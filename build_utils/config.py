"""Build configuration helpers.

Centralises path construction, platform-specific defaults,
and Skia / Aseprite download-URL generation so they can be
unit-tested independently of the CI environment.
"""

from __future__ import annotations

import os
import platform
from dataclasses import dataclass, field
from typing import Dict, List

# ── Public constants ──────────────────────────────────────────────

GITHUB_API_LATEST = (
    "https://api.github.com/repos/aseprite/aseprite/releases/latest"
)

SKIA_URLS: Dict[str, str] = {
    "windows": (
        "https://github.com/aseprite/skia/releases/latest/download/"
        "Skia-Windows-Release-x64.zip"
    ),
    "linux": (
        "https://github.com/aseprite/skia/releases/download/"
        "m124-08a5439a6b/Skia-Linux-Release-x64-libstdc++.zip"
    ),
}

REQUIRED_TOOLS: Dict[str, List[str]] = {
    "windows": ["cmake", "ninja"],
    "linux": ["cmake", "ninja", "clang", "clang++"],
}

LINUX_APT_DEPS: List[str] = [
    "g++",
    "clang",
    "cmake",
    "ninja-build",
    "libx11-dev",
    "libxcursor-dev",
    "libxi-dev",
    "libxrandr-dev",
    "libgl1-mesa-dev",
    "libfontconfig1-dev",
]


# ── BuildConfig dataclass ────────────────────────────────────────

@dataclass
class BuildConfig:
    """Immutable snapshot of all paths / URLs needed for a build."""

    root_dir: str
    aseprite_dir: str = ""
    build_dir: str = ""
    skia_dir: str = ""
    installer_dir: str = ""
    skia_url: str = ""
    target_platform: str = field(default_factory=lambda: _detect_platform())

    def __post_init__(self) -> None:
        if not self.root_dir:
            raise ValueError("root_dir must not be empty")
        if not self.aseprite_dir:
            self.aseprite_dir = os.path.join(self.root_dir, "aseprite")
        if not self.build_dir:
            self.build_dir = os.path.join(self.root_dir, "build")
        if not self.skia_dir:
            self.skia_dir = os.path.join(self.root_dir, "skia")
        if not self.installer_dir:
            self.installer_dir = os.path.join(self.root_dir, "installer")
        if not self.skia_url:
            self.skia_url = get_skia_url(self.target_platform)

    @property
    def skia_library_dir(self) -> str:
        if self.target_platform == "windows":
            return os.path.join(self.skia_dir, "out", "Release-x64")
        return os.path.join(self.skia_dir, "out", "Release-x64")

    @property
    def required_tools(self) -> List[str]:
        return REQUIRED_TOOLS.get(self.target_platform, [])


# ── Helper functions ─────────────────────────────────────────────

def _detect_platform() -> str:
    """Return normalised platform name (``windows`` or ``linux``)."""
    system = platform.system().lower()
    if system == "windows":
        return "windows"
    return "linux"


def get_skia_url(target_platform: str) -> str:
    """Return the Skia download URL for *target_platform*.

    Raises ``ValueError`` for unsupported platforms.
    """
    target_platform = target_platform.lower()
    if target_platform not in SKIA_URLS:
        raise ValueError(
            f"Unsupported platform: {target_platform!r}. "
            f"Supported: {sorted(SKIA_URLS)}"
        )
    return SKIA_URLS[target_platform]


def get_cmake_flags(cfg: BuildConfig) -> Dict[str, str]:
    """Build the CMake flag dictionary for *cfg*.

    This mirrors the flags used in the CI workflows.
    """
    flags: Dict[str, str] = {
        "CMAKE_BUILD_TYPE": (
            "RelWithDebInfo" if cfg.target_platform == "windows" else "Release"
        ),
        "LAF_BACKEND": "skia",
        "SKIA_DIR": cfg.skia_dir,
        "SKIA_LIBRARY_DIR": cfg.skia_library_dir,
        "ENABLE_UPDATER": "OFF",
    }
    if cfg.target_platform == "windows":
        skia_lib = os.path.join(cfg.skia_library_dir, "skia.lib")
        flags["SKIA_LIBRARY"] = skia_lib
    if cfg.target_platform == "linux":
        flags["CMAKE_CXX_FLAGS:STRING"] = "-stdlib=libstdc++"
        flags["CMAKE_EXE_LINKER_FLAGS:STRING"] = "-stdlib=libstdc++"
        flags["ENABLE_TESTS"] = "OFF"
    return flags
