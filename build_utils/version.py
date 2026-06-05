"""Version parsing and GitHub release helpers.

Handles version string manipulation, GitHub API response
parsing, and download-URL extraction used by both the local
batch script and the CI workflows.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


# ── Version dataclass ────────────────────────────────────────────

@dataclass(frozen=True, order=True)
class Version:
    """Semantic version parsed from an Aseprite tag (e.g. ``v1.3.17``)."""

    major: int
    minor: int
    patch: int

    _TAG_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")

    @classmethod
    def parse(cls, tag: str) -> "Version":
        """Parse *tag* into a ``Version``.

        Accepts both ``"v1.3.17"`` and ``"1.3.17"`` forms.

        Raises ``ValueError`` on malformed input.
        """
        m = cls._TAG_RE.match(tag.strip())
        if not m:
            raise ValueError(f"Invalid version tag: {tag!r}")
        return cls(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    def __str__(self) -> str:
        return f"v{self.major}.{self.minor}.{self.patch}"

    @property
    def clean(self) -> str:
        """Version string without the leading ``v`` (for packaging)."""
        return f"{self.major}.{self.minor}.{self.patch}"


# ── GitHub release parsing ───────────────────────────────────────

def find_source_asset_url(assets: List[Dict[str, Any]]) -> Optional[str]:
    """Return the ``browser_download_url`` of the *Source.zip* asset.

    Returns ``None`` if no matching asset is found.
    """
    for asset in assets:
        name = asset.get("name", "")
        if name.lower().endswith("source.zip"):
            url = asset.get("browser_download_url")
            if url:
                return str(url)
    return None


def parse_release_response(
    response_json: Dict[str, Any],
) -> tuple[Optional[str], Optional[Version]]:
    """Extract the source download URL and version from a GitHub release.

    Parameters
    ----------
    response_json:
        Decoded JSON from ``/repos/aseprite/aseprite/releases/latest``.

    Returns
    -------
    tuple
        ``(download_url, version)`` – either may be ``None`` on failure.
    """
    tag = response_json.get("tag_name")
    version: Optional[Version] = None
    if tag:
        try:
            version = Version.parse(tag)
        except ValueError:
            version = None

    assets: List[Dict[str, Any]] = response_json.get("assets", [])
    url = find_source_asset_url(assets)
    return url, version


def build_deb_filename(version: Version) -> str:
    """Return the expected ``.deb`` filename for a Linux build."""
    return f"aseprite-{version}-linux.deb"


def build_portable_filename(version: Version) -> str:
    """Return the expected portable ``.tar.gz`` filename for a Linux build."""
    return f"aseprite-{version}-linux-portable.tar.gz"
