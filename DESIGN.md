# SuperCalender — 详细技术设计方案 v2

## 1. 概述

**SuperCalender** 是一款 Windows 桌面应用（Python + PySide6），面向公司员工，提供**假期日历管理**和基于 **WiFi 自动打卡的 WIO 出勤率统计**。数据全部存储在本地 SQLite，无账号系统，即开即用。支持中英文切换，打包为单个安装包，安装后自动创建桌面快捷方式。

---

## 2. 技术栈

| 层 | 技术 | 理由 |
|---|---|---|
| 语言 | Python 3.11+ | 用户指定 |
| GUI 框架 | PySide6 (Qt 6) | 原生 Windows 外观，系统托盘，日历控件 |
| 数据库 | sqlite3 | Python 内置，零配置，单文件 |
| 图表 | pyqtgraph | 原生 Qt，轻量 |
| WiFi 监控 | subprocess + netsh | Windows 原生命令 |
| 打包 | PyInstaller (onefile) | 输出为单个 EXE |
| 安装器 | Inno Setup | 安装包 + 桌面快捷方式 |
| i18n | Qt Linguist / 自建 JSON | 中英文切换 |

### 依赖清单

```
PySide6>=6.6
pyqtgraph>=0.13
pyinstaller>=6.0
```

---

## 3. 核心概念定义

### 3.1 假期分类

| 类型 | 说明 | 额度 | 结转 | 影响 WIO |
|---|---|---|---|---|
| **年假** | 法定年假 | 有上限 (如10天) | 可配置 | ✅ 算真假期（不统计WIO） |
| **事假** | 个人事务 | 有上限 | 不可结转 | ✅ 算真假期 |
| **病假** | 病假 | 有上限 | 不可结转 | ✅ 算真假期 |
| **公共假期** | 法定节假日（手动配置） | **无上限** | N/A | ✅ 算真假期 |
| **自定义假期** | 如「加班调休」「老板特批假」 | 可配置 | 可配置 | ❓ **用户可自由配置** |

### 3.2 `affects_wio` 字段含义

每种假期类型可由用户配置 `affects_wio`：

- **`affects_wio = True`**（真假期）：请假当天从 WIO 统计中排除（不纳入分子也不纳入分母）。
  - 例：年假、病假
- **`affects_wio = False`**（假假期）：请假当天仍纳入 WIO 统计（老板知道你请假，但 WIO 系统不认）。
  - 例：老板口头特批假、某些公司内部的加班调休

### 3.3 WIOE（Work In Office Exception）

公司指定的不统计 WIO 出勤率的特殊日期（如团建日、年会日）。这些日期从 WIO 计算基数中扣除。

---

## 4. 项目结构

```
SuperCalender/
├── main.py
├── super_calender/
│   ├── __init__.py
│   ├── app.py                      # QApplication 启动 & 托盘管理
│   │
│   ├── database/
│   │   ├── __init__.py
│   │   ├── connection.py           # SQLite 连接
│   │   ├── models.py               # 数据模型（dataclass / 原生 SQL）
│   │   └── repository.py           # CRUD 封装
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   ├── wifi_monitor.py         # QThread WiFi 监控
│   │   ├── attendance.py           # 出勤汇总计算
│   │   └── wio_engine.py           # WIO 达标率计算引擎
│   │
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── main_window.py          # 主窗口 + 导航
│   │   ├── calendar_page.py        # 日历页面（假期日历）
│   │   ├── leave_page.py           # 假期管理页面
│   │   ├── wio_page.py             # WIO 统计页面
│   │   ├── settings_page.py        # 设置页面
│   │   ├── tray_icon.py            # 系统托盘
│   │   ├── widgets/
│   │   │   ├── __init__.py
│   │   │   ├── leave_calendar.py   # 假期月历控件（彩色标注）
│   │   │   ├── leave_dialog.py     # 请假编辑弹窗（半天/全天）
│   │   │   ├── leave_type_dialog.py # 假期类型编辑弹窗
│   │   │   ├── wifi_rule_widget.py  # WiFi 规则可视化编辑
│   │   │   ├── wio_status_card.py  # WIO 达标状态卡片
│   │   │   ├── wio_chart.py        # WIO 趋势图
│   │   │   └── wifi_indicator.py   # WiFi 连接状态
│   │   └── resources/
│   │       ├── icons/
│   │       ├── i18n/
│   │       │   ├── zh_CN.json      # 中文翻译
│   │       │   └── en_US.json      # 英文翻译
│   │       └── style.qss
│   │
│   └── utils/
│       ├── __init__.py
│       ├── config.py               # 应用配置 (语言/WIO参数)
│       ├── i18n.py                 # 国际化工具
│       ├── workday.py              # 工作日计算
│       └── wifi_helper.py          # Windows WiFi 查询
│
├── installer/
│   └── setup.iss
├── requirements.txt
├── build.ps1
└── DESIGN.md
```

