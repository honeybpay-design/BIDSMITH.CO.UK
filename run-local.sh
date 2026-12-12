#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")"
# Build locally if npm registry is reachable. No Azure operations.
(cd web && npm install --no-audit --no-fund && npm run build)
BIDSMITH_MODE=local PUBLIC_ORIGIN=http://127.0.0.1:8000 python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000 --no-access-log
