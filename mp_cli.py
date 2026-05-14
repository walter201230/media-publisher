from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Awaitable, Callable, Iterable, Sequence

from conf import BASE_DIR
from uploaders.bilibili_uploader.runtime import run_biliup_command
from uploaders.douyin_uploader.main import (
    DOUYIN_PUBLISH_STRATEGY_IMMEDIATE,
    DOUYIN_PUBLISH_STRATEGY_SCHEDULED,
    DouYinNote,
    DouYinVideo,
    cookie_auth as douyin_cookie_auth,
    douyin_setup,
)
from uploaders.ks_uploader.main import (
    KUAISHOU_PUBLISH_STRATEGY_IMMEDIATE,
    KUAISHOU_PUBLISH_STRATEGY_SCHEDULED,
    KSNote,
    KSVideo,
    cookie_auth as kuaishou_cookie_auth,
    ks_setup,
)
from uploaders.xiaohongshu_uploader.main import (
    XIAOHONGSHU_PUBLISH_STRATEGY_IMMEDIATE,
    XIAOHONGSHU_PUBLISH_STRATEGY_SCHEDULED,
    XiaoHongShuNote,
    XiaoHongShuVideo,
    cookie_auth as xiaohongshu_cookie_auth,
    xiaohongshu_setup,
)
from uploaders.x_uploader.main import (
    XTweet,
    cookie_auth as x_cookie_auth,
    x_setup,
)

from cli import fetch_cmd, publish_cmd

logger = logging.getLogger("mp")

SCHEDULE_FORMAT = "%Y-%m-%d %H:%M"


# ---------------------------------------------------------------------------
# Upload Request 数据类
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class DouyinVideoUploadRequest:
    account_name: str
    video_file: Path
    title: str
    description: str
    tags: list[str]
    publish_date: datetime | int
    thumbnail_file: Path | None = None
    product_link: str = ""
    product_title: str = ""
    publish_strategy: str = DOUYIN_PUBLISH_STRATEGY_IMMEDIATE
    debug: bool = True
    headless: bool = True


@dataclass(slots=True)
class DouyinNoteUploadRequest:
    account_name: str
    image_files: list[Path]
    title: str
    note: str
    tags: list[str]
    publish_date: datetime | int
    publish_strategy: str = DOUYIN_PUBLISH_STRATEGY_IMMEDIATE
    debug: bool = True
    headless: bool = True


@dataclass(slots=True)
class KuaishouVideoUploadRequest:
    account_name: str
    video_file: Path
    title: str
    description: str
    tags: list[str]
    publish_date: datetime | int
    thumbnail_file: Path | None = None
    publish_strategy: str = KUAISHOU_PUBLISH_STRATEGY_IMMEDIATE
    debug: bool = True
    headless: bool = True


@dataclass(slots=True)
class KuaishouNoteUploadRequest:
    account_name: str
    image_files: list[Path]
    title: str
    note: str
    tags: list[str]
    publish_date: datetime | int
    publish_strategy: str = KUAISHOU_PUBLISH_STRATEGY_IMMEDIATE
    debug: bool = True
    headless: bool = True


@dataclass(slots=True)
class XiaohongshuVideoUploadRequest:
    account_name: str
    video_file: Path
    title: str
    description: str
    tags: list[str]
    publish_date: datetime | int
    thumbnail_file: Path | None = None
    publish_strategy: str = XIAOHONGSHU_PUBLISH_STRATEGY_IMMEDIATE
    debug: bool = True
    headless: bool = True


@dataclass(slots=True)
class XiaohongshuNoteUploadRequest:
    account_name: str
    image_files: list[Path]
    title: str
    note: str
    tags: list[str]
    publish_date: datetime | int
    publish_strategy: str = XIAOHONGSHU_PUBLISH_STRATEGY_IMMEDIATE
    debug: bool = True
    headless: bool = True


