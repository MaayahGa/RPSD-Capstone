#!/bin/bash
set -e
cd "$(dirname "$0")"
if [ -x ".venv/bin/python" ]; then
    DASHBOARD_PYTHON=".venv/bin/python"
else
    python3 -m venv .venv
    DASHBOARD_PYTHON=".venv/bin/python"
    "$DASHBOARD_PYTHON" -m pip install -r requirements.txt
fi
exec "$DASHBOARD_PYTHON" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502
