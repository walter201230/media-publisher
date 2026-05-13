# social-auto-upload 项目技术分析

> **来源**：[dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload)
> **分析日期**：2026-05-12
> **目的**：对照 media-publisher，借鉴其登录态持久化与反检测方案

---

## 1. 项目定位

一个 Python 实现的多平台**视频/图文**自动上传工具。覆盖：

| 平台 | 视频 | 图文 | 定时发布 | CLI |
|---|---|---|---|---|
| 抖音 | ✅ | ✅ | ✅ | ✅ |
| Bilibili | ✅ | ❌ | ✅ | ✅（用 `biliup`）|
| 小红书 | ✅ | ✅ | ✅ | ✅ |
| 快手 | ✅ | ✅ | ✅ | ✅ |
| 视频号 | ✅ | ❌ | ✅ | ❌ |
| 百家号 | ✅ | ❌ | ✅ | ❌ |
| TikTok | ✅ | ❌ | ✅ | ❌ |

**核心思路**：不依赖各平台开放 API，全部用浏览器自动化 + cookie 持久化完成。

---

## 2. 技术栈

| 类别 | 选择 |
|---|---|
| 语言 | Python 3.10+ |
| 浏览器自动化 | `playwright==1.52.0` + `patchright`（反检测分支）|
| 异步运行时 | `asyncio` |
| HTTP 服务（可选）| `aiohttp` |
| Web 后端（可选）| `mp_backend.py`（独立的 web server）|
| Web 前端（可选）| `mp_frontend/` |
| CLI | `argparse`（统一入口 `mp`）|
| 反检测脚本 | `stealth.min.js`（puppeteer-extra-plugin-stealth）|
| 二维码处理 | 终端打印 + 本地图片 + 解码识别 |
| 数据库（可选）| `sqlalchemy` + `alembic` |
| Bilibili 上传 | `biliup`（B 站官方工具）|

