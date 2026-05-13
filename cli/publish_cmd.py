from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from typing import Any

from article import SCHEDULE_FORMAT, load_from_markdown
from orchestrator import publish as orchestrator_publish


def _schedule_value(raw: str) -> datetime:
    try:
        return datetime.strptime(raw, SCHEDULE_FORMAT)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"schedule 必须是 `{SCHEDULE_FORMAT}` 格式：{raw}"
        ) from exc


def register_parser(subparsers: Any) -> None:
    p = subparsers.add_parser(
        "publish",
        help="一篇 Markdown 自动适配并发布到多个平台",
    )
    p.add_argument("article", type=Path, help="Markdown 文件路径（含 frontmatter）")
    p.add_argument(
        "--only",
        default="",
        help="逗号分隔的平台名，覆盖 frontmatter.publish_to",
    )
    p.add_argument(
        "--account",
        default=None,
        help="覆盖 frontmatter.account",
    )
    schedule_help = SCHEDULE_FORMAT.replace("%", "%%")
    p.add_argument(
        "--schedule",
        type=_schedule_value,
        default=None,
        help=f"定时发布时间（{schedule_help}），覆盖 frontmatter.schedule",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="只跑适配，生成 payload 与卡片图，不真实发布",
    )


async def run(args: argparse.Namespace) -> int:
    article = load_from_markdown(args.article)
    only_list = [s.strip() for s in args.only.split(",") if s.strip()] if args.only else None

    results = await orchestrator_publish(
        article,
        only=only_list,
        dry_run=args.dry_run,
        account_override=args.account,
        schedule_override=args.schedule,
    )

    print()
    print(f"=== publish: {article.title}  (type={article.type})  ===")
    if article.source_path:
        print(f"   source: {article.source_path}")
    print(f"   account: {article.account}")
    print(f"   targets: {', '.join(r.platform for r in results)}")
    if args.dry_run:
        print("   mode: dry-run")
    print()

    exit_code = 0
    for r in results:
        marker = "✅" if r.success else "❌"
        print(f"{marker} [{r.platform}] {r.message}")
        if r.artifacts:
            print("   产物:")
            for a in r.artifacts:
                print(f"     - {a}")
        if not r.success:
            exit_code = 1
    return exit_code
