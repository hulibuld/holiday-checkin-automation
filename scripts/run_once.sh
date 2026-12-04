#!/usr/bin/env bash
# 手动运行一次（也是定时任务实际调用的入口）。
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="/opt/homebrew/bin:/opt/local/bin:/usr/local/bin:$PATH"
cd "$DIR"
mkdir -p logs
exec ./.venv/bin/python main.py "$@"
