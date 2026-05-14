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

NAME = "kuaishou"
SUPPORTED_TYPES = {"note", "video", "article"}
_MISSING_MEDIA_HINT = "快手图文要求 media 至少一张图片（暂不自动渲染卡片）"


def supports(article_type: str) -> bool:
    return article_type in SUPPORTED_TYPES


async def adapt(article: Article, output_dir: Path) -> dict[str, Any]:
    if not supports(article.type):
        raise ValueError(f"快手不支持的 type: {article.type}")
    if article.type == "video":
        return build_video_payload(article, platform_label="快手")
    return build_note_payload(
        article,
        platform_label="快手",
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
            login_hint=f"先跑 `mp kuaishou login --account {payload['account']}`",
        )

    from uploaders.ks_uploader.main import (
        KUAISHOU_PUBLISH_STRATEGY_IMMEDIATE,
        KUAISHOU_PUBLISH_STRATEGY_SCHEDULED,
        KSNote,
        KSVideo,
    )

    schedule = payload.get("schedule")
    strategy = KUAISHOU_PUBLISH_STRATEGY_SCHEDULED if schedule else KUAISHOU_PUBLISH_STRATEGY_IMMEDIATE
    publish_date = schedule if schedule else 0

    if payload["kind"] == "video":
        app = KSVideo(
            title=payload["title"],
            file_path=payload["file_path"],
            tags=payload["tags"],
            publish_date=publish_date,
            account_file=str(account_file),
            thumbnail_path=payload.get("thumbnail_path"),
            desc=payload.get("desc", ""),
            publish_strategy=strategy,
        )
        await app.main()
    else:
        app = KSNote(
            image_paths=payload["image_paths"],
            note=payload["note"],
            tags=payload["tags"],
            publish_date=publish_date,
            account_file=str(account_file),
            title=payload["title"],
            publish_strategy=strategy,
        )
        await app.main()

    return make_success_result(NAME, payload)
