"""X (Twitter) uploader.

特殊点：
- 不支持扫码登录，走密码登录（用户在可见浏览器里手动完成）。
- X 对自动化检测严格，必须 patchright + stealth + 真实登录留下的 storage_state。
- 国内访问可能被墙，conf.py 里可设 `X_PROXY = "http://host:port"`。
"""
from __future__ import annotations

import os
from datetime import datetime

from patchright.async_api import Page, Playwright, async_playwright

from conf import BASE_DIR, DEBUG_MODE, LOCAL_CHROME_HEADLESS
from utils.base_social_media import set_init_script
from utils.log import x_logger
from uploaders.base_video import BaseVideoUploader

try:
    from conf import X_PROXY  # type: ignore[attr-defined]
except ImportError:
    X_PROXY = None

X_PUBLISH_STRATEGY_IMMEDIATE = "immediate"
X_PUBLISH_STRATEGY_SCHEDULED = "scheduled"

X_HOME_URL = "https://x.com/home"
X_LOGIN_URL = "https://x.com/i/flow/login"
X_COMPOSE_URL = "https://x.com/compose/post"

TWEET_EDITOR_SELECTOR = '[data-testid="tweetTextarea_0"]'
TWEET_BUTTON_SELECTOR = '[data-testid="tweetButtonInline"], [data-testid="tweetButton"]'
PRIMARY_COLUMN_SELECTOR = '[data-testid="primaryColumn"]'
MEDIA_INPUT_SELECTOR = 'input[data-testid="fileInput"]'


def _msg(emoji: str, text: str) -> str:
    return f"{emoji} {text}"


def _proxy_options() -> dict | None:
    proxy = X_PROXY or os.environ.get("MP_X_PROXY")
    if not proxy:
        return None
    return {"server": proxy}


async def cookie_auth(account_file: str) -> bool:
    """用已保存的 storage_state 加载 x.com/home，判断是否仍登录。"""
    if not os.path.exists(account_file):
        return False
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, proxy=_proxy_options())
        try:
            ctx = await browser.new_context(storage_state=account_file)
            ctx = await set_init_script(ctx)
            page = await ctx.new_page()
            try:
                await page.goto(X_HOME_URL, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_selector(PRIMARY_COLUMN_SELECTOR, timeout=15000)
                return "/login" not in page.url and "/i/flow" not in page.url
            except Exception:
                return False
        finally:
            await browser.close()


async def x_setup(
    account_file: str,
    handle: bool = False,
    return_detail: bool = False,
    qrcode_callback=None,  # 接口对齐其他 uploader，但 X 不使用
    headless: bool = LOCAL_CHROME_HEADLESS,
) -> bool | dict:
    """X 不能扫码，走密码登录。

    - handle=True 且 cookie 不存在/失效 → 启动可见浏览器，让用户手动输入账号密码。
    - handle=False → 仅校验 cookie，缺/失效返回 False。
    """
    is_valid = await cookie_auth(account_file)
    if is_valid:
        return _login_result(True, "cookie_valid", "cookie 有效", account_file, return_detail)

    if not handle:
        return _login_result(False, "cookie_invalid", "cookie 不存在或已失效", account_file, return_detail)

    x_logger.info(_msg("🧭", "X cookie 不存在/失效，启动可见浏览器，请手动登录"))
    success = await _interactive_login(account_file)
    if success:
        return _login_result(True, "logged_in", "已保存 storage_state", account_file, return_detail)
    return _login_result(False, "login_failed", "未检测到登录成功", account_file, return_detail)


def _login_result(success: bool, status: str, message: str, account_file: str, return_detail: bool):
    if not return_detail:
        return success
    return {"success": success, "status": status, "message": message, "account_file": account_file}


async def _interactive_login(account_file: str) -> bool:
    """启动可见浏览器，导航到 X 登录页，等 URL 跳转到 /home（用户登录成功），保存 storage_state。"""
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=False, proxy=_proxy_options())
        try:
            ctx = await browser.new_context()
            ctx = await set_init_script(ctx)
            page = await ctx.new_page()
            await page.goto(X_LOGIN_URL, wait_until="domcontentloaded", timeout=60000)
            x_logger.info(_msg("🧍", "请在浏览器里完成登录（含双因素），脚本最多等 5 分钟"))
            try:
                await page.wait_for_function(
                    "() => location.href.startsWith('https://x.com/home') || location.href.startsWith('https://twitter.com/home')",
                    timeout=300_000,
                )
            except Exception:
                x_logger.error(_msg("⏱️", "5 分钟内未检测到登录成功"))
                return False
            await ctx.storage_state(path=account_file)
            x_logger.success(_msg("🥳", f"storage_state 已写入 {account_file}"))
            return True
        finally:
            await browser.close()


