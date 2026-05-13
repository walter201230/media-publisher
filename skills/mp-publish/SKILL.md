---
name: mp-publish
description: 当 agent 需要把一篇 Markdown 文章/笔记/视频通过已安装的 `mp` CLI 自动适配并发布到多个社交平台（小红书 / 抖音 / 快手 / 视频号）时使用这个 skill。覆盖 `mp publish` 子命令的输入格式、frontmatter 字段、dry-run 验证、故障排除。优先在多平台分发场景下使用本 skill，避免直接读 orchestrator / adapter 源码。
---

# mp publish Skill

把一篇 Markdown 自动适配并发布到多个平台，是 mp 工具的主入口能力。

不要假设环境一定能读取仓库源码。优先用 `mp publish ...` 命令完成任务，命令失败再回退查 adapter / orchestrator。

## 何时使用本 skill

- 用户给一份 Markdown，要发到多个平台。
- 用户问 "一篇文章怎么同步到 X 平台和 Y 平台"。
- 用户问 mp publish 命令的用法、frontmatter 字段、平台兼容性。

不适用：

- 单平台单条命令（如只发小红书一次）→ 用 `xiaohongshu-upload` 等单平台 skill。
- 登录扫码、cookie 校验 → 用各平台 skill 的 `login` / `check`。

## 命令契约

```bash
mp publish <article.md>                                # 按 frontmatter.publish_to 发布到所有目标平台
mp publish <article.md> --only xiaohongshu,douyin      # 覆盖目标平台
mp publish <article.md> --account other_account        # 覆盖 frontmatter.account
mp publish <article.md> --schedule "2026-05-20 14:00"  # 覆盖 frontmatter.schedule
mp publish <article.md> --dry-run                      # 只跑适配 + 生成卡片图，不真实发布
```

退出码：

- `0`：所有目标平台都成功。
- `1`：至少一个平台失败。终端打印每个平台的 ✅/❌ 状态。

## 已支持平台

| 名字（CLI 用）| frontmatter `publish_to` | 支持 type | cookie 路径 | 登录入口 |
|---|---|---|---|---|
| `xiaohongshu` | xiaohongshu | note / video / article | `cookies/xiaohongshu_<account>.json` | `mp xiaohongshu login --account <name>` |
| `douyin` | douyin | note / video | `cookies/douyin_<account>.json` | `mp douyin login --account <name>` |
| `kuaishou` | kuaishou | note / video | `cookies/kuaishou_<account>.json` | `mp kuaishou login --account <name>` |
| `tencent`（视频号）| tencent | note / video / article | `cookies/tencent_uploader/<account>.json` | `python examples/get_tencent_cookie.py` |
| `x` (Twitter)| x | note / article（≤4 图，无视频）| `cookies/x_<account>.json` | `mp x login --account <name>`（密码登录）|

新平台正在排期：知乎 / 微博 / B 站（B 站走 biliup，CLI 用 `mp bilibili upload-video`，未接 `publish`）。

## 公众号文章 → Markdown 入口

如果用户给的是「微信公众号文章 URL」而不是已有 Markdown：

```bash
mp fetch wechat <url>            # 抓到 fetched/<sha8>/
mp fetch wechat <url> -o <dir>   # 指定目录
```

生成 `article.md` 含 frontmatter（title/author/publish_time/source_url），编辑 `publish_to: []` 填目标平台后即可 `mp publish`。

## Markdown frontmatter 字段

```yaml
---
title: 必填，文章/视频标题
type: note | video | article    # note 与 article 走图文卡片；video 直接传视频
tags: [tag1, tag2]              # 可选，平台无关
publish_to: [xiaohongshu, douyin, kuaishou, tencent]   # 必填或用 --only 覆盖
account: creator                # 可选，默认 creator
desc: 兜底简介                  # 可选，平台用作 desc/note
schedule: 2026-05-20 14:00      # 可选，定时发布
media:                          # video 必填，列第一项；note 可选，缺则自动渲染卡片
  - videos/demo.mp4
cover: videos/demo.png          # 可选，视频封面
---

正文写 Markdown。当 type=note/article 且 media 为空时，工具会把正文切片并渲染成图文卡片。
```

