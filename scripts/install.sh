#!/usr/bin/env bash
# 一键安装：建虚拟环境、装依赖、准备浏览器内核、检查 OCR。
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DIR"
mkdir -p logs screenshots

echo "== 1/4 创建 Python 虚拟环境 =="
python3 -m venv .venv

echo "== 2/4 安装 Python 依赖 =="
./.venv/bin/python -m pip install --upgrade pip -q || true
if ! ./.venv/bin/python -m pip install -r requirements.txt; then
  echo "默认源失败，改用官方源重试……"
  ./.venv/bin/python -m pip install -i https://pypi.org/simple -r requirements.txt
fi

echo "== 3/4 准备浏览器内核 =="
if [ -d "/Applications/Google Chrome.app" ]; then
  echo "检测到 Google Chrome，将直接使用它（config.yaml 里 channel 保持 \"chrome\"）。"
else
  echo "未检测到 Chrome，下载 Playwright 自带 Chromium……"
  ./.venv/bin/python -m playwright install chromium
  echo "提示：若没有 Chrome，请把 config.yaml 里 browser.channel 改成 \"\"。"
fi

echo "== 4/4 检查 OCR 引擎 tesseract =="
if command -v tesseract >/dev/null 2>&1; then
  if tesseract --list-langs 2>&1 | grep -q chi_sim; then
    echo "tesseract 及中文包就绪。"
  else
    echo "警告：tesseract 缺少中文包，请执行：brew install tesseract-lang"
  fi
else
  echo "警告：未安装 tesseract。请执行：brew install tesseract tesseract-lang"
fi

if [ ! -f config.yaml ]; then
  echo "下一步：cp config.example.yaml config.yaml，然后填写你的学校地址与账号。"
else
  echo "检测到 config.yaml 已存在。"
fi
echo "安装完成。"
