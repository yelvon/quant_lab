# Quant Lab 文档索引

更细的说明按主题拆分如下（建议按需阅读）。

| 文档 | 内容 |
|------|------|
| [快速开始](./getting-started.md) | 环境要求、一键安装、`dev.sh`、分终端启动、验证 |
| [配置与数据库](./environment.md) | `.env`、`QLAB_*`、PostgreSQL / SQLite、`docker-compose`、Alembic、代理 `NO_PROXY` |
| [行情同步与回测](./sync-and-backtest.md) | 多数据源链、同步流程、股票代码、回测前提、主要 HTTP 接口摘要 |
| [常见问题](./troubleshooting.md) | venv、依赖、代理、Alembic、端口与进程 |
| [行情口径与可追溯性](./data-lineage.md) | `bar_source` / `adj_type`、缺日、公司行为说明 |

默认配置项仍以源码 **`quant_lab/config.py`** 为准。