---

## 5. 数据库模型

### 5.1 ER 图

```
┌──────────────────────────┐
│       LeaveType          │  ← 假期类型（含自定义）
├──────────────────────────┤
│ PK id                    │
│    name                  │  "年假"/"事假"/"加班调休"…
│    default_days          │  年度额度 (NULL = 无上限，如公共假期)
│    color                 │  日历显示颜色 (#RRGGBB)
│    carry_over            │  是否允许结转
│    carry_max             │  最大结转天数
│    affects_wio           │  请假是否影响WIO统计
│    is_public_holiday     │  是否为公共假期类型
│    sort_order            │  排序
│    is_builtin            │  是否为系统预置（不可删除）
└────────────┬─────────────┘
             │
             │
┌────────────▼─────────────┐
│      LeaveBalance        │  ← 年度额度快照
├──────────────────────────┤
│ PK id                    │
│ FK leave_type_id         │
│    year                  │  年份
│    total_days            │  当年总额度
│    used_days             │  已用天数
│    carried_days          │  上年结转
│    updated_at            │
└──────────────────────────┘

┌──────────────────────────┐
│      LeaveRecord         │  ← 请假记录
├──────────────────────────┤
│ PK id                    │
│ FK leave_type_id         │
│    start_date            │
│    end_date              │
│    total_days            │  请假天数 (0.5 或 1.0 的整数倍)
│    is_half_day           │  半天假标记
│    reason                │  请假事由
│    created_at            │
└──────────────────────────┘

┌──────────────────────────┐
│      WioeDate            │  ← WIOE 不统计日期
├──────────────────────────┤
│ PK id                    │
│    date                  │  日期 (唯一)
│    reason                │  原因 ("公司团建"/"年会"…)
└──────────────────────────┘

┌──────────────────────────┐
│      WifiRecord          │  ← WiFi 连接原始日志
├──────────────────────────┤
│ PK id                    │
│    date                  │  日期
│    ssid                  │  连接WiFi名称
│    total_minutes         │  当日总连接时长(分钟)
│    updated_at            │
└──────────────────────────┘

┌──────────────────────────┐
│     AttendanceRecord     │  ← 每日出勤快照
├──────────────────────────┤
│ PK id                    │
│    date                  │  日期 (唯一)
│    status                │  PRESENT / LEAVE / WEEKEND / HOLIDAY / WIOE / ABSENT
│ FK leave_record_id       │  关联请假记录 (nullable)
│    wifi_hours            │  WiFi 连接时长(小时)
│    is_auto               │  是否 WiFi 自动打卡
│    note                  │
└──────────────────────────┘

┌──────────────────────────┐
│       AppConfig          │  ← 应用配置 (K-V)
├──────────────────────────┤
│ PK key                   │  "language" / "wio_min_days" / "wio_period" …
│    value                 │  JSON 值
└──────────────────────────┘
```

### 5.2 核心枚举

```python
class AttendanceStatus(enum.Enum):
    PRESENT = "present"     # WiFi 自动打卡到岗
    LEAVE = "leave"         # 请假
    WEEKEND = "weekend"     # 周末
    HOLIDAY = "holiday"     # 公共假期
    WIOE = "wioe"           # WIO Exception（不统计日）
    ABSENT = "absent"       # 缺勤（未打卡）

class WifiMatchMode(enum.Enum):
    EXACT = "exact"         # 完全匹配
    PREFIX = "prefix"       # 前缀匹配
    SUFFIX = "suffix"       # 后缀匹配
    CONTAINS = "contains"   # 包含匹配
    REGEX = "regex"         # 正则匹配

class WioPeriod(enum.Enum):
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"
    CUSTOM = "custom"
```

### 5.3 系统预置假期类型

