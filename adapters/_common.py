"""平台 adapter 共用逻辑。

提供：
- cookie 路径解析（扁平 / 嵌套）
- payload 元数据构造（video / note）
- 结果构造（dry-run / missing cookie / success）
- 文本辅助
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from article import Article
from orchestrator.result import PublishResult


def account_file_for(base_dir: Path, platform: str, account: str) -> Path:
    """扁平结构：cookies/<platform>_<account>.json"""
    return Path(base_dir) / "cookies" / f"{platform}_{account}.json"


def nested_account_file_for(base_dir: Path, platform_dir: str, account: str) -> Path:
    """嵌套结构：cookies/<platform_dir>/<account>.json （视频号等）"""
    return Path(base_dir) / "cookies" / platform_dir / f"{account}.json"


def build_note_text(article: Article) -> str:
    body = (article.desc or article.content_md).strip()
    if article.tags:
        body = body + "\n\n" + " ".join(f"#{t}" for t in article.tags)
    return body


def build_video_payload(article: Article, *, platform_label: str) -> dict[str, Any]:
    """4 个图文/视频平台 video adapt 的统一构造。

    platform_label 仅用于错误消息（"小红书"/"抖音"/...）。
    """
    if article.type != "video":
        raise ValueError(f"{platform_label} build_video_payload 仅用于 type=video")
    if not article.media:
        raise ValueError(f"{platform_label} 视频文章 media 不能为空")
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


def build_note_payload(
    article: Article,
    *,
    platform_label: str,
    missing_media_hint: str,
) -> dict[str, Any]:
    """4 个图文/视频平台 note adapt 的统一构造。

    missing_media_hint 用于 media 缺失时的报错文案，因平台而异。
    """
    if not article.media:
        raise ValueError(missing_media_hint)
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


def collect_artifacts(payload: dict[str, Any]) -> list[str]:
    """从 payload 中收集产物文件列表（用于结果展示）。"""
    artifacts = list(payload.get("image_paths") or [])
    if payload.get("file_path"):
        artifacts.append(payload["file_path"])
    return artifacts


def make_dry_run_result(
    platform: str,
    payload: dict[str, Any],
    *,
    message: str | None = None,
) -> PublishResult:
    return PublishResult(
        platform=platform,
        success=True,
        message=message or "dry-run：已生成 payload，未真实发布",
        payload=payload,
        artifacts=collect_artifacts(payload),
    )


def make_missing_cookie_result(
    platform: str,
    payload: dict[str, Any],
    account_file: Path,
    *,
    login_hint: str,
) -> PublishResult:
    return PublishResult(
        platform=platform,
        success=False,
        message=f"找不到 cookie：{account_file}\n   {login_hint}",
        payload=payload,
    )


def make_success_result(
    platform: str,
    payload: dict[str, Any],
    *,
    message: str = "发布完成",
) -> PublishResult:
    return PublishResult(
        platform=platform,
        success=True,
        message=message,
        payload=payload,
        artifacts=collect_artifacts(payload),
    )
