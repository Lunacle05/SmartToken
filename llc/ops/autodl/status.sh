#!/usr/bin/env bash
set -euo pipefail

BASE=/root/autodl-tmp/smarttoken
for name in ollama frontend; do
  pidfile="$BASE/run/$name.pid"
  if [[ -f "$pidfile" ]]; then
    read -r pid < "$pidfile"
    if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null; then
      echo "$name: PID $pid 运行中"
      continue
    fi
  fi
  echo "$name: 未运行或 PID 文件已过期"
done
echo "Ollama API: $(curl -sS --max-time 2 -o /dev/null -w '%{http_code}' http://127.0.0.1:11434/api/tags 2>/dev/null || true)"
echo "前端未登录响应: $(curl -sS --max-time 2 -o /dev/null -w '%{http_code}' http://127.0.0.1:6006/ 2>/dev/null || true)（应为 401）"
if curl -fsS --max-time 2 http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  OLLAMA_HOST=127.0.0.1:11434 /usr/local/bin/ollama list
  OLLAMA_HOST=127.0.0.1:11434 /usr/local/bin/ollama ps
fi