@dataclass(slots=True)
class BilibiliVideoUploadRequest:
    account_name: str
    video_file: Path
    title: str
    description: str
    tid: int
    tags: list[str]
    publish_date: datetime | int


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def has_interactive_terminal() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def resolve_runtime_home() -> Path:
    return Path(BASE_DIR)


def resolve_account_file(platform: str, account_name: str) -> Path:
    account_file = resolve_runtime_home() / "cookies" / f"{platform}_{account_name}.json"
    account_file.parent.mkdir(exist_ok=True)
    return account_file


def parse_tags(raw_tags: str | None) -> list[str]:
    if not raw_tags:
        return []
    tags: list[str] = []
    for item in raw_tags.split(","):
        cleaned = item.strip().lstrip("#")
        if cleaned:
            tags.append(cleaned)
    return tags


def parse_image_files(raw_files: Iterable[Path]) -> list[Path]:
    return [Path(file) for file in raw_files]


def parse_schedule(raw_schedule: str | None) -> datetime | int:
    if not raw_schedule:
        return 0
    return datetime.strptime(raw_schedule, SCHEDULE_FORMAT)


def _require_ready(platform_label: str, account_file: Path, account_name: str, platform_cmd: str) -> None:
    """upload 前共用的 cookie 缺失/失效报错。"""
    raise RuntimeError(
        f"{platform_label} cookie is missing or expired: {account_file}. "
        f"Run `mp {platform_cmd} login --account {account_name}` first."
    )


# ---------------------------------------------------------------------------
# Account 管理（login / check）
# ---------------------------------------------------------------------------


async def login_douyin_account(account_name: str, headless: bool = True) -> dict:
    account_file = resolve_account_file("douyin", account_name)
    return await douyin_setup(str(account_file), handle=True, return_detail=True, headless=headless)


async def check_douyin_account(account_name: str) -> bool:
    account_file = resolve_account_file("douyin", account_name)
    if not account_file.exists():
        return False
    return await douyin_cookie_auth(str(account_file))


async def login_kuaishou_account(account_name: str, headless: bool = True) -> dict:
    account_file = resolve_account_file("kuaishou", account_name)
    return await ks_setup(str(account_file), handle=True, return_detail=True, headless=headless)


async def check_kuaishou_account(account_name: str) -> bool:
    account_file = resolve_account_file("kuaishou", account_name)
    if not account_file.exists():
        return False
    return await kuaishou_cookie_auth(str(account_file))


async def login_xiaohongshu_account(account_name: str, headless: bool = True) -> dict:
    account_file = resolve_account_file("xiaohongshu", account_name)
    return await xiaohongshu_setup(str(account_file), handle=True, return_detail=True, headless=headless)


async def check_xiaohongshu_account(account_name: str) -> bool:
    account_file = resolve_account_file("xiaohongshu", account_name)
    if not account_file.exists():
        return False
    return await xiaohongshu_cookie_auth(str(account_file))


async def login_x_account(account_name: str) -> dict:
    account_file = resolve_account_file("x", account_name)
    return await x_setup(str(account_file), handle=True, return_detail=True)


async def check_x_account(account_name: str) -> bool:
    account_file = resolve_account_file("x", account_name)
    if not account_file.exists():
        return False
    return await x_cookie_auth(str(account_file))


async def login_bilibili_account(account_name: str) -> dict:
    account_file = resolve_account_file("bilibili", account_name)
    if not has_interactive_terminal():
        return {
            "success": False,
            "message": (
                "Bilibili login requires a local interactive terminal. "
                f"Please run `mp bilibili login --account {account_name}` yourself in a local terminal. "
                "If the terminal QR code does not render completely, open `./qrcode.png` and scan that image."
            ),
            "account_file": str(account_file),
        }

    result = run_biliup_command(["-u", str(account_file), "login"], interactive=True)
    success = result.returncode == 0
    fallback = (result.stderr or result.stdout or "").strip()
    message = fallback or ("Bilibili login completed" if success else "Bilibili login failed")
    return {
        "success": success,
        "message": message,
        "account_file": str(account_file),
    }


