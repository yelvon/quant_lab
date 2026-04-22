#!/usr/bin/env bash
# 一键完成：虚拟环境、后端 pip、前端 npm；可选执行 Alembic（默认不跑，避免与 create_all 已有表冲突）
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
# 默认不执行 alembic：应用首次连库会用 SQLAlchemy create_all 建表，与「空库跑迁移」二选一即可。
# 需要显式用 Alembic 管版本时再加：bash scripts/setup.sh --migrate
RUN_MIGRATE=0
for arg in "$@"; do
  case "$arg" in
    --migrate) RUN_MIGRATE=1 ;;
    --no-migrate) RUN_MIGRATE=0 ;; # 显式跳过（与默认相同，保留兼容）
  esac
done

if ! command -v "$PYTHON" &>/dev/null; then
  echo "[setup] 未找到 ${PYTHON}，请先安装 Python 3.9+" >&2
  exit 1
fi

if [[ ! -d .venv ]]; then
  echo "[setup] 创建虚拟环境 .venv ..."
  "$PYTHON" -m venv .venv
fi

# macOS/Linux: .venv/bin/python ；Windows Git Bash: .venv/Scripts/python.exe
PY=""
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PY="$ROOT/.venv/bin/python"
elif [[ -x "$ROOT/.venv/Scripts/python.exe" ]]; then
  PY="$ROOT/.venv/Scripts/python.exe"
else
  echo "[setup] 虚拟环境里找不到 python，请删除 .venv 后重试" >&2
  exit 1
fi

echo "[setup] 安装 / 更新后端依赖（可编辑安装 quant_lab）..."
"$PY" -m pip install -U pip
"$PY" -m pip install -e ".[dev]"

if command -v npm &>/dev/null; then
  echo "[setup] npm install（仓库根，concurrently）..."
  npm install
  echo "[setup] npm install（web/）..."
  (cd web && npm install)
else
  echo "[setup] 未找到 npm，已跳过前端依赖。安装 Node 18+ 后执行: npm install && (cd web && npm install)" >&2
fi

if [[ "$RUN_MIGRATE" -eq 1 ]]; then
  echo "[setup] 数据库迁移 alembic upgrade head ..."
  "$PY" -m alembic upgrade head
else
  echo "[setup] 已跳过 alembic（默认）。表结构由服务启动时的 create_all 维护；若需 Alembic 管理版本请使用: bash scripts/setup.sh --migrate（请先启动 PostgreSQL 或设置 QLAB_DATABASE_URL）"
fi

echo "[setup] 完成。启动开发服务请执行: bash scripts/dev.sh"
