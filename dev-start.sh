#!/usr/bin/env bash
# macOS 本地开发启动脚本
# 用法: bash dev-start.sh [backend|frontend|all]
# 默认启动全部

set -e

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
VENV="$REPO_ROOT/.venv"
LOG_DIR="$REPO_ROOT/.dev-logs"
mkdir -p "$LOG_DIR"

# ── 颜色输出 ──────────────────────────────────────
green()  { echo -e "\033[32m$*\033[0m"; }
yellow() { echo -e "\033[33m$*\033[0m"; }
red()    { echo -e "\033[31m$*\033[0m"; }

# ── 检查依赖 ──────────────────────────────────────
check_deps() {
  # Python venv
  if [ ! -f "$VENV/bin/activate" ]; then
    yellow "▶ 创建 Python 虚拟环境..."
    python3 -m venv "$VENV"
  fi

  source "$VENV/bin/activate"

  # 检查后端依赖是否安装
  if ! python -c "import fastapi" 2>/dev/null; then
    yellow "▶ 安装后端依赖（首次较慢）..."
    pip install -r "$REPO_ROOT/backend/requirements-macos-local.txt" \
      -i https://pypi.tuna.tsinghua.edu.cn/simple \
      --extra-index-url https://pypi.org/simple
  fi

  # Node 版本检查
  NODE_VER=$(node --version 2>/dev/null | sed 's/v//' | cut -d. -f1)
  if [ -z "$NODE_VER" ] || [ "$NODE_VER" -lt 22 ]; then
    yellow "▶ 切换 Node 到 v22（需要 nvm）..."
    export NVM_DIR="$HOME/.nvm"
    # shellcheck source=/dev/null
    [ -s "$NVM_DIR/nvm.sh" ] && source "$NVM_DIR/nvm.sh"
    nvm use 22 || { red "错误: 请先运行 nvm install 22"; exit 1; }
  fi

  # 检查前端依赖
  if [ ! -d "$REPO_ROOT/node_modules" ]; then
    yellow "▶ 安装前端依赖..."
    cd "$REPO_ROOT"
    npm install
  fi

  # 检查 pyodide
  if [ ! -d "$REPO_ROOT/node_modules/pyodide" ]; then
    yellow "▶ 安装 pyodide..."
    cd "$REPO_ROOT"
    npm install pyodide
  fi
}

# ── 后端 ──────────────────────────────────────────
start_backend() {
  green "▶ 启动后端 (http://localhost:8080)..."
  source "$VENV/bin/activate"
  export CORS_ALLOW_ORIGIN="http://localhost:5173;http://localhost:8080"
  export PORT=8080
  export FORWARDED_ALLOW_IPS="*"

  # 加载 .env
  if [ -f "$REPO_ROOT/.env" ]; then
    set -o allexport
    # shellcheck source=/dev/null
    source "$REPO_ROOT/.env"
    set +o allexport
  fi

  cd "$REPO_ROOT/backend"
  uvicorn open_webui.main:app \
    --port "$PORT" \
    --host 0.0.0.0 \
    --forwarded-allow-ips "$FORWARDED_ALLOW_IPS" \
    --reload
}

# ── 前端 ──────────────────────────────────────────
start_frontend() {
  green "▶ 启动前端 (http://localhost:5173)..."
  # 确保 nvm 可用
  export NVM_DIR="$HOME/.nvm"
  # shellcheck source=/dev/null
  [ -s "$NVM_DIR/nvm.sh" ] && source "$NVM_DIR/nvm.sh"
  nvm use 22 2>/dev/null || true

  cd "$REPO_ROOT"
  npm run dev
}

# ── 同时启动两个进程 ───────────────────────────────
start_all() {
  green "▶ 同时启动后端和前端（Ctrl+C 退出全部）"

  # 后端放后台，日志写文件
  (
    source "$VENV/bin/activate"
    export CORS_ALLOW_ORIGIN="http://localhost:5173;http://localhost:8080"
    export PORT=8080
    export FORWARDED_ALLOW_IPS="*"
    if [ -f "$REPO_ROOT/.env" ]; then
      set -o allexport; source "$REPO_ROOT/.env"; set +o allexport
    fi
    cd "$REPO_ROOT/backend"
    uvicorn open_webui.main:app \
      --port "$PORT" --host 0.0.0.0 \
      --forwarded-allow-ips "$FORWARDED_ALLOW_IPS" \
      --reload
  ) > "$LOG_DIR/backend.log" 2>&1 &
  BACKEND_PID=$!
  green "  后端 PID=$BACKEND_PID，日志: $LOG_DIR/backend.log"

  # 等后端就绪
  echo -n "  等待后端就绪"
  for i in $(seq 1 20); do
    if curl -s --max-time 1 http://localhost:8080/health | grep -q "true"; then
      echo " ✓"
      break
    fi
    echo -n "."
    sleep 1
  done

  # 前端前台运行（方便看日志）
  export NVM_DIR="$HOME/.nvm"
  [ -s "$NVM_DIR/nvm.sh" ] && source "$NVM_DIR/nvm.sh"
  nvm use 22 2>/dev/null || true

  cd "$REPO_ROOT"
  npm run dev

  # 前端退出后清理后端
  kill "$BACKEND_PID" 2>/dev/null
}

# ── 入口 ──────────────────────────────────────────
check_deps

case "${1:-all}" in
  backend)  start_backend ;;
  frontend) start_frontend ;;
  all)      start_all ;;
  *)
    echo "用法: bash dev-start.sh [backend|frontend|all]"
    exit 1
    ;;
esac
