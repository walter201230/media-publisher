# social-auto-upload 设计哲学解读

> **来源**：[dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload)
> **日期**：2026-05-12
> **目的**：记录这个项目最有意思的设计决策，给我们自己的项目（media-publisher）做参考

如果说 [social-auto-upload-analysis.md](./social-auto-upload-analysis.md) 是「技术清单」，那这份是「设计美学」 —— 不讲技术怎么实现，讲为什么这样设计。

---

## 核心命题

> **怎么用最小的代码量、最低的维护成本，做一个能持续维护 7+ 个平台的浏览器自动化工具？**

每个平台都有自己的 DOM 结构、登录方式、风控规则。如果每个平台写一套独立架构，维护会爆炸。social-auto-upload 给出的答案，可以总结成一句话：

> **让最容易做对的事，成为默认路径。**

---

## 一、架构哲学

### 1. CLI 是一等公民，Web 是 legacy

很多类似项目会先做 Web UI，因为「看起来更产品化」。social-auto-upload 反过来：

- `mp` 命令是唯一主入口
- 注册在 `pyproject.toml` 的 `[project.scripts]`
- Web 后端代码（`mp_backend.py`）明确标 `docs/legacy-web.md`，告诉新用户「不要走这边」
- 文档反复强调「优先 CLI」

**为什么对**：
- 内容创作者其实更喜欢 CLI 的稳定性（脚本化、可重复、可放到 cron）
- Web UI 维护成本高 N 倍（前端框架、状态同步、API 设计）
- 真有 Web UI 需求的可以自己包一层

**给我们的启示**：media-publisher 也应该 CLI-first，不要被「做个 Web UI 才像产品」的本能带偏。

---

### 2. 平台对称：每个平台都是同一个模子

打开 `uploader/` 任何一个子目录，结构都一样：

```
xiaohongshu_uploader/
├── __init__.py
└── main.py    ← 全部逻辑都在这一个文件
    ├── 常量（LOGIN_URL / PUBLISH_URL / SELECTORS）
    ├── cookie_auth()           # 检查 cookie
    ├── <platform>_setup()      # 登录主流程
    ├── <platform>_cookie_gen() # 扫码登录
    └── XPlatformNote / XPlatformVideo 类
```

每个平台都是「复制粘贴改名」。这个看起来「不够 DRY」，其实是：

**为什么对**：
- 平台之间的「相同点」是结构（流程），「不同点」是细节（选择器、URL、按钮文字）
- 共同抽出来就要写抽象基类 + 各种 hooks，反而难维护
- 直接复制粘贴，每个平台的代码自包含，看一个文件就懂
- 加新平台 = `cp -r douyin_uploader x_uploader` + 改名 + 改选择器，**5 分钟搞定**

**给我们的启示**：抗拒过早抽象的诱惑。三个平台只有三遍代码，第四个再考虑抽象。

---

### 3. 登录与发布完全解耦

```
login（扫一次码）→ cookie_auth（每次发布前自检）→ publish（任意多次）
```

这是项目最大的 UX 胜利：**第一次扫码，后面几周/几月只管发**。

**为什么对**：
- 扫码是「人在场才能做」的事
- 发布是「机器自己做」的事
- 把这两件事强行耦合在一起就是失败的工具（每次发都要扫）
- 解耦后才能：定时发布、批量发布、CI/CD 触发

**给我们的启示**：所有「需要人手操作」的步骤都要和「机器自动」的步骤分开。

---

## 二、关键技术决策

### 4. 站在 Playwright 巨人肩膀上：storage_state

Cookie 持久化是 90% 浏览器自动化项目的痛点。大多数项目自己实现一套 cookie 提取/注入逻辑，bug 不断。

social-auto-upload 没有这么做。它直接用 Playwright 的内置 `storage_state`：

```python
# 保存
await context.storage_state(path=account_file)

# 加载
context = await browser.new_context(storage_state=account_file)
```

**为什么对**：
- Playwright 团队负责维护这个功能，碰到 cookie/localStorage 边界情况，他们解决
- 自己写的话，每个平台的 cookie 行为都不一样，要踩坑
- 节省的不只是代码量，是「未来 N 年的维护成本」

