#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
echo 'Ready. Run: source .venv/bin/activate'
echo 'Then: python scripts/r5py_detailed_itin.py --demo'
