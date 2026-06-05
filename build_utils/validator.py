"""Build-environment and workflow validation utilities.

Provides helpers that verify the host has the necessary tools,
that paths exist, and that workflow YAML files contain the
expected structure.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from build_utils.config import REQUIRED_TOOLS, BuildConfig


# ── Tool checking ────────────────────────────────────────────────

def check_tool(name: str) -> bool:
    """Return ``True`` if *name* is found on ``$PATH``."""
    return shutil.which(name) is not None


def check_required_tools(target_platform: str) -> Dict[str, bool]:
    """Check every required tool for *target_platform*.

    Returns a mapping ``{tool_name: is_available}``.
    """
    tools = REQUIRED_TOOLS.get(target_platform.lower(), [])
    return {t: check_tool(t) for t in tools}


def missing_tools(target_platform: str) -> List[str]:
    """Return the list of tools that are **not** available."""
    return [
        t for t, ok in check_required_tools(target_platform).items() if not ok
    ]


# ── Path validation ──────────────────────────────────────────────

@dataclass
class PathCheckResult:
    """Outcome of validating the paths in a ``BuildConfig``."""

    missing: List[str] = field(default_factory=list)
    exists: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.missing) == 0


def validate_paths(cfg: BuildConfig) -> PathCheckResult:
    """Check whether the key directories in *cfg* exist."""
    result = PathCheckResult()
    for label, path in [
        ("root_dir", cfg.root_dir),
        ("aseprite_dir", cfg.aseprite_dir),
        ("build_dir", cfg.build_dir),
        ("skia_dir", cfg.skia_dir),
    ]:
        if os.path.isdir(path):
            result.exists.append(label)
        else:
            result.missing.append(label)
    return result


# ── Workflow YAML validation ─────────────────────────────────────

@dataclass
class WorkflowCheckResult:
    """Outcome of validating a GitHub Actions workflow file."""

    valid: bool
    errors: List[str] = field(default_factory=list)
    jobs: List[str] = field(default_factory=list)


def validate_workflow(path: str) -> WorkflowCheckResult:
    """Parse and validate a GitHub Actions workflow YAML file.

    Checks:
    * File exists and is valid YAML.
    * Top-level ``name`` key present.
    * ``on`` trigger key present.
    * ``jobs`` mapping present with at least one job.
    * Each job has a ``runs-on`` and ``steps`` key.
    """
    errors: List[str] = []
    jobs: List[str] = []

    if not os.path.isfile(path):
        return WorkflowCheckResult(valid=False, errors=[f"File not found: {path}"])

    try:
        with open(path, "r") as fh:
            data: Optional[Dict[str, Any]] = yaml.safe_load(fh)
    except yaml.YAMLError as exc:
        return WorkflowCheckResult(valid=False, errors=[f"YAML parse error: {exc}"])

    if data is None or not isinstance(data, dict):
        return WorkflowCheckResult(valid=False, errors=["Empty or non-mapping YAML"])

    if "name" not in data:
        errors.append("Missing top-level 'name' key")

    if "on" not in data and True not in data:
        errors.append("Missing 'on' trigger key")

    jobs_data = data.get("jobs")
    if not isinstance(jobs_data, dict) or len(jobs_data) == 0:
        errors.append("Missing or empty 'jobs' mapping")
        return WorkflowCheckResult(valid=len(errors) == 0, errors=errors, jobs=jobs)

    for job_name, job_body in jobs_data.items():
        jobs.append(job_name)
        if not isinstance(job_body, dict):
            errors.append(f"Job '{job_name}' is not a mapping")
            continue
        if "runs-on" not in job_body:
            errors.append(f"Job '{job_name}' missing 'runs-on'")
        if "steps" not in job_body:
            errors.append(f"Job '{job_name}' missing 'steps'")

    return WorkflowCheckResult(valid=len(errors) == 0, errors=errors, jobs=jobs)


def validate_all_workflows(repo_root: str) -> Dict[str, WorkflowCheckResult]:
    """Validate every ``.yml`` / ``.yaml`` file under ``.github/workflows``."""
    wf_dir = os.path.join(repo_root, ".github", "workflows")
    results: Dict[str, WorkflowCheckResult] = {}
    if not os.path.isdir(wf_dir):
        return results
    for fname in sorted(os.listdir(wf_dir)):
        if fname.endswith((".yml", ".yaml")):
            results[fname] = validate_workflow(os.path.join(wf_dir, fname))
    return results
