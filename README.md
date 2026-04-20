# Quant Lab

Python 回测系统（MVP）：

- 第一阶段支持 A 股日线：**同步**时从 `adata` 拉取并写入本地库；**回测**只读本地库已同步的 K 线，不直接请求 `adata`
- 事件驱动回测引擎
- 策略插件机制（内置双均线策略）
- 风控链与绩效分析
- SQLAlchemy 持久化 + CLI/FastAPI 接口
- **Web 前端**（`web/`）：回测可视化 + 按交易日行情同步（不完整记录、重试、清除失败）
- 为币圈数据接入预留 `MarketDataProvider` 扩展接口

---

## 本地运行（推荐流程）

下面假设你已克隆仓库，**始终在「本目录」操作**：即包含 `setup.py`、`pyproject.toml`、子目录 `quant_lab/`（Python 包）和 `web/`（前端）的**仓库根目录**。下文记为 `quant_lab/`。

> **若执行 `source .venv/bin/activate` 报错 `no such file or directory`**：说明还没有虚拟环境。可直接运行 **`bash scripts/setup.sh`**，或手动执行 **`python3 -m venv .venv`** 后再激活。

### 环境要求

| 组件 | 要求 |
|------|------|
| Python | 3.9+（推荐 3.11） |
| Node.js | 18+（用于前端，仅跑 API/CLI 时可不装） |
| 网络 | **同步**行情时需能访问公网以请求 `adata`；若本地库已覆盖回测区间，纯回测可不联网 |

### 一键安装与启动（推荐）

在**仓库根** `quant_lab/`（含 `setup.py`、`web/` 的那一层）依次执行两条即可：**先装依赖，再起服务**。

```bash
cd /path/to/quant_lab

bash scripts/setup.sh    # 创建 .venv、pip、npm（默认不跑 Alembic，见下）
bash scripts/dev.sh      # 同时启动 API :8000 与前端 :5173
```

也可写成**一行**（先装依赖，再起服务；后半段会持续占用终端）：

```bash
cd /path/to/quant_lab && bash scripts/setup.sh && bash scripts/dev.sh
```

- `setup.sh` 可重复执行（幂等），用于新机器或依赖变更后同步环境。
- **数据库**：默认**不**执行 `alembic`；首次连库时应用会用 SQLAlchemy `create_all` 建表。若要用 Alembic 管理版本：`bash scripts/setup.sh --migrate`。
- 未装 Node 时，`setup.sh` 会跳过 npm，仅装好 Python；装好 Node 后再跑一次 `setup.sh` 或手动 `npm install` 与 `(cd web && npm install)`。
- Windows 请用 **Git Bash** 运行上述脚本；纯 CMD/PowerShell 需按下文「分步说明」操作。

### 启动开发服务（依赖已装好时）

```bash
bash scripts/dev.sh
```

等价：在仓库根已激活 venv 时也可 **`npm run dev`**（内部为 **`exec bash scripts/dev.sh`**，让前台进程是 bash，Ctrl+C 能可靠收到；脚本会递归结束 **uvicorn --reload** 与 **npm/vite** 整棵子进程树）。若仍想用旧版 `concurrently`，可执行 `npm run dev:concurrent`（需先在仓库根 `npm install`）。

### 优雅退出开发服务

- **推荐**：在运行 `bash scripts/dev.sh` / `npm run dev` 的**同一个终端**里按一次 **Ctrl+C**（发送 SIGINT）。脚本会结束 **API（8000）** 与 **Vite（5173）** 及其子进程，属于正常关闭。
- **分两个终端启动时**：在后端终端、前端终端里各按一次 Ctrl+C。
- **仍卡死或残留进程**：再按一次 Ctrl+C；或在新终端执行  
  `lsof -i :8000 -i :5173` 查看 PID 后 `kill <pid>`，必要时 `kill -9 <pid>`。使用 `npm run dev:concurrent` 时若 Ctrl+C 不灵，也可按上法按端口清理。

### 分步说明（可选，等价于 setup.sh + dev.sh）

<details>
<summary>点击展开：手动创建 venv、安装、迁移、分终端启动</summary>

**创建虚拟环境并安装后端**

```bash
cd /path/to/quant_lab

python3 -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\activate

pip install -U pip
pip install -e ".[dev]"
```

检查：`ls .venv/bin/activate`（Windows 为 `Scripts` 目录）。安装成功后，在**仓库根**执行 `python -c "import quant_lab"` 应无报错。

**不想用 venv 时**：`pip3 install -e ".[dev]"` 后用同一解释器运行 `uvicorn` / `python -m uvicorn`。

**数据库迁移（可选）**

默认 SQLite：`quant_lab.db` 在仓库根。补全表结构：

```bash
alembic upgrade head
```

使用 PostgreSQL 时先设置 `QLAB_DATABASE_URL`，再 `alembic upgrade head`。

</details>

### 分两个终端分别启动（可选）

若不想用 `npm run dev` / `scripts/dev.sh`，可仍用两个终端：

**终端 A — 后端**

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

**终端 B — 前端**

```bash
cd quant_lab/web
npm install
npm run dev
```

默认前端地址：<http://localhost:5173>。开发环境下 `VITE_API_BASE` 为空，请求通过 Vite **代理**转发到 `http://127.0.0.1:8000`（`/api`、`/health`），因此**分终端启动时须先起后端再起前端**，否则页面请求会失败。