```python
BUILTIN_LEAVE_TYPES = [
    {"name": "年假",       "default_days": 10, "carry_over": True,  "carry_max": 5,  "affects_wio": True,  "color": "#4CAF50", "is_public_holiday": False},
    {"name": "事假",       "default_days": 5,  "carry_over": False, "carry_max": 0,  "affects_wio": True,  "color": "#FF9800", "is_public_holiday": False},
    {"name": "病假",       "default_days": 5,  "carry_over": False, "carry_max": 0,  "affects_wio": True,  "color": "#F44336", "is_public_holiday": False},
    {"name": "公共假期",   "default_days": None,"carry_over": False, "carry_max": 0,  "affects_wio": True,  "color": "#9C27B0", "is_public_holiday": True},
]
# 用户可自行添加更多类型，每个类型的属性均可自定义
```

---

## 6. 日历颜色体系

日历不同日期使用不同颜色标注，一目了然：

| 日期类型 | 颜色 | 说明 |
|---|---|---|
| **普通工作日** | 白色 / 浅灰 | 正常上班日 |
| **到岗** (WiFi打卡) | 🟢 绿色 | 当天已通过 WiFi 自动打卡 |
| **缺勤** | 🔴 红色 | 工作日但未打卡 |
| **请假** | 🟡 黄色 | 已请真假期（affects_wio=True） |
| **假假期** | 🟠 橙色 | 已请假但 WIO 仍统计（affects_wio=False） |
| **公共假期** | 🟣 紫色 | 法定节假日 |
| **WIOE** | 🔵 蓝色 | 公司不统计 WIO 的特殊日期 |
| **周末** | ⬜ 深灰 | 周六/周日 |
| **今天** | 粗体边框 | 当前日期高亮 |
| **未来** | 浅色 | 尚未发生的日期 |

---

## 7. WIO 规则引擎

### 7.1 核心算法

```
对于选定的统计周期 (周/月/年/自定义)：

Step 1: 计算基数 (Base)
  Base = 周期内工作日总数
       - WIOE 日期数（公司明确不统计的日子）
       - 真假期天数（affects_wio=True 的请假天数）
       - 半天年假 × 0.5（从基数中扣半天）

  ── 注意：「假假期」（affects_wio=False）不扣除基数 ──

Step 2: 判定每日出勤
  For each 工作日 in 周期:
    IF 当日 WiFi 连接到公司网络时长 >= 阈值:
      标记为 PRESENT（到岗）
    ELIF 当日有真假期请假记录（affects_wio=True）:
      标记为 LEAVE（不纳入统计）
    ELIF 当日为 WIOE / 周末 / 公共假期:
      跳过
    ELSE:
      标记为 ABSENT（缺勤）

Step 3: 计算实际到岗天数
  Actual = COUNT(标记为 PRESENT)

Step 4: 判定达标
  达标率 = Actual / Base × 100%（Base 为 0 时，达标率 = 100%）
  达标 = Actual >= min_office_days

Step 5: 达标状态预测
  remaining_workdays = 周期剩余工作日 - 剩余真假期 - 剩余WIOE
  needed = min_office_days - Actual

  IF Actual >= min_office_days:
    🟢 绿色 - 已达标
  ELIF needed <= remaining_workdays:
    🟡 黄色 - 还差 {needed} 天，剩余全勤可达标
  ELSE:
    🔴 红色 - 还差 {needed} 天，即使全勤也无法达标
```

### 7.2 WIO 状态卡片 UI

```
┌─────────────────────────────────┐
│                                 │
│   📊 本月 WIO 出勤率            │
│                                 │
│        ╭───────────╮            │
│        │    85%    │  ← 仪表盘   │
│        │  ✅ 已达标 │            │
│        ╰───────────╯            │
│                                 │
│   到岗天数   17 / 20 天         │
│   最低要求   12 天              │
│   剩余工作日 5 天               │
│                                 │
│   ── 或 ──                      │
│                                 │
│   🟡 还差 3 天达标              │
│   剩余 5 个工作日全勤可达标     │
│                                 │
│   ── 或 ──                      │
│                                 │
│   🔴 还差 8 天达标              │
│   即使全勤也无法达标            │
│                                 │
└─────────────────────────────────┘
```

### 7.3 AppConfig 存储的 WIO 参数

```json
{
  "wifi_rules": [
    {"match_mode": "contains", "pattern": "CompanyWiFi", "description": "公司主WiFi"},
    {"match_mode": "regex",   "pattern": "^Office-.*-5G$", "description": "5G频段"}
  ],
  "wio_daily_hours_threshold": 4.0,
  "wio_min_office_days": 12,
  "wio_period": "monthly",
  "language": "zh_CN"
}
```

