#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then
    runtime=.venv/bin/python
else
    runtime=python3
fi
exec "$runtime" -m streamlit run app.py --server.address 127.0.0.1 --server.port "${NEWSCHECK_PORT:-8501}" --server.headless true --browser.gatherUsageStats false
