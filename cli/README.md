# cli/

**职责**：注册 `mp publish` 等高层命令。

## 待实现

- `publish_cmd.py` — `mp publish <article.md>` 子命令
- `__init__.py` 里注册到上游 `mp_cli.py`（fork 后改 mp_cli.py 添加一段 register 逻辑）

## CLI 设计

```bash
mp publish article.md                                # 按 frontmatter.publish_to 发到所有平台
mp publish article.md --only xiaohongshu             # 单平台
mp publish article.md --dry-run                      # 不实际发，只生成 payload
mp publish article.md --account my_other             # 覆盖 account
mp publish article.md --schedule "2026-05-15 14:00"  # 覆盖 schedule
```

## 与上游的关系

上游的 `mp_cli.py` 是 argparse 主入口。我们的 `publish_cmd.py` 提供一个 `register(subparsers)` 函数，
fork 之后改一行 `mp_cli.py`：

```python
from extensions.cli import publish_cmd
publish_cmd.register(subparsers)
```

这样既不破坏上游既有命令，也不需要每次同步上游都重新插入代码。
