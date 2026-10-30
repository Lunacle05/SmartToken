#!/usr/bin/env bash
set -euo pipefail

BASE=/root/autodl-tmp/smarttoken
NODE="$BASE/runtime/node-v24.22.1-linux-x64/bin/node"
OLLAMA=/usr/local/bin/ollama
mkdir -p "$BASE/logs" "$BASE/run"

is_live() {
  local pidfile=$1 pid
  [[ -f "$pidfile" ]] || return 1
  read -r pid < "$pidfile"
  [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null
}

start_ollama() {
  if is_live "$BASE/run/ollama.pid"; then
    echo "Ollama 已运行，PID $(cat "$BASE/run/ollama.pid")"
    return
  fi
  if curl -fsS --max-time 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
    echo '11434 已有 Ollama 服务；请用 status.sh 检查模型目录。'
    return
  fi
  OLLAMA_MODELS="$BASE/llm/models/ollama" OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 \
    nohup "$OLLAMA" serve >> "$BASE/logs/ollama.log" 2>&1 < /dev/null &
  echo $! > "$BASE/run/ollama.pid"
  for _ in {1..30}; do
    if curl -fsS --max-time 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; then
      echo "Ollama 已启动，PID $(cat "$BASE/run/ollama.pid")"
      return
    fi
    sleep 1
  done
  tail -n 30 "$BASE/logs/ollama.log"
  echo 'Ollama 启动失败' >&2
  exit 1
}

start_frontend() {
  if is_live "$BASE/run/frontend.pid"; then
    echo "Node 前端已运行，PID $(cat "$BASE/run/frontend.pid")"
    return
  fi
  if ! curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null; then
    echo '先运行 bash scripts/start.sh ollama' >&2
    exit 1
  fi
  if [[ ! -r "$BASE/config/smartspace-access.env" ]]; then
    echo '缺少 config/smartspace-access.env 中的访问密码' >&2
    exit 1
  fi
  set -a
  [[ ! -f "$BASE/config/frontend.env" ]] || . "$BASE/config/frontend.env"
  . "$BASE/config/smartspace-access.env"
  set +a
  : "${SMARTSPACE_ACCESS_PASSWORD:?访问密码不能为空}"
  HOST=127.0.0.1 PORT=6006 LLM_API_URL=http://127.0.0.1:11434/v1/chat/completions \
    nohup "$NODE" "$BASE/llm/server/index.js" >> "$BASE/logs/frontend.log" 2>&1 < /dev/null &
  echo $! > "$BASE/run/frontend.pid"
  for _ in {1..20}; do
    if ! is_live "$BASE/run/frontend.pid"; then break; fi
    code=$(curl -sS --max-time 2 -o /dev/null -w '%{http_code}' http://127.0.0.1:6006/ 2>/dev/null || true)
    if [[ "$code" == 401 ]]; then
      echo "Node 前端已启动，PID $(cat "$BASE/run/frontend.pid")，端口 6006，HTTP Basic 登录已生效"
      return
    fi
    sleep 1
  done
  tail -n 30 "$BASE/logs/frontend.log"
  echo 'Node 前端未正常启动；请检查 6006 端口和日志' >&2
  exit 1
}

case "${1:-all}" in
  all) start_ollama; start_frontend ;;
  ollama) start_ollama ;;
  frontend) start_frontend ;;
  *) echo '用法: bash scripts/start.sh [all|ollama|frontend]' >&2; exit 2 ;;
esac
