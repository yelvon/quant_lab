# Quant Lab

Python 回测系统（MVP）：

- 第一阶段支持 A 股日线（数据源固定为 `adata`）
- 事件驱动回测引擎
- 策略插件机制（内置双均线策略）
- 风控链与绩效分析
- SQLAlchemy 持久化 + CLI/FastAPI 接口
- **Web 前端**（`web/`）：回测可视化 + 按交易日行情同步（不完整记录、重试、清除失败）
- 为币圈数据接入预留 `MarketDataProvider` 扩展接口

---

## 本地运行（推荐流程）

下面假设你已克隆仓库，**始终在「本目录」操作**：即包含 `setup.py`、`pyproject.toml`、子目录 `quant_lab/`（Python 包）和 `web/`（前端）的**仓库根目录**。下文记为 `quant_lab/`。

> **若执行 `source .venv/bin/activate` 报错 `no such file or directory`**：说明**还没有创建**虚拟环境。必须先执行下面的 **`python3 -m venv .venv`**（只需做一次），成功后再 `source .venv/bin/activate`。可用 `ls .venv/bin/activate` 确认文件存在。

### 环境要求

| 组件 | 要求 |
|------|------|
| Python | 3.9+（推荐 3.11） |
| Node.js | 18+（用于前端，仅跑 API/CLI 时可不装） |
| 网络 | 回测/同步会请求 `adata` 行情，需能访问公网；若走代理，请在本机配置系统代理或 `adata` 支持的代理方式 |

### 第一步：创建虚拟环境并安装后端（首次必做）

下面四条依次执行，**不要跳过第一行**（不执行则永远没有 `.venv`）：

```bash
cd /path/to/quant_lab

python3 -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\activate

pip install -U pip
pip install -e ".[dev]"
```

检查虚拟环境是否创建成功：

```bash
ls .venv/bin/activate
```

应能列出该文件；然后再执行 `source .venv/bin/activate`。

安装成功后，**必须在已激活 venv 的 shell 里**执行后续 `python`、`uvicorn`、`pytest`。**不要**在仅包含内层 `quant_lab/quant_lab/` 的路径下用 `python -c "import quant_lab"` 测试导入，以免与目录名冲突；应在**仓库根** `quant_lab/` 下用 `python -c "import quant_lab"` 或 `python -m pytest`。

**不想用 venv 时**：可在本机全局安装依赖后，用当前 Python 直接启动（需自行保证 `quant_lab` 包可被导入）：

```bash
cd /path/to/quant_lab
pip3 install -e ".[dev]"
python3 -m uvicorn quant_lab.interfaces.api:app --reload --host 127.0.0.1 --port 8000
```

### 第二步（可选）：数据库迁移

默认使用 SQLite：`quant_lab.db` 会生成在**当前工作目录**（一般在仓库根 `quant_lab/` 下）。若需补全表结构（如 `report_json` 列）：

```bash
# 仍在仓库根 quant_lab/，且已激活 venv
alembic upgrade head
```

使用 PostgreSQL 时，设置环境变量 `QLAB_DATABASE_URL`（见 `quant_lab/config.py`），再执行 `alembic upgrade head`。

### 第三步：启动后端 API（终端 A）

**每次新开终端**都要先进入仓库根并激活 venv（若上一步已创建）：

```bash
cd /path/to/quant_lab
source .venv/bin/activate

uvicorn quant_lab.interfaces.api:app --reload --host 127.0.0.1 --port 8000
```

或使用模块方式（避免 PATH 里找不到 `uvicorn`）：

```bash
python -m uvicorn quant_lab.interfaces.api:app --reload --host 127.0.0.1 --port 8000
```

看到 `Uvicorn running on http://127.0.0.1:8000` 即成功。

- 交互文档：<http://127.0.0.1:8000/docs>
- 健康检查：`curl http://127.0.0.1:8000/health` 应返回 `{"status":"ok"}`

已开启 CORS，允许 `http://localhost:5173`、`http://127.0.0.1:5173` 访问 API。

### 第四步：启动前端（终端 B）

**新开一个终端**（后端保持运行）：

```bash
cd quant_lab/web
npm install
npm run dev
```

默认前端地址：<http://localhost:5173>。开发环境下 `VITE_API_BASE` 为空，请求通过 Vite **代理**转发到 `http://127.0.0.1:8000`（`/api`、`/health`），因此**必须先起后端再起前端**，否则页面请求会失败。

### 第五步：验证

1. 浏览器打开 <http://localhost:5173>，在「策略回测」页提交一次回测（需网络以拉取 `adata` 数据）。
2. 或仅用命令行回测：

```bash
cd quant_lab
source .venv/bin/activate

python -m quant_lab.interfaces.cli run \
  --symbol 600000.SH \
  --start 2020-01-01 \
  --end 2024-01-01
```

---

## 环境变量（可选）

| 变量 | 含义 | 默认 |
|------|------|------|
| `QLAB_DATABASE_URL` | SQLAlchemy 连接串 | `sqlite+pysqlite:///./quant_lab.db` |

其它默认项见 `quant_lab/config.py`（初始资金、默认手续费、滑点、缓存目录等）。

---

## 主要 HTTP 接口

- `GET /health` — 健康检查
- `POST /api/v1/backtests` — 运行回测（手续费率、滑点、仓位上限、双均线周期、可选止损/止盈等）
- `GET /api/v1/backtests/{run_id}` — 回测详情（净值、回撤、月度收益、扩展绩效、成交明细）
- `POST /api/v1/sync/bars` — 按交易日同步日线
- `GET /api/v1/sync/bars/status` — 区间内每日同步状态
- `POST /api/v1/sync/bars/retry` — 重试未完整日
- `POST /api/v1/sync/bars/clear-failed` — 清除失败/不完整日数据与状态

回测扩展指标（P0）：胜率与胜/负笔数、盈亏比、平均持仓天数；图表含资金曲线、回撤、月度收益。

---

## 运行测试

在仓库根 `quant_lab/`、已激活 venv：

```bash
pytest -q
```

---

## 前端生产构建（可选）

```bash
cd quant_lab/web
npm run build
```

产物在 `web/dist`。部署时需将 `VITE_API_BASE` 设为后端公网地址（例如 `https://api.example.com`），或由反向代理同域转发到后端。

---

## 常见问题

1. **`source: no such file or directory: .venv/bin/activate`**  
   尚未创建虚拟环境。在仓库根执行：`python3 -m venv .venv`，再 `source .venv/bin/activate`。不要把「创建 venv」和「激活 venv」两步只做了后一步。

2. **`ModuleNotFoundError: quant_lab`**  
   未安装或 venv 未激活：在仓库根执行 `pip install -e ".[dev]"`，并 `source .venv/bin/activate`。

3. **导入 `quant_lab` 异常**  
   请确认当前目录是**仓库根**（含 `setup.py`），不要站在错误的 `quant_lab` 子路径里混淆包名与目录名。

4. **前端能打开但接口报错**  
   先确认后端已启动且 `curl http://127.0.0.1:8000/health` 正常；防火墙勿拦截 8000 端口。

5. **回测/同步超时或失败**  
   多为网络或 `adata` 源限制；可尝试代理或更换时段重试。

6. **SQLite 表结构过旧**  
   执行 `alembic upgrade head`；或备份后删除 `quant_lab.db` 让程序重新 `create_all`（会丢失本地回测记录）。