async def check_bilibili_account(account_name: str) -> bool:
    account_file = resolve_account_file("bilibili", account_name)
    if not account_file.exists():
        return False
    result = run_biliup_command(["-u", str(account_file), "renew"])
    return result.returncode == 0


# ---------------------------------------------------------------------------
# Upload 执行
# ---------------------------------------------------------------------------


async def upload_video(request: DouyinVideoUploadRequest) -> Path:
    account_file = resolve_account_file("douyin", request.account_name)
    if not await douyin_setup(str(account_file), handle=False):
        _require_ready("Douyin", account_file, request.account_name, "douyin")

    app = DouYinVideo(
        request.title,
        str(request.video_file),
        request.tags,
        request.publish_date,
        str(account_file),
        desc=request.description,
        thumbnail_portrait_path=str(request.thumbnail_file) if request.thumbnail_file else None,
        productLink=request.product_link,
        productTitle=request.product_title,
        publish_strategy=request.publish_strategy,
        debug=request.debug,
        headless=request.headless,
    )
    await app.douyin_upload_video()
    return account_file


async def upload_note(request: DouyinNoteUploadRequest) -> Path:
    account_file = resolve_account_file("douyin", request.account_name)
    if not await douyin_setup(str(account_file), handle=False):
        _require_ready("Douyin", account_file, request.account_name, "douyin")

    app = DouYinNote(
        image_paths=[str(path) for path in request.image_files],
        title=request.title,
        note=request.note,
        tags=request.tags,
        publish_date=request.publish_date,
        account_file=str(account_file),
        publish_strategy=request.publish_strategy,
        debug=request.debug,
        headless=request.headless,
    )
    await app.douyin_upload_note()
    return account_file


async def upload_kuaishou_video(request: KuaishouVideoUploadRequest) -> Path:
    account_file = resolve_account_file("kuaishou", request.account_name)
    if not await ks_setup(str(account_file), handle=False):
        _require_ready("Kuaishou", account_file, request.account_name, "kuaishou")

    app = KSVideo(
        title=request.title,
        file_path=str(request.video_file),
        desc=request.description,
        tags=request.tags,
        publish_date=request.publish_date,
        account_file=str(account_file),
        thumbnail_path=str(request.thumbnail_file) if request.thumbnail_file else None,
        publish_strategy=request.publish_strategy,
        debug=request.debug,
        headless=request.headless,
    )
    await app.main()
    return account_file


async def upload_kuaishou_note(request: KuaishouNoteUploadRequest) -> Path:
    account_file = resolve_account_file("kuaishou", request.account_name)
    if not await ks_setup(str(account_file), handle=False):
        _require_ready("Kuaishou", account_file, request.account_name, "kuaishou")

    app = KSNote(
        image_paths=[str(path) for path in request.image_files],
        title=request.title,
        note=request.note,
        tags=request.tags,
        publish_date=request.publish_date,
        account_file=str(account_file),
        publish_strategy=request.publish_strategy,
        debug=request.debug,
        headless=request.headless,
    )
    await app.main()
    return account_file


async def upload_xiaohongshu_video(request: XiaohongshuVideoUploadRequest) -> Path:
    account_file = resolve_account_file("xiaohongshu", request.account_name)
    if not await xiaohongshu_setup(str(account_file), handle=False):
        _require_ready("Xiaohongshu", account_file, request.account_name, "xiaohongshu")

    app = XiaoHongShuVideo(
        title=request.title,
        file_path=str(request.video_file),
        desc=request.description,
        tags=request.tags,
        publish_date=request.publish_date,
        account_file=str(account_file),
        thumbnail_path=str(request.thumbnail_file) if request.thumbnail_file else None,
        publish_strategy=request.publish_strategy,
        debug=request.debug,
        headless=request.headless,
    )
    await app.main()
    return account_file


