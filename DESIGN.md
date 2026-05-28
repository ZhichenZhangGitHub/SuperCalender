# SuperCalender 设计文档

## 1. 产品概述

SuperCalender 是一个 Windows 桌面应用，用来管理假期、日历标记和 WIO 出勤统计。

它的核心目标是把下面几类日常信息放到一个本地工具里统一管理：

- 年假、事假、病假、自定义假期
- 全天请假和半天请假
- WIO、WFH、半天 WIO、半天 WFH
- WIOE 例外日
- 公共假期
- 工作日/周末手动覆盖
- 周、月、年的 WIO 达标情况
- WiFi SSID 匹配规则

应用是本地优先设计，不依赖服务器和账号系统。默认数据保存在用户本机，便于备份和迁移。

主导航包含五个页面：

- 日历
- 假期管理
- WIO统计
- 自动打卡配置
- 设置

## 2. 当前实现状态

已经实现：

- PySide6 主窗口和侧边栏导航。
- 自定义日历控件。
- 日历上月/下月日期颜色变淡。
- 假期类型新增、编辑、删除。
- 假期类型颜色配置。
- 假期类型是否影响 WIO 配置。
- 年度额度单独弹窗编辑。
- 编辑假期类型时不再直接修改历史年度额度。
- 请假记录新增和删除。
- 全天请假和半天请假。
- 同一天两个半天请假。
- 同一天半天请假加半天 WIO/WFH。
- 半天组合使用对角线三角形显示。
- WIO 统计按浮点天数计算。
- 周、月、年的 WIO 统计。
- 上一个/当前/下一个周期查看。
- 每个具体周期独立保存达标率。
- WIO 年度趋势图。
- WIO 每日明细表。
- 自动打卡配置页面。
- 当前 WiFi 检测。
- WiFi 匹配规则测试。
- 后台持续 WiFi 轮询。
- WiFi 连接时长自动累计到 `wifi_records`。
- 空白工作日先自动生成 WFH 标记。
- 达到每日阈值后，自动 WFH 升级为自动 WIO。
- 用户选择优先，自动监听不覆盖手动假期、WIOE、公共假期、WFH/WIO 或周末。
- 半天假可与自动 WIO 组合，并且只计半天 WIO。
- 基础系统托盘，关闭窗口时隐藏到托盘。
- 设置页面支持 Windows 开机自启动。
- 中文和英文翻译文件。
- 应用 logo 和 Windows `.ico` 图标。
- AGPL-3.0-only 开源协议。

尚未完全实现：

- 托盘状态详情。
- 数据导入/导出。
- 安装器脚本。

## 3. 技术栈

| 模块 | 技术 | 说明 |
|---|---|---|
| 语言 | Python 3.11+ | 应用主语言 |
| GUI | PySide6 | 原生 Windows 桌面 UI |
| 日历 | 自定义 `QCalendarWidget` 绘制 | 控制每个日期格子的颜色和半天形状 |
| 图表 | pyqtgraph | WIO 趋势图 |
| 数据库 | sqlite3 | 本地 SQLite 数据库 |
| 配置 | JSON + SQLite `app_config` | 兼容当前配置读写方式 |
| WiFi 查询 | Windows `netsh` | 用于读取当前 SSID |
| 打包 | PyInstaller | 生成 Windows EXE |
| 协议 | AGPL-3.0-only | 见 `LICENSE` |

## 4. 数据位置

默认数据目录：

```text
%USERPROFILE%\SuperCalenderData
```

数据库文件：

```text
supercalender.db
```

JSON 配置文件：

```text
config.json
```

开发或测试时可以通过环境变量切换数据目录：

```powershell
$env:SUPERCALENDER_DATA="D:\Temp\SuperCalenderData"
python main.py
```

## 5. 项目结构

```text
SuperCalender/
├── main.py
├── README.md
├── DESIGN.md
├── LICENSE
├── requirements.txt
├── super_calender/
│   ├── app.py
│   ├── database/
│   │   ├── connection.py
│   │   └── schema.py
│   ├── services/
│   │   ├── date_status.py
│   │   ├── leave_service.py
│   │   ├── startup_service.py
│   │   ├── wifi_monitor.py
│   │   ├── wifi_service.py
│   │   └── wio_engine.py
│   ├── ui/
│   │   ├── calendar_page.py
│   │   ├── leave_page.py
│   │   ├── main_window.py
│   │   ├── settings_page.py
│   │   ├── general_settings_page.py
│   │   ├── wio_page.py
│   │   ├── icons.py
│   │   ├── resources/
│   │   │   ├── icons/
│   │   │   └── i18n/
│   │   └── widgets/
│   │       ├── calendar_legend.py
│   │       ├── leave_calendar.py
│   │       ├── leave_dialog.py
│   │       ├── leave_type_dialog.py
│   │       ├── wio_chart.py
│   │       └── wio_status_card.py
│   └── utils/
│       ├── config.py
│       └── i18n.py
```

## 6. 数据模型

### 6.1 `leave_types`

