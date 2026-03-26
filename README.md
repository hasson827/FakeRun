# FakeRun - 工程化 iOS 虚拟跑步工具

基于 [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) 的现代化 iOS 虚拟跑步解决方案。

## 特性

- 🏃 **多种跑步模式**：匀速、变速、间歇、渐进
- 📍 **多种路线格式**：JSON、GPX、CSV、TXT（自动检测）
- 📊 **实时统计**：距离、时间、配速、卡路里
- 🎯 **工程化设计**：模块化架构、类型安全、完善的错误处理
- 💻 **现代化 CLI**：基于 Typer + Rich，美观易用
- 🗺️ **坐标转换**：自动转换百度坐标到 WGS-84
- 🔧 **可扩展**：易于添加新的配速策略和功能

## 系统要求

- Python 3.10+
- macOS / Windows / Linux
- iOS 17+ 设备（已开启开发者模式）
- iTunes (Windows) / usbmuxd (Linux)

## 安装

```bash
# 创建 conda 环境
conda create -n fakerun python=3.12
conda activate fakerun

# 安装 FakeRun
pip install -e .

# 或使用 uv
uv pip install -e .
```

## 快速开始

### 最简单的方式（推荐）

```bash
# 1. 直接使用默认配置（读取 config.yaml，默认使用 HNroute.txt）
sudo fakerun run

# 2. 或者覆盖某些参数
sudo fakerun run -s 3.0 -m interval
```

### 详细步骤

#### 1. 创建示例路线

```bash
fakerun init my_route --lat 39.9042 --lng 116.4074 --radius 100
```

#### 2. 验证路线

```bash
fakerun validate HNroute.txt
```

#### 3. 开始跑步

```bash
# 方式 1: 无参数（自动使用 config.yaml 中的配置）
sudo fakerun run

# 方式 2: 指定路线
sudo fakerun run -r HNroute.txt

# 方式 3: 完整参数
sudo fakerun run -r HNroute.txt -s 2.5 -m constant --no-loop
```

## 使用指南

### CLI 命令详解

#### 1. init - 创建示例路线

创建一个圆形测试路线：

```bash
# 创建默认路线（北京天安门附近，100米半径）
fakerun init

# 创建自定义路线
fakerun init my_route --lat 39.9042 --lng 116.4074 --radius 200

# 创建绍兴路线（使用 HNroute 附近坐标）
fakerun init shaoxing --lat 30.5280 --lng 120.7336 --radius 100
```

**提示**: 创建路线后，修改 `config.yaml` 中的 `route.file` 指向你的路线文件，即可使用 `sudo fakerun run` 直接运行。

#### 2. validate - 验证路线

验证路线文件格式是否正确：

```bash
# 验证 JSON 路线
fakerun validate my_route.json

# 验证 HNroute.txt（原项目格式）
fakerun validate HNroute.txt

# 验证 GPX 路线
fakerun validate route.gpx
```

#### 3. run - 开始虚拟跑步

**基本用法：**

```bash
# 使用默认路线 (route.json)，速度 3.3 m/s，循环模式
sudo fakerun run

# 指定路线和速度（推荐）
sudo fakerun run -r HNroute.txt -s 2.5

# 完整参数示例
sudo fakerun run \
  -r HNroute.txt \           # 路线文件
  -s 2.5 \                   # 速度 2.5 m/s（约 9 km/h）
  -m constant \              # 配速模式
  --no-loop \                # 不循环（只跑一圈）
  --refresh 1.0              # 面板每秒刷新
```

**配速模式选项：**

| 模式 | 说明 | 示例 |
|------|------|------|
| `constant` | 固定配速（±5%波动） | `-m constant` |
| `variable` | 变速跑（随机变化） | `-m variable` |
| `interval` | 间歇跑（5秒快跑/5秒慢跑） | `-m interval` |
| `progressive` | 渐进加速（热身→稳定→冲刺） | `-m progressive` |

**常用选项：**

```bash
# 不循环模式（只跑一圈）
sudo fakerun run -r HNroute.txt --no-loop

# 使用配置文件
sudo fakerun run -c config.yaml

# 调整面板刷新频率（默认1秒）
sudo fakerun run -r HNroute.txt --refresh 0.5  # 每0.5秒刷新
sudo fakerun run -r HNroute.txt --refresh 5.0  # 每5秒刷新
```

