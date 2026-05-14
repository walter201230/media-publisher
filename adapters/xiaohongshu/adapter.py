from __future__ import annotations

from pathlib import Path
from typing import Any

from article import Article

from .._common import (
    account_file_for,
    build_note_payload,
    build_video_payload,
    make_dry_run_result,
    make_missing_cookie_result,
    make_success_result,
)
from ..base import PublishResult

NAME = "xiaohongshu"
SUPPORTED_TYPES = {"note", "video", "article"}
# 小红书 note 要求 article.media 已存在（卡片在 orchestrator 里预渲染）
_MISSING_MEDIA_HINT = "小红书图文 adapter 需要 article.media（应由 orchestrator 预渲染）"


def supports(article_type: str) -> bool:
    return article_type in SUPPORTED_TYPES


async def adapt(article: Article, output_dir: Path) -> dict[str, Any]:
    if not supports(article.type):
        raise ValueError(f"小红书不支持的 type: {article.type}")
    if article.type == "video":
        return build_video_payload(article, platform_label="小红书")
    return build_note_payload(
        article,
        platform_label="小红书",
        missing_media_hint=_MISSING_MEDIA_HINT,
    )


async def publish(payload: dict, *, dry_run: bool, base_dir: Path) -> PublishResult:
    if dry_run:
        return make_dry_run_result(NAME, payload)

    account_file = account_file_for(base_dir, NAME, payload["account"])
    if not account_file.exists():
        return make_missing_cookie_result(
            NAME,
            payload,
            account_file,
            login_hint=f"先跑 `mp xiaohongshu login --account {payload['account']}` 完成扫码",
        )

    from uploaders.xiaohongshu_uploader.main import (
        XIAOHONGSHU_PUBLISH_STRATEGY_IMMEDIATE,
        XIAOHONGSHU_PUBLISH_STRATEGY_SCHEDULED,
        XiaoHongShuNote,
        XiaoHongShuVideo,
    )

    schedule = payload.get("schedule")
    strategy = (
        XIAOHONGSHU_PUBLISH_STRATEGY_SCHEDULED if schedule else XIAOHONGSHU_PUBLISH_STRATEGY_IMMEDIATE
    )
    publish_date = schedule if schedule else 0

    if payload["kind"] == "video":
        app = XiaoHongShuVideo(
            title=payload["title"],
            file_path=payload["file_path"],
            tags=payload["tags"],
            publish_date=publish_date,
            account_file=str(account_file),
            thumbnail_path=payload.get("thumbnail_path"),
            desc=payload.get("desc", ""),
            publish_strategy=strategy,
        )
        await app.xiaohongshu_upload_video()
    else:
        app = XiaoHongShuNote(
            image_paths=payload["image_paths"],
            note=payload["note"],
            tags=payload["tags"],
            publish_date=publish_date,
            account_file=str(account_file),
            title=payload["title"],
            desc=payload.get("desc") or payload["note"],
            publish_strategy=strategy,
        )
        await app.xiaohongshu_upload_note()

    return make_success_result(NAME, payload)
