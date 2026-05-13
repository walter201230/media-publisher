from __future__ import annotations

from pathlib import Path
from typing import Any

from article import Article

from .._common import account_file_for
from ..base import PublishResult

NAME = "x"
SUPPORTED_TYPES = {"note", "article"}  # video 暂不支持
MAX_TEXT_LEN = 280
MAX_IMAGES = 4


def supports(article_type: str) -> bool:
    return article_type in SUPPORTED_TYPES


def _build_tweet_text(article: Article) -> str:
    """X 单推 280 字符上限，CJK 算 2。这里保守取 title + desc 拼接后截断。"""
    parts: list[str] = []
    if article.title:
        parts.append(article.title)
    body = article.desc or article.content_md.strip()
    # 把 Markdown 简化成纯文本（去 # 与 list 标记）
    body = body.replace("#", "").replace("\n\n", "\n")
    if body:
        parts.append(body)
    if article.tags:
        parts.append(" ".join(f"#{t}" for t in article.tags))
    text = "\n".join(parts).strip()
    # 简化截断：CJK 占 2，ASCII 占 1
    out: list[str] = []
    weight = 0
    for ch in text:
        w = 2 if ord(ch) > 0x7F else 1
        if weight + w > MAX_TEXT_LEN:
            out.append("…")
            break
        out.append(ch)
        weight += w
    return "".join(out)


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
    artifacts = list(payload.get("image_paths") or [])

    if dry_run:
        return PublishResult(
            platform=NAME,
            success=True,
            message=f"dry-run：已生成 payload（text={len(payload['text'])} 字符，图 {len(artifacts)} 张）",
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
                f"   先跑 `mp x login --account {payload['account']}` 完成登录"
            ),
            payload=payload,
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
    return PublishResult(
        platform=NAME,
        success=True,
        message="发推完成",
        payload=payload,
        artifacts=artifacts,
    )