### 验证

1. 浏览器打开 <http://localhost:5173>，在「策略回测」页提交一次回测（需网络以拉取 `adata` 数据）。
2. 或仅用命令行回测：

```bash
cd quant_lab
source .venv/bin/activate

python -m quant_lab.interfaces.cli run \
  --symbol 600000.SH \
  --start 2024-01-01 \
  --end 2025-01-01
```

---

## 环境变量（可选）

| 变量 | 含义 | 默认 |
|------|------|------|
| `QLAB_DATABASE_URL` | SQLAlchemy 连接串 | `sqlite+pysqlite:///./quant_lab.db` |
| `QLAB_SKIP_EASTMONEY_NO_PROXY` | 设为 `1`/`true` 时，**不**自动合并东方财富域名的 `NO_PROXY`（自行控制代理时可用） | 未设置（会合并） |

启动 **API** 或 **CLI** 时，若未设置 `QLAB_SKIP_EASTMONEY_NO_PROXY`，会合并 `NO_PROXY` / `no_proxy`，将 `eastmoney.com`、`.eastmoney.com` 及常见行情子域（如 `push2*.eastmoney.com`）加入列表，使 `requests` 对这些主机**直连**，避免系统 HTTP(S) 代理误伤 `adata` 东方财富请求；并调用 `adata.proxy(is_proxy=False)` 关闭 adata 内置代理。这与 Clash 等工具里对 `*.eastmoney.com` 配 **DIRECT**（直连规则）是同一目的。

其它默认项见 `quant_lab/config.py`（初始资金、默认手续费、滑点、缓存目录等）。

---

## 主要 HTTP 接口

- `GET /health` — 健康检查
- `POST /api/v1/backtests` — 运行回测（**仅使用本地库已同步的日线**；区间内需与「同步」页同代码、同区间先拉齐，否则返回 422）
- `GET /api/v1/backtests/{run_id}` — 回测详情（净值、回撤、月度收益、扩展绩效、成交明细）
- `POST /api/v1/sync/bars` — 按交易日同步日线（一次性返回汇总）
- `POST /api/v1/sync/bars/stream` — 同上，**NDJSON 流**（`start` → 多条 `progress` → `done`），终端与前端可展示进度
- `POST /api/v1/sync/bars/retry/stream` — 与「重试」相同逻辑，流式进度
- `GET /api/v1/sync/bars/status` — 区间内每日同步状态
- `GET /api/v1/sync/inventory` — **已落库汇总**：按 `symbol`+`timeframe` 聚合，返回代码、简称、库内起止日、区间内交易日总数、已成功同步天数
- `POST /api/v1/sync/bars/retry` — 重试未完整日
- `POST /api/v1/sync/bars/clear-failed` — 清除失败/不完整日数据与状态

**adata 与股票代码**：与 [adata README](https://github.com/1nchaos/adata) 一致，`stock.market.get_market` 的 `stock_code` 为 **6 位数字**（示例 `000001`）。带交易所后缀的写法（如 `600000.SH`）在底层会拼成非法 `secid`，易导致空表；本项目会 **自动规范为 6 位** 再调用，并在终端以 **`adata_provider`** 日志打印请求参数、返回 `shape/columns` 及异常栈，便于排查。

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
   尚未创建虚拟环境。在仓库根执行 **`bash scripts/setup.sh`**，或手动：`python3 -m venv .venv` 后再 `source .venv/bin/activate`。

2. **`ModuleNotFoundError: quant_lab`**  
   未安装依赖：在仓库根执行 **`bash scripts/setup.sh`**，或手动 `pip install -e ".[dev]"`（需已激活 venv）。

3. **导入 `quant_lab` 异常**  
   请确认当前目录是**仓库根**（含 `setup.py`），不要站在错误的 `quant_lab` 子路径里混淆包名与目录名。

4. **前端能打开但接口报错**  
   先确认后端已启动且 `curl http://127.0.0.1:8000/health` 正常；防火墙勿拦截 8000 端口。

5. **回测/同步超时或失败**  
   多为网络或 `adata` 源限制；若终端出现 `ProxyError`、指向 `eastmoney.com` 的报错，多为本机代理/VPN 干扰——项目已默认把东方财富域名并入 `NO_PROXY`（见上文环境变量）；你也可在代理客户端里将 `*.eastmoney.com` 设为直连。仍失败时可更换时段或检查防火墙。

6. **SQLite 表结构过旧；或 `alembic upgrade` 报 `table ... already exists`**  
   应用启动会用 `create_all` 建表，与「空库跑 Alembic」可能重叠。`setup.sh` 默认不跑 Alembic；需要时用 `bash scripts/setup.sh --migrate`（迁移已尽量幂等）。也可在激活 venv 后手动 `alembic upgrade head`。仍异常时可备份后删除 `quant_lab.db` 再启动（会丢失本地回测记录）。

7. **Ctrl+C 停不掉 / 端口仍被占用**  
   优先用 **`bash scripts/dev.sh` 或 `npm run dev`**（不用 `dev:concurrent`）以减少该问题。仍残留时按端口结束进程（见上文「优雅退出」），或 `pkill -f "uvicorn.*quant_lab"`、`pkill -f vite`（注意会结束本机其他同名进程）。
