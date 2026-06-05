"""Tests for build_utils.config."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest

from build_utils.config import (
    GITHUB_API_LATEST,
    LINUX_APT_DEPS,
    REQUIRED_TOOLS,
    SKIA_URLS,
    BuildConfig,
    get_cmake_flags,
    get_skia_url,
)


# ── Constants ────────────────────────────────────────────────────


class TestConstants:
    def test_github_api_latest_url(self) -> None:
        assert GITHUB_API_LATEST.startswith("https://api.github.com/")
        assert "aseprite/aseprite" in GITHUB_API_LATEST

    def test_skia_urls_has_windows_and_linux(self) -> None:
        assert "windows" in SKIA_URLS
        assert "linux" in SKIA_URLS

    def test_skia_urls_are_https(self) -> None:
        for url in SKIA_URLS.values():
            assert url.startswith("https://")

    def test_required_tools_windows(self) -> None:
        assert "cmake" in REQUIRED_TOOLS["windows"]
        assert "ninja" in REQUIRED_TOOLS["windows"]

    def test_required_tools_linux(self) -> None:
        assert "cmake" in REQUIRED_TOOLS["linux"]
        assert "ninja" in REQUIRED_TOOLS["linux"]
        assert "clang" in REQUIRED_TOOLS["linux"]

    def test_linux_apt_deps_not_empty(self) -> None:
        assert len(LINUX_APT_DEPS) > 0
        assert "cmake" in LINUX_APT_DEPS


# ── get_skia_url ─────────────────────────────────────────────────


class TestGetSkiaUrl:
    def test_windows(self) -> None:
        url = get_skia_url("windows")
        assert "Windows" in url
        assert url.endswith(".zip")

    def test_linux(self) -> None:
        url = get_skia_url("linux")
        assert "Linux" in url

    def test_case_insensitive(self) -> None:
        assert get_skia_url("WINDOWS") == get_skia_url("windows")
        assert get_skia_url("Linux") == get_skia_url("linux")

    def test_unsupported_platform_raises(self) -> None:
        with pytest.raises(ValueError, match="Unsupported platform"):
            get_skia_url("macos")


# ── BuildConfig ──────────────────────────────────────────────────


class TestBuildConfig:
    def test_auto_populates_subdirs(self) -> None:
        cfg = BuildConfig(root_dir="/tmp/workspace", target_platform="windows")
        assert cfg.aseprite_dir == os.path.join("/tmp/workspace", "aseprite")
        assert cfg.build_dir == os.path.join("/tmp/workspace", "build")
        assert cfg.skia_dir == os.path.join("/tmp/workspace", "skia")
        assert cfg.installer_dir == os.path.join("/tmp/workspace", "installer")

    def test_explicit_subdirs_not_overwritten(self) -> None:
        cfg = BuildConfig(
            root_dir="/tmp/workspace",
            aseprite_dir="/custom/ase",
            target_platform="linux",
        )
        assert cfg.aseprite_dir == "/custom/ase"

    def test_empty_root_dir_raises(self) -> None:
        with pytest.raises(ValueError, match="root_dir must not be empty"):
            BuildConfig(root_dir="")

    def test_skia_url_auto_set(self) -> None:
        cfg = BuildConfig(root_dir="/ws", target_platform="linux")
        assert "Linux" in cfg.skia_url

    def test_skia_library_dir(self) -> None:
        cfg = BuildConfig(root_dir="/ws", target_platform="windows")
        assert cfg.skia_library_dir.endswith(os.path.join("out", "Release-x64"))

    def test_required_tools_property(self) -> None:
        cfg = BuildConfig(root_dir="/ws", target_platform="linux")
        assert "cmake" in cfg.required_tools

    @patch("build_utils.config._detect_platform", return_value="linux")
    def test_platform_auto_detected(self, _mock: object) -> None:
        cfg = BuildConfig(root_dir="/ws")
        assert cfg.target_platform == "linux"


# ── get_cmake_flags ──────────────────────────────────────────────


class TestGetCmakeFlags:
    def test_windows_flags(self) -> None:
        cfg = BuildConfig(root_dir="/ws", target_platform="windows")
        flags = get_cmake_flags(cfg)
        assert flags["CMAKE_BUILD_TYPE"] == "RelWithDebInfo"
        assert flags["LAF_BACKEND"] == "skia"
        assert "SKIA_LIBRARY" in flags
        assert flags["ENABLE_UPDATER"] == "OFF"

    def test_linux_flags(self) -> None:
        cfg = BuildConfig(root_dir="/ws", target_platform="linux")
        flags = get_cmake_flags(cfg)
        assert flags["CMAKE_BUILD_TYPE"] == "Release"
        assert flags["ENABLE_TESTS"] == "OFF"
        assert "CMAKE_CXX_FLAGS:STRING" in flags
        assert "SKIA_LIBRARY" not in flags

    def test_skia_dir_in_flags(self) -> None:
        cfg = BuildConfig(root_dir="/ws", target_platform="windows")
        flags = get_cmake_flags(cfg)
        assert flags["SKIA_DIR"] == cfg.skia_dir
