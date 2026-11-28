#!/usr/bin/env bash
# Copyright (C) 2026 SectorSky
# SPDX-License-Identifier: GPL-3.0-or-later
# ==============================================================================
# EN: SectorTail emergency offline rollback script (Ubuntu / Linux / Termux).
# JA: SectorTail 緊急復旧オフラインロールバックスクリプト (Ubuntu / Linux / Termux)。
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# EN: Discover available Python binary prioritizing local virtual environment.
# JA: ローカル仮想環境を優先して利用可能な Python バイナリを探索・決定する。
if [[ -x ".venv/bin/python" ]]; then
  PYTHON_BIN=".venv/bin/python"
elif [[ -x "backend/.venv/bin/python" ]]; then
  PYTHON_BIN="backend/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python)"
else
  echo "[ERROR] Python interpreter not found (.venv/bin/python or python3)." >&2
  exit 1
fi

exec "$PYTHON_BIN" "$SCRIPT_DIR/scripts/rollback_update.py" "$@"
