from __future__ import annotations

from pathlib import Path
from typing import Any

from article import Article
from utils.text import truncate_by_visual_width

from .._common import (
    account_file_for,
    make_dry_run_result,
    make_missing_cookie_result,
    make_success_result,
)
from ..base import PublishResult

NAME = "x"
SUPPORTED_TYPES = {"note", "article"}  # video 暂不支持
MAX_TEXT_LEN = 280
MAX_IMAGES = 4


def supports(article_type: str) -> bool:
    return article_type in SUPPORTED_TYPES


def _build_tweet_text(article: Article) -> str:
    """X 单推 280 字符上限，CJK 按 2 计权。取 title + body + tags 拼接后截断。"""
    parts: list[str] = []
    if article.title:
        parts.append(article.title)
    body = article.desc or article.content_md.strip()
    # 把 Markdown 简化成纯文本（去 # 与多余空行）
    body = body.replace("#", "").replace("\n\n", "\n")
    if body:
        parts.append(body)
    if article.tags:
        parts.append(" ".join(f"#{t}" for t in article.tags))
    return truncate_by_visual_width("\n".join(parts).strip(), MAX_TEXT_LEN)


async def adapt(article: Article, output_dir: Path) -> dict[str, Any]:
    if not supports(article.type):
        raise ValueError(f"X 不支持的 type: {article.type}（仅 note/article）")

    image_paths = [str(p) for p in article.media[:MAX_IMAGES]] if article.media else []
    return {
        "kind": "tweet",
        "text": _build_tweet_text(article),
        "image_paths": image_paths,
        "schedule": article.schedule,
        "account": article.account,
    }


async def publish(payload: dict, *, dry_run: bool, base_dir: Path) -> PublishResult:
    if dry_run:
        msg = (
            f"dry-run：已生成 payload（text={len(payload['text'])} 字符，"
            f"图 {len(payload.get('image_paths') or [])} 张）"
        )
        return make_dry_run_result(NAME, payload, message=msg)

    account_file = account_file_for(base_dir, NAME, payload["account"])
    if not account_file.exists():
        return make_missing_cookie_result(
            NAME,
            payload,
            account_file,
            login_hint=f"先跑 `mp x login --account {payload['account']}` 完成登录",
        )

    from uploaders.x_uploader.main import X_PUBLISH_STRATEGY_IMMEDIATE, XTweet

    app = XTweet(
        text=payload["text"],
        image_paths=payload["image_paths"],
        account_file=str(account_file),
        publish_date=0,
        publish_strategy=X_PUBLISH_STRATEGY_IMMEDIATE,
    )
    await app.x_upload_tweet()
    return make_success_result(NAME, payload, message="发推完成")
