#!/usr/bin/env bash
set -euo pipefail

# Run from the Code folder regardless of where this script is invoked from.
cd "$(dirname "$0")"

source .venv/bin/activate
exec uvicorn ghar_api.app.main:app --host 0.0.0.0 --port 8080
