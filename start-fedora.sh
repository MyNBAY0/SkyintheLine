#!/usr/bin/env bash
# Skyline — avvio su Fedora (e qualsiasi Linux con Python 3.9+)
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python3 non trovato. Su Fedora: sudo dnf install python3"
  exit 1
fi
exec python3 skyline.py "$@"
