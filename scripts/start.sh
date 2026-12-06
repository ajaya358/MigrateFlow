#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
logs=$root/.runtime/logs
frontend=$root/frontend
python_bin=$root/backend/.venv/bin/python
standalone=$frontend/.next/standalone

if [[ ! -x "$python_bin" || ! -f "$frontend/node_modules/next/package.json" ]]; then
  echo 'Run bash scripts/setup.sh before starting the console.' >&2
  exit 1
fi
node -e '
const net = require("node:net");
for (const port of [8000, 3000]) {
  const server = net.createServer();
  server.on("error", (error) => {
    console.error(`Cannot listen on port ${port}: ${error.code}`);
    process.exitCode = 1;
  });
  server.listen(port, () => server.close());
}'
if [[ ! -f "$standalone/server.js" || ! -f "$frontend/.next/migrateflow-local-build" ]]; then
  NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm --prefix "$frontend" run build
  touch "$frontend/.next/migrateflow-local-build"
fi
mkdir -p "$logs" "$standalone/.next"
cp -R "$frontend/.next/static" "$standalone/.next/"

cd "$root/backend"
APP_ENV=local DEMO_MODE=true ALLOW_CUSTOM_UPLOADS=true SHC_API_EXTERNAL_MOCK=0 ALLOWED_ORIGINS=http://localhost:3000 \
  nohup "$python_bin" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log \
  > "$logs/backend-local.log" 2>&1 < /dev/null &
backend_pid=$!
cd "$standalone"
HOSTNAME=127.0.0.1 PORT=3000 nohup node server.js > "$logs/frontend-local.log" 2>&1 < /dev/null &
frontend_pid=$!

for path in 8000/health 8000/docs 3000/; do
  ready=false
  for ((attempt=0; attempt<20; attempt++)); do
    if "$python_bin" -c 'import sys, urllib.request; sys.exit(urllib.request.urlopen(sys.argv[1], timeout=2).status != 200)' \
      "http://127.0.0.1:$path" 2>/dev/null; then
      ready=true
      break
    fi
    sleep 0.35
  done
  if [[ "$ready" != true ]]; then
    kill "$backend_pid" "$frontend_pid" 2>/dev/null || true
    echo "MigrateFlow failed to start on $path. Check $logs." >&2
    exit 1
  fi
  echo "HTTP 200 http://localhost:$path"
done
printf 'Backend PID %s; frontend PID %s\n' "$backend_pid" "$frontend_pid"
