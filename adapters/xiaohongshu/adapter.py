from __future__ import annotations

from pathlib import Path
from typing import Any

from article import Article

from .._common import account_file_for, build_note_text
from ..base import PublishResult

NAME = "xiaohongshu"
SUPPORTED_TYPES = {"note", "video", "article"}


def supports(article_type: str) -> bool:
    return article_type in SUPPORTED_TYPES


async def adapt(article: Article, output_dir: Path) -> dict[str, Any]:
    if not supports(article.type):
        raise ValueError(f"小红书不支持的 type: {article.type}")

    if article.type == "video":
        if not article.media:
            raise ValueError("视频文章 media 不能为空")
        return {
            "kind": "video",
            "title": article.title,
            "file_path": str(article.media[0]),
            "tags": list(article.tags),
            "thumbnail_path": str(article.cover) if article.cover else None,
            "desc": article.desc or "",
            "schedule": article.schedule,
            "account": article.account,
        }

    if not article.media:
        raise ValueError("小红书图文 adapter 需要 article.media（应由 orchestrator 预渲染）")
    return {
        "kind": "note",
        "title": article.title,
        "image_paths": [str(p) for p in article.media],
        "note": build_note_text(article),
        "tags": list(article.tags),
        "desc": article.desc or "",
        "schedule": article.schedule,
        "account": article.account,
    }


async def publish(payload: dict, *, dry_run: bool, base_dir: Path) -> PublishResult:
    artifacts = list(payload.get("image_paths") or [])
    if payload.get("file_path"):
        artifacts.append(payload["file_path"])

    if dry_run:
        return PublishResult(
            platform=NAME,
            success=True,
            message="dry-run：已生成 payload，未真实发布",
            payload=payload,
            artifacts=artifacts,
        )

    account_file = account_file_for(base_dir, NAME, payload["account"])
    if not account_file.exists():
        return PublishResult(
            platform=NAME,
            success=False,
            message=(
                f"找不到 cookie：{account_file}\n"
                f"   先跑 `mp xiaohongshu login --account {payload['account']}` 完成扫码"
            ),
            payload=payload,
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

    return PublishResult(
        platform=NAME,
        success=True,
        message="发布完成",
        payload=payload,
        artifacts=artifacts,
    )
