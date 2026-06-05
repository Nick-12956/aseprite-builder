"""Tests for build_utils.version."""

from __future__ import annotations

import pytest

from build_utils.version import (
    Version,
    build_deb_filename,
    build_portable_filename,
    find_source_asset_url,
    parse_release_response,
)


# ── Version parsing ──────────────────────────────────────────────


class TestVersionParse:
    def test_with_v_prefix(self) -> None:
        v = Version.parse("v1.3.17")
        assert v.major == 1
        assert v.minor == 3
        assert v.patch == 17

    def test_without_v_prefix(self) -> None:
        v = Version.parse("1.3.17")
        assert (v.major, v.minor, v.patch) == (1, 3, 17)

    def test_leading_trailing_whitespace(self) -> None:
        v = Version.parse("  v2.0.0  ")
        assert v == Version(2, 0, 0)

    def test_invalid_tag_raises(self) -> None:
        with pytest.raises(ValueError, match="Invalid version tag"):
            Version.parse("not-a-version")

    def test_partial_version_raises(self) -> None:
        with pytest.raises(ValueError):
            Version.parse("v1.3")

    def test_empty_string_raises(self) -> None:
        with pytest.raises(ValueError):
            Version.parse("")


# ── Version display ──────────────────────────────────────────────


class TestVersionDisplay:
    def test_str(self) -> None:
        assert str(Version(1, 3, 17)) == "v1.3.17"

    def test_clean(self) -> None:
        assert Version(1, 3, 17).clean == "1.3.17"


# ── Version ordering ────────────────────────────────────────────


class TestVersionOrdering:
    def test_equal(self) -> None:
        assert Version(1, 3, 17) == Version(1, 3, 17)

    def test_less_than_patch(self) -> None:
        assert Version(1, 3, 16) < Version(1, 3, 17)

    def test_less_than_minor(self) -> None:
        assert Version(1, 2, 99) < Version(1, 3, 0)

    def test_less_than_major(self) -> None:
        assert Version(0, 99, 99) < Version(1, 0, 0)

    def test_greater_than(self) -> None:
        assert Version(2, 0, 0) > Version(1, 99, 99)


# ── find_source_asset_url ───────────────────────────────────────


class TestFindSourceAssetUrl:
    def test_finds_source_zip(self) -> None:
        assets = [
            {"name": "Aseprite-v1.3.17-Source.zip", "browser_download_url": "https://example.com/src.zip"},
            {"name": "other.tar.gz", "browser_download_url": "https://example.com/other"},
        ]
        assert find_source_asset_url(assets) == "https://example.com/src.zip"

    def test_case_insensitive_match(self) -> None:
        assets = [
            {"name": "SOURCE.ZIP", "browser_download_url": "https://example.com/src.zip"},
        ]
        assert find_source_asset_url(assets) == "https://example.com/src.zip"

    def test_returns_none_when_no_match(self) -> None:
        assets = [
            {"name": "readme.md", "browser_download_url": "https://example.com/readme"},
        ]
        assert find_source_asset_url(assets) is None

    def test_empty_assets(self) -> None:
        assert find_source_asset_url([]) is None

    def test_skips_asset_without_url(self) -> None:
        assets = [{"name": "Source.zip"}]
        assert find_source_asset_url(assets) is None


# ── parse_release_response ───────────────────────────────────────


class TestParseReleaseResponse:
    def _make_response(
        self,
        tag: str = "v1.3.17",
        asset_name: str = "Aseprite-v1.3.17-Source.zip",
        asset_url: str = "https://example.com/src.zip",
    ) -> dict:
        return {
            "tag_name": tag,
            "assets": [
                {"name": asset_name, "browser_download_url": asset_url},
            ],
        }

    def test_happy_path(self) -> None:
        url, version = parse_release_response(self._make_response())
        assert url == "https://example.com/src.zip"
        assert version == Version(1, 3, 17)

    def test_missing_tag(self) -> None:
        resp = {"assets": [{"name": "Source.zip", "browser_download_url": "u"}]}
        url, version = parse_release_response(resp)
        assert url == "u"
        assert version is None

    def test_invalid_tag(self) -> None:
        resp = self._make_response(tag="latest")
        _, version = parse_release_response(resp)
        assert version is None

    def test_no_source_asset(self) -> None:
        resp = self._make_response(asset_name="README.md")
        url, version = parse_release_response(resp)
        assert url is None
        assert version == Version(1, 3, 17)

    def test_empty_response(self) -> None:
        url, version = parse_release_response({})
        assert url is None
        assert version is None


# ── Filename builders ────────────────────────────────────────────


class TestFilenameBuilders:
    def test_deb_filename(self) -> None:
        v = Version(1, 3, 17)
        assert build_deb_filename(v) == "aseprite-v1.3.17-linux.deb"

    def test_portable_filename(self) -> None:
        v = Version(1, 3, 17)
        assert build_portable_filename(v) == "aseprite-v1.3.17-linux-portable.tar.gz"
