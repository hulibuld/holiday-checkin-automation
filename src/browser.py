"""浏览器自动化流程：登录 -> 进入去向登记 -> 读状态(OCR) -> 需要时提交留校登记。

要点：
- 登录用真实浏览器执行页面自身 JS（密码由站点前端加密），所以用 Playwright 驱动真实 Chrome。
- 状态判定：读页面 #StatusName 文本，同时截图做 OCR 交叉验证。
- 提交必须走“提交登记”按钮打开的真实编辑表单（该回发会写入隐藏状态，否则前端校验永远不过）。
- 留校时间默认给 0 天 1 小时（开始=当前，结束=+1 小时）；若前端拦截，退回跨天时间并直接服务端提交。
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import time
from typing import Any, Dict, Optional

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout, Error as PWError

from . import ocr as ocr_mod
from .logger import get_logger

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT_DIR = os.path.join(_PROJECT_ROOT, "screenshots")

_SET_VALUE_JS = ("(el, val) => { const s = Object.getOwnPropertyDescriptor("
                 "HTMLInputElement.prototype,'value').set; s.call(el, val); "
                 "el.dispatchEvent(new Event('input',{bubbles:true})); }")


def _fmt_hour(d: _dt.datetime) -> str:
    return d.strftime("%Y-%m-%d %H")


def _norm_status(text: str) -> str:
    t = (text or "").replace(" ", "").replace("\n", "")
    if "已提交" in t:
        return "submitted"
    if "登记中" in t or "请提交登记" in t:
        return "pending"
    return "unknown"


class HolidayFlow:
    def __init__(self, cfg: Dict[str, Any], dry_run: bool = False, headed: bool = False):
        self.cfg = cfg
        self.dry_run = dry_run
        self.headed = headed
        self.log = get_logger()
        bcfg = cfg.get("browser", {})
        self.timeout = int(bcfg.get("timeout_ms", 45000))
        self.slow_mo = int(bcfg.get("slow_mo", 0))
        self.channel = bcfg.get("channel") or None
        self.headless = (not headed) and bool(bcfg.get("headless", True))
        ocfg = cfg.get("ocr", {})
        self.ocr_lang = ocfg.get("lang", "chi_sim+eng")
        ocr_mod.setup(ocfg.get("tesseract_cmd"))
        self.appbase: Optional[str] = None
        self.reg_url: Optional[str] = None

    # ---------------- 主流程 ----------------
    def run(self) -> Dict[str, Any]:
        os.makedirs(SHOT_DIR, exist_ok=True)
        stamp = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        result: Dict[str, Any] = {"ok": False, "state": "unknown", "submitted": False,
                                  "message": "", "holiday_name": ""}
        with sync_playwright() as p:
            launch_kwargs = dict(headless=self.headless, slow_mo=self.slow_mo)
            if self.channel:
                launch_kwargs["channel"] = self.channel
            browser = p.chromium.launch(**launch_kwargs)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.set_default_timeout(self.timeout)
            try:
                self._login(page)
                self._goto_register(page)
                result["holiday_name"] = self._read_holiday_name(page)
                state = self._read_status(page, f"status-{stamp}")
                result["state"] = state
                self.log.info("当前状态：%s（假期：%s）", state, result["holiday_name"])

                if state == "submitted":
                    result.update(ok=True, message="本周已提交登记，无需重复提交。")
                    return result
                if state != "pending":
                    result.update(ok=False, message="未识别到明确登记状态，请查看 screenshots/。")
                    return result
                if self.dry_run:
                    result.update(ok=True, message="检测到待提交（dry-run，未实际提交）。")
                    return result

                self._submit(page)
                # 提交后回到登记页重新确认
                self._goto_register(page)
                final = self._read_status(page, f"after-{stamp}")
                result["state_final"] = final
                if final == "submitted":
                    result.update(ok=True, submitted=True, message="已提交留校登记，状态已确认。")
                else:
                    result.update(ok=False, message=f"提交后状态未确认（{final}），请查看 screenshots/。")
                return result
            except Exception as e:  # noqa: BLE001
                self.log.exception("流程异常")
                try:
                    page.screenshot(path=os.path.join(SHOT_DIR, f"error-{stamp}.png"), full_page=True)
                except Exception:  # noqa: BLE001
                    pass
                result.update(ok=False, message=f"流程异常：{e}")
                return result
            finally:
                try:
                    ctx.close()
                finally:
                    browser.close()

    # ---------------- 登录 ----------------
    def _login(self, page) -> None:
        auth_url = self.cfg["school"]["auth_url"]
        self.log.info("打开登录页……")
        page.goto(auth_url, wait_until="domcontentloaded")
        page.wait_for_selector("#username", timeout=self.timeout)
        page.fill("#username", str(self.cfg["login"]["username"]))
        page.fill("#password", str(self.cfg["login"]["password"]))
        if self.cfg["login"].get("remember_me", True):
            try:
                page.check("#rememberMe", force=True)
            except Exception:  # noqa: BLE001
                pass
        page.locator("#login_submit").first.click()
        try:
            page.wait_for_load_state("networkidle", timeout=60000)
        except PWTimeout:
            pass
        if "authserver" in page.url and "login" in page.url:
            page.screenshot(path=os.path.join(SHOT_DIR, "login-failed.png"), full_page=True)
            raise RuntimeError("登录未完成：可能密码错误或需要验证码，请查看 screenshots/login-failed.png")
        m = re.search(r"(.*/HolidayWhereabouts/\(S\([^)]*\)\))/", page.url)
        if not m:
            raise RuntimeError(f"登录后未进入节假日应用页面，当前 URL：{page.url}")
        self.appbase = m.group(1)
        self.reg_url = self.appbase + "/Features/HolidayWhereabouts/StuLeaveRegister.aspx"
        self.log.info("登录成功：%s", page.url)

    def _goto_register(self, page) -> None:
        self.log.info("打开去向登记页……")
        page.goto(self.reg_url, wait_until="domcontentloaded")
        page.wait_for_selector("#StatusName", timeout=self.timeout)

    def _read_holiday_name(self, page) -> str:
        try:
            return page.locator("#HolidayName option:checked").inner_text(timeout=8000).strip()
        except Exception:  # noqa: BLE001
            return ""

    def _read_status(self, page, tag: str) -> str:
        dom = ""
        try:
            dom = page.locator("#StatusName").inner_text(timeout=10000).strip()
        except Exception as e:  # noqa: BLE001
            self.log.warning("读取状态文本失败：%s", e)
        shot = os.path.join(SHOT_DIR, f"page-{tag}.png")
        ocr_state = "unknown"
        try:
            page.screenshot(path=shot, full_page=True)
            ocr_state = ocr_mod.parse_status(ocr_mod.image_to_text(shot, lang=self.ocr_lang))
        except Exception as e:  # noqa: BLE001
            self.log.warning("OCR 失败：%s", e)
        dom_state = _norm_status(dom)
        state = dom_state if dom_state in ("submitted", "pending") else (
            ocr_state if ocr_state in ("submitted", "pending") else "unknown")
        self.log.info("状态判定 → DOM='%s'(%s) OCR(%s)", dom, dom_state, ocr_state)
        return state

    # ---------------- 提交 ----------------
    def _wait_frame(self, page, substr: str, timeout_ms: int):
        end = time.time() + timeout_ms / 1000.0
        while time.time() < end:
            for fr in page.frames:
                if substr in (fr.url or ""):
                    return fr
            page.wait_for_timeout(200)
        return None

    def _submit(self, page) -> None:
        rcfg = self.cfg.get("register", {})
        stay_hours = max(1, int(rcfg.get("stay_hours", 1) or 1))
        self.log.info("开始提交（留校，时长约 %s 小时）", stay_hours)

        # 1) 点“提交登记”，打开真实编辑表单（会写入隐藏状态）
        btn = page.locator("#ApplyBtn")
        try:
            btn.click(timeout=self.timeout)
        except PWError:
            # 点击触发了回发/跳转时，退化用 DOM click
            try:
                btn.evaluate("el => el.click()")
            except PWError as e:
                raise RuntimeError(f"“提交登记”按钮不可点击（可能已提交或未开放）：{e}")
        edit = self._wait_frame(page, "StuLeaveRegister_Edit", self.timeout)
        if edit is None:
            raise RuntimeError("没有等到编辑表单（StuLeaveRegister_Edit）")
        edit.wait_for_selector("#Save", timeout=self.timeout)

        # 2) 选“留校”
        radio = edit.locator("#ApplyInfo1_LeaveType_1")
        try:
            radio.click()
        except PWError:
            radio.evaluate("el => el.click()")
        edit.wait_for_selector("#ApplyInfo1_StayBeginTime", state="visible", timeout=self.timeout)

        # 3) 设留校时间（默认 0 天 1 小时：开始=现在，结束=+N 小时）
        now = _dt.datetime.now()
        self._set_times(edit, _fmt_hour(now), _fmt_hour(now + _dt.timedelta(hours=stay_hours)))
        self._fill_phone(edit, rcfg.get("phone") or "")

        # 4) 保存
        save = edit.locator("#Save")
        try:
            save.click()
        except PWError:
            # 回发/跳转打断点击时，直接调用页面自身的保存校验
            edit.evaluate("() => { try { FormValid(); } catch (e) { try { __doPostBack('Save',''); } catch (_) {} } }")
        if self._confirm_success(edit):
            self.log.info("已保存并确认成功提示")
            return

        # 5) 兜底：前端校验可能因“同日时间”被拦，改用跨天时间并跳过前端校验直接提交
        self.log.warning("首次保存未出现成功提示，改用跨天时间兜底提交")
        self._set_times(edit, now.strftime("%Y-%m-%d 00"),
                        (now + _dt.timedelta(days=1)).strftime("%Y-%m-%d 23"))
        try:
            edit.evaluate("() => { if (typeof __doPostBack === 'function') __doPostBack('Save',''); }")
        except Exception as e:  # noqa: BLE001
            self.log.warning("兜底提交调用失败：%s", e)
        self._confirm_success(edit)

    def _set_times(self, edit, begin: str, end: str) -> None:
        edit.locator("#ApplyInfo1_StayBeginTime").evaluate(_SET_VALUE_JS, begin)
        edit.locator("#ApplyInfo1_StayEndTime").evaluate(_SET_VALUE_JS, end)
        self.log.info("留校时间设为 %s ~ %s", begin, end)

    def _fill_phone(self, edit, phone: str) -> None:
        try:
            tel = edit.locator("#ApplyInfo1_StuMoveTel")
            if not (tel.input_value(timeout=5000) or "").strip() and phone:
                tel.fill(str(phone))
        except Exception:  # noqa: BLE001
            pass

    def _confirm_success(self, edit) -> bool:
        try:
            btn = edit.locator(".layui-layer-btn0")
            btn.wait_for(state="visible", timeout=20000)
            btn.click()
            return True
        except PWTimeout:
            return False
