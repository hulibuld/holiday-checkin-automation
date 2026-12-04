# 节假日去向登记 · 本机自动提交

一个跑在你自己 Mac 上的小工具。每到“放假前最后一个工作日”，它会自动打开学校办事大厅，检查本周的“节假日 / 周末留离校去向登记”有没有提交；如果没提交，就自动按“留校”帮你填好并提交。

**它全程在本机运行**：不调用任何 AI，不消耗 token，不上传任何数据到第三方。判断“今天要不要做”用的是离线的中国节假日库（含调休），再叠加你本机日历里的提示。

---

## 一、它到底做了什么（四步）

1. **判断今天要不要登记**
   规则：*今天是工作日，且明天是休息日* → 说明今天是放假前最后一个工作日，需要去登记。
   工作日 / 休息日来自离线节假日库（自动识别周末、法定节假日、调休上班），若你本机日历里有“放假 / 补班”这类事件，会以日历为准做覆盖。
   不是登记日就直接退出，连浏览器都不打开。

2. **自动登录**：用浏览器自动化打开学校的统一身份认证，填好学号密码登录（密码加密由页面自己完成，脚本只是“像人一样”点）。

3. **OCR 识别状态**：把登记页面截图，用 OCR（tesseract 文字识别）读出当前是“登记中·请提交登记”还是“你已提交登记”，同时读取页面文字做双重确认。

4. **需要时自动提交**：如果是“登记中”，就点“提交登记”→ 选“留校”→ 填留校时间（默认 0 天 1 小时）→ 保存 → 确定，最后再 OCR 复核状态。

定时执行交给 macOS 自带的 `launchd`，每天固定两个时间各跑一次（默认 08:30 和 20:00）。多跑几次没关系：已经提交过的，它会识别为“已提交”并跳过。

---

## 二、目录结构

```
holiday-checkin-automation/
├── main.py                  # 入口
├── config.example.yaml      # 配置模板（复制成 config.yaml 再填）
├── requirements.txt
├── src/
│   ├── config.py            # 读配置
│   ├── calendar_utils.py    # 工作日/节假日判断 + 读本机日历
│   ├── browser.py           # 浏览器自动化（登录/读状态/提交）
│   ├── ocr.py               # OCR 识别
│   └── logger.py            # 日志
├── scripts/
│   ├── install.sh           # 一键装依赖
│   ├── run_once.sh          # 跑一次（定时任务用的就是它）
│   ├── install_launchd.sh   # 安装定时任务
│   └── uninstall_launchd.sh # 卸载定时任务
├── logs/                    # 运行日志（自动生成）
└── screenshots/             # 每次运行的截图（自动生成）
```

---

## 三、快速开始（照着做就行）

> 前提：macOS，装有 Google Chrome。需要 Python 3.10 及以上（macOS 自带的可能偏旧，建议 `brew install python`）。

### 第 0 步：装 Homebrew（若已装可跳过）
```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

### 第 1 步：装 OCR 引擎（识别中文状态用）
```bash
brew install tesseract tesseract-lang
```

### 第 2 步：拿到本项目
把本项目文件夹放到电脑上任意位置（例如 `~/holiday-checkin-automation`），在“终端”里进到该目录：
```bash
cd ~/holiday-checkin-automation
```

### 第 3 步：写配置
```bash
cp config.example.yaml config.yaml
```
用文本编辑器打开 `config.yaml`，填三样：学校办事大厅地址、统一认证登录地址、学号与密码。

**怎么拿到“统一认证登录地址”**：
1. 浏览器打开学校办事大厅首页；
2. 点右上角“登录”，会跳到统一身份认证页面；
3. 把地址栏里那一整串 `https://……/authserver/login?service=……` 复制下来，填到 `school.auth_url`。

### 第 4 步：安装依赖
```bash
bash scripts/install.sh
```
它会建虚拟环境、装好所需库、并检查 OCR。看到“安装完成”即可。

### 第 5 步：先试跑一次（只检查，不提交）
```bash
./.venv/bin/python main.py --dry-run
```
看日志最后一行是不是“已提交登记，无需重复（或 dry-run）”。`screenshots/` 里会有截图，可以打开核对。

### 第 6 步：装定时任务
```bash
bash scripts/install_launchd.sh
```
装好后，每天 08:30、20:00 会自动跑一次，日志写在 `logs/`。

---

## 四、配置项说明（config.yaml）

