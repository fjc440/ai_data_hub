#!/usr/bin/env bash
# 一键启动前后端开发环境 (Linux / WSL2)
# 用法: bash start-dev.sh [all|backend|frontend|stop]
#   all      同时启动前后端 (默认)
#   backend  仅启动后端 (前台)
#   frontend 仅启动前端 (前台)
#   stop     停止由本脚本占用的 8080 / 5173 端口进程
# Ctrl+C 退出 all 模式时会一并关闭后端。

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$REPO_ROOT/.venv"
LOG_DIR="$REPO_ROOT/.dev-logs"
BACKEND_PORT="${BACKEND_PORT:-8080}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

mkdir -p "$LOG_DIR"

green()  { echo -e "\033[32m$*\033[0m"; }
yellow() { echo -e "\033[33m$*\033[0m"; }
red()    { echo -e "\033[31m$*\033[0m"; }

# ── 释放端口（杀掉监听该端口的进程）────────────────
free_port() {
  local port="$1"
  local pids
  pids="$(ss -ltnp 2>/dev/null | awk -v p=":$port" '$4 ~ p {print $0}' \
            | grep -oP 'pid=\K[0-9]+' | sort -u || true)"
  if [ -n "$pids" ]; then
    yellow "▶ 端口 $port 被占用 (PID: $pids)，正在停止旧进程..."
    # shellcheck disable=SC2086
    kill $pids 2>/dev/null || true
    sleep 1
    # 仍未退出则强杀
    pids="$(ss -ltnp 2>/dev/null | awk -v p=":$port" '$4 ~ p {print $0}' \
              | grep -oP 'pid=\K[0-9]+' | sort -u || true)"
    if [ -n "$pids" ]; then
      # shellcheck disable=SC2086
      kill -9 $pids 2>/dev/null || true
    fi
  fi
}

# ── 依赖检查 ───────────────────────────────────────
check_deps() {
  if [ ! -x "$VENV/bin/python" ]; then
    red "错误: 未找到 Python 虚拟环境 $VENV"
    red "请先创建并安装后端依赖, 例如:"
    red "  uv venv $VENV && $VENV/bin/pip install -r backend/requirements.txt"
    exit 1
  fi
  if ! "$VENV/bin/python" -c "import uvicorn" 2>/dev/null; then
    red "错误: 虚拟环境内未安装 uvicorn, 请先安装后端依赖。"
    exit 1
  fi
  if [ ! -d "$REPO_ROOT/node_modules" ]; then
    yellow "▶ 未发现 node_modules, 正在安装前端依赖..."
    (cd "$REPO_ROOT" && npm install)
  fi
}

# ── 后端 ───────────────────────────────────────────
start_backend() {
  green "▶ 启动后端 (http://localhost:$BACKEND_PORT)..."
  export CORS_ALLOW_ORIGIN="http://localhost:$FRONTEND_PORT;http://localhost:$BACKEND_PORT"
  export FORWARDED_ALLOW_IPS="${FORWARDED_ALLOW_IPS:-*}"
  cd "$REPO_ROOT/backend"
  exec "$VENV/bin/python" -m uvicorn open_webui.main:app \
    --port "$BACKEND_PORT" --host 0.0.0.0 \
    --forwarded-allow-ips "$FORWARDED_ALLOW_IPS" --reload
}

# ── 前端 ───────────────────────────────────────────
start_frontend() {
  green "▶ 启动前端 (http://localhost:$FRONTEND_PORT)..."
  cd "$REPO_ROOT"
  exec npm run dev
}

# ── 同时启动 ───────────────────────────────────────
start_all() {
  free_port "$BACKEND_PORT"
  free_port "$FRONTEND_PORT"

  green "▶ 同时启动前后端 (Ctrl+C 退出全部)"

  # 后端放后台, 日志写文件
  (
    export CORS_ALLOW_ORIGIN="http://localhost:$FRONTEND_PORT;http://localhost:$BACKEND_PORT"
    export FORWARDED_ALLOW_IPS="${FORWARDED_ALLOW_IPS:-*}"
    cd "$REPO_ROOT/backend"
    "$VENV/bin/python" -m uvicorn open_webui.main:app \
      --port "$BACKEND_PORT" --host 0.0.0.0 \
      --forwarded-allow-ips "$FORWARDED_ALLOW_IPS" --reload
  ) > "$LOG_DIR/backend.log" 2>&1 &
  BACKEND_PID=$!
  green "  后端 PID=$BACKEND_PID, 日志: $LOG_DIR/backend.log"

  # 退出时清理后端
  trap 'echo; yellow "▶ 关闭后端 (PID=$BACKEND_PID)..."; kill "$BACKEND_PID" 2>/dev/null || true' EXIT INT TERM

  # 等后端就绪
  echo -n "  等待后端就绪"
  for _ in $(seq 1 30); do
    if curl -s --max-time 1 "http://localhost:$BACKEND_PORT/health" 2>/dev/null | grep -q "true"; then
      echo " ✓"
      break
    fi
    if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
      echo
      red "后端启动失败, 请查看日志: $LOG_DIR/backend.log"
      tail -n 20 "$LOG_DIR/backend.log" || true
      exit 1
    fi
    echo -n "."
    sleep 1
  done

  # 前端前台运行
  green "▶ 启动前端 (http://localhost:$FRONTEND_PORT)..."
  cd "$REPO_ROOT"
  npm run dev
}

# ── 入口 ───────────────────────────────────────────
case "${1:-all}" in
  stop)
    free_port "$BACKEND_PORT"
    free_port "$FRONTEND_PORT"
    green "▶ 已停止前后端端口进程。"
    ;;
  backend)  check_deps; start_backend ;;
  frontend) check_deps; start_frontend ;;
  all)      check_deps; start_all ;;
  *)
    echo "用法: bash start-dev.sh [all|backend|frontend|stop]"
    exit 1
    ;;
esac