#### 4. test-pace - 测试配速策略

**在不连接设备的情况下测试速度变化：**

```bash
# 测试所有模式
fakerun test-pace all --duration 20

# 测试特定模式
fakerun test-pace constant    # 固定配速
fakerun test-pace variable    # 变速跑
fakerun test-pace interval    # 间歇跑
fakerun test-pace progressive # 渐进加速

# 调整测试时间（默认20秒，范围5-120秒）
fakerun test-pace interval --duration 30
```

#### 5. convert - 转换路线格式

```bash
# JSON 转 GPX（用于导入其他应用）
fakerun convert route.json route.gpx

# GPX 转 JSON
fakerun convert route.gpx route.json
```

### 速度参考表

| 速度 (m/s) | km/h | 配速 (min/km) | 说明 |
|-----------|------|--------------|------|
| 1.0 | 3.6 | 16:40 | 慢走 |
| 2.0 | 7.2 | 08:20 | 快走/慢跑 |
| 2.5 | 9.0 | 06:40 | 轻松跑（推荐） |
| 3.0 | 10.8 | 05:33 | 中等强度 |
| 3.3 | 11.9 | 05:03 | 标准跑步 |
| 4.0 | 14.4 | 04:10 | 快跑 |
| 5.0 | 18.0 | 03:20 | 冲刺 |

### 实时统计面板

跑步时会显示实时更新的面板：

```
┏━━━━━━━━━━━━ 跑步实时统计 ━━━━━━━━━━━━┓
┃                                       ┃
┃  总距离:      123.4 m                 ┃
┃  总时间:      00:00:45                ┃
┃  当前配速:    06:12 min/km            ┃
┃  当前速度:    9.62 km/h               ┃
┃  最大速度:    10.15 km/h              ┃
┃  完成圈数:    0                       ┃
┃  当前第几圈:  1                       ┃
┃                                       ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
```

### 完整示例流程

**示例 1: 最简单的方式（推荐）**

```bash
# 确保 HNroute.txt 存在，且 config.yaml 中 route.file 设置为 "HNroute.txt"
# 然后直接运行（自动读取 config.yaml 中的所有配置）：
sudo fakerun run

# 或者只覆盖速度参数，其他使用配置文件的默认值：
sudo fakerun run -s 3.0

# 或者覆盖多个参数：
sudo fakerun run -s 3.0 -m interval --no-loop
```

**示例 2: 使用 HNroute.txt 跑步（显式指定参数）**

```bash
# 1. 验证路线
fakerun validate HNroute.txt

# 2. 先测试配速模式
fakerun test-pace constant --duration 10

# 3. 开始跑步（速度 2.5 m/s，只跑一圈）
sudo fakerun run -r HNroute.txt -s 2.5 -m constant --no-loop
```

**示例 4: 间歇跑训练**

```bash
# 测试间歇跑模式
fakerun test-pace interval --duration 20

# 开始间歇跑训练
sudo fakerun run -r HNroute.txt -s 3.0 -m interval --no-loop
```

**示例 5: 使用自定义配置文件**

编辑 `config.yaml`:
```yaml
device_timeout: 30
auto_reconnect: true

pace:
  mode: interval  # 间歇跑模式
  base_speed: 3.0

route:
  file: "HNroute.txt"
  loop: false     # 不循环

enable_stats: true
log_level: INFO
user_weight: 70  # 用于卡路里计算
```

运行:
```bash
sudo fakerun run -c config.yaml
```

### 配置文件 (config.yaml)

当运行 `sudo fakerun run` **不带任何参数**时，会自动读取当前目录的 `config.yaml`：

