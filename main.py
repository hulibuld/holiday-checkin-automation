"""入口：判断今天是否需要做节假日去向登记，需要则自动登录办事大厅并提交。

用法：
  python main.py                # 正常自动运行（按今天判断）
  python main.py --dry-run      # 只检查状态，不实际提交
  python main.py --force        # 忽略日历判断，强制尝试一次
  python main.py --headed       # 弹出浏览器窗口（调试用）
  python main.py --date 2026-12-04   # 按指定日期判断（测试用）
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys

from src.browser import HolidayFlow
from src.config import load_config
from src.logger import get_logger
from src import calendar_utils


def main() -> int:
    parser = argparse.ArgumentParser(description="节假日去向登记自动提交")
    parser.add_argument("--date", help="按指定日期判断（YYYY-MM-DD），默认今天")
    parser.add_argument("--force", action="store_true", help="忽略日历判断，强制执行")
    parser.add_argument("--dry-run", action="store_true", help="只检查状态，不实际提交")
    parser.add_argument("--headed", action="store_true", help="弹出浏览器窗口（调试）")
    args = parser.parse_args()

    log = get_logger()
    cfg = load_config()

    today = dt.date.fromisoformat(args.date) if args.date else dt.date.today()
    events = calendar_utils.read_calendar_events()
    decision = calendar_utils.decide(today, events)

    log.info("==== 节假日去向登记 自动任务开始 ====")
    log.info("日期 %s；未来几天：%s", today.isoformat(),
             calendar_utils.describe(today, 6, events))
    log.info("今天=%s 明天=%s → 需要登记=%s（%s）",
             decision["today_kind"], decision["tomorrow_kind"],
             decision["should_register"], decision["reason"])

    if not decision["should_register"] and not args.force:
        log.info("按日历判断今天无需登记，结束。")
        return 0

    flow = HolidayFlow(cfg, dry_run=args.dry_run, headed=args.headed)
    result = flow.run()
    log.info("任务结果：ok=%s 状态=%s 假期=%s → %s",
             result.get("ok"), result.get("state"),
             result.get("holiday_name"), result.get("message"))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
