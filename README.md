# Quant Lab

A 股日线回测与行情同步（MVP）：**多数据源拉数**（Tushare / AkShare / Baostock / adata 等，可配置链式回退）→ 落库 → **回测只读本地 K 线**；含事件驱动引擎、策略插件（内置双均线）、风控与绩效、FastAPI + 可选 Web 前端（`web/`）。

**详细说明见 [docs/](./docs/README.md)。**

---

## 快速开始

要求：Python 3.9+；前端需 Node 18+。在**仓库根**（含 `pyproject.toml`、`web/`）执行：

```bash
bash scripts/setup.sh
bash scripts/dev.sh
```

- 后端：<http://127.0.0.1:8000>（API 文档：/docs）  
- 前端：<http://localhost:5173>  

首次使用请复制 **`.env.example` → `.env`**，配置数据库等。仅跑 API 时可不装 Node，用 `python -m uvicorn quant_lab.interfaces.api:app --reload --host 127.0.0.1 --port 8000`。

更多：分步安装、分终端启动、验证、故障排除 → **[docs/getting-started.md](./docs/getting-started.md)**、**[docs/troubleshooting.md](./docs/troubleshooting.md)**。

---

## 配置速览

| 变量 | 作用 |
|------|------|
| `QLAB_DATABASE_URL` | 数据库；可用 PostgreSQL 或 `sqlite+pysqlite:///./quant_lab.db` |
| `QLAB_TUSHARE_TOKEN` | Tushare Pro（可选；不配则链中跳过 tushare） |
| `QLAB_BAR_SOURCE_CHAIN` | 日线源顺序，如 `tushare,akshare,baostock,adata` |

完整列表与代理说明 → **[docs/environment.md](./docs/environment.md)**。

---

## 同步与回测

- 在 Web「同步」页或 `POST /api/v1/sync/bars` 等接口**先拉齐日线**；**回测不实时打行情接口**，只读本地表。  
- 接口摘要 → **[docs/sync-and-backtest.md](./docs/sync-and-backtest.md)**。

---

## 测试

```bash
pytest -q
```

---

## 目录

| 路径 | 说明 |
|------|------|
| `quant_lab/` | Python 包（引擎、策略、API、同步服务） |
| `web/` | Vite + React 前端 |
| `docs/` | 详细文档 |
| `scripts/setup.sh` / `dev.sh` | 安装与联调启动 |
