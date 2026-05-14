from __future__ import annotations

import importlib
import logging
from datetime import datetime
from pathlib import Path
from types import ModuleType
from typing import Sequence

from article import Article
from conf import BASE_DIR

from .result import PublishResult

logger = logging.getLogger(__name__)

DRY_RUN_DIR_BASE = Path.home() / ".cache" / "mp" / "dry-run"

# 平台名 → adapter 模块的导入路径。
ADAPTER_MAP: dict[str, str] = {
    "xiaohongshu": "adapters.xiaohongshu.adapter",
    "douyin": "adapters.douyin.adapter",
    "kuaishou": "adapters.kuaishou.adapter",
    "tencent": "adapters.tencent.adapter",
    "x": "adapters.x.adapter",
}


def _load_adapter(platform: str) -> ModuleType | None:
    module_path = ADAPTER_MAP.get(platform)
    if not module_path:
        return None
    return importlib.import_module(module_path)


def known_platforms() -> list[str]:
    return sorted(ADAPTER_MAP)


async def publish(
    article: Article,
    only: Sequence[str] | None = None,
    dry_run: bool = False,
    account_override: str | None = None,
    schedule_override: datetime | None = None,
) -> list[PublishResult]:
    if account_override:
        article.account = account_override
    if schedule_override:
        article.schedule = schedule_override

    targets = [t.strip() for t in (only if only else article.publish_to) if t and t.strip()]
    if not targets:
        raise ValueError("没有目标平台：在 frontmatter.publish_to 指定，或用 --only 覆盖")

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    work_dir = DRY_RUN_DIR_BASE / timestamp
    work_dir.mkdir(parents=True, exist_ok=True)

    if article.type in ("note", "article") and not article.media:
        from adapters.xiaohongshu.image_card import render_cards

        article.media = await render_cards(
            title=article.title,
            body_text=article.content_md,
            output_dir=work_dir / "_cards",
            footer="via mp",
        )

    base_dir = Path(BASE_DIR)
    results: list[PublishResult] = []
    for platform in targets:
        adapter = _load_adapter(platform)
        if adapter is None:
            results.append(
                PublishResult(
                    platform=platform,
                    success=False,
                    message=f"暂未实现适配器：{platform}（已知 {known_platforms()}）",
                )
            )
            continue

        if not adapter.supports(article.type):
            results.append(
                PublishResult(
                    platform=platform,
                    success=False,
                    message=f"{platform} 不支持 type={article.type}（仅支持 {sorted(adapter.SUPPORTED_TYPES)}）",
                )
            )
            continue

        try:
            payload = await adapter.adapt(article, output_dir=work_dir / platform)
            result = await adapter.publish(payload, dry_run=dry_run, base_dir=base_dir)
        except (ValueError, KeyError, FileNotFoundError) as exc:
            # 业务错误：payload 校验失败、缺字段、文件路径不存在等。用户能看懂，不打堆栈。
            result = PublishResult(
                platform=platform,
                success=False,
                message=f"适配/发布失败：{exc}",
            )
        except Exception as exc:  # noqa: BLE001 — 编排器要保证单平台失败不阻断其它平台
            # 预期外异常（浏览器超时、上游 uploader bug 等）。打完整堆栈到日志，对外只暴露摘要。
            logger.exception("[%s] 适配/发布预期外异常", platform)
            result = PublishResult(
                platform=platform,
                success=False,
                message=f"适配/发布异常（{type(exc).__name__}）：{exc}",
            )
        results.append(result)
    return results