保存假期类型。

关键字段：

- `name`：假期名称。
- `default_days`：默认年度额度，`NULL` 表示无上限。
- `color`：日历显示颜色。
- `carry_over`：是否允许结转。
- `carry_max`：最大结转天数。
- `affects_wio`：是否影响 WIO 统计。
- `is_public_holiday`：是否是公共假期类型。
- `sort_order`：排序。
- `is_builtin`：是否系统预置。

### 6.2 `leave_balances`

保存每个假期类型每一年的额度快照。

关键字段：

- `leave_type_id`
- `year`
- `total_days`
- `used_days`
- `carried_days`

设计原则：

- 年度额度和假期类型元信息分开编辑。
- 修改 2026 年额度不会影响 2025 年额度。
- 编辑假期类型名称、颜色、WIO 属性时，不直接改年度额度。

### 6.3 `leave_records`

保存实际请假记录。

关键字段：

- `leave_type_id`
- `start_date`
- `end_date`
- `total_days`
- `is_half_day`
- `reason`

当前 UI 主要创建单日记录。半天请假使用：

```text
total_days = 0.5
is_half_day = 1
```

### 6.4 `day_types`

保存日历上某一天的主显示状态。

支持的 `type`：

- `workday`
- `weekend`
- `leave`
- `wio`
- `wfh`
- `wioe`
- `public_holiday`

关键字段：

- `date`
- `type`
- `leave_type_id`
- `is_half_day`
- `reason`

说明：

`day_types` 是日历显示的主要来源，但详细请假记录仍保存在 `leave_records`。这样可以支持“同一天半天 WIO/WFH 加半天请假”的组合。

### 6.5 `wifi_records`

用于保存 WiFi 自动打卡的累计结果。

关键字段：

- `date`
- `ssid`
- `total_minutes`

后台轮询会把匹配公司 WiFi 的时长累计到此表。自动打卡逻辑按每日阈值读取累计分钟数，决定是否把当天从自动 WFH 升级为自动 WIO。

### 6.6 `attendance_records`

每日出勤快照和自动/手动标记保护表。

当前 WIO 计算主要基于 `day_types` 和 `leave_records`。`attendance_records` 用来保存 `wifi_hours`，并通过 `is_auto` / `is_manual` 区分自动监听生成的标记和用户手动选择，避免后台轮询覆盖用户选择。

### 6.7 `app_config`

SQLite key-value 配置表。

常见键：

- `language`
- `wio_target_rate_weekly`
- `wio_target_rate_monthly`
- `wio_target_rate_yearly`
- `wio_daily_hours_threshold`
- `wifi_rules`

目前自动打卡设置会同时写入 JSON 配置和 SQLite `app_config`，避免不同模块读取来源不一致。

## 7. 日历设计

日历页面由 `LeaveCalendarWidget` 实现。

主要职责：

- 加载当前可见月份范围的数据。
- 绘制每个日期格子的背景色。
- 对上个月/下个月日期做变淡处理。
- 高亮今天。
- 用对角线三角形绘制半天组合。
- 右键菜单支持请假、WIO、WFH、半天 WIO、半天 WFH、WIOE、公共假期、工作日覆盖、清除标记。

半天显示规则：

- 一个半天假：显示一个三角形。
- 两个半天假：显示两个不同颜色的三角形。
- 半天 WIO/WFH 加半天假：一个三角形表示出勤，另一个三角形表示假期。

## 8. 假期管理设计

假期页面包含：

- 假期类型卡片列表。
- 请假记录表格。

假期类型卡片显示：

- 假期名称。
- 当前年度剩余额度和总额度。
- 是否允许结转。
- 是否影响 WIO。
- 日历颜色。
- 编辑额度按钮。
- 编辑类型按钮。
- 删除类型按钮。

相关弹窗：

- `LeaveDialog`：新增请假。
- `LeaveTypeDialog`：新增/编辑假期类型。
- `_BalanceDialog`：编辑某一年的年度额度。

关键行为：

- 新增假期类型时可以设置初始额度。
- 编辑假期类型时不修改额度。
- 编辑额度是独立窗口。
- 可以删除不再需要的假期类型。
- 删除假期类型会删除相关请假记录和日历标记。
- 同一天最多两个半天安排。
- 全天请假会替换当天已有半天假。

## 9. WIO 统计设计

WIO 计算在 `services/wio_engine.py`。

核心结果对象：

```python
WioResult(
    start_date,
    end_date,
    base_days,
    actual_days,
    rate,
    target_rate,
    min_required,
    status,
    remaining_needed,
    remaining_workdays,
)
```

基数 `base_days` 规则：

- 自然周末不计入。
- 被设为工作日的周末计入。
- WIOE 不计入。
- 公共假期不计入。
- `affects_wio=True` 的全天假扣 1 天。
- `affects_wio=True` 的半天假扣 0.5 天。
- `affects_wio=False` 的假期不扣基数。

实际到岗 `actual_days` 规则：