---

## 8. WiFi 监控服务

### 8.1 匹配模式（可视化配置界面）

```
┌─ WiFi 打卡规则 ────────────────────────────────────┐
│                                                     │
│  [+ 添加规则]                                       │
│                                                     │
│  ┌───────────────────────────────────────────────┐  │
│  │ 模式: [ 包含 ▾ ]   内容: [ CompanyWiFi    ]  │  │
│  │       │ 精确  │                              │  │
│  │       │ 前缀  │              [ 删除 ] [ 测试 ]│  │
│  │       │ 后缀  │                              │  │
│  │       │ 包含  │                              │  │
│  │       │ 正则  │                              │  │
│  │       └───────┘                              │  │
│  └───────────────────────────────────────────────┘  │
│                                                     │
│  ┌───────────────────────────────────────────────┐  │
│  │ 模式: [ 正则 ▾ ]   内容: [ ^Office-\dF$   ]  │  │
│  │                                [ 删除 ] [ 测试 ]│  │
│  └───────────────────────────────────────────────┘  │
│                                                     │
│  每日最低连接时长: [ 4.0 ] 小时                      │
│                                                     │
└─────────────────────────────────────────────────────┘
```

「测试」按钮实时检查当前连接的 WiFi 是否匹配该规则。

### 8.2 匹配逻辑

| 模式 | 示例 pattern | Python 逻辑 |
|---|---|---|
| 精确 | `CompanyWiFi` | `ssid == pattern` |
| 前缀 | `Company-` | `ssid.startswith(pattern)` |
| 后缀 | `-Office` | `ssid.endswith(pattern)` |
| 包含 | `Office` | `pattern in ssid` |
| 正则 | `^Office-\dF$` | `re.fullmatch(pattern, ssid)` |

### 8.3 后台实现

```python
class WifiMonitor(QThread):
    """每 60 秒轮询 WiFi 状态，累积连接时长"""

    def run(self):
        while self.running:
            ssid = get_current_ssid()        # 调用 netsh
            if any(match_rule(ssid, rule) for rule in rules):
                self.accumulate_minutes()    # 累加连接时长
            self.check_day_change()          # 跨天时写入 WifiRecord
            time.sleep(60)
```

---

## 9. UI 设计

### 9.1 主窗口 — 日历页

```
┌──────────────────────────────────────────────────────┐
│  SuperCalender                          [_][□][X]    │
├──────────┬───────────────────────────────────────────┤
│          │  2026年 5月              ◀  ▶  [ 今天 ]  │
│  📅 日历 │  ┌─────────────────────────────────────┐  │
│  🏖 假期 │  │ 一  二  三  四  五  六  日          │  │
│  📊 WIO  │  │             1   2   3   4           │  │
│  ⚙ 设置  │  │  5   6   7   8   9  10  11          │  │
│          │  │ 12  13  14  15  16  17  18          │  │
│          │  │ 19 🟢20 🟡21  22  23  24  25        │  │  🟢=到岗 🟡=请假
│          │  │ 26  27  28 🔵29  30  31             │  │  🔵=WIOE
│          │  └─────────────────────────────────────┘  │
│          │                                           │
│          │  ┌─── 图例 ──────────────────────────┐   │
│          │  │ 🟢 到岗  🟡 请假  🟣 公假  🔵 WIOE │   │
│          │  │ 🔴 缺勤  🟠 假假期  ⬜ 周末        │   │
│          │  └────────────────────────────────────┘   │
│          │                                           │
│          │  ┌──────────────┐  ┌──────────────────┐   │
│          │  │ 📊 本月 WIO  │  │ 🏖 假期余额       │   │
│          │  │  🟢 已达标   │  │ 年假 3/10 天     │   │
│          │  │  到岗 17/20  │  │ 事假 2/5 天      │   │
│          │  │  最低要求 12 │  │ 病假 0/5 天      │   │
│          │  └──────────────┘  └──────────────────┘   │
│          │                                           │
├──────────┴───────────────────────────────────────────┤
│  🟢 WiFi: CompanyWiFi · 今日已连接 3.2h  │  EN/中  │
└──────────────────────────────────────────────────────┘
```

### 9.2 假期管理页面

