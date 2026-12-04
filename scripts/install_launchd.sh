#!/usr/bin/env bash
# 安装 macOS 定时任务（LaunchAgent）：每周五 08:30 跑一次。
# 脚本自己会按“工作日/节假日”判断该不该真的去登记。
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLIST_NAME="com.holidaycheckin.auto"
DEST="$HOME/Library/LaunchAgents/$PLIST_NAME.plist"
mkdir -p "$HOME/Library/LaunchAgents" "$DIR/logs"

cat > "$DEST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$PLIST_NAME</string>
  <key>ProgramArguments</key>
  <array>
    <string>$DIR/scripts/run_once.sh</string>
  </array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>StandardOutPath</key><string>$DIR/logs/launchd.out.log</string>
  <key>StandardErrorPath</key><string>$DIR/logs/launchd.err.log</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Weekday</key><integer>5</integer>
    <key>Hour</key><integer>8</integer>
    <key>Minute</key><integer>30</integer>
  </dict>
  <key>RunAtLoad</key><false/>
</dict>
</plist>
PLIST

chmod +x "$DIR/scripts/run_once.sh" || true
launchctl unload "$DEST" 2>/dev/null || true
launchctl load "$DEST"
echo "已安装定时任务：$DEST"
echo "它会在每个周五 08:30 运行一次，日志见 $DIR/logs/"
