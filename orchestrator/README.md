# orchestrator/

**职责**：编排整个发布流程。

```
读 .md → loader 解析成 Article
       → 对 article.publish_to 里的每个平台：
           - 找对应 adapter
           - adapter.adapt(article) → payload
           - 调上游 uploader 真正发布
       → 汇总结果
```

## 待实现

- `publish.py`
  - `async def publish(article: Article, only: list[str] | None = None, dry_run: bool = False) -> list[PublishResult]`
- `result.py`
  - `@dataclass PublishResult` — 每个平台的发布结果

## dry-run 模式

- 跑完所有适配（生成卡片图、文本截断等）
- **不**真正调发布 uploader
- 输出每个平台的 payload 预览（终端打印）
- 适配生成的文件（卡片图）保存到 `~/.cache/mp/dry-run/<timestamp>/`
