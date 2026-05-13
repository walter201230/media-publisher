# mp 项目文档

> **mp** = media-publisher：基于上游 social-auto-upload 扩展的多平台自动发文工具。
> 一篇 Markdown 文件，自动适配并发布到 X / 小红书 / 知乎 / 微博 / 视频号 / 抖音 / B 站 / 快手。

## 文档导航

| 文档 | 内容 |
|---|---|
| [social-auto-upload-analysis.md](./social-auto-upload-analysis.md) | 上游项目的技术清单（架构、模块、文件路径）|
| [social-auto-upload-design-philosophy.md](./social-auto-upload-design-philosophy.md) | 上游项目的设计哲学解读 |

## 代码位置

- 上游代码：`uploader/`, `utils/`, `mp_cli.py` 等 — **不修改**
- 我们的扩展：`extensions/` — **新代码全放这里**
  - 详见 `extensions/README.md`

## 当前阶段

- ✅ 安装好上游 social-auto-upload，跑通小红书 + 视频号登录
- 🔧 实施 Phase B1：mp publish 最小闭环（md → 小红书）
- 📅 Phase B2/C 待启动