注意：

- `media` 和 `cover` 是相对 `.md` 文件目录的路径。
- 一份 frontmatter 可能给多个平台用，每个平台只取自己需要的字段。

## 类型选择决策

| 用户意图 | type | 必备字段 |
|---|---|---|
| 发文字 / 想生成图文卡片 | `note` 或 `article` | （`media` 可空，工具自动渲染卡片）|
| 已有现成图片，发图文 | `note` 或 `article` | `media: [...png 路径]` |
| 发视频 | `video` | `media: [视频路径]`；`cover` 可选 |

`note` 和 `article` 当前行为完全一致；`article` 是预留给「长图文」的语义标签。

## 默认工作流

1. **写 Markdown**：参考 `docs/mp/examples/note-example.md` 与 `docs/mp/examples/video-example.md`。
2. **先 dry-run**：`mp publish article.md --dry-run`，看每个平台 ✅/❌、确认卡片图渲染正确（产物路径打印在终端，通常在 `~/.cache/mp/dry-run/<时间戳>/`）。
3. **登录所需平台**：dry-run 通过后，对每个目标平台跑一次 `mp <platform> login --account <name>`（视频号见上表）。
4. **真实发布**：`mp publish article.md`（移除 `--dry-run`）。
5. **看终端汇总**：每个平台一行 ✅/❌；任一失败则退出码 1。

## 行为细节

- **图文卡片渲染**：note/article 类型且 `media` 为空时，orchestrator 在编排阶段统一渲染一组卡片图，所有目标平台共用。卡片样式：1080×1440 竖屏，封面带标题，正文按段落切片（默认 200 字/张），含 N/total 索引。
- **平台不支持 type**：`type=article` 发到不支持 article 的平台 → 该平台返回 ❌，message 提示「不支持 type=article，仅支持 ...」，其他平台不受影响。
- **cookie 不存在**：返回 ❌ 并提示登录命令；其他平台不受影响。
- **adapter 抛异常**：捕获并写到该平台 message，不中断整体流程。

## 故障排除

| 现象 | 原因 | 处理 |
|---|---|---|
| `没有目标平台` | frontmatter `publish_to` 空且未用 `--only` | 加 frontmatter 或加 `--only platform1,platform2` |
| `找不到 cookie：...` | 该平台未登录 | 跑对应平台的 login 命令 |
| `<platform> 不支持 type=...` | 该平台 SUPPORTED_TYPES 不含该类型 | 改 type，或从 publish_to 移除该平台 |
| `暂未实现适配器：<platform>` | 平台名拼错，或还没接入 | 检查表格里的「frontmatter publish_to」名 |
| 卡片图显示乱码 / 错字 | Markdown 含特殊符号未被 strip 掉 | 简化原文格式；或自己提供 `media: [png]` |
| 视频发布卡在「上传中」 | 平台后端慢/网络问题 | 等待，或终端 Ctrl-C 后重试 |

## 与单平台 skill 的关系

- 本 skill 处理「一份内容多平台」编排。
- 各平台的登录 / 单条命令 / DOM 兼容 → 走单平台 skill（`xiaohongshu-upload` / `douyin-upload` / `kuaishou-upload` / `bilibili-upload`）。
- 单条发布需要 `mp publish` 没暴露的字段（如抖音的小黄车 productLink）时，绕过 publish，直接用 `mp douyin upload-video ...`。

## 示例 prompt 应对

> "把这篇 Markdown 同时发到小红书和抖音的草稿"

→ 用本 skill。检查 frontmatter 是否齐全，先 `--dry-run` 验证，再去掉 `--dry-run` 真实发。

> "我没图片，只有文字内容，能发小红书吗"

→ 把内容写成 frontmatter type=note 的 .md（不填 media），`mp publish` 会自动渲染卡片。

> "公众号文章怎么转到小红书"

→ 把公众号正文拷成 Markdown 加 frontmatter，跑 `mp publish article.md --only xiaohongshu`。
