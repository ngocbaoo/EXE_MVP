#!/usr/bin/env bash
set -euo pipefail

PORT="${1:-8790}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORKER_DIR="${ROOT_DIR}/agent-worker"

cd "${WORKER_DIR}"
python -m uvicorn app.main:app --reload --port "${PORT}"
