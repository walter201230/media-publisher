# adapters/xiaohongshu/

**职责**：把 Article 适配成小红书需要的 payload，调用 `uploader/xiaohongshu_uploader/main.py`。

## 待实现

- `adapter.py` — 主适配逻辑
  - `note` 类型：调 `image_card.py` 切片成卡片图片 → 调上游 `XiaoHongShuNote`
  - `video` 类型：直接传视频路径 → 调上游 `XiaoHongShuVideo`
- `image_card.py` — 把 Markdown 正文切片渲染成 PNG 卡片
  - 切分算法：按段落/字数（默认 200 字/张）
  - 渲染：用 playwright 加载 `templates/card.html`，截图保存

## 资源

- `templates/card.html` — 卡片 HTML 模板（1080×1440 竖屏规格）
- `templates/sample/` — 测试用预渲染图片（端到端 dry-run 时直接用）
