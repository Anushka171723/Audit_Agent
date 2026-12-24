#!/usr/bin/env bash
# Render build step: install the backend, then build the React app that the backend serves.
set -euo pipefail

pip install --upgrade pip
pip install -r backend/requirements.txt

# Vite 8 needs Node 20.19+ or 22.12+. Use the platform's Node when it is new enough, otherwise fetch one
# into ./.nodeenv with pip (no system packages, no root needed).
if ! command -v node >/dev/null 2>&1 || ! node -e "const [a,b]=process.versions.node.split('.').map(Number);process.exit(a>22||(a===22&&b>=12)||(a===20&&b>=19)?0:1)"; then
  echo "Platform Node is missing or too old: installing Node 22 with nodeenv."
  pip install nodeenv
  nodeenv --node=22.12.0 --prebuilt .nodeenv
  # shellcheck disable=SC1091
  . .nodeenv/bin/activate
fi
node --version

cd frontend
npm ci
npm run build
test -f dist/index.html
echo "Frontend built: frontend/dist/index.html"
