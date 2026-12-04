#!/usr/bin/env bash
# 卸载定时任务。
set -euo pipefail
PLIST_NAME="com.holidaycheckin.auto"
DEST="$HOME/Library/LaunchAgents/$PLIST_NAME.plist"
launchctl unload "$DEST" 2>/dev/null || true
rm -f "$DEST"
echo "已卸载定时任务。"