async def upload_xiaohongshu_note(request: XiaohongshuNoteUploadRequest) -> Path:
    account_file = resolve_account_file("xiaohongshu", request.account_name)
    if not await xiaohongshu_setup(str(account_file), handle=False):
        _require_ready("Xiaohongshu", account_file, request.account_name, "xiaohongshu")

    app = XiaoHongShuNote(
        image_paths=[str(path) for path in request.image_files],
        title=request.title,
        desc=request.note,
        note=request.note,
        tags=request.tags,
        publish_date=request.publish_date,
        account_file=str(account_file),
        publish_strategy=request.publish_strategy,
        debug=request.debug,
        headless=request.headless,
    )
    await app.main()
    return account_file


async def upload_bilibili_video(request: BilibiliVideoUploadRequest) -> Path:
    account_file = resolve_account_file("bilibili", request.account_name)
    if not account_file.exists():
        raise RuntimeError(
            f"Bilibili account file is missing: {account_file}. Run `mp bilibili login --account {request.account_name}` first."
        )

    arguments = [
        "-u",
        str(account_file),
        "upload",
        str(request.video_file),
        "--title",
        request.title,
        "--desc",
        request.description,
        "--tid",
        str(request.tid),
    ]
    if request.tags:
        arguments.extend(["--tag", ",".join(request.tags)])
    if isinstance(request.publish_date, datetime):
        arguments.extend(["--dtime", str(int(request.publish_date.timestamp()))])

    result = run_biliup_command(arguments)
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout or "").strip() or "Bilibili upload failed")
    return account_file


# ---------------------------------------------------------------------------
# argparse 辅助
# ---------------------------------------------------------------------------


def existing_file_path(value: str) -> Path:
    path = Path(value)
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"File not found: {value}")
    return path


def schedule_value(value: str) -> datetime | int:
    try:
        return parse_schedule(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid schedule '{value}'. Expected format: {SCHEDULE_FORMAT}"
        ) from exc


def add_runtime_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    headless_group = parser.add_mutually_exclusive_group()
    headless_group.add_argument("--headed", dest="headless", action="store_false", help="Run with browser UI")
    headless_group.add_argument("--headless", dest="headless", action="store_true", help="Run in headless mode")
    parser.set_defaults(headless=True)


def _register_login_check(actions: argparse._SubParsersAction, label: str, login_has_runtime: bool = True) -> None:
    for action_name in ("login", "check"):
        action_parser = actions.add_parser(action_name, help=f"{label} {action_name}")
        action_parser.add_argument("--account", required=True, help=f"{label} user-defined account_name")
        if action_name == "login" and login_has_runtime:
            add_runtime_flags(action_parser)


def _add_upload_video_args(parser: argparse.ArgumentParser, schedule_help: str) -> None:
    parser.add_argument("--account", required=True, help="user-defined account_name")
    parser.add_argument("--file", required=True, type=existing_file_path, help="Video file path")
    parser.add_argument("--title", required=True, help="Video title")
    parser.add_argument("--desc", default="", help="Optional video description")
    parser.add_argument("--tags", default="", help="Comma-separated tags, such as tag1,tag2")
    parser.add_argument("--schedule", type=schedule_value, help=f"Schedule time in {schedule_help}")
    parser.add_argument("--thumbnail", type=existing_file_path, help="Optional thumbnail path")
    add_runtime_flags(parser)


def _add_upload_note_args(parser: argparse.ArgumentParser, schedule_help: str) -> None:
    parser.add_argument("--account", required=True, help="user-defined account_name")
    parser.add_argument("--images", required=True, nargs="+", type=existing_file_path, help="Image file paths")
    parser.add_argument("--title", required=True, help="Note title")
    parser.add_argument("--note", default="", help="Optional note content")
    parser.add_argument("--tags", default="", help="Comma-separated tags, such as tag1,tag2")
    parser.add_argument("--schedule", type=schedule_value, help=f"Schedule time in {schedule_help}")
    add_runtime_flags(parser)