class XBaseUploader(BaseVideoUploader):
    def __init__(
        self,
        publish_date,
        account_file,
        publish_strategy: str = X_PUBLISH_STRATEGY_IMMEDIATE,
        debug: bool = DEBUG_MODE,
        headless: bool = LOCAL_CHROME_HEADLESS,
    ):
        self.publish_date = publish_date
        self.account_file = account_file
        self.publish_strategy = publish_strategy
        self.debug = debug
        self.headless = headless

    async def validate_base_args(self):
        if not os.path.exists(self.account_file):
            raise FileNotFoundError(f"X cookie 不存在：{self.account_file}")


class XTweet(XBaseUploader):
    """发一条推文，支持 0-4 张图片。X 视频上传暂未实现。"""

    MAX_TEXT_LEN = 280  # X 官方上限；CJK 字符按 2 算（这里不做严格计算，由用户控制）
    MAX_IMAGES = 4

    def __init__(
        self,
        text: str,
        account_file: str,
        publish_date: datetime | int = 0,
        image_paths: list[str] | None = None,
        publish_strategy: str = X_PUBLISH_STRATEGY_IMMEDIATE,
        debug: bool = DEBUG_MODE,
        headless: bool = LOCAL_CHROME_HEADLESS,
    ):
        super().__init__(
            publish_date=publish_date,
            account_file=account_file,
            publish_strategy=publish_strategy,
            debug=debug,
            headless=headless,
        )
        self.text = (text or "").strip()
        self.image_paths = list(image_paths or [])

    async def validate_upload_args(self):
        await self.validate_base_args()
        if not self.text and not self.image_paths:
            raise ValueError("text 与 image_paths 至少要有一项")
        if len(self.image_paths) > self.MAX_IMAGES:
            raise ValueError(f"X 单条推文最多 {self.MAX_IMAGES} 张图，当前 {len(self.image_paths)} 张")
        self.image_paths = [str(self.validate_image_file(p)) for p in self.image_paths]
        if self.publish_strategy == X_PUBLISH_STRATEGY_SCHEDULED:
            raise NotImplementedError("X 定时发推暂未实现")

    async def _upload_images(self, page: Page) -> None:
        if not self.image_paths:
            return
        input_locator = page.locator(MEDIA_INPUT_SELECTOR).first
        await input_locator.wait_for(state="attached", timeout=15000)
        await input_locator.set_input_files(self.image_paths)
        # 等图片缩略图渲染完
        await page.wait_for_selector('[data-testid="attachments"]', timeout=60000)
        x_logger.success(_msg("🖼️", f"已上传 {len(self.image_paths)} 张图"))

    async def _fill_and_post(self, page: Page) -> None:
        editor = page.locator(TWEET_EDITOR_SELECTOR).first
        await editor.wait_for(state="visible", timeout=30000)
        await editor.click()
        if self.text:
            await editor.fill(self.text)
        await self._upload_images(page)

        button = page.locator(TWEET_BUTTON_SELECTOR).first
        await button.wait_for(state="visible", timeout=30000)
        # 等按钮变可点击（X 在内容空 / 上传中时禁用按钮）
        for _ in range(60):
            if await button.is_enabled():
                break
            await page.wait_for_timeout(1000)
        else:
            raise RuntimeError("发推按钮一直 disabled，可能图片还在上传或文本为空")
        await button.click()
        x_logger.info(_msg("🚀", "已点发推按钮，等结果"))

        # 编辑器复位 / URL 变化都算成功
        try:
            await page.wait_for_function(
                "() => !document.querySelector('[data-testid=\"tweetTextarea_0\"]')"
                " || document.querySelector('[data-testid=\"tweetTextarea_0\"]').innerText === ''",
                timeout=60000,
            )
        except Exception:
            x_logger.warning(_msg("🤔", "未确认到发推成功，请到 X 上手动检查"))

    async def upload(self, playwright: Playwright) -> None:
        x_logger.info(_msg("🧍", "X 上传前检查"))
        await self.validate_upload_args()
        x_logger.info(_msg("🥳", "X 上传前检查通过"))
        browser = await playwright.chromium.launch(headless=self.headless, proxy=_proxy_options())
        ctx = await browser.new_context(storage_state=self.account_file)
        ctx = await set_init_script(ctx)
        try:
            page = await ctx.new_page()
            await page.goto(X_COMPOSE_URL, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_selector(TWEET_EDITOR_SELECTOR, timeout=30000)
            await self._fill_and_post(page)
            await ctx.storage_state(path=self.account_file)
            x_logger.success(_msg("🥳", "cookie 更新完毕"))
        finally:
            await ctx.close()
            await browser.close()

    async def x_upload_tweet(self) -> None:
        async with async_playwright() as pw:
            await self.upload(pw)

    async def main(self) -> None:
        await self.x_upload_tweet()


# 兼容别名（多平台 publish 用统一的 XNote / XVideo 命名习惯）
XNote = XTweet


class XVideo(XBaseUploader):
    """X 视频上传：暂未实现（HLS 转码 + 处理时间长，单独工程化）。"""

    def __init__(self, *args, **kwargs):
        raise NotImplementedError("X 视频上传暂未实现，先用图文")
