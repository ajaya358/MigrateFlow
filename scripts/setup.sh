#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if ! command -v node >/dev/null || ! command -v npm >/dev/null; then
  echo 'Install Node.js 24 with npm before running setup.' >&2
  exit 1
fi
node -e "const [major,minor] = process.versions.node.split('.').map(Number); process.exit(major < 20 || (major === 20 && minor < 9) ? 1 : 0)" || {
  echo 'Next.js requires Node.js 20.9 or later. Use Node.js 24 for this project.' >&2
  exit 1
}
python_bin=backend/.venv/bin/python
if [[ ! -x "$python_bin" ]]; then
  python_base=${MIGRATEFLOW_PYTHON:-python3.12}
  "$python_base" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' || {
    echo 'Install Python 3.12 or set MIGRATEFLOW_PYTHON to its executable.' >&2
    exit 1
  }
  "$python_base" -m venv backend/.venv
fi
"$python_bin" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' || {
  echo 'backend/.venv must use Python 3.12.' >&2
  exit 1
}
fingerprint() {
  node -e 'const fs=require("node:fs"), crypto=require("node:crypto"); console.log(process.argv.slice(1).map(path=>crypto.createHash("sha256").update(fs.readFileSync(path)).digest("hex").toUpperCase()).join(":"))' "$@"
}
backend_stamp=backend/.venv/migrateflow-dependencies.sha256
backend_hash=$(fingerprint backend/requirements.txt backend/requirements-dev.txt backend/constraints.txt)
if [[ ! -f "$backend_stamp" || $(cat "$backend_stamp") != "$backend_hash" ]]; then
  "$python_bin" -m pip install -r backend/requirements-dev.txt -c backend/constraints.txt
  printf '%s' "$backend_hash" > "$backend_stamp"
fi
frontend_stamp=frontend/node_modules/.migrateflow-lock.sha256
frontend_hash=$(fingerprint frontend/package.json frontend/package-lock.json)
if [[ ! -f frontend/node_modules/next/package.json || ! -f "$frontend_stamp" || $(cat "$frontend_stamp") != "$frontend_hash" ]]; then
  npm --prefix frontend ci
  printf '%s' "$frontend_hash" > "$frontend_stamp"
fi
echo 'Ready: backend/.venv and frontend/node_modules'