**给我们的启示**：能用框架内置的，绝对不要自己实现。

---

### 5. 反检测：纵深防御，不押宝单一手段

平台都会检测自动化。这个项目用了**三层**防御：

```
第一层（CDP 协议层）：patchright（Playwright 反检测 fork）
第二层（JavaScript 层）：stealth.min.js（注入到每个 context）
第三层（启动参数层）：--disable-blink-features=AutomationControlled 等
```

**为什么对**：
- 平台的检测手段是组合拳：UA、navigator.webdriver、WebGL 指纹、CDP 痕迹
- 任何一层防御都可能被绕过
- 三层叠加才能挡住 99% 的检测
- 这也意味着：当某一层失效时（比如新版 Chrome 改了行为），还有其他层兜底

**给我们的启示**：所有「对抗性场景」（反检测、风控、反爬）都要纵深，单点设计必然脆弱。

---

### 6. 多账号：靠文件命名，不靠环境变量

多账号管理在很多工具里是个复杂特性（环境变量、配置文件、命令行参数都要扯进来）。这里就是一行规约：

```
cookies/<platform>_<account_name>.json
```

CLI 通过 `--account my_creator` 区分账号。要加第二个账号？再扫一次码就好，零代码改动。

**为什么对**：
- 文件系统是天然的命名空间
- Cookie 文件天然隔离，无干扰
- 用户不用学新概念
- 备份/迁移就是 `cp` 文件夹

**给我们的启示**：能用文件约定解决的，不要发明新机制。

---

### 7. dataclass + slots：轻量类型安全

Python 项目要选数据结构通常在「dict / TypedDict / Pydantic / dataclass / attrs」里挑。这个项目选了最朴素的：

```python
@dataclass(slots=True)
class XiaohongshuNoteUploadRequest:
    account_name: str
    image_files: list[Path]
    title: str
    note: str
    tags: list[str]
    publish_date: datetime | int
```

不用 Pydantic（避免运行时校验开销 + 重依赖），不用 dict（避免 typo bug），就用 stdlib 的 `dataclass`。`slots=True` 还能省内存。

**为什么对**：
- 输入数据是 CLI 解析出来的，已经类型校验过，不需要 Pydantic 再校验一遍
- IDE 提示和类型检查 stdlib 就够
- 零依赖

**给我们的启示**：80% 的项目根本用不到 Pydantic。

---

## 三、用户体验细节

### 8. 二维码多通道展示

扫码登录的二维码，怎么展示给用户？这个项目支持三种通道：

```
首选：终端 ASCII 字符（直接打印在终端，能看就扫）
备选：本地 PNG 文件（终端不支持渲染时打开 PNG）
高级：Agent 直接展示图片（在 Claude Code / OpenClaw 等 agent 环境里）
```

`agent-bootstrap.md` 还明确告诉 agent：「**不要只把图片路径发给用户，要直接展示图片**」。

**为什么对**：
- 不同终端能力差异极大（macOS Terminal、iTerm、VSCode 内置 Terminal、Tmux、SSH 远程）
- 提供降级方案，让任意环境都能扫到码
- 主动思考 agent 的使用场景

**给我们的启示**：任何用户输入/反馈环节都要想 N 种通道，单一通道必然有人用不了。

---

### 9. 中文 + Emoji 日志

日志输出长这样：

```
🥹 cookie 失效了，准备打开浏览器重新登录
🖼️ 二维码已经准备好啦，已保存到: ...
🧍 请扫码，小人正在耐心等待登录完成
🥳 小红书扫码登录成功，小人开心收工
🧹 临时二维码文件已清理: ...
```

不是装可爱。是：

**为什么对**：
- 中文用户读中文比读英文快 3 倍
- Emoji 是「图形语言」，扫一眼就能区分进度类型（🥹失败/🥳成功/🧹清理/🧍等待/🖼️图片）
- 比传统的 `[INFO] [ERROR] [WARN]` 更直观
- 降低非技术用户的认知门槛

**给我们的启示**：日志是给人看的，不是给机器解析的。中文用户的项目就用中文日志。

---

### 10. Headless 一键切换

`conf.py` 一个变量控制所有平台的 headless 行为：