def build_parser() -> argparse.ArgumentParser:
    schedule_help = SCHEDULE_FORMAT.replace("%", "%%")
    parser = argparse.ArgumentParser(
        prog="mp",
        description="media-publisher (mp): 多平台自动发文工具",
    )
    platform_parsers = parser.add_subparsers(dest="platform", required=True)

    publish_cmd.register_parser(platform_parsers)
    fetch_cmd.register_parser(platform_parsers)

    # Douyin
    douyin_parser = platform_parsers.add_parser("douyin", help="Douyin operations")
    douyin_actions = douyin_parser.add_subparsers(dest="action", required=True)
    _register_login_check(douyin_actions, "Douyin")
    douyin_video = douyin_actions.add_parser("upload-video", help="Upload one video to Douyin")
    _add_upload_video_args(douyin_video, schedule_help)
    douyin_video.add_argument("--product-link", default="", help="Optional product link")
    douyin_video.add_argument("--product-title", default="", help="Optional product title")
    _add_upload_note_args(douyin_actions.add_parser("upload-note", help="Upload one note to Douyin"), schedule_help)

    # Kuaishou
    kuaishou_parser = platform_parsers.add_parser("kuaishou", help="Kuaishou operations")
    kuaishou_actions = kuaishou_parser.add_subparsers(dest="action", required=True)
    _register_login_check(kuaishou_actions, "Kuaishou")
    _add_upload_video_args(kuaishou_actions.add_parser("upload-video", help="Upload one video to Kuaishou"), schedule_help)
    _add_upload_note_args(kuaishou_actions.add_parser("upload-note", help="Upload one note to Kuaishou"), schedule_help)

    # Xiaohongshu
    xiaohongshu_parser = platform_parsers.add_parser("xiaohongshu", help="Xiaohongshu operations")
    xiaohongshu_actions = xiaohongshu_parser.add_subparsers(dest="action", required=True)
    _register_login_check(xiaohongshu_actions, "Xiaohongshu")
    _add_upload_video_args(
        xiaohongshu_actions.add_parser("upload-video", help="Upload one video to Xiaohongshu"),
        schedule_help,
    )
    _add_upload_note_args(
        xiaohongshu_actions.add_parser("upload-note", help="Upload one note to Xiaohongshu"),
        schedule_help,
    )

    # X (Twitter)
    x_parser = platform_parsers.add_parser("x", help="X (Twitter) operations")
    x_actions = x_parser.add_subparsers(dest="action", required=True)
    _register_login_check(x_actions, "X", login_has_runtime=False)
    x_tweet = x_actions.add_parser("upload-tweet", help="Send one tweet (text + up to 4 images)")
    x_tweet.add_argument("--account", required=True, help="X user-defined account_name")
    x_tweet.add_argument("--text", required=True, help="Tweet text (≤280 chars; CJK counts as 2)")
    x_tweet.add_argument("--images", nargs="*", type=existing_file_path, default=[], help="Up to 4 image file paths")
    add_runtime_flags(x_tweet)

    # Bilibili
    bilibili_parser = platform_parsers.add_parser("bilibili", help="Bilibili operations")
    bilibili_actions = bilibili_parser.add_subparsers(dest="action", required=True)
    _register_login_check(bilibili_actions, "Bilibili", login_has_runtime=False)
    bilibili_video = bilibili_actions.add_parser("upload-video", help="Upload one video to Bilibili")
    bilibili_video.add_argument("--account", required=True, help="Bilibili user-defined account_name")
    bilibili_video.add_argument("--file", required=True, type=existing_file_path, help="Video file path")
    bilibili_video.add_argument("--title", required=True, help="Video title")
    bilibili_video.add_argument("--desc", required=True, help="Video description")
    bilibili_video.add_argument("--tid", required=True, type=int, help="Bilibili category id")
    bilibili_video.add_argument("--tags", default="", help="Comma-separated tags, such as tag1,tag2")
    bilibili_video.add_argument("--schedule", type=schedule_value, help=f"Schedule time in {schedule_help}")

    return parser


# ---------------------------------------------------------------------------
# 分平台 dispatch handler
# ---------------------------------------------------------------------------


PlatformHandler = Callable[[argparse.Namespace], Awaitable[int]]


