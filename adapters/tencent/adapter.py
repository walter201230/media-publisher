from __future__ import annotations

from pathlib import Path
from typing import Any

from article import Article

from .._common import (
    build_note_payload,
    build_video_payload,
    make_dry_run_result,
    make_missing_cookie_result,
    make_success_result,
    nested_account_file_for,
)
from ..base import PublishResult

NAME = "tencent"
SUPPORTED_TYPES = {"note", "video", "article"}
# 视频号 cookie 路径与 examples/get_tencent_cookie.py 约定一致：cookies/tencent_uploader/<account>.json
_COOKIE_DIR = "tencent_uploader"
_MISSING_MEDIA_HINT = "视频号图文要求 media 至少一张图片（暂不自动渲染卡片）"


def supports(article_type: str) -> bool:
    return article_type in SUPPORTED_TYPES


async def adapt(article: Article, output_dir: Path) -> dict[str, Any]:
    if not supports(article.type):
        raise ValueError(f"视频号不支持的 type: {article.type}")
    if article.type == "video":
        return build_video_payload(article, platform_label="视频号")
    return build_note_payload(
        article,
        platform_label="视频号",
        missing_media_hint=_MISSING_MEDIA_HINT,
    )


async def publish(payload: dict, *, dry_run: bool, base_dir: Path) -> PublishResult:
    if dry_run:
        return make_dry_run_result(NAME, payload)

    account_file = nested_account_file_for(base_dir, _COOKIE_DIR, payload["account"])
    if not account_file.exists():
        return make_missing_cookie_result(
            NAME,
            payload,
            account_file,
            login_hint="先跑 `python examples/get_tencent_cookie.py` 完成扫码",
        )

    from uploaders.tencent_uploader.main import (
        TENCENT_PUBLISH_STRATEGY_IMMEDIATE,
        TENCENT_PUBLISH_STRATEGY_SCHEDULED,
        TencentNote,
        TencentVideo,
    )

    schedule = payload.get("schedule")
    strategy = TENCENT_PUBLISH_STRATEGY_SCHEDULED if schedule else TENCENT_PUBLISH_STRATEGY_IMMEDIATE
    publish_date = schedule if schedule else 0

    if payload["kind"] == "video":
        app = TencentVideo(
            title=payload["title"],
            file_path=payload["file_path"],
            tags=payload["tags"],
            publish_date=publish_date,
            account_file=str(account_file),
            thumbnail_path=payload.get("thumbnail_path"),
            desc=payload.get("desc", ""),
            publish_strategy=strategy,
        )
        await app.tencent_upload_video()
    else:
        app = TencentNote(
            image_paths=payload["image_paths"],
            note=payload["note"],
            tags=payload["tags"],
            publish_date=publish_date,
            account_file=str(account_file),
            title=payload["title"],
            publish_strategy=strategy,
        )
        await app.tencent_upload_note()

    return make_success_result(NAME, payload)