```
┌──────────────────────────────────────────────────────┐
│  假期管理                                            │
├──────────────────────────────────────────────────────┤
│  假期类型:  [ 年假 ▾ ]  [ 事假 ]  [ 病假 ]  [+ 新增] │
│                                                      │
│  ┌─ 年假 ───────────────────────────────────────┐   │
│  │  年度额度: 10 天                               │   │
│  │  已用: 3 天   剩余: 7 天                      │   │
│  │  允许结转: 是 · 最大结转: 5 天                │   │
│  │  影响 WIO: 是 (请假不计入WIO统计)             │   │
│  │  日历颜色: 🟡                                 │   │
│  │                              [ 编辑 ] [ 删除 ] │   │
│  └────────────────────────────────────────────────┘   │
│                                                      │
│  [+ 新增请假]                                        │
│  ┌──────────────────────────────────────────────┐   │
│  │ 日期   │ 类型   │ 天数 │ 事由        │ 操作  │   │
│  ├──────────────────────────────────────────────┤   │
│  │ 5/21   │ 年假   │  1天 │ 个人事务    │ 🗑    │   │
│  │ 5/28   │ 年假   │ 0.5天│ 上午看医生  │ 🗑    │   │
│  │ 6/3    │ 加班调休│ 1天 │ 调休       │ 🗑    │   │
│  └──────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────┘
```

### 9.3 请假弹窗

```
┌─────────────────────────────┐
│  新增请假                   │
├─────────────────────────────┤
│                             │
│  假期类型: [ 年假 ▾ ]       │
│                             │
│  日期: [ 2026-05-25 ]       │
│                             │
│  时长:  ○ 全天  ● 半天      │
│                             │
│  事由: [_________________]  │
│                             │
│         [ 取消 ] [ 确认 ]   │
└─────────────────────────────┘
```

### 9.4 新增/编辑假期类型弹窗

```
┌───────────────────────────────────┐
│  新增假期类型                     │
├───────────────────────────────────┤
│                                   │
│  名称: [ 加班调休            ]    │
│                                   │
│  年度额度: [ 5 ] 天               │
│  (0 = 无上限，用于公共假期)       │
│                                   │
│  允许结转: [ ✓ ]                  │
│  最大结转: [ 3 ] 天              │
│                                   │
│  影响 WIO: [ ✓ ]                 │
│  说明: 请假后是否从WIO统计中排除  │
│                                   │
│  日历颜色: [ 🟠 #FF9800 ▾ ]      │
│                                   │
│           [ 取消 ] [ 保存 ]       │
└───────────────────────────────────┘
```

### 9.5 WIO 统计页面

```
┌──────────────────────────────────────────────────────┐
│  WIO 出勤率统计                                      │
├──────────────────────────────────────────────────────┤
│  统计周期: [ 本周 ] [ 本月 ● ] [ 今年 ] [ 自定义 ]    │
│                                                      │
│  ┌─────────────┐  ┌──────────────┐  ┌─────────────┐  │
│  │   WIO 率    │  │  到岗天数    │  │  达标状态   │  │
│  │    85%      │  │  17 / 20     │  │  🟢 已达标  │  │
│  │             │  │  最低要求 12 │  │             │  │
│  └─────────────┘  └──────────────┘  └─────────────┘  │
│                                                      │
│  月度趋势图                                           │
│  ┌────────────────────────────────────────────────┐  │
│  │  ██▆▄▂▁                                        │  │
│  │  1月 2月 3月 4月 5月 6月 ...                    │  │
│  │  ── 达标线 (12天)                               │  │
│  └────────────────────────────────────────────────┘  │
│                                                      │
│  每日明细                                            │
│  ┌──────┬──────────┬──────────┬──────────┐          │
│  │ 日期 │ 状态     │ WiFi时长 │ 备注     │          │
│  ├──────┼──────────┼──────────┼──────────┤          │
│  │ 5/19 │ 🟢 到岗  │  8.5h    │          │          │
│  │ 5/20 │ 🟢 到岗  │  9.0h    │          │          │
│  │ 5/21 │ 🟡 请假  │    -     │ 年假     │          │
│  │ 5/22 │ 🔴 缺勤  │  1.2h    │ 未达标   │          │
│  └──────┴──────────┴──────────┴──────────┘          │
└──────────────────────────────────────────────────────┘
```

### 9.6 设置页面

