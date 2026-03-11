#!/bin/bash
set -euo pipefail

cd "$(dirname "$0")/../backend"
# Make sure to create and activate a venv, then pip install -r requirements.txt
uvicorn app.main:app --reload --port 8787
