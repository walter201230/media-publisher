"""
小红书发布页连通性验证脚本（不实际发布）。

加载已保存的 cookie → 打开发布页 → 截图 → 停留 20 秒供肉眼确认 → 退出。
"""

import asyncio
import sys
from pathlib import Path

# 把项目根目录加到 sys.path，让脚本可以直接 `python extensions/diagnose/xiaohongshu.py` 运行
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from patchright.async_api import async_playwright  # noqa: E402

from conf import BASE_DIR, LOCAL_CHROME_PATH  # noqa: E402
from utils.base_social_media import set_init_script  # noqa: E402

XHS_PUBLISH_NOTE_URL = "https://creator.xiaohongshu.com/publish/publish?from=homepage&target=image"


async def diagnose(account_name: str = "creator") -> int:
    account_file = BASE_DIR / "cookies" / f"xiaohongshu_{account_name}.json"
    if not account_file.exists():
        print(f"❌ 未找到 cookie: {account_file}")
        return 1

    print(f"✓ 找到 cookie: {account_file.name}")
    screenshot_path = BASE_DIR / "cookies" / f"xhs-publish-page-diagnose.png"

    async with async_playwright() as playwright:
        if LOCAL_CHROME_PATH:
            browser = await playwright.chromium.launch(
                headless=False, executable_path=LOCAL_CHROME_PATH
            )
        else:
            browser = await playwright.chromium.launch(
                headless=False, channel="chrome"
            )

        context = await browser.new_context(storage_state=str(account_file))
        context = await set_init_script(context)
        page = await context.new_page()

        try:
            print("▸ 正在打开小红书图文发布页...")
            await page.goto(XHS_PUBLISH_NOTE_URL, wait_until="domcontentloaded")
            await page.wait_for_timeout(3000)
            print(f"当前 URL: {page.url}")

            if "login" in page.url.lower():
                print("❌ 被重定向到登录页 — cookie 可能失效")
                await page.screenshot(path=str(screenshot_path))
                return 2

            print(f"✓ 发布页加载成功，截图保存到 {screenshot_path.name}")
            await page.screenshot(path=str(screenshot_path), full_page=True)

            print("▸ 浏览器窗口停留 20 秒供肉眼确认（你可以手动检查页面是否正常）...")
            await page.wait_for_timeout(20000)
            print("✓ 诊断完成，关闭浏览器")
            return 0
        except Exception as e:
            print(f"❌ 出错: {e}")
            try:
                await page.screenshot(path=str(screenshot_path))
            except Exception:
                pass
            return 3
        finally:
            await context.close()
            await browser.close()


if __name__ == "__main__":
    account = sys.argv[1] if len(sys.argv) > 1 else "creator"
    sys.exit(asyncio.run(diagnose(account)))
