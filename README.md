# NetMon - 网络连通性监控工具

一个用于监控和可视化网络连通性的工具集，包含路由器端监控脚本和本地可视化程序。

## 项目结构

```
netmon/
├── README.md                    # 本文件
├── requirements.txt             # Python依赖
├── config.yaml                  # 配置文件（需自行创建，.gitignore忽略）
├── config.example.yaml          # 配置模板
├── .gitignore                   # Git忽略文件
├── scripts/
│   └── router/
│       └── netlog-monitor.sh    # 路由器监控脚本
├── netmonviz/                   # Python可视化包
│   ├── __init__.py
│   ├── __main__.py              # CLI入口
│   ├── config_loader.py         # 配置加载模块
│   ├── download.py              # 日志下载模块
│   ├── log_parser.py            # 日志解析模块
│   └── visualizer.py            # 可视化模块
├── data/                        # 数据目录
│   └── net_status.log           # 下载的日志文件
└── output/                      # 输出目录
    └── *.html                   # 生成的可视化报告
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置

复制配置模板并修改：

```bash
cp config.example.yaml config.yaml
# 编辑 config.yaml，填入您的路由器信息
```

配置文件示例：

```yaml
# 远程设备配置（路由器）
remote:
  host: "192.168.31.1"           # 路由器IP地址
  user: "root"                    # SSH用户名
  password: "your_password"       # SSH密码
  path: "/data/netlog/net_status.log"  # 远程日志路径

# 本地配置
local:
  data_dir: "./data"              # 本地数据目录
  output_dir: "./output"          # 输出目录
  log_file: "net_status.log"      # 日志文件名
```

### 3. 在路由器上部署监控脚本

将 [`scripts/router/netlog-monitor.sh`](scripts/router/netlog-monitor.sh) 复制到路由器：

```bash
scp scripts/router/netlog-monitor.sh root@192.168.31.1:/data/netlog/
ssh root@192.168.31.1 "chmod +x /data/netlog/netlog-monitor.sh"
```

在路由器上启动监控（建议添加到开机启动）：

```bash
/data/netlog/netlog-monitor.sh &
```

### 4. 下载日志并生成可视化

```bash
# 下载最新日志并生成可视化
python -m netmonviz

# 指定日期查看
python -m netmonviz -D 2026-03-20

# 仅显示统计信息
python -m netmonviz --stats

# 生成后自动打开浏览器
python -m netmonviz --open
```

## 使用说明

### 命令行参数

```
python -m netmonviz [选项] [日志文件路径]

选项:
  -o, --output FILE       输出HTML文件路径
  -t, --title TITLE       图表标题
  --stats                 仅显示统计信息
  -D, --date DATE         指定日期 (YYYY-MM-DD)
  --open                  生成后在浏览器中打开
  --no-download           跳过下载步骤
  -h, --help              显示帮助信息
```

### 日志格式

监控脚本生成的日志格式：

```
2026-03-20 08:30:00 START
2026-03-20 08:30:05 up
2026-03-20 09:15:23 down
2026-03-20 09:16:45 up
```

- `START` - 监控开始
- `up` - 网络连接正常
- `down` - 网络连接断开

## 工作原理

1. **路由器端**：[`netlog-monitor.sh`](scripts/router/netlog-monitor.sh) 通过读取LED状态判断网络连通性，记录到 `/data/netlog/net_status.log`

2. **下载**：本地程序通过SSH/SCP从路由器下载日志文件到 [`data/`](data/) 目录

3. **解析**：[`log_parser.py`](netmonviz/log_parser.py) 解析日志，计算在线/离线时长

4. **可视化**：[`visualizer.py`](netmonviz/visualizer.py) 生成交互式HTML图表，支持：
   - 单日24小时时间轴视图
   - 多日总览视图
   - 时间密度缩放
   - 鼠标悬停查看详情

## 依赖

- Python 3.7+
- PyYAML
- sshpass（可选，用于自动密码认证）

## 安全提示

⚠️ **重要**：`config.yaml` 包含敏感信息（SSH密码），已添加到 `.gitignore`，请勿提交到版本控制！

## 许可证

MIT License
