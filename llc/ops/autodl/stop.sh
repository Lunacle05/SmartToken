#!/usr/bin/env bash
set -euo pipefail

BASE=/root/autodl-tmp/smarttoken
stop_one() {
  local name=$1 expected=$2 pidfile="$BASE/run/$1.pid" pid args
  if [[ ! -f "$pidfile" ]]; then
    echo "$name 没有记录的运行进程"
    return
  fi
  read -r pid < "$pidfile"
  if [[ ! "$pid" =~ ^[0-9]+$ ]]; then
    echo "$name 的 PID 文件无效，未执行停止" >&2
    return 1
  fi
  args=$(ps -p "$pid" -o args= 2>/dev/null || true)
  if [[ -n "$args" && "$args" == *"$expected"* ]]; then
    kill "$pid"
    echo "已停止 $name，PID $pid"
  elif [[ -n "$args" ]]; then
    echo "PID $pid 已被其他程序使用，未执行停止" >&2
    return 1
  else
    echo "$name 原进程已结束"
  fi
  rm -f -- "$pidfile"
}

case "${1:-frontend}" in
  frontend) stop_one frontend "$BASE/llm/server/index.js" ;;
  ollama) stop_one ollama '/usr/local/bin/ollama serve' ;;
  all)
    stop_one frontend "$BASE/llm/server/index.js"
    stop_one ollama '/usr/local/bin/ollama serve'
    ;;
  *) echo '用法: bash scripts/stop.sh [frontend|ollama|all]' >&2; exit 2 ;;
esac