async def _print_login_result(label: str, result: dict) -> int:
    if not result["success"]:
        raise RuntimeError(result["message"])
    print(f"{label} login flow completed: {result['account_file']}")
    return 0


async def _print_check_result(is_valid: bool) -> int:
    print("valid" if is_valid else "invalid")
    return 0 if is_valid else 1


async def _dispatch_douyin(args: argparse.Namespace) -> int:
    if args.action == "login":
        return await _print_login_result(
            "Douyin",
            await login_douyin_account(args.account, headless=args.headless),
        )
    if args.action == "check":
        return await _print_check_result(await check_douyin_account(args.account))

    strategy = DOUYIN_PUBLISH_STRATEGY_SCHEDULED if args.schedule else DOUYIN_PUBLISH_STRATEGY_IMMEDIATE

    if args.action == "upload-video":
        request = DouyinVideoUploadRequest(
            account_name=args.account,
            video_file=args.file,
            title=args.title,
            description=args.desc,
            tags=parse_tags(args.tags),
            publish_date=args.schedule or 0,
            thumbnail_file=args.thumbnail,
            product_link=args.product_link,
            product_title=args.product_title,
            publish_strategy=strategy,
            debug=args.debug,
            headless=args.headless,
        )
        await upload_video(request)
        print(f"Douyin video upload submitted: {request.video_file}")
        return 0

    if args.action == "upload-note":
        request = DouyinNoteUploadRequest(
            account_name=args.account,
            image_files=parse_image_files(args.images),
            title=args.title,
            note=args.note,
            tags=parse_tags(args.tags),
            publish_date=args.schedule or 0,
            publish_strategy=strategy,
            debug=args.debug,
            headless=args.headless,
        )
        await upload_note(request)
        print(f"Douyin note upload submitted: {len(request.image_files)} images")
        return 0

    raise RuntimeError(f"Unsupported Douyin action: {args.action}")


async def _dispatch_kuaishou(args: argparse.Namespace) -> int:
    if args.action == "login":
        return await _print_login_result(
            "Kuaishou",
            await login_kuaishou_account(args.account, headless=args.headless),
        )
    if args.action == "check":
        return await _print_check_result(await check_kuaishou_account(args.account))

    strategy = KUAISHOU_PUBLISH_STRATEGY_SCHEDULED if args.schedule else KUAISHOU_PUBLISH_STRATEGY_IMMEDIATE

    if args.action == "upload-video":
        request = KuaishouVideoUploadRequest(
            account_name=args.account,
            video_file=args.file,
            title=args.title,
            description=args.desc,
            tags=parse_tags(args.tags),
            publish_date=args.schedule or 0,
            thumbnail_file=args.thumbnail,
            publish_strategy=strategy,
            debug=args.debug,
            headless=args.headless,
        )
        await upload_kuaishou_video(request)
        print(f"Kuaishou video upload submitted: {request.video_file}")
        return 0

    if args.action == "upload-note":
        request = KuaishouNoteUploadRequest(
            account_name=args.account,
            image_files=parse_image_files(args.images),
            title=args.title,
            note=args.note,
            tags=parse_tags(args.tags),
            publish_date=args.schedule or 0,
            publish_strategy=strategy,
            debug=args.debug,
            headless=args.headless,
        )
        await upload_kuaishou_note(request)
        print(f"Kuaishou note upload submitted: {len(request.image_files)} images")
        return 0

    raise RuntimeError(f"Unsupported Kuaishou action: {args.action}")


