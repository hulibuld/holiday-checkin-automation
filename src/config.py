"""读取配置。"""
from __future__ import annotations
import os
from typing import Any, Dict

import yaml

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_config(path: str | None = None) -> Dict[str, Any]:
    """读取 config.yaml。默认读项目根目录下的 config.yaml，可用环境变量 HOLIDAY_CONFIG 覆盖。"""
    path = path or os.environ.get("HOLIDAY_CONFIG") or os.path.join(_PROJECT_ROOT, "config.yaml")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"找不到配置文件：{path}\n请先把 config.example.yaml 复制成 config.yaml 并填好。"
        )
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    return cfg