```yaml
# FakeRun 配置文件
# 当运行 `sudo fakerun run` 不带参数时，会自动读取此文件

# 设备配置
device_timeout: 30
auto_reconnect: true

# 跑步配置
pace:
  mode: constant          # constant, variable, interval, progressive
  base_speed: 2.5         # m/s (推荐 2.0-3.5)
  variation: 0.5

route:
  file: "HNroute.txt"     # 默认路线文件
  format: auto            # auto, json, gpx, csv, txt
  loop: false             # 默认不循环，只跑一圈
  interpolation_interval: 0.2

# 面板刷新频率（秒）
refresh_rate: 1.0

# GPS 噪声模拟（让跑步更真实）
gps_noise:
  enabled: true
  meters: 3.0             # 噪声范围（米）

# 统计配置
enable_stats: true
auto_pause: true
auto_pause_threshold: 10

# 日志配置
log_level: INFO
# log_file: "fakerun.log"

# 用户配置（可选，用于卡路里计算）
# user_weight: 70         # kg
```

## 项目结构

```
fakerun/
├── core/                 # 核心功能
│   ├── device_manager.py    # 设备管理
│   ├── location_simulator.py # 位置模拟
│   └── route_engine.py      # 路线引擎
├── models/               # 数据模型
│   ├── config.py            # 配置模型
│   ├── route.py             # 路线模型
│   └── stats.py             # 统计模型
├── services/             # 业务逻辑
│   ├── running_session.py   # 跑步会话
│   └── pace_strategies.py   # 配速策略
├── cli/                  # 命令行界面
│   └── main.py              # CLI 入口
└── utils/                # 工具函数
```

## 开发

```bash
# 安装开发依赖
pip install -e ".[dev]"

# 运行测试
pytest

# 代码检查
ruff check .
ruff format .
mypy fakerun

# 预提交钩子
pre-commit install
pre-commit run --all-files
```

## 与原项目的改进对比

| 方面 | iOSRealRun-cli-18 | FakeRun |
|------|-------------------|---------|
| pymobiledevice3 | 4.26.3 | 9.7.1 |
| 架构 | 简单脚本 | 分层架构 |
| 配置 | 简单 YAML | Pydantic 验证 |
| 类型注解 | 部分 | 完整 |
| 跑步模式 | 单一 | 4 种 |
| 路线格式 | JSON | JSON/GPX/CSV/TXT |
| 统计 | 无 | 完整统计 |
| 错误处理 | 基础 | 完善 |
| 测试 | 无 | pytest |
| CLI | 基础 | Rich/Typer |

## 故障排除

### 无法连接设备

```bash
# 检查设备是否被识别
python -m pymobiledevice3 lockdown info | head -5

# 重新配对设备
python -m pymobiledevice3 lockdown pair
```

**可能原因：**
- iPhone 未解锁或未点击"信任此电脑"
- 数据线连接不稳定
- 未开启开发者模式

### 隧道建立失败

- 确保使用 `sudo` 运行
- 确保开发者模式已开启（设置 → 隐私与安全性 → 开发者模式）
- 尝试重新插拔数据线

### 定位没有改变

- 检查 iPhone 定位服务是否开启（设置 → 隐私与安全性 → 定位服务）
- 在地图应用中查看蓝点位置
- 确保没有其他程序占用定位
- 尝试放大地图查看位置变化

### 程序卡住或无响应

- 按 `Ctrl+C` 终止程序
- 重新运行前确保之前的隧道进程已终止：
  ```bash
  pkill -f pymobiledevice3
  ```

### 配速异常（太快或太慢）

- 使用 `test-pace` 命令测试配速策略是否正常
- 检查路线文件是否正确（使用 `validate` 命令）
- 调整速度参数 `-s`（推荐 2.0-3.5 m/s）

## 注意事项

⚠️ **重要安全提示：**

1. **虚拟跑步会影响所有使用 GPS 的应用**，包括：
   - 地图导航
   - 运动健康应用（Keep、Nike Run、Strava 等）
   - 天气应用
   - 其他基于位置的服务

2. **建议在演示完成后立即恢复真实定位**，或重启手机

3. **跑步过程中请勿关闭终端**，否则可能无法恢复定位

4. **首次使用需要：**
   - 在 iPhone 上点击"信任此电脑"
   - 输入 iPhone 密码
   - 确保开发者模式已开启

## 许可证

MIT License

## 致谢

- 基于 [iOSRealRun-cli-18](https://github.com/BiancoChiu/iOSRealRun-cli-18) 重构
- 使用 [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) 进行设备通信
