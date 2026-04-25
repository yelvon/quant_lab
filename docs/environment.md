# 配置与数据库

## `.env` 文件

- 仓库根提供 **`.env.example`**，复制为 **`.env`** 后按需修改。  
- **`web/.env.example`** 对应前端 `VITE_*`（如生产构建的 API 根地址）。  
- **勿将** `.env` / `.env.local` 提交到版本库。

启动 API / CLI 时，工作目录建议在**仓库根**，以便 pydantic 加载 `.env`。详见下文 SQLite 路径说明。

## 后端环境变量（`QLAB_*`）

| 变量 | 含义 | 默认（见 `quant_lab/config.py`） |
|------|------|----------------------------------|
| `QLAB_DATABASE_URL` | SQLAlchemy 连接串 | PostgreSQL（与 `docker-compose.yml` 一致） |
| `QLAB_TUSHARE_TOKEN` | [Tushare Pro](https://tushare.pro/) token；不配则链中 `tushare` 档跳过 | 未设置 |
| `QLAB_BAR_SOURCE_CHAIN` | 日线故障切换顺序，逗号分隔 | `tushare,akshare,baostock,adata` |
| `QLAB_BAR_SOURCE_LABEL` | 写入 `sync_bar_days.bar_source` 的标签 | `adata_chain` |
| `QLAB_BAR_ADJ_TYPE` | 写入 `sync_bar_days.adj_type` 的口径占位（见 [data-lineage.md](./data-lineage.md)） | `unknown` |
| `QLAB_DEFAULT_STAMP_DUTY_RATE_SELL` | 回测默认卖出印花税比例 | `0` |
| `QLAB_DEFAULT_MIN_COMMISSION` | 回测默认单笔佣金下限（元） | `0` |
| `QLAB_DEFAULT_T1_RULES` | 回测默认是否启用 A 股 T+1 | `true` |
| `QLAB_CORS_ORIGINS` | CORS 允许源，逗号分隔；`*` 表示任意源 | 未设时仅 5173 |
| `QLAB_API_KEY` | 若设置，则 `/api/*` 需请求头 `X-API-Key` | 未设置 |
| `QLAB_LOG_JSON` | `true` 时部分根日志为 JSON 行 | `false` |
| `QLAB_SERVE_STATIC` | `true` 且存在 `web/dist` 时由 API 挂载前端静态资源 | `false` |
| `QLAB_STATIC_WEB_DIST` | 静态资源目录（相对 cwd） | `web/dist` |
| `QLAB_SKIP_EASTMONEY_NO_PROXY` | `1`/`true` 时不自动合并东方财富域名到 `NO_PROXY` | 未设置（会合并） |

其它字段（初始资金默认值、手续费、滑点、缓存目录等）见 **`quant_lab/config.py`**。

## 数据库：PostgreSQL（默认）

- 默认连接串与 **`docker-compose.yml`** 对齐：`postgresql+psycopg://quant_lab:quant_lab@127.0.0.1:5432/quant_lab`。  
- **Docker**：仓库根执行 `docker compose up -d`，健康检查通过后再 `bash scripts/setup.sh` 并启动服务。  
- **自建**：创建用户/数据库或修改 `.env` 中的 `QLAB_DATABASE_URL`。

## 数据库：SQLite（轻量 / 无需 Docker）

将 `QLAB_DATABASE_URL` 设为：

```bash
QLAB_DATABASE_URL=sqlite+pysqlite:///./quant_lab.db
```

**路径 `./quant_lab.db` 相对进程的当前工作目录（cwd）**。在仓库根启动 API 时，库文件一般在**仓库根**；若从其它目录启动，文件会落在该目录。

## Alembic 与 `create_all`（长期策略建议）

- 应用启动时 **`SqlAlchemyResultRepository`** 会执行 **`Base.metadata.create_all`**，并在 SQLite/Postgres 上对 `sync_bar_days` 做**轻量列补齐**（与 Alembic `0003` 等效目的）。  
- **推荐二选一作为主路径**：  
  - **仅开发 / 单机 SQLite**：依赖 `create_all` + 内置 `_ensure_*` 即可。  
  - **生产 PostgreSQL**：以 **`alembic upgrade head`** 为唯一结构变更来源，部署流水线先迁移再启服务；避免在已迁移库上依赖 `create_all` 隐式改表。  
- `alembic.ini` 与 **`alembic/env.py`** 读取 **`QLAB_DATABASE_URL`**，并尝试加载仓库根 `.env`。

## 代理与东方财富

若未设置 `QLAB_SKIP_EASTMONEY_NO_PROXY`，启动 API/CLI 时会合并 `NO_PROXY`/`no_proxy`，将 `eastmoney.com`、`.eastmoney.com` 及常见行情子域加入列表，并对 `adata` 调用 `proxy(is_proxy=False)`，减轻系统全局代理对东财请求的干扰。与 Clash 等工具里对 `*.eastmoney.com` 配 **DIRECT** 目的一致。