```
┌──────────────────────────────────────────────────────┐
│  设置                                                │
├──────────────────────────────────────────────────────┤
│  ┌─ 语言 / Language ────────────────────────────┐   │
│  │  ○ 中文  ● English                            │   │
│  └────────────────────────────────────────────────┘   │
│                                                      │
│  ┌─ WiFi 打卡规则 ──────────────────────────────┐   │
│  │  [+ 添加规则]                                  │   │
│  │  ┌──────────────────────────────────────────┐ │   │
│  │  │ [包含 ▾] [CompanyWiFi       ] [测试][删除]│ │   │
│  │  │ [正则 ▾] [^Office-\dF$      ] [测试][删除]│ │   │
│  │  └──────────────────────────────────────────┘ │   │
│  │  每日最低时长: [ 4.0 ] 小时                    │   │
│  └────────────────────────────────────────────────┘   │
│                                                      │
│  ┌─ WIO 达标设置 ───────────────────────────────┐   │
│  │  统计周期: [ 按月 ▾ ]                          │   │
│  │  每月最少到岗天数: [ 12 ]                      │   │
│  │  半天年假扣减基数: [ ✓ ]                       │   │
│  └────────────────────────────────────────────────┘   │
│                                                      │
│  ┌─ WIOE 日期管理 ──────────────────────────────┐   │
│  │  [+ 添加]                                      │   │
│  │  ┌──────────────────────────────────────────┐ │   │
│  │  │ 2026-06-15 | 公司团建          | 删除    │ │   │
│  │  │ 2026-09-20 | 年会              | 删除    │ │   │
│  │  └──────────────────────────────────────────┘ │   │
│  └────────────────────────────────────────────────┘   │
│                                                      │
│  ┌─ 假期类型管理 ──────────────────────────────┐   │
│  │  [+ 新增假期类型]                              │   │
│  │  ┌──────────────────────────────────────────┐ │   │
│  │  │ 年假     |10天|可结转(5)|影响WIO|编辑 删 │ │   │
│  │  │ 事假     | 5天|不可结转 |影响WIO|编辑 删 │ │   │
│  │  │ 公共假期 |无上限|N/A    |影响WIO|编辑(锁)│ │   │
│  │  │ 加班调休 | 5天|可结转(3)|不影响 |编辑 删 │ │   │
│  │  └──────────────────────────────────────────┘ │   │
│  └────────────────────────────────────────────────┘   │
│                                                      │
│  ┌─ 数据管理 ──────────────────────────────────┐   │
│  │  [ 导出数据 (JSON) ]  [ 导入数据 ]            │   │
│  │  [ 清空所有数据 ]                              │   │
│  └────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────┘
```

### 9.7 系统托盘

```
┌──────────────────────────┐
│ 显示主窗口               │
│ ──────────────────────── │
│ 🟢 WiFi: CompanyWiFi     │
│    今日已连接 3.2h       │
│ 📊 本月 WIO: 85% 🟢已达标│
│ ──────────────────────── │
│ 退出                     │
└──────────────────────────┘
```

窗口关闭 → 最小化到系统托盘，后台持续监控 WiFi。

---

## 10. 国际化 (i18n)

### 10.1 结构

```
super_calender/ui/resources/i18n/
├── zh_CN.json
└── en_US.json
```

### 10.2 使用方式

```python
# utils/i18n.py
class I18n:
    _instance = None
    _lang = "zh_CN"
    _translations = {}

    @classmethod
    def t(cls, key: str, **kwargs) -> str:
        """获取翻译文本，支持插值"""
        text = cls._translations.get(key, key)
        return text.format(**kwargs) if kwargs else text

# 使用:
label.setText(I18n.t("wio.status.compliant"))
label.setText(I18n.t("wio.days_needed", count=3))
```

### 10.3 翻译示例

```json
// zh_CN.json
{
  "app.title": "SuperCalender",
  "nav.calendar": "日历",
  "nav.leave": "假期",
  "nav.wio": "WIO统计",
  "nav.settings": "设置",
  "wio.status.compliant": "已达标",
  "wio.status.yellow": "还差 {count} 天，剩余工作日全勤可达标",
  "wio.status.red": "还差 {count} 天，即使全勤也无法达标",
  "leave.type.annual": "年假",
  "leave.type.personal": "事假",
  "leave.type.sick": "病假",
  "leave.type.public_holiday": "公共假期",
  "leave.full_day": "全天",
  "leave.half_day": "半天",
  "wifi.match.exact": "精确",
  "wifi.match.prefix": "前缀",
  "wifi.match.suffix": "后缀",
  "wifi.match.contains": "包含",
  "wifi.match.regex": "正则"
}
```

