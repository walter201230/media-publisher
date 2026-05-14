from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from adapters._common import (
    account_file_for,
    build_note_payload,
    build_note_text,
    build_video_payload,
    collect_artifacts,
    make_dry_run_result,
    make_missing_cookie_result,
    make_success_result,
    nested_account_file_for,
)
from article.model import Article


def _article(**overrides) -> Article:
    base = dict(
        title="标题",
        type="note",
        content_md="正文内容",
        tags=["t1", "t2"],
        media=[Path("/tmp/a.jpg")],
        cover=None,
        publish_to=[],
        schedule=None,
        account="alice",
        desc="",
        source_path=None,
    )
    base.update(overrides)
    return Article(**base)


class TestAccountFileResolution:
    def test_flat(self):
        p = account_file_for(Path("/base"), "xiaohongshu", "alice")
        assert p == Path("/base/cookies/xiaohongshu_alice.json")

    def test_nested(self):
        p = nested_account_file_for(Path("/base"), "tencent_uploader", "alice")
        assert p == Path("/base/cookies/tencent_uploader/alice.json")


class TestBuildNoteText:
    def test_uses_desc_when_present(self):
        article = _article(desc="自定义描述")
        assert build_note_text(article).startswith("自定义描述")

    def test_falls_back_to_content_md(self):
        article = _article(desc="", content_md="MD 内容")
        assert build_note_text(article).startswith("MD 内容")

    def test_appends_tags(self):
        article = _article(desc="hi", tags=["a", "b"])
        text = build_note_text(article)
        assert "#a #b" in text


class TestBuildVideoPayload:
    def test_basic(self):
        article = _article(
            type="video",
            media=[Path("/tmp/v.mp4")],
            cover=Path("/tmp/c.jpg"),
            desc="d",
            schedule=datetime(2026, 5, 1, 9, 0),
        )
        payload = build_video_payload(article, platform_label="测试")
        assert payload["kind"] == "video"
        assert payload["title"] == "标题"
        assert payload["file_path"] == "/tmp/v.mp4"
        assert payload["tags"] == ["t1", "t2"]
        assert payload["thumbnail_path"] == "/tmp/c.jpg"
        assert payload["desc"] == "d"
        assert payload["schedule"] == datetime(2026, 5, 1, 9, 0)
        assert payload["account"] == "alice"

    def test_no_cover_is_none(self):
        article = _article(type="video", media=[Path("/tmp/v.mp4")], cover=None)
        assert build_video_payload(article, platform_label="x")["thumbnail_path"] is None

    def test_rejects_non_video_type(self):
        article = _article(type="note")
        with pytest.raises(ValueError, match="仅用于 type=video"):
            build_video_payload(article, platform_label="x")

    def test_rejects_empty_media(self):
        article = _article(type="video", media=[])
        with pytest.raises(ValueError, match="media 不能为空"):
            build_video_payload(article, platform_label="x")


class TestBuildNotePayload:
    def test_basic(self):
        article = _article(media=[Path("/tmp/a.jpg"), Path("/tmp/b.jpg")])
        payload = build_note_payload(
            article, platform_label="测试", missing_media_hint="should not happen"
        )
        assert payload["kind"] == "note"
        assert payload["image_paths"] == ["/tmp/a.jpg", "/tmp/b.jpg"]
        assert "正文内容" in payload["note"]
        assert payload["tags"] == ["t1", "t2"]

    def test_empty_media_uses_custom_hint(self):
        article = _article(media=[])
        with pytest.raises(ValueError, match="自定义提示"):
            build_note_payload(article, platform_label="x", missing_media_hint="自定义提示")


class TestArtifactsCollection:
    def test_video_only(self):
        artifacts = collect_artifacts({"file_path": "/tmp/v.mp4"})
        assert artifacts == ["/tmp/v.mp4"]

    def test_images_only(self):
        artifacts = collect_artifacts({"image_paths": ["a", "b"]})
        assert artifacts == ["a", "b"]

    def test_both(self):
        artifacts = collect_artifacts(
            {"image_paths": ["a"], "file_path": "/tmp/v.mp4"}
        )
        assert artifacts == ["a", "/tmp/v.mp4"]

    def test_neither(self):
        assert collect_artifacts({}) == []

    def test_none_image_paths_safe(self):
        assert collect_artifacts({"image_paths": None, "file_path": "v"}) == ["v"]


class TestResultBuilders:
    def test_dry_run_success(self):
        payload = {"image_paths": ["a"], "file_path": "v"}
        result = make_dry_run_result("xhs", payload)
        assert result.platform == "xhs"
        assert result.success is True
        assert "dry-run" in result.message
        assert result.artifacts == ["a", "v"]

    def test_dry_run_custom_message(self):
        result = make_dry_run_result("x", {}, message="自定义 dry-run 文案")
        assert result.message == "自定义 dry-run 文案"

    def test_missing_cookie_failure(self):
        result = make_missing_cookie_result(
            "xhs",
            {"account": "alice"},
            Path("/tmp/missing.json"),
            login_hint="run login first",
        )
        assert result.success is False
        assert "找不到 cookie" in result.message
        assert "missing.json" in result.message
        assert "run login first" in result.message

    def test_success_default_message(self):
        result = make_success_result("xhs", {"file_path": "v"})
        assert result.success is True
        assert result.message == "发布完成"
        assert result.artifacts == ["v"]

    def test_success_custom_message(self):
        result = make_success_result("x", {}, message="发推完成")
        assert result.message == "发推完成"
