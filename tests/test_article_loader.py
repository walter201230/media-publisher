from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from article.loader import (
    SCHEDULE_FORMAT,
    _normalize_list,
    _parse_schedule,
    _resolve_path,
    load_from_markdown,
)


class TestNormalizeList:
    def test_none_returns_empty(self):
        assert _normalize_list(None) == []

    def test_comma_string(self):
        assert _normalize_list("a, b ,c") == ["a", "b", "c"]

    def test_empty_string(self):
        assert _normalize_list("") == []

    def test_string_with_only_commas(self):
        assert _normalize_list(",, ,") == []

    def test_list_input(self):
        assert _normalize_list(["a", "b"]) == ["a", "b"]

    def test_list_with_whitespace(self):
        assert _normalize_list(["  a  ", "b"]) == ["a", "b"]

    def test_list_with_empty_items_dropped(self):
        assert _normalize_list(["a", "", "  "]) == ["a"]

    def test_tuple_input(self):
        assert _normalize_list(("a", "b")) == ["a", "b"]

    def test_non_string_items_converted(self):
        assert _normalize_list([1, 2]) == ["1", "2"]

    def test_invalid_type_raises(self):
        with pytest.raises(TypeError):
            _normalize_list(123)
        with pytest.raises(TypeError):
            _normalize_list({"a": 1})


class TestParseSchedule:
    def test_none(self):
        assert _parse_schedule(None) is None

    def test_empty_string(self):
        assert _parse_schedule("") is None

    def test_valid_format(self):
        result = _parse_schedule("2026-05-14 10:30")
        assert result == datetime(2026, 5, 14, 10, 30)

    def test_strips_whitespace(self):
        result = _parse_schedule("  2026-05-14 10:30  ")
        assert result == datetime(2026, 5, 14, 10, 30)

    def test_datetime_passthrough(self):
        dt = datetime(2026, 1, 1, 0, 0)
        assert _parse_schedule(dt) is dt

    def test_invalid_format_raises(self):
        with pytest.raises(ValueError):
            _parse_schedule("2026/05/14 10:30")

    def test_unsupported_type_raises(self):
        with pytest.raises(TypeError):
            _parse_schedule(12345)


class TestResolvePath:
    def test_absolute_path_unchanged(self, tmp_path):
        p = _resolve_path("/etc/hosts", tmp_path)
        assert p == Path("/etc/hosts")

    def test_relative_path_resolved_against_base(self, tmp_path):
        p = _resolve_path("media/a.jpg", tmp_path)
        assert p == (tmp_path / "media/a.jpg").resolve()

    def test_tilde_expanded(self, tmp_path):
        p = _resolve_path("~/x.jpg", tmp_path)
        # ~ 已被 expanduser
        assert "~" not in str(p)


class TestLoadFromMarkdown:
    def _write(self, tmp_path: Path, content: str, name: str = "a.md") -> Path:
        md = tmp_path / name
        md.write_text(content, encoding="utf-8")
        return md

    def test_minimal_note(self, tmp_path):
        md = self._write(
            tmp_path,
            "---\ntitle: T\ntype: note\n---\nBody\n",
        )
        article = load_from_markdown(md)
        assert article.title == "T"
        assert article.type == "note"
        assert "Body" in article.content_md
        assert article.tags == []
        assert article.publish_to == []
        assert article.account == "creator"

    def test_full_frontmatter(self, tmp_path):
        (tmp_path / "v.mp4").write_text("")
        md = self._write(
            tmp_path,
            "---\n"
            "title: T\n"
            "type: video\n"
            "media: v.mp4\n"
            "tags: [a, b]\n"
            "publish_to: xiaohongshu, douyin\n"
            "account: alice\n"
            "schedule: 2026-05-14 10:30\n"
            "desc: some desc\n"
            "---\nBody\n",
        )
        article = load_from_markdown(md)
        assert article.tags == ["a", "b"]
        assert article.publish_to == ["xiaohongshu", "douyin"]
        assert article.account == "alice"
        assert article.schedule == datetime(2026, 5, 14, 10, 30)
        assert article.desc == "some desc"
        assert article.media[0].name == "v.mp4"

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_from_markdown(tmp_path / "nope.md")

    def test_missing_title_raises(self, tmp_path):
        md = self._write(tmp_path, "---\ntype: note\n---\nBody\n")
        with pytest.raises(ValueError, match="title"):
            load_from_markdown(md)

    def test_invalid_type_raises(self, tmp_path):
        md = self._write(tmp_path, "---\ntitle: T\ntype: blog\n---\nBody\n")
        with pytest.raises(ValueError, match="type"):
            load_from_markdown(md)

    def test_video_requires_media(self, tmp_path):
        md = self._write(tmp_path, "---\ntitle: T\ntype: video\n---\nBody\n")
        with pytest.raises(ValueError, match="media"):
            load_from_markdown(md)

    def test_default_type_is_note(self, tmp_path):
        md = self._write(tmp_path, "---\ntitle: T\n---\nBody\n")
        article = load_from_markdown(md)
        assert article.type == "note"


def test_schedule_format_constant():
    """SCHEDULE_FORMAT 应与 strftime/strptime 对应。"""
    sample = datetime(2026, 1, 2, 3, 4)
    formatted = sample.strftime(SCHEDULE_FORMAT)
    assert datetime.strptime(formatted, SCHEDULE_FORMAT) == sample
