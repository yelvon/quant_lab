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

## Alembic

- `alembic.ini` 与 **`alembic/env.py`** 优先读取环境变量 **`QLAB_DATABASE_URL`**，并尝试加载仓库根 `.env`。  
- 空库可先依赖应用 **`create_all`**；需要版本化管理时再 `alembic upgrade head`。  
- `create_all` 与迁移并存时可能出现「表已存在」类提示，`setup.sh --migrate` 使用的迁移脚本已尽量幂等。

## 代理与东方财富

若未设置 `QLAB_SKIP_EASTMONEY_NO_PROXY`，启动 API/CLI 时会合并 `NO_PROXY`/`no_proxy`，将 `eastmoney.com`、`.eastmoney.com` 及常见行情子域加入列表，并对 `adata` 调用 `proxy(is_proxy=False)`，减轻系统全局代理对东财请求的干扰。与 Clash 等工具里对 `*.eastmoney.com` 配 **DIRECT** 目的一致。