async def _dispatch_xiaohongshu(args: argparse.Namespace) -> int:
    if args.action == "login":
        return await _print_login_result(
            "Xiaohongshu",
            await login_xiaohongshu_account(args.account, headless=args.headless),
        )
    if args.action == "check":
        return await _print_check_result(await check_xiaohongshu_account(args.account))

    strategy = (
        XIAOHONGSHU_PUBLISH_STRATEGY_SCHEDULED if args.schedule else XIAOHONGSHU_PUBLISH_STRATEGY_IMMEDIATE
    )

    if args.action == "upload-video":
        request = XiaohongshuVideoUploadRequest(
            account_name=args.account,
            video_file=args.file,
            title=args.title,
            description=args.desc,
            tags=parse_tags(args.tags),
            publish_date=args.schedule or 0,
            thumbnail_file=args.thumbnail,
            publish_strategy=strategy,
            debug=args.debug,
            headless=args.headless,
        )
        await upload_xiaohongshu_video(request)
        print(f"Xiaohongshu video upload submitted: {request.video_file}")
        return 0

    if args.action == "upload-note":
        request = XiaohongshuNoteUploadRequest(
            account_name=args.account,
            image_files=parse_image_files(args.images),
            title=args.title,
            note=args.note,
            tags=parse_tags(args.tags),
            publish_date=args.schedule or 0,
            publish_strategy=strategy,
            debug=args.debug,
            headless=args.headless,
        )
        await upload_xiaohongshu_note(request)
        print(f"Xiaohongshu note upload submitted: {len(request.image_files)} images")
        return 0

    raise RuntimeError(f"Unsupported Xiaohongshu action: {args.action}")


async def _dispatch_x(args: argparse.Namespace) -> int:
    if args.action == "login":
        return await _print_login_result("X", await login_x_account(args.account))
    if args.action == "check":
        return await _print_check_result(await check_x_account(args.account))

    if args.action == "upload-tweet":
        account_file = resolve_account_file("x", args.account)
        if not account_file.exists():
            raise RuntimeError(
                f"X cookie 不存在：{account_file}，请先 `mp x login --account {args.account}`"
            )
        app = XTweet(
            text=args.text,
            image_paths=[str(p) for p in (args.images or [])],
            account_file=str(account_file),
            publish_date=0,
            debug=args.debug,
            headless=args.headless,
        )
        await app.x_upload_tweet()
        print(f"X tweet posted: {len(args.images or [])} images")
        return 0

    raise RuntimeError(f"Unsupported X action: {args.action}")


async def _dispatch_bilibili(args: argparse.Namespace) -> int:
    if args.action == "login":
        return await _print_login_result("Bilibili", await login_bilibili_account(args.account))
    if args.action == "check":
        return await _print_check_result(await check_bilibili_account(args.account))

    if args.action == "upload-video":
        request = BilibiliVideoUploadRequest(
            account_name=args.account,
            video_file=args.file,
            title=args.title,
            description=args.desc,
            tid=args.tid,
            tags=parse_tags(args.tags),
            publish_date=args.schedule or 0,
        )
        await upload_bilibili_video(request)
        print(f"Bilibili video upload submitted: {request.video_file}")
        return 0

    raise RuntimeError(f"Unsupported Bilibili action: {args.action}")


# 平台 → handler 注册表。新增平台只需要加一行 + 一个 _dispatch_xxx 函数。
PLATFORM_HANDLERS: dict[str, PlatformHandler] = {
    "douyin": _dispatch_douyin,
    "kuaishou": _dispatch_kuaishou,
    "xiaohongshu": _dispatch_xiaohongshu,
    "x": _dispatch_x,
    "bilibili": _dispatch_bilibili,
}


async def dispatch(args: argparse.Namespace) -> int:
    if args.platform == "publish":
        return await publish_cmd.run(args)
    if args.platform == "fetch":
        return await fetch_cmd.run(args)

    handler = PLATFORM_HANDLERS.get(args.platform)
    if handler is None:
        raise RuntimeError(f"Unsupported platform: {args.platform}")
    return await handler(args)


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    try:
        return asyncio.run(dispatch(args))
    except (ValueError, RuntimeError) as exc:
        # 业务侧失败（cookie 失效、参数非法、上传逻辑报错），堆栈对用户无价值
        print(str(exc), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n已取消", file=sys.stderr)
        return 130
    except Exception:
        # 真正预期外的异常：打完整堆栈方便复盘
        logger.exception("mp CLI 发生未预期异常")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