```json
// en_US.json
{
  "app.title": "SuperCalender",
  "nav.calendar": "Calendar",
  "nav.leave": "Leave",
  "nav.wio": "WIO Stats",
  "nav.settings": "Settings",
  "wio.status.compliant": "Compliant",
  "wio.status.yellow": "Need {count} more days, achievable with full attendance",
  "wio.status.red": "Need {count} more days, impossible even with full attendance",
  "leave.type.annual": "Annual Leave",
  "leave.type.personal": "Personal Leave",
  "leave.type.sick": "Sick Leave",
  "leave.type.public_holiday": "Public Holiday",
  "leave.full_day": "Full Day",
  "leave.half_day": "Half Day",
  "wifi.match.exact": "Exact",
  "wifi.match.prefix": "Prefix",
  "wifi.match.suffix": "Suffix",
  "wifi.match.contains": "Contains",
  "wifi.match.regex": "Regex"
}
```

---

## 11. 打包方案

### 11.1 PyInstaller

```powershell
# build.ps1
pyinstaller `
  --onefile `
  --windowed `
  --name "SuperCalender" `
  --icon "super_calender/ui/resources/icons/app.ico" `
  --add-data "super_calender/ui/resources/i18n;resources/i18n" `
  --hidden-import "PySide6.QtNetwork" `
  main.py
```

### 11.2 Inno Setup 安装器（单安装包）

```iss
[Setup]
AppName=SuperCalender
AppVersion=1.0.0
DefaultDirName={autopf}\SuperCalender
DefaultGroupName=SuperCalender
OutputBaseFilename=SuperCalender_Setup
OutputDir=dist\installer
UninstallDisplayIcon={app}\SuperCalender.exe

[Files]
Source: "dist\SuperCalender.exe"; DestDir: "{app}"

[Icons]
Name: "{commondesktop}\SuperCalender"; Filename: "{app}\SuperCalender.exe"
Name: "{commonprograms}\SuperCalender"; Filename: "{app}\SuperCalender.exe"
Name: "{commonstartup}\SuperCalender"; Filename: "{app}\SuperCalender.exe"; \
  Parameters: "--minimized"

[Run]
Filename: "{app}\SuperCalender.exe"; Description: "启动 SuperCalender"; \
  Flags: nowait postinstall
```

---

## 12. 开发路线图

| 阶段 | 内容 | 优先级 |
|---|---|---|
| **Phase 1** | 项目骨架（PySide6 窗口、SQLite 初始化、i18n 框架、侧边导航） | P0 |
| **Phase 2** | 假期日历控件（自定义 QCalendarWidget，颜色标注，图例） | P0 |
| **Phase 3** | 假期类型管理（CRUD + 系统预置 + 自定义属性） | P0 |
| **Phase 4** | 请假记录（弹窗半天/全天 + 列表 + 余额自动扣减） | P0 |
| **Phase 5** | WiFi 监控服务（后台线程、规则匹配、WifiRecord） | P0 |
| **Phase 6** | WIO 规则引擎（核心计算 + 状态卡片 + 趋势图） | P1 |
| **Phase 7** | 设置页面（WiFi规则UI、WIO参数、WIOE、假期类型管理） | P1 |
| **Phase 8** | 系统托盘 + 开机自启 + 中英文完整翻译 | P2 |
| **Phase 9** | 打包 + 安装器 + 测试 | P2 |

---

## 13. 关键设计决策

1. **日历只显示假期状态，不显示个人事项** — 聚焦 WIO/假期管理场景，避免功能膨胀。
2. **`affects_wio` 字段让每个假期类型可独立配置** — 支持「老板知道但系统不认」的灵活场景。
3. **WIO 实时计算不预存** — 规则随时可调，实时计算保证数据一致性。
4. **WiFi 匹配规则可视化编辑** — 下拉选择模式 + 文本输入 + 实时测试按钮，降低配置门槛。
5. **纯本地 + 无账号** — 即开即用，数据文件可备份迁移。
6. **Qt 而非 Web 技术** — 系统托盘、原生日历、后台线程是桌面应用的刚需，Qt 提供最完整的原生支持。
