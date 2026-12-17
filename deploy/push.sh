#!/usr/bin/env bash
# Build the sample first: uv run --extra desk python -m rfcad.desk build
# Then: deploy/push.sh <ssh host>
set -euo pipefail
cd "$(dirname "$0")/.."
test -f out/desk/site/files/CV-204/204-model.glb
rsync -az --delete --relative --exclude __pycache__ src/rfcad out/desk/site deploy "$1:/opt/readyforcad/"
ssh "$1" 'cd /opt/readyforcad && docker compose -f deploy/compose.yml up -d --build --wait'
