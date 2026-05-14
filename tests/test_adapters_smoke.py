"""Adapter 烟雾测试：验证 adapt() 不依赖 uploader，能为各平台正确生成 payload。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from adapters.douyin import adapter as douyin_adapter
from adapters.kuaishou import adapter as kuaishou_adapter
from adapters.tencent import adapter as tencent_adapter
from adapters.x import adapter as x_adapter
from adapters.xiaohongshu import adapter as xhs_adapter
from article.model import Article


def _article(article_type="note", **overrides) -> Article:
    base = dict(
        title="标题",
        type=article_type,
        content_md="正文内容 ABC",
        tags=["生活", "记录"],
        media=[Path("/tmp/a.jpg"), Path("/tmp/b.jpg")],
        cover=None,
        publish_to=[],
        schedule=None,
        account="alice",
        desc="",
    )
    base.update(overrides)
    return Article(**base)


VIDEO_LIKE_ADAPTERS = [douyin_adapter, kuaishou_adapter, xhs_adapter, tencent_adapter]


class TestSupports:
    @pytest.mark.parametrize("adapter", VIDEO_LIKE_ADAPTERS)
    def test_supports_video_and_note(self, adapter):
        assert adapter.supports("note")
        assert adapter.supports("video")
        assert adapter.supports("article")

    @pytest.mark.parametrize("adapter", VIDEO_LIKE_ADAPTERS)
    def test_rejects_unknown(self, adapter):
        assert not adapter.supports("xxx")

    def test_x_only_text_types(self):
        assert x_adapter.supports("note")
        assert x_adapter.supports("article")
        assert not x_adapter.supports("video")


class TestVideoAdaptBehavior:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("adapter", VIDEO_LIKE_ADAPTERS)
    async def test_video_payload_shape(self, adapter, tmp_path):
        article = _article(article_type="video", media=[Path("/tmp/v.mp4")])
        payload = await adapter.adapt(article, output_dir=tmp_path)
        assert payload["kind"] == "video"
        assert payload["file_path"] == "/tmp/v.mp4"
        assert payload["title"] == "标题"
        assert payload["tags"] == ["生活", "记录"]
        assert payload["account"] == "alice"

    @pytest.mark.asyncio
    @pytest.mark.parametrize("adapter", VIDEO_LIKE_ADAPTERS)
    async def test_video_requires_media(self, adapter, tmp_path):
        article = _article(article_type="video", media=[])
        with pytest.raises(ValueError, match="media"):
            await adapter.adapt(article, output_dir=tmp_path)


class TestNoteAdaptBehavior:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("adapter", VIDEO_LIKE_ADAPTERS)
    async def test_note_payload_shape(self, adapter, tmp_path):
        article = _article()
        payload = await adapter.adapt(article, output_dir=tmp_path)
        assert payload["kind"] == "note"
        assert payload["image_paths"] == ["/tmp/a.jpg", "/tmp/b.jpg"]
        # tags 既出现在 payload["tags"] 也被拼到了 note 文本里
        assert payload["tags"] == ["生活", "记录"]
        assert "#生活" in payload["note"]

    @pytest.mark.asyncio
    @pytest.mark.parametrize("adapter", VIDEO_LIKE_ADAPTERS)
    async def test_note_requires_media(self, adapter, tmp_path):
        article = _article(media=[])
        with pytest.raises(ValueError):
            await adapter.adapt(article, output_dir=tmp_path)


class TestXAdapter:
    @pytest.mark.asyncio
    async def test_tweet_basic(self, tmp_path):
        article = _article(article_type="note")
        payload = await x_adapter.adapt(article, output_dir=tmp_path)
        assert payload["kind"] == "tweet"
        # text 包含 title 和 tags
        assert "标题" in payload["text"]
        assert "#生活" in payload["text"]
        # 最多 4 张图
        assert len(payload["image_paths"]) <= x_adapter.MAX_IMAGES

    @pytest.mark.asyncio
    async def test_rejects_video_type(self, tmp_path):
        article = _article(article_type="video", media=[Path("/tmp/v.mp4")])
        with pytest.raises(ValueError, match="不支持的 type"):
            await x_adapter.adapt(article, output_dir=tmp_path)

    @pytest.mark.asyncio
    async def test_text_truncated_to_limit(self, tmp_path):
        # 故意造很长的 article，确认 280 字符上限生效
        article = _article(
            article_type="note",
            title="A" * 200,
            content_md="B" * 200,
            tags=["t" * 50],
        )
        payload = await x_adapter.adapt(article, output_dir=tmp_path)
        # 简化校验：text 末尾应该有省略号
        assert payload["text"].endswith("…")


class TestSchedulePropagation:
    @pytest.mark.asyncio
    async def test_schedule_carried_in_payload(self, tmp_path):
        when = datetime(2026, 6, 1, 12, 0)
        article = _article(article_type="video", media=[Path("/tmp/v.mp4")], schedule=when)
        payload = await douyin_adapter.adapt(article, output_dir=tmp_path)
        assert payload["schedule"] == when
