"""工作日 / 节假日判定，并结合本机日历（Calendar.app）里的事件做覆盖。

判定口径：
- 基准用 chinese_calendar 库（离线，含法定节假日与调休），覆盖不到时退回"周一到周五=工作日"。
- 本机日历：读取 Calendar.app 里今天到未来几天的事件标题，
  含"放假/假期/节假日/休假/休息"的当天视为休息日，
  含"补班/调休上班/上班/补课"的当天视为工作日。以此覆盖基准判断。
- 登记时机：今天是工作日、且明天是休息日 —— 即"放假前的最后一个工作日"，
  这时去提交周末/假期的去向登记。
"""
from __future__ import annotations
import datetime as _dt
import subprocess
from typing import Dict, List, Tuple

try:
    import chinese_calendar as _cc
    _HAS_CC = True
except Exception:  # pragma: no cover
    _HAS_CC = False


# ---------- 基准判断 ----------
def _base_is_workday(d: _dt.date) -> bool:
    if _HAS_CC:
        try:
            return _cc.is_workday(d)
        except Exception:
            pass
    return d.weekday() < 5  # 周一~周五


def _base_classify(d: _dt.date) -> str:
    return "workday" if _base_is_workday(d) else "holiday"


# ---------- 本机日历 ----------
_AS_SCRIPT = r'''
tell application "Calendar"
  set out to ""
  set startD to (current date)
  set hours of startD to 0
  set minutes of startD to 0
  set seconds of startD to 0
  set endD to startD + (__DAYS__ * days)
  repeat with cal in calendars
    try
      repeat with ev in (every event of cal whose start date is greater than or equal to startD and start date is less than or equal to endD)
        set sd to start date of ev
        set theYear to (year of sd) as integer
        set theMonth to (month of sd) as integer
        set theDay to (day of sd) as integer
        set out to out & theYear & "-" & theMonth & "-" & theDay & "|" & (summary of ev) & linefeed
      end repeat
    end try
  end repeat
  return out
end tell
'''


def read_calendar_events(days: int = 6, timeout: int = 10) -> List[Dict[str, str]]:
    """读取本机 Calendar.app 未来 days 天内的事件标题。失败（未授权/无日历）时返回空列表。"""
    script = _AS_SCRIPT.replace("__DAYS__", str(days))
    try:
        proc = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True, text=True, timeout=timeout,
        )
        if proc.returncode != 0:
            return []
        events = []
        for line in proc.stdout.splitlines():
            line = line.strip()
            if not line or "|" not in line:
                continue
            datepart, title = line.split("|", 1)
            try:
                y, m, d = datepart.split("-")
                iso = f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
            except Exception:
                continue
            events.append({"date": iso, "title": title.strip()})
        return events
    except Exception:
        return []


def _override_sets(events: List[Dict[str, str]]) -> Tuple[set, set]:
    holiday_days, work_days = set(), set()
    for e in events:
        t = e.get("title", "")
        if any(k in t for k in ("放假", "假期", "节假日", "休假", "休息")):
            holiday_days.add(e["date"])
        elif any(k in t for k in ("补班", "调休上班", "上班", "补课")):
            work_days.add(e["date"])
    return holiday_days, work_days


def classify(d: _dt.date, holiday_days: set, work_days: set) -> str:
    iso = d.isoformat()
    if iso in work_days:
        return "workday"
    if iso in holiday_days:
        return "holiday"
    return _base_classify(d)


# ---------- 对外 ----------
def decide(d: _dt.date, events: List[Dict[str, str]]) -> Dict:
    """返回今天的登记判断。"""
    hol, work = _override_sets(events)
    today_kind = classify(d, hol, work)
    tomorrow = d + _dt.timedelta(days=1)
    tomorrow_kind = classify(tomorrow, hol, work)

    result = {
        "today": d.isoformat(),
        "today_kind": today_kind,
        "tomorrow": tomorrow.isoformat(),
        "tomorrow_kind": tomorrow_kind,
        "should_register": False,
        "reason": "",
    }
    if today_kind == "holiday":
        result["reason"] = "今天是休息日，不需要登记。"
        return result
    if tomorrow_kind == "holiday":
        result["should_register"] = True
        result["reason"] = "今天是工作日、明天休息，属于放假前最后一个工作日，需要提交登记。"
        return result
    result["reason"] = "接下来不是休息日，暂不需要登记。"
    return result


def describe(d: _dt.date, days: int, events: List[Dict[str, str]]) -> str:
    hol, work = _override_sets(events)
    parts = []
    for i in range(days):
        cur = d + _dt.timedelta(days=i)
        parts.append(f"{cur.isoformat()}({'工作' if classify(cur, hol, work)=='workday' else '休息'})")
    return " ".join(parts)