```python
LOCAL_CHROME_HEADLESS = True   # 生产
# LOCAL_CHROME_HEADLESS = False  # 调试时改这个
```

**为什么对**：
- 调试时要看浏览器在干什么，需要 headed
- 生产时不需要弹窗，需要 headless
- 这是同一个工具的两种使用场景，不该用两条命令
- 一行配置切换比加 `--headless` flag 更简洁

**给我们的启示**：用户体验的「模式切换」要做到最小代价。

---

### 11. 自愈式 cookie 处理

每次上传操作前，都会自动跑一次 `cookie_auth()`：

```python
async def validate_base_args(self):
    if not os.path.exists(self.account_file):
        raise RuntimeError(f"cookie文件不存在，请先完成登录: {self.account_file}")
    if not await cookie_auth(self.account_file):
        raise RuntimeError(f"cookie文件已失效，请先完成登录: {self.account_file}")
```

不静默失败，明确告诉用户「去 login」。

**为什么对**：
- 网络/平台改动可能让 cookie 任何时候失效
- 不要让用户先发了一半才发现挂了
- 明确的错误提示 + 明确的下一步动作 = 最好的 UX

**给我们的启示**：所有可能失败的前置条件，都要提前检查 + 给出明确的修复指引。

---

## 四、AI Agent 友好设计（这是亮点）

### 12. Skill 系统：让 Claude 不读源码也能用

每个平台都有配套的 SKILL.md，里面包含：

```
- 何时触发这个 skill
- 怎么调用 CLI
- 元数据约定（标题、描述、标签字段名）
- 故障排查步骤
```

agent 看了 SKILL.md 就能完成所有操作，**完全不用读 `uploader/` 源码**。

**为什么对**：
- agent 读源码是 token 浪费（每次几千 token）
- SKILL.md 是「人为压缩过的知识」（几百 token）
- 给 agent 看的文档应该是「指令」不是「实现」

**给我们的启示**：做工具时同时做 SKILL 文档，agent 用户体验立刻起飞。

---

### 13. 文档分层：For Humans vs For AI Agents

`docs/install.md` 文档结构很特别：

```markdown
## For Humans
（给开发者看的，详细安装步骤）

## For AI Agents
（给 agent 看的，命令优先级 + 优先文档列表）
```

同一份文档，两段内容，分别针对人和 agent。

**为什么对**：
- 人需要的是「为什么这么做」「踩过哪些坑」
- agent 需要的是「执行什么命令」「按什么优先级」
- 两个受众的 attention budget 完全不同
- 强行用同一种文风会让两边都不满意

**给我们的启示**：写文档时主动分受众，agent 也是一种用户。

---

### 14. agent-bootstrap.md：教用户怎么把项目交给 agent

这是我见过最聪明的文档之一。它解决的问题是：

> 用户第一次把一个仓库交给 Claude Code 时，应该说什么？

提供了一段完整的 prompt 模板，用户复制粘贴给 agent，agent 就会按正确步骤安装/验证/汇报。

**为什么对**：
- 用户不知道怎么和 agent 沟通是大问题
- 项目方给一段提示词，agent 就有标准 onboarding
- 这是「项目方主动塑造 agent 的行为」

**给我们的启示**：我们的项目也应该给一段 "send-to-agent.md" 提示词。

---

## 五、维护策略

### 15. 把易失性显式暴露给用户

DOM 选择器随平台改版会失效。这个项目没有装作能永久工作，而是：

- README 直接说「平台 DOM 改版会导致脚本失效」
- 每个 SKILL 都有 `troubleshooting.md`
- 提供 `check` 命令让用户自己验证 cookie
- 鼓励用户/agent 提 PR 修选择器

**为什么对**：
- 浏览器自动化项目的本质是「和平台 DOM 的猫鼠游戏」
- 假装能永久工作是不诚实的
- 主动告诉用户「这是常态」可以避免 issue 区被「为什么不能用了」刷屏
- 把维护负担社区化

**给我们的启示**：所有「易失性的事实」都要写在 README 顶部，不要藏。

---

### 16. 上游依赖最小

`pyproject.toml` 只有 6 个生产依赖：