`patchright` 是 [Kaliiiiiiiiii-Vinyzu/patchright](https://github.com/Kaliiiiiiiiii-Vinyzu/patchright) —— Playwright 的反检测 fork，在 protocol 层做了修改让平台更难识别自动化痕迹。

---

## 3. 项目结构

```
social-auto-upload/
├── mp_cli.py                  # 主 CLI 入口，argparse 解析子命令
├── mp_backend.py              # 可选的 HTTP 后端服务
├── mp_backend/                # 后端服务模块
├── mp_frontend/               # 可选的 Web UI
├── conf.example.py             # 配置模板
├── uploader/                   # 各平台上传器
│   ├── base_video.py           # 视频上传基类（文件校验、时间校验）
│   ├── douyin_uploader/main.py
│   ├── xiaohongshu_uploader/main.py
│   ├── ks_uploader/main.py     # 快手
│   ├── tencent_uploader/main.py # 视频号
│   ├── bilibili_uploader/runtime.py
│   ├── baijiahao_uploader/main.py
│   ├── tk_uploader/main.py     # TikTok
│   └── xhs_uploader/           # 历史的小红书 web 版（用 accounts.ini）
├── utils/
│   ├── base_social_media.py    # set_init_script 注入 stealth.min.js
│   ├── browser_hook.py         # 浏览器启动参数封装
│   ├── login_qrcode.py         # 二维码保存、解码、终端打印
│   ├── log.py                  # 日志
│   ├── files_times.py          # 文件/时间工具
│   ├── network.py
│   ├── constant.py
│   └── stealth.min.js          # 反检测 JS（注入到每个 context）
├── examples/                   # 各平台使用示例
│   ├── get_<platform>_cookie.py
│   └── upload_video_to_<platform>.py
├── skills/                     # AI agent 用的 skill 定义
│   └── <platform>-upload/
├── cookies/<platform>/<account>.json  # 持久化的登录态
├── videos/                     # 待上传素材目录
└── requirements.txt
```

---

## 4. 核心机制：登录态持久化

这是整个项目的灵魂，也是与 media-publisher 当前 CDP 方案最大的区别。

### 4.1 完整流程

```
首次登录（一次性）
    ↓
工具弹出独立 Chromium 窗口
    ↓
导航到平台登录页（如 https://creator.xiaohongshu.com/login）
    ↓
切换到「扫一扫」面板
    ↓
抓取二维码图片：
    - 解析 <img src="data:image/..."> 的 data URL
    - 保存到 cookies/<platform>/<qrcode_name>.png
    - 调用 pyzbar 解码，把 URL 在终端 ASCII 打印
    ↓
用户用平台 App 扫码（小红书 App、抖音 App 等）
    ↓
工具轮询页面状态（每 3 秒）
    - 如 URL 不再是 /login → 登录成功
    - 或 login-box 不可见 → 登录成功
    ↓
登录成功后：
    await context.storage_state(path=account_file)
    # 把 cookies + localStorage + sessionStorage 序列化到 JSON
    ↓
保存到 cookies/xiaohongshu_uploader/<account_name>.json
    ↓
下次使用：
    context = await browser.new_context(storage_state=account_file)
    # 一次性恢复所有登录态
```

### 4.2 关键代码

**保存**：
```python
# 登录成功后
await context.storage_state(path=account_file)
```

**加载**：
```python
browser = await playwright.chromium.launch(headless=True, channel="chrome")
context = await browser.new_context(storage_state=account_file)
context = await set_init_script(context)  # 注入反检测脚本
page = await context.new_page()
# 此时已经是登录态
```

### 4.3 Cookie 校验

每次操作前先验证 cookie 是否还有效：

```python
async def cookie_auth(account_file):
    if not os.path.exists(account_file):
        return False
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True, channel="chrome")
        context = await browser.new_context(storage_state=account_file)
        page = await context.new_page()
        await page.goto(PUBLISH_URL)
        await page.wait_for_timeout(3000)
        if page.url.startswith(LOGIN_URL):
            return False  # 被重定向到登录页 = cookie 失效
        # 检测页面上还有没有登录框
        login_box = page.locator(LOGIN_BOX_SELECTOR).first
        if await login_box.count() and await login_box.is_visible():
            return False
        return True
```

**失效后**：自动触发重新扫码（`<platform>_cookie_gen()`），生成新的 cookie 文件。

---

## 5. 反检测机制

平台都会用 JS 检测 `navigator.webdriver` 等指纹来判断是不是自动化。这个项目用三层防御：

### 5.1 patchright 替代 playwright

```python
from patchright.async_api import async_playwright  # 不是 playwright，是 patchright
```

`patchright` 修改了 Playwright 的 CDP 协议交互，让特定指纹更难被识别。

### 5.2 Stealth JS 注入

```python
# utils/base_social_media.py
async def set_init_script(context):
    stealth_js_path = Path(BASE_DIR / "utils/stealth.min.js")
    await context.add_init_script(path=stealth_js_path)
    return context
```

`stealth.min.js` 来自 puppeteer 社区的 stealth 插件，每个新页面加载前注入，伪造：
- `navigator.webdriver = undefined`
- `navigator.plugins` 长度
- `navigator.languages`
- WebGL vendor / renderer
- Chrome runtime 对象
- 等等

### 5.3 Chrome 启动参数

```python
# utils/browser_hook.py
'args': [
    '--disable-blink-features=AutomationControlled',  # 关键
    '--lang=zh-CN',
    '--disable-infobars',
    '--start-maximized',
    '--no-sandbox',
    '--disable-web-security',
]
```

最重要的是 `--disable-blink-features=AutomationControlled`，它直接关掉 Chrome 自带的「自动化模式」标识。

### 5.4 优先用真实 Chrome 二进制

```python
# conf.py
LOCAL_CHROME_PATH = "/Applications/Google Chrome.app/..."  # 系统 Chrome 路径

if LOCAL_CHROME_PATH:
    browser = await playwright.chromium.launch(executable_path=LOCAL_CHROME_PATH)
else:
    browser = await playwright.chromium.launch(channel="chrome")
```

用系统装的 Chrome 二进制（不是 Playwright 自带的 Chromium），UA、扩展、字体等指纹更像真实用户。

---

## 6. Uploader 通用模式

每个平台的 `uploader/<platform>/main.py` 都遵循同一套结构：

### 6.1 顶部常量

```python
LOGIN_URL = "https://..."
PUBLISH_VIDEO_URL = "https://.../publish?target=video"
PUBLISH_NOTE_URL = "https://.../publish?target=image"
PUBLISH_SUCCESS_URL_PATTERN = "**/publish/success?**"
LOGIN_BOX_SELECTOR = "div[class*='login-box']"
PUBLISH_STRATEGY_IMMEDIATE = "immediate"
PUBLISH_STRATEGY_SCHEDULED = "scheduled"
```

### 6.2 三个核心函数

| 函数 | 职责 |
|---|---|
| `cookie_auth(account_file)` | 试访问发布页验证 cookie 有效性 |
| `<platform>_cookie_gen(account_file)` | 扫码登录，写入 storage_state |
| `<platform>_setup(account_file, handle=True)` | 整合校验和登录：cookie 没有/失效时自动触发扫码 |

### 6.3 上传器类

```python
class XiaoHongShuVideo(BaseVideoUploader):
    def __init__(
        self,
        title,
        file_path,
        desc,
        tags,
        publish_date,           # 0 表示立即，datetime 表示定时
        account_file,
        publish_strategy=PUBLISH_STRATEGY_IMMEDIATE,
        thumbnail_path=None,
    ):
        ...

    async def xiaohongshu_upload_video(self):
        await self.validate_base_args()
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(...)
            context = await browser.new_context(storage_state=self.account_file)
            context = await set_init_script(context)
            page = await context.new_page()
            await page.goto(PUBLISH_VIDEO_URL)

            # 填表 + 上传文件
            await page.locator('input[type=file]').set_input_files(self.file_path)
            await page.locator('input[placeholder*=标题]').fill(self.title)
            await page.locator('[contenteditable]').type(self.desc)
            for tag in self.tags:
                await page.keyboard.type(f"#{tag}")

            # 可选：定时
            if self.publish_strategy == PUBLISH_STRATEGY_SCHEDULED:
                await self.set_schedule_time(page, self.publish_date)

            # 发布并等成功页
            await page.locator('button:has-text("发布")').click()
            await page.wait_for_url(PUBLISH_SUCCESS_URL_PATTERN, timeout=60000)

            await context.close()
            await browser.close()
```

### 6.4 BaseVideoUploader 基类职责

仅做静态校验，不涉及浏览器：

- `validate_video_file(path)`: 文件存在 + 后缀在白名单（mp4/mov/avi/...）
- `validate_image_file(path)`: 同上（jpg/png/webp/...）
- `validate_publish_date(date)`: 必须是 datetime，必须晚于「当前 + 2 小时」（多数平台定时发布的最短延后约束）
- 常量 `MIN_SCHEDULE_LEAD_TIME = timedelta(hours=2)`

---

## 7. CLI 接入

统一入口 `mp`，安装后通过 `uv pip install -e .` 注册。

### 7.1 命令风格

```bash
mp <platform> <action> [--flags]
```

子命令：
- `login`: 触发扫码登录，写入 `cookies/<platform>/<account>.json`
- `check`: 验证 cookie 是否有效
- `upload-video`: 上传视频
- `upload-note`: 上传图文

### 7.2 示例

```bash
# 一次性配置
mp xiaohongshu login --account my_account
# → 弹出浏览器 → 扫码 → 保存 cookie

# 验证
mp xiaohongshu check --account my_account

# 上传视频
mp xiaohongshu upload-video \
  --account my_account \
  --file videos/demo.mp4 \
  --title "示例标题" \
  --desc "示例简介" \
  --tags 小红书,视频
```

### 7.3 实现要点

`mp_cli.py` 用 dataclass 把每个动作的参数收敛成一个 Request：

```python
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
```

argparse 子命令解析 → 构造 Request → 调用 platform uploader。

---

## 8. AI Agent 集成

`skills/<platform>-upload/` 给 OpenClaw / Codex 等 agent 使用的 skill 定义，把上传能力包装成可被 agent 调用的工具。本质上就是把 CLI 命令的描述、示例、参数 schema 写成结构化的 skill manifest。

---

## 9. 与 media-publisher 当前方案的对比

| 维度 | media-publisher（CDP）| social-auto-upload（cookie 持久化）|
|---|---|---|
| 浏览器实例 | 连用户日常 Chrome | 工具自启独立 Chromium |
| 登录方式 | 复用 Chrome 已有的 cookie | 扫码 → 存 JSON |
| 用户日常 Chrome | 需要带调试端口重启一次 | 不动 |
| Cookie 过期 | Chrome 自己续期，几乎不发生 | 手动触发重新扫码 |
| Headless | 不行 | 可以 |
| 多账号 | 难（共用一个 Chrome）| 简单（每个账号一个 JSON）|
| 反检测 | 真实 Chrome 自带 | patchright + stealth.min.js + 启动参数 |
| 服务器部署 | 不行（要 GUI）| 行 |
| 代码复杂度 | 低 | 中 |
| 实施成本 | 已完成 | 需要重写 |

**评估**：

社区方案（cookie 持久化）更通用、更可移植，是更主流的做法。我们当前的 CDP 方案在「不想离开自己的 Chrome 环境」这点上更省心，但需要用户接受一次性 Chrome 重启 + 长期带调试端口的代价。

---

## 10. 可借鉴的点（按优先级）

### 高优先级（如果做 v2 重构）

1. **storage_state 持久化方案**：完全不依赖 CDP，工具行为更可控
2. **stealth.min.js 注入**：防风控的基础
3. **`--disable-blink-features=AutomationControlled` 启动参数**：必加
4. **`cookie_auth()` 校验函数**：每次操作前的健康检查
5. **多账号目录结构**：`cookies/<platform>/<account>.json`，零成本支持多账号

### 中优先级

6. **CLI 子命令风格**：`<platform> <action>` 比 `--diagnose <platform>` 更直观
7. **统一的 BaseUploader 基类**：抽取文件校验、时间校验等共性
8. **二维码登录流程**：扫码比手动输入用户名密码更稳，平台也更容许

### 低优先级（暂时不需要）

9. patchright 替换 playwright（先用 stealth 已经够；patchright 后续可选）
10. Web 前端 / HTTP 后端（CLI 已够用）
11. 数据库持久化发布历史（YAGNI）

---

## 11. 我们如果要重构，路线图建议

如果你认可走 social-auto-upload 的路线，重构大致是：

1. **删 CDP 模块**：`src/browser.ts` 改为「启动独立 Chromium 并加载 storage_state」
2. **新增 auth 模块**：`src/auth/<platform>.ts`，每个平台一份扫码登录流程
3. **新增 CLI 子命令**：`media-publisher <platform> login` / `check`
4. **改 Publisher**：每个 publish 方法开头加载 storage_state，结尾不变
5. **新增反检测**：下载 stealth.min.js 到 `assets/`，启动每个 context 时 `addInitScript`
6. **新增 cookie_auth**：每次 publish 前先校验，失效就友好提示「请先跑 login」
7. **目录新增**：`accounts/<platform>/<name>.json`（要加到 `.gitignore`）

整体改动量约：删 50 行，新增 200~300 行，主要在 auth 模块。
