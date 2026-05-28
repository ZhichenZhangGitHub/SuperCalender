# SuperCalender

SuperCalender 是一个本地优先的 Windows 桌面应用，用来管理假期、日历标记和 WIO 出勤统计。它使用 Python、PySide6、SQLite 和 pyqtgraph 构建，数据默认保存在本机，不需要账号、服务器或云同步。

这个应用适合需要同时追踪年假、半天假、WIO/WFH、公共假期、WIOE 例外日和 WIO 达标率的人。

## 主要功能

- 日历视图：用颜色显示工作日、周末、请假、WIO、WFH、WIOE、公共假期。
- 假期类型管理：支持自定义名称、颜色、年度额度、结转规则、是否影响 WIO。
- 年度假期额度：每一种假期、每一年都可以单独编辑额度。
- 请假记录：支持全天和半天。
- 同一天两个半天：例如半天年假加半天 WIO，或者两个不同类型的半天假。
- 半天日历显示：用对角线三角形显示半天组合。
- WIO 统计：支持按周、按月、按年查看。
- WIO 周期切换：可以查看上一周/本周/下一周，上个月/本月/下个月，上一年/今年/下一年。
- WIO 达标率：默认 40%，每个具体周期可以单独保存，不互相影响。
- WIO 图表：显示年度月度趋势，图表固定尺寸，不会挤压下方明细。
- 每日明细：展示每一天的状态、标签和备注。
- 自动打卡配置：支持精确、前缀、后缀、包含、正则匹配 SSID。
- WiFi 测试：可以测试当前 WiFi 是否匹配某条规则或全部规则。
- WiFi 后台轮询：匹配公司 WiFi 时自动累计连接时长。
- WiFi 自动 WFH/WIO：空白工作日先自动视为 WFH，累计时长超过用户设置的小时数后自动改为 WIO。
- 用户选择优先：用户已经选择假期、WIOE、公共假期、WFH/WIO 或周末时，自动监听不会覆盖。
- 半天假组合：当天有半天假时，WiFi 达标后只自动统计半天 WIO。
- 系统托盘：点窗口 X 会隐藏到托盘，右键托盘图标可以显示主窗口或退出。
- 开机自启动：可在设置页面开启 Windows 登录后自动启动。
- 中英文界面：支持中文和英文 UI 文案。
- 本地 SQLite 数据库：默认保存在用户目录。
- 应用图标：包含 SVG、PNG、ICO 多格式图标。
- 开源协议：AGPL-3.0-only。

## 界面结构

- 日历：查看和标记每日请假、WIO、WFH、WIOE、公共假期和调休。
- 假期管理：管理假期类型、年度额度和请假记录。
- WIO统计：按周、月、年查看 WIO 达标情况和每日明细。
- 自动打卡配置：配置 WiFi 规则、每日最低连接时长和自动打卡行为。
- 设置：配置开机自启动等应用级选项。

## 当前状态

已经完成：

- 主窗口和侧边栏导航
- 日历页面
- 假期类型 CRUD
- 请假记录 CRUD
- 年度额度编辑
- 半天请假和半天 WIO/WFH
- 同一天半天组合显示和 WIO 计算
- WIO 统计引擎
- WIO 达标率按周期保存
- 自动打卡配置页面
- 当前 WiFi 检测和规则测试
- 后台持续 WiFi 轮询
- 自动累计 WiFi 连接时长并生成 WFH/WIO 记录
- 基础系统托盘和关闭到托盘
- 开机自启动设置
- 中英文翻译文件
- 应用图标

还没有完全完成：

- 托盘状态详情
- 安装器脚本
- 数据导入/导出页面

## 技术栈

- Python 3.11+
- PySide6
- SQLite
- pyqtgraph
- PyInstaller

## 本地运行

在项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

启动应用：

```powershell
python main.py
```

## 数据位置

默认数据目录：

```text
%USERPROFILE%\SuperCalenderData
```

测试时可以临时改到其他目录：

```powershell
$env:SUPERCALENDER_DATA="D:\Temp\SuperCalenderData"
python main.py
```

## 打包成 EXE

先安装依赖：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

然后在项目根目录执行：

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

运行测试：

```powershell
.\dist\SuperCalender.exe
```

## 打包注意事项

- Windows 下 PyInstaller 的 `--add-data` 使用分号分隔源路径和目标路径。
- 资源目标路径必须是 `super_calender\ui\resources`，因为代码会按包内相对路径加载图标和翻译文件。
- `--windowed` 会隐藏控制台窗口。
- `--onefile` 会生成单个 EXE，但启动速度会比目录模式稍慢。
- `build/`、`dist/` 和 `.spec` 文件已经被 `.gitignore` 忽略。

## 开源协议

本项目使用 AGPL-3.0-only 协议，详见 [LICENSE](LICENSE)。