| 字段 | 说明 |
| --- | --- |
| `school.ehall_url` | 办事大厅首页地址 |
| `school.auth_url` | 统一身份认证登录地址（带 service 参数） |
| `login.username` | 学号 / 工号 |
| `login.password` | 密码 |
| `login.remember_me` | 是否勾选“7 天免登录” |
| `register.leave_type` | `stay`=留校（默认）；`leave`=离校（暂未实现自动填，需手动） |
| `register.stay_hours` | 留校时长（小时），默认 1 |
| `register.phone` | 本人手机号；留空则用系统里已绑定的号码 |
| `browser.headless` | `true`=后台无窗口；`false`=弹出浏览器（调试） |
| `browser.channel` | `"chrome"`=用本机 Chrome（推荐）；`""`=用 Playwright 自带内核 |
| `browser.timeout_ms` | 单步最长等待（毫秒） |
| `ocr.lang` | OCR 语言，默认 `chi_sim+eng` |

---

## 五、“工作日 / 节假日 / 调休”怎么判

- 基准用离线节假日库判断每天是“工作日”还是“休息日”，**已包含国家法定节假日与调休上班**。
- **本机日历覆盖**：程序会读你 Mac 日历里今天到未来几天的事件标题——
  - 标题含“放假 / 假期 / 节假日 / 休假 / 休息”的日子，当作休息日；
  - 标题含“补班 / 调休上班 / 上班 / 补课”的日子，当作工作日。
  这条是可选的：没给日历权限也能正常工作，只是少了这层自定义覆盖。
- 判定“需要登记”的条件：**今天是工作日，且明天是休息日**。这样无论是普通周末、还是国庆这种长假、以及调休打乱作息的周，都能对上号。

> 如果你希望用日历覆盖，第一次读日历时 macOS 会弹窗问“是否允许访问日历”，点允许即可。

---

## 六、常用命令

```bash
# 手动跑一次（按今天判断，正常提交）
./.venv/bin/python main.py

# 只检查不提交
./.venv/bin/python main.py --dry-run

# 弹出浏览器窗口，肉眼看它操作（排查问题）
./.venv/bin/python main.py --headed

# 忽略日历判断，强制尝试一次
./.venv/bin/python main.py --force

# 按指定日期判断（测试用）
./.venv/bin/python main.py --date 2026-12-04 --dry-run

# 暂停 / 恢复定时任务
launchctl unload ~/Library/LaunchAgents/com.holidaycheckin.auto.plist
launchctl load   ~/Library/LaunchAgents/com.holidaycheckin.auto.plist

# 彻底卸载定时任务
bash scripts/uninstall_launchd.sh
```

---

## 七、安全与隐私

- `config.yaml`（含你的学号密码）已被 `.gitignore` 排除，**不会被提交到任何仓库**。
- 账号密码只保存在本机 `config.yaml` 里，程序只用于登录你自己的学校系统。
- 运行截图和日志只保存在本机 `screenshots/` 与 `logs/`，也在 `.gitignore` 里。
- 本工具只针对“本人自有账号”的日常登记。请勿用于他人账号或批量操作。

---

## 八、常见问题

**Q：登录失败 / 提示要验证码？**
A：偶尔学校会在多次登录后要求验证码，或密码过期。先手动在浏览器登录一次确认能进；如必须验证码，程序会截图到 `screenshots/login-failed.png` 并停下，这时需要你手动处理。

**Q：找不到“去向登记”入口？**
A：可能是学校页面改版或当天没有开放登记。程序会直接跳到登记页地址；若打开后读不到状态，会把截图存到 `screenshots/`，打开看看是哪种情况。

**Q：没装 Chrome 能用吗？**
A：可以。先 `./.venv/bin/python -m playwright install chromium` 下载自带内核，再把 `config.yaml` 里 `browser.channel` 改成 `""`。

**Q：OCR 识别不准？**
A：确认装了 `tesseract-lang`（中文包）。程序同时读页面文字，OCR 只做二次确认，一般不影响判断。

**Q：定时没跑？**
A：确认 `logs/launchd.out.log` 有没有内容；电脑要处于开机/唤醒状态；首次装完可用 `launchctl list | grep holidaycheckin` 看是否在列表里。

---

## 九、技术栈

Python · Playwright（驱动浏览器） · pytesseract + Tesseract（OCR） · chinesecalendar（离线工作日判断） · macOS launchd（定时）。
