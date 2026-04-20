#!/usr/bin/env bash
# 同时启动 FastAPI + Vite。不用 concurrently，避免 Ctrl+C 无法结束子进程（尤其 uvicorn --reload、npm/vite 子树）。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ -d "$ROOT/.venv/bin" ]]; then
  export PATH="$ROOT/.venv/bin:$PATH"
elif [[ -d "$ROOT/.venv/Scripts" ]]; then
  export PATH="$ROOT/.venv/Scripts:$PATH"
fi

if ! python -c "import quant_lab" 2>/dev/null; then
  echo "未检测到 quant_lab 包。请先在本目录执行：" >&2
  echo "  bash scripts/setup.sh" >&2
  exit 1
fi

if [[ ! -d web/node_modules ]]; then
  echo "[dev] 安装前端依赖 web/ ..."
  (cd web && npm install)
fi

API_PID=""
WEB_PID=""
SHUTDOWN_DONE=0

# 自底向上结束子进程树（先子后父），避免孤儿 node/uvicorn 残留
_kill_tree_sig() {
  local sig=$1
  local pid=$2
  [[ -z "$pid" ]] && return 0
  [[ "$pid" -eq "$$" ]] && return 0
  local c
  for c in $(pgrep -P "$pid" 2>/dev/null || true); do
    _kill_tree_sig "$sig" "$c"
  done
  kill "-${sig}" "$pid" 2>/dev/null || true
}

shutdown_children() {
  [[ "${SHUTDOWN_DONE}" -eq 1 ]] && return 0
  SHUTDOWN_DONE=1

  if [[ -n "${API_PID}" ]]; then
    _kill_tree_sig TERM "${API_PID}"
  fi
  if [[ -n "${WEB_PID}" ]]; then
    _kill_tree_sig TERM "${WEB_PID}"
  fi
  sleep 0.4
  if [[ -n "${API_PID}" ]]; then
    _kill_tree_sig KILL "${API_PID}"
  fi
  if [[ -n "${WEB_PID}" ]]; then
    _kill_tree_sig KILL "${WEB_PID}"
  fi
  wait "${API_PID}" 2>/dev/null || true
  wait "${WEB_PID}" 2>/dev/null || true
}

cleanup_and_exit() {
  local s=${1:-130}
  shutdown_children
  exit "$s"
}

trap 'cleanup_and_exit 130' INT
trap 'cleanup_and_exit 143' TERM
trap 'shutdown_children' EXIT

echo "[dev] API http://127.0.0.1:8000  |  Web http://localhost:5173"
echo "[dev] 按 Ctrl+C 可结束前后端进程（若仍残留可: lsof -i :8000 -i :5173）"

python -m uvicorn quant_lab.interfaces.api:app --reload --host 127.0.0.1 --port 8000 &
API_PID=$!

(cd web && exec npm run dev) &
WEB_PID=$!

wait "${API_PID}" "${WEB_PID}" || true
