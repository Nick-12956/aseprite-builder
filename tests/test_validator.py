"""Tests for build_utils.validator."""

from __future__ import annotations

import os
import textwrap
from pathlib import Path
from unittest.mock import patch

import pytest

from build_utils.config import BuildConfig
from build_utils.validator import (
    PathCheckResult,
    WorkflowCheckResult,
    check_required_tools,
    check_tool,
    missing_tools,
    validate_all_workflows,
    validate_paths,
    validate_workflow,
)


# ── check_tool ───────────────────────────────────────────────────


class TestCheckTool:
    def test_known_tool(self) -> None:
        # 'ls' or 'python3' should always exist in CI / dev
        assert check_tool("ls") is True or check_tool("python3") is True

    def test_nonexistent_tool(self) -> None:
        assert check_tool("this_tool_does_not_exist_12345") is False

    @patch("build_utils.validator.shutil.which", return_value="/usr/bin/cmake")
    def test_with_mock(self, _mock: object) -> None:
        assert check_tool("cmake") is True

    @patch("build_utils.validator.shutil.which", return_value=None)
    def test_with_mock_missing(self, _mock: object) -> None:
        assert check_tool("cmake") is False


# ── check_required_tools / missing_tools ─────────────────────────


class TestRequiredTools:
    @patch("build_utils.validator.shutil.which", return_value="/usr/bin/tool")
    def test_all_present(self, _mock: object) -> None:
        result = check_required_tools("windows")
        assert all(result.values())

    @patch("build_utils.validator.shutil.which", return_value=None)
    def test_all_missing(self, _mock: object) -> None:
        result = check_required_tools("linux")
        assert not any(result.values())

    @patch("build_utils.validator.shutil.which", return_value=None)
    def test_missing_tools_returns_names(self, _mock: object) -> None:
        names = missing_tools("windows")
        assert "cmake" in names
        assert "ninja" in names

    def test_unknown_platform_returns_empty(self) -> None:
        assert check_required_tools("freebsd") == {}
        assert missing_tools("freebsd") == []


# ── PathCheckResult ──────────────────────────────────────────────


class TestPathCheckResult:
    def test_ok_when_no_missing(self) -> None:
        r = PathCheckResult(missing=[], exists=["a"])
        assert r.ok is True

    def test_not_ok_when_missing(self) -> None:
        r = PathCheckResult(missing=["a"], exists=[])
        assert r.ok is False


# ── validate_paths ───────────────────────────────────────────────


class TestValidatePaths:
    def test_all_dirs_exist(self, tmp_path: Path) -> None:
        root = tmp_path / "workspace"
        for d in ("aseprite", "build", "skia"):
            (root / d).mkdir(parents=True)
        cfg = BuildConfig(
            root_dir=str(root),
            aseprite_dir=str(root / "aseprite"),
            build_dir=str(root / "build"),
            skia_dir=str(root / "skia"),
            target_platform="linux",
        )
        result = validate_paths(cfg)
        assert result.ok

    def test_missing_dirs_reported(self, tmp_path: Path) -> None:
        cfg = BuildConfig(
            root_dir=str(tmp_path / "nope"),
            target_platform="linux",
        )
        result = validate_paths(cfg)
        assert not result.ok
        assert "root_dir" in result.missing


# ── validate_workflow ────────────────────────────────────────────


class TestValidateWorkflow:
    def _write_yaml(self, tmp_path: Path, content: str, name: str = "wf.yml") -> str:
        p = tmp_path / name
        p.write_text(textwrap.dedent(content))
        return str(p)

    def test_valid_workflow(self, tmp_path: Path) -> None:
        path = self._write_yaml(
            tmp_path,
            """\
            name: CI
            on: push
            jobs:
              build:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@v4
            """,
        )
        result = validate_workflow(path)
        assert result.valid
        assert "build" in result.jobs

    def test_missing_file(self) -> None:
        result = validate_workflow("/does/not/exist.yml")
        assert not result.valid
        assert any("not found" in e.lower() for e in result.errors)

    def test_missing_name_key(self, tmp_path: Path) -> None:
        path = self._write_yaml(
            tmp_path,
            """\
            on: push
            jobs:
              build:
                runs-on: ubuntu-latest
                steps:
                  - run: echo hi
            """,
        )
        result = validate_workflow(path)
        assert not result.valid
        assert any("name" in e for e in result.errors)

    def test_missing_on_key(self, tmp_path: Path) -> None:
        path = self._write_yaml(
            tmp_path,
            """\
            name: CI
            jobs:
              build:
                runs-on: ubuntu-latest
                steps:
                  - run: echo hi
            """,
        )
        result = validate_workflow(path)
        assert not result.valid
        assert any("on" in e.lower() for e in result.errors)

    def test_empty_jobs(self, tmp_path: Path) -> None:
        path = self._write_yaml(
            tmp_path,
            """\
            name: CI
            on: push
            jobs: {}
            """,
        )
        result = validate_workflow(path)
        assert not result.valid

    def test_job_missing_runs_on(self, tmp_path: Path) -> None:
        path = self._write_yaml(
            tmp_path,
            """\
            name: CI
            on: push
            jobs:
              build:
                steps:
                  - run: echo hi
            """,
        )
        result = validate_workflow(path)
        assert not result.valid
        assert any("runs-on" in e for e in result.errors)

    def test_job_missing_steps(self, tmp_path: Path) -> None:
        path = self._write_yaml(
            tmp_path,
            """\
            name: CI
            on: push
            jobs:
              build:
                runs-on: ubuntu-latest
            """,
        )
        result = validate_workflow(path)
        assert not result.valid
        assert any("steps" in e for e in result.errors)

    def test_invalid_yaml(self, tmp_path: Path) -> None:
        path = self._write_yaml(tmp_path, ":::bad yaml\n  - broken")
        result = validate_workflow(path)
        assert not result.valid

    def test_empty_file(self, tmp_path: Path) -> None:
        path = self._write_yaml(tmp_path, "")
        result = validate_workflow(path)
        assert not result.valid


# ── validate_all_workflows ───────────────────────────────────────


class TestValidateAllWorkflows:
    def test_real_repo_workflows(self) -> None:
        """Validate the actual workflow files in this repository."""
        repo_root = os.path.join(os.path.dirname(__file__), "..")
        results = validate_all_workflows(repo_root)
        assert len(results) >= 2
        for name, r in results.items():
            assert r.valid, f"{name}: {r.errors}"

    def test_empty_directory(self, tmp_path: Path) -> None:
        results = validate_all_workflows(str(tmp_path))
        assert results == {}

    def test_multiple_files(self, tmp_path: Path) -> None:
        wf_dir = tmp_path / ".github" / "workflows"
        wf_dir.mkdir(parents=True)
        (wf_dir / "a.yml").write_text(
            "name: A\non: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo\n"
        )
        (wf_dir / "b.yml").write_text(
            "name: B\non: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo\n"
        )
        results = validate_all_workflows(str(tmp_path))
        assert len(results) == 2
        assert all(r.valid for r in results.values())
