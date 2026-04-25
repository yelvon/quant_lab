# 快速开始

下文「仓库根」指包含 `pyproject.toml`、`quant_lab/`（Python 包）、`web/`（前端）、`scripts/` 的那一层目录。

## 环境要求

| 组件 | 说明 |
|------|------|
| Python | 3.9+（推荐 3.11） |
| Node.js | 18+（仅前端需要；只跑 API/CLI 可不装） |
| 网络 | **同步行情**时需访问公网；**仅回测**且本地库已覆盖区间时可离线 |
| 数据库 | 默认 PostgreSQL（见 [配置与数据库](./environment.md)）；本地轻量可用 SQLite |

若执行 `source .venv/bin/activate` 报错找不到文件：尚未创建虚拟环境，先运行 **`bash scripts/setup.sh`**，或手动 `python3 -m venv .venv`。

## 一键安装与启动（推荐）

在**仓库根**依次执行：

```bash
cd /path/to/quant_lab

bash scripts/setup.sh    # .venv、pip、npm（默认不跑 Alembic）
bash scripts/dev.sh      # API :8000 + 前端 :5173
```

一行写法：

```bash
cd /path/to/quant_lab && bash scripts/setup.sh && bash scripts/dev.sh
```

说明：

- `setup.sh` 可重复执行（幂等）。
- 默认**不**跑 `alembic`；首次连库会用 SQLAlchemy `create_all` 建表。需要 Alembic 时：`bash scripts/setup.sh --migrate`（须数据库已就绪）。
- 未装 Node 时脚本会跳过 npm；装好 Node 后可再跑一次 `setup.sh`，或手动 `npm install` 与 `(cd web && npm install)`。
- Windows 建议用 **Git Bash** 跑上述脚本，或在仓库根用 **PowerShell** 执行 `.\scripts\setup.ps1` 与 `.\scripts\dev.ps1`（与 bash 版步骤等价；若提示执行策略，可先 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`）。

## 仅依赖已装好：启动开发服务

```bash
bash scripts/dev.sh
```

仓库根已激活 venv 时也可 **`npm run dev`**（内部 `exec bash scripts/dev.sh`，便于 Ctrl+C 结束 uvicorn 与 Vite 子进程）。若使用仓库根的 `npm run dev:concurrent`，需先 `npm install`。

## 优雅退出

在运行 `bash scripts/dev.sh` / `npm run dev` 的**同一终端**按 **Ctrl+C**。分两个终端启动时，两端各按一次。

仍占用端口时：`lsof -i :8000 -i :5173` 查 PID 后 `kill`；必要时 `kill -9`。详见 [常见问题](./troubleshooting.md)。

## 手动安装（等价于 setup.sh）

```bash
cd /path/to/quant_lab

python3 -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\activate

pip install -U pip
pip install -e ".[dev]"
```

验证：`python -c "import quant_lab"` 无报错（须在**仓库根**执行）。

数据库迁移（可选）：配置好 `QLAB_DATABASE_URL` 后执行 `alembic upgrade head`。详见 [配置与数据库](./environment.md)。

## 分两个终端启动（可选）

**终端 A — 后端**

```bash
cd /path/to/quant_lab
source .venv/bin/activate

python -m uvicorn quant_lab.interfaces.api:app --reload --host 127.0.0.1 --port 8000
```

- 交互文档：<http://127.0.0.1:8000/docs>
- 健康检查：`curl http://127.0.0.1:8000/health`

**终端 B — 前端**

```bash
cd quant_lab/web
npm install
npm run dev
```

开发环境下 `VITE_API_BASE` 为空时，请求经 Vite 代理到 `http://127.0.0.1:8000`，**须先起后端再起前端**。已开启 CORS（`localhost:5173` / `127.0.0.1:5173`）。

## 验证

1. 浏览器打开 <http://localhost:5173>。  
2. **行情同步**：在「同步」页对目标代码与区间拉取日线（需联网）。  
3. **回测**：在「策略回测」页提交；回测**只读本地库**，须先同步同代码、同区间数据，否则会 422。  
4. 或 CLI：`python -m quant_lab.interfaces.cli run --symbol 600000.SH --start 2024-01-01 --end 2025-01-01`（同样依赖本地库有 K 线）。