```toml
dependencies = [
  "loguru==0.7.3",        # 日志
  "opencv-python>=4.13",  # 图像处理（小红书的图片操作）
  "patchright==1.58.2",   # 浏览器自动化
  "qrcode==8.2",          # 二维码生成
  "requests==2.32.3",     # HTTP
  "segno>=1.6.6",         # 二维码渲染（终端 ASCII）
]
```

不依赖 selenium、puppeteer、httpx、aiohttp、pydantic、fastapi 任何重型框架。

**为什么对**：
- 每个依赖都是「未来 N 年的维护负担」
- 依赖越少，被上游 break 的概率越低
- 安装速度更快、bug 更少

**给我们的启示**：写每行 `pip install xxx` 之前都要先问「真的需要吗？」

---

## 六、它没做但值得反思

诚实地说，这个项目也有一些没做但可以学的：

### 17. 没有 dry-run 模式

所有命令都是真发布，没有 `--dry-run` 模式只跑到「点发布按钮前」。我们做 media-publisher 时应该加这个。

### 18. 没有发布历史去重

同一篇文章可以被发两次没有警告。我们应该至少有个 `~/.cache/media-publisher/history.jsonl` 记录已发布的内容哈希。

### 19. 没有 retry 策略

失败了就失败。但某些失败（网络抖动、selector 临时找不到）值得重试。但要小心：发布类操作如果重试可能导致重复发帖。

### 20. 没有 webhook/状态回调

纯阻塞 CLI，外部系统不知道发完了没。如果做了 webhook 就能集成到自动化流水线。

### 21. 没有平台特性矩阵

哪个平台支持视频、哪个支持图文、哪个支持定时，散在各个 uploader 的源码里。应该有个 `PLATFORM_CAPABILITIES.md`。

---

## 七、可借鉴的具体模式清单

我们做 media-publisher 时，应该照搬：

| 模式 | 出处 | 怎么用 |
|---|---|---|
| CLI 优先 | `mp_cli.py` | 我们的入口也是 CLI（`mp publish` 等） |
| 平台对称 | `uploader/*/main.py` | 每个 adapter 同一个模子 |
| 登录与发布解耦 | `*_setup` vs `*_upload` | `mp login` 和 `mp publish` 分开 |
| storage_state | Playwright 内置 | 不要自己造 cookie 轮子 |
| Skill 配套 | `skills/*/SKILL.md` | 我们的扩展也有自己的 skill 目录 |
| 中文 + emoji 日志 | loguru + emoji | 提升 UX |
| dataclass + slots | `@dataclass(slots=True)` | 类型安全且轻量 |
| 文档分层 | `## For Humans` / `## For AI Agents` | 我们的文档也分受众 |
| Headless 切换 | `LOCAL_CHROME_HEADLESS` | 调试 vs 生产一键切换 |
| 自愈式 cookie 处理 | `cookie_auth()` 前置检查 | 每次操作前主动校验 |
| 多账号文件命名 | `cookies/<platform>_<account>.json` | 文件即配置 |
| 反检测三层 | patchright + stealth + 启动参数 | 纵深防御 |
| 依赖最小化 | 只 6 个依赖 | 不引入重框架 |
| agent-bootstrap | `docs/agent-bootstrap.md` | 我们也给一段「send-to-agent.md」|
| 易失性显式 | README 警告 | 不藏维护性问题 |

我们应该补的：

| 模式 | 它没做 | 我们要做 |
|---|---|---|
| dry-run | 没有 | `mp publish --dry-run` |
| 发布历史去重 | 没有 | `~/.cache/mp/history.jsonl` |
| 平台特性矩阵 | 没有 | `PLATFORM_CAPABILITIES.md` |
| 内容适配规则可配置 | 没有 | 每平台的 truncate/hashtag 规则放配置 |

---

## 八、一句话总结

> social-auto-upload 是一个**对自己的局限性诚实**的项目：
> - 知道哪些是 legacy（Web 后端）
> - 知道哪些是临时的（cookie 会过期）
> - 知道哪些是核心（CLI + uploader 模板）
> - 知道未来怎么扩展（pyproject.toml + skill 系统）
>
> 它没有试图当「最强的多平台发布工具」，它只是把「让一个能用的工具长期可维护」这件事做对了。

这是我们做 media-publisher 应该有的姿态。
