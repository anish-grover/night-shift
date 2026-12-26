#!/bin/sh
# Double-click to connect Gmail. What you type stays on this Mac.
cd "$(dirname "$0")" && .venv/bin/python run.py gmail