- 全天 WIO 计 1 天。
- 半天 WIO 计 0.5 天。
- WFH 计入基数，但不计入 WIO 到岗。
- 半天 WFH 可以和半天请假共存，但不增加 WIO 到岗天数。

达标率：

```text
rate = actual_days / base_days * 100
```

如果基数为 0，则视为 100%。

达标率设置：

- 默认 40%。
- 周、月、年分别保存。
- 每个具体周期也可以单独覆盖。
- 例如：`wio_target_rate_monthly_2026-05-01`。

## 10. 自动打卡配置设计

自动打卡相关实现：

- `services/wifi_monitor.py`
- `services/wifi_service.py`
- `ui/settings_page.py`

支持匹配模式：

| 模式 | 逻辑 |
|---|---|
| `exact` | `ssid == pattern` |
| `prefix` | `ssid.startswith(pattern)` |
| `suffix` | `ssid.endswith(pattern)` |
| `contains` | `pattern in ssid` |
| `regex` | `re.fullmatch(pattern, ssid)` |

自动打卡配置页功能：

- 添加规则。
- 删除规则。
- 编辑匹配模式、SSID 内容、备注。
- 测试单条规则。
- 测试全部规则。
- 设置每日最低连接时长。

自动打卡状态机：

- 空白工作日先写入自动 WFH。
- 当天匹配 WiFi 的累计时长达到每日阈值后，自动 WFH 升级为自动 WIO。
- 用户已经选择假期、WIOE、公共假期、手动 WFH/WIO 或周末时，自动监听不覆盖。
- 当天存在半天假时，WiFi 达标后只生成半天 WIO，WIO 统计中也只计 0.5 天。
- 全天假、两个半天假或自然周末不会被自动打卡改写。

当前限制：

- 可以检测当前 SSID。
- 可以测试规则是否匹配当前 SSID。
- 后台轮询间隔为 60 秒。
- 为避免电脑睡眠后一次性补记过多时长，单次轮询最多累计两个轮询周期。
- 自动 WFH/WIO 只作用于空白工作日或半天假组合，不覆盖用户已有选择。

## 11. 应用设置设计

应用级设置相关实现：

- `services/startup_service.py`
- `ui/general_settings_page.py`

设置页功能：

- 查看和切换 Windows 开机自启动。
- 使用当前用户 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`，不需要管理员权限。
- 开机自启动使用自绘开关控件展示开启/关闭状态。

## 12. 国际化设计

翻译文件：

```text
super_calender/ui/resources/i18n/zh_CN.json
super_calender/ui/resources/i18n/en_US.json
```

应用使用 `utils/i18n.py` 中的 JSON 翻译 helper。页面在语言切换时通过 `on_language_changed` 刷新可见文案。

## 13. 图标设计

图标资源：

```text
super_calender/ui/resources/icons/app.svg
super_calender/ui/resources/icons/app.png
super_calender/ui/resources/icons/app.ico
```

`ui/icons.py` 负责加载图标。

图标用于：

- `QApplication`
- 主窗口标题栏/任务栏
- 侧边栏品牌区域

`.ico` 包含多个尺寸：

- 16
- 32
- 48
- 64
- 128
- 256

## 14. 打包设计

### 14.1 安装依赖

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 14.2 打包前运行一次

```powershell
python main.py
```

确认 UI、图标和翻译文件都正常后再打包。

### 14.3 生成单文件 EXE

在项目根目录执行：

```powershell
python -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name "SuperCalender" `
  --icon "super_calender\ui\resources\icons\app.ico" `
  --add-data "super_calender\ui\resources;super_calender\ui\resources" `
  --hidden-import "PySide6.QtSvg" `
  --hidden-import "pyqtgraph" `
  main.py
```

生成结果：

```text
dist\SuperCalender.exe
```

测试：

```powershell
.\dist\SuperCalender.exe
```

### 14.4 为什么资源路径这样写

代码中资源是按包路径读取的：

```python
Path(__file__).parent / "ui" / "resources"
```

所以 PyInstaller 必须把资源放到：

```text
super_calender\ui\resources
```

Windows 上 `--add-data` 的格式是：

```text
源路径;目标路径
```

### 14.5 可选安装器

后续可以增加 Inno Setup 安装器。安装器主要做这些事：

- 复制 `dist\SuperCalender.exe` 到安装目录。
- 创建开始菜单快捷方式。
- 创建桌面快捷方式。
- 可选：引导用户开启应用内的开机自启动。

当前仓库还没有安装器脚本。

## 15. 后续路线图

建议下一步：

1. 增加托盘状态详情。
2. 增加数据导入/导出。
3. 增加 Inno Setup 安装器。
4. 给 WIO 半天组合、假期额度、目标达标率补测试。

## 16. 设计原则

- 数据本地保存，便于备份。
- 用户手动标记优先，自动识别作为辅助。
- 假期类型和 WIO 规则都要可配置。
- WIO 统计保持透明，可随规则重新计算。
- 不引入账号系统和云依赖。
- UI 保持信息密度，但不要牺牲可读性。
