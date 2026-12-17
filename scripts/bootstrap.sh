#!/usr/bin/env bash
# Waits for Kestra, then deploys the Pulse flows and the AI secret. Safe to re-run.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "Waiting for Kestra..."
for i in $(seq 1 90); do
  if python3 scripts/kapi.py run pulse hello_kestra >/dev/null 2>&1 || python3 -c "
import sys; sys.path.insert(0,'scripts'); import kapi
sys.exit(0 if kapi.call('GET','/api/v1/configs')[0]==200 else 1)" 2>/dev/null; then break; fi
  sleep 3
done

docker pull -q python:3.12-slim >/dev/null
python3 scripts/kapi.py secret pulse ANTHROPIC_API_KEY KESTRA_ANTHROPIC_API_KEY
python3 scripts/kapi.py deploy
curl -fsS -X POST localhost:8000/api/reset >/dev/null
python3 scripts/kapi.py run pulse infra_check
echo "Ready: dashboard http://localhost:8000  |  Kestra http://localhost:8080"
