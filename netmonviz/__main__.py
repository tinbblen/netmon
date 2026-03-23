#!/usr/bin/env python3
"""
网络连通性可视化工具

一个用于可视化网络连通性日志的命令行工具。
支持解析 /data/netlog/net_status.log 格式的日志文件，
并生成 HTML 格式的可视化图表。

用法:
    python -m netmonviz [选项] <日志文件路径>

示例:
    python -m netmonviz /data/netlog/net_status.log
    python -m netmonviz -o output.html /data/netlog/net_status.log
    python -m netmonviz -t "我的网络监控" /data/netlog/net_status.log
"""

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List

from .log_parser import parse_log_files, group_into_sessions, get_file_duration_stats
from .visualizer import TimeVisualizer, generate_visualization
from .config_loader import get_local_config, get_viz_config, get_remote_config, get_sync_config

# 导入下载模块
try:
    from .download import download_file as run_download
except ImportError:
    # 如果无法导入，则定义一个简单的下载函数
    def run_download():
        print("⚠️  无法导入下载模块，请确保 download.py 存在于 netmonviz 目录")
        return False

# 导入同步模块
try:
    from .sync import SyncService, SyncServiceConfig
    HAS_SYNC = True
except ImportError as e:
    HAS_SYNC = False
    SYNC_IMPORT_ERROR = str(e)


def get_default_data_dir() -> str:
    """获取默认数据目录"""
    try:
        local_config = get_local_config()
        data_dir = local_config.get('data_dir', './data')
        # 转换为绝对路径
        if not os.path.isabs(data_dir):
            project_root = Path(__file__).parent.parent
            data_dir = str(project_root / data_dir)
        return data_dir
    except:
        return './data'


def get_default_output_dir() -> str:
    """获取默认输出目录"""
    try:
        local_config = get_local_config()
        output_dir = local_config.get('output_dir', './output')
        # 转换为绝对路径
        if not os.path.isabs(output_dir):
            project_root = Path(__file__).parent.parent
            output_dir = str(project_root / output_dir)
        return output_dir
    except:
        return './output'


def get_default_title() -> str:
    """获取默认标题"""
    try:
        viz_config = get_viz_config()
        return viz_config.get('default_title', '网络连通性图表')
    except:
        return '网络连通性图表'


def find_log_files(directory: str = "/data/netlog", pattern: str = "*.log") -> List[str]:
    """
    在指定目录中查找日志文件

    Args:
        directory: 要搜索的目录
        pattern: 文件名模式

    Returns:
        找到的日志文件路径列表
    """
    log_files = []
    dir_path = Path(directory)

    if not dir_path.exists():
        return log_files

    for file_path in dir_path.glob(pattern):
        if file_path.is_file():
            log_files.append(str(file_path))

    return sorted(log_files)


def print_stats(stats: dict):
    """打印统计信息"""
    print("\n" + "=" * 60)
    print("📊 网络连通性统计")
    print("=" * 60)

    print(f"\n汇总信息:")
    print(f"  监控会话数: {stats.get('sessions', 0)}")
    print(f"  总事件数: {stats.get('total_events', 0)}")

    total_duration = stats.get('total_duration', 0)
    if total_duration > 0:
        print(f"  总监控时间: {format_duration(total_duration)}")

    total_up = stats.get('total_up_duration', 0)
    total_down = stats.get('total_down_duration', 0)

    print(f"\n时间分布:")
    print(f"  ✅ 在线时间: {format_duration(total_up)} ({stats.get('uptime_ratio', 0) * 100:.1f}%)")
    print(f"  ❌ 离线时间: {format_duration(total_down)}")

    sessions_detail = stats.get('sessions_detail', [])
    if sessions_detail:
        print(f"\n会话详情:")
        print("-" * 60)

        for i, session in enumerate(sessions_detail, 1):
            start_time = session.get('start_time')
            start_str = start_time.strftime('%Y-%m-%d %H:%M:%S') if start_time else 'N/A'
            uptime = session.get('up_duration', 0)
            downtime = session.get('down_duration', 0)
            uptime_ratio = session.get('uptime_ratio', 0) * 100

            print(f"\n会话 {i}:")
            print(f"  开始时间: {start_str}")
            print(f"  事件数: {session.get('event_count', 0)}")
            print(f"  在线: {format_duration(uptime)} ({uptime_ratio:.1f}%)")
            print(f"  离线: {format_duration(downtime)}")

    print("\n" + "=" * 60)


def format_duration(seconds: float) -> str:
    """格式化持续时间"""
    if seconds < 60:
        return f"{seconds:.0f}秒"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}分钟"
    elif seconds < 86400:
        hours = seconds / 3600
        return f"{hours:.1f}小时"
    else:
        days = seconds / 86400
        return f"{days:.1f}天"


def run_sync_service():
    """运行实时同步服务"""
    if not HAS_SYNC:
        print("=" * 60)
        print("❌ 同步模块不可用")
        print("=" * 60)
        print()
        print("缺少依赖: paramiko")
        print()
        print("请安装依赖:")
        print("  pip install paramiko")
        print()
        print("或使用系统包管理器:")
        print("  Arch Linux: sudo pacman -S python-paramiko")
        print("  Ubuntu/Debian: sudo apt-get install python3-paramiko")
        print("  Fedora: sudo dnf install python3-paramiko")
        print("=" * 60)
        return 1
    
    # 获取配置
    remote_config = get_remote_config()
    local_config = get_local_config()
    sync_config = get_sync_config()
    
    local_path = os.path.join(
        local_config.get('data_dir', './data'),
        local_config.get('log_file', 'net_status.log')
    )
    
    # 创建同步服务配置
    config = SyncServiceConfig(
        host=remote_config.get('host', '192.168.31.1'),
        port=remote_config.get('port', 22),
        user=remote_config.get('user', 'root'),
        password=remote_config.get('password', ''),
        remote_path=remote_config.get('path', '/data/netlog/net_status.log'),
        local_path=local_path,
        timeout=sync_config.get('ssh', {}).get('timeout', 30),
        keepalive_interval=sync_config.get('ssh', {}).get('keepalive_interval', 30),
        reconnect_enabled=sync_config.get('reconnect', {}).get('enabled', True),
        max_retries=sync_config.get('reconnect', {}).get('max_retries', 10),
        initial_delay=sync_config.get('reconnect', {}).get('initial_delay', 1.0),
        max_delay=sync_config.get('reconnect', {}).get('max_delay', 60.0),
        buffer_size=sync_config.get('writer', {}).get('buffer_size', 1024),
        flush_interval=sync_config.get('writer', {}).get('flush_interval', 5),
        on_line=lambda line: print(f"📥 {line}"),
        on_status_change=lambda status, info: print(f"📡 状态: {status}")
    )
    
    print("=" * 60)
    print("🔄 启动实时同步服务")
    print("=" * 60)
    print(f"远程: {config.user}@{config.host}:{config.remote_path}")
    print(f"本地: {config.local_path}")
    print("-" * 60)
    print("按 Ctrl+C 停止服务")
    print("=" * 60)
    
    service = SyncService(config)
    
    try:
        service.start()
        
        # 主循环
        while service.is_running():
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n\n⚠️  收到停止信号，正在关闭...")
    finally:
        service.stop()
        
    print("✅ 同步服务已停止")
    return 0


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        prog='netmonviz',
        description='网络连通性可视化工具 - 将网络监控日志转换为可视化的HTML图表',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m netmonviz /data/netlog/net_status.log
  python -m netmonviz -o output.html /data/netlog/net_status.log
  python -m netmonviz -t "家庭网络监控" -o report.html /data/netlog/*.log
  python -m netmonviz --stats /data/netlog/net_status.log
  python -m netmonviz --sync              # 启动实时同步
        """
    )

    parser.add_argument(
        'files',
        nargs='*',
        help='日志文件路径（支持通配符）'
    )

    parser.add_argument(
        '-o', '--output',
        metavar='FILE',
        help='输出 HTML 文件路径'
    )

    parser.add_argument(
        '-t', '--title',
        metavar='TITLE',
        default=get_default_title(),
        help='图表标题（默认: 网络连通性图表）'
    )

    parser.add_argument(
        '--stats',
        action='store_true',
        help='仅显示统计信息，不生成 HTML'
    )

    parser.add_argument(
        '--dir', '-d',
        metavar='DIR',
        default=get_default_data_dir(),
        help='日志文件目录（默认: ./data）'
    )

    parser.add_argument(
        '--pattern',
        metavar='PATTERN',
        default='*.log',
        help='日志文件匹配模式（默认: *.log）'
    )

    parser.add_argument(
        '--open',
        action='store_true',
        help='生成后在浏览器中打开 HTML 文件'
    )

    parser.add_argument(
        '--date', '-D',
        metavar='DATE',
        help='指定日期查看（格式: YYYY-MM-DD），例如: 2026-03-20'
    )

    parser.add_argument(
        '--no-download',
        action='store_true',
        help='跳过下载步骤，直接使用本地文件'
    )

    parser.add_argument(
        '--sync', '-s',
        action='store_true',
        help='启动实时同步模式（通过SSH实时同步远程日志）'
    )

    parser.add_argument(
        '--version',
        action='version',
        version='%(prog)s 1.0.0'
    )

    args = parser.parse_args()
    
    # 处理实时同步模式
    if args.sync:
        return run_sync_service()

    # 确定要处理的文件
    filepaths = args.files if args.files else []
    
    # 获取默认数据目录和日志文件路径
    data_dir = get_default_data_dir()
    local_config = get_local_config()
    log_filename = local_config.get('log_file', 'net_status.log')
    default_log_path = os.path.join(data_dir, log_filename)

    # 如果没有指定文件，尝试从目录中查找
    if not filepaths:
        log_files = find_log_files(args.dir, args.pattern)
        if log_files:
            filepaths = log_files
        else:
            # 尝试默认路径
            if os.path.exists(default_log_path):
                filepaths = [default_log_path]
            else:
                print(f"错误: 没有找到日志文件")
                print(f"请指定日志文件路径或使用 --dir 参数指定目录")
                print(f"默认路径: {default_log_path}")
                sys.exit(1)

    # 先尝试下载文件（除非指定了 --no-download）
    if not args.no_download:
        print("🔄 正在尝试下载最新日志文件...")
        download_success = run_download()
        if download_success:
            print("✅ 下载成功")
        else:
            print("⚠️  下载失败，将使用本地现有文件")
    
    # 验证文件存在
    valid_files = []
    for filepath in filepaths:
        # 处理通配符
        import glob
        matched = glob.glob(filepath)
        if matched:
            valid_files.extend(matched)
        elif os.path.exists(filepath):
            valid_files.append(filepath)
        else:
            print(f"警告: 文件不存在 - {filepath}")

    if not valid_files:
        print("错误: 没有找到有效的日志文件")
        sys.exit(1)

    # 移除重复并排序
    valid_files = sorted(set(valid_files))

    print(f"📁 处理 {len(valid_files)} 个文件:")
    for f in valid_files:
        print(f"   - {f}")

    # 获取统计信息
    stats = get_file_duration_stats(valid_files)

    if args.stats:
        # 仅打印统计信息
        print_stats(stats)
        sys.exit(0)

    # 生成可视化
    output_html = args.output

    if not output_html:
        # 生成默认输出文件名
        output_dir = get_default_output_dir()
        os.makedirs(output_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_html = os.path.join(output_dir, f"netmonviz_{timestamp}.html")

    # 生成 HTML（支持日期过滤）
    html = generate_visualization(valid_files, output_html, args.title, target_date=args.date)
    
    # 如果指定了日期，显示提示
    if args.date:
        print(f"📅 正在显示日期: {args.date} 的数据")

    # 输出结果
    if output_html:
        print(f"\n✅ 已生成可视化图表: {output_html}")
        print(f"   文件大小: {os.path.getsize(output_html)} 字节")

    # 在浏览器中打开
    if args.open:
        import webbrowser
        import urllib.parse
        abs_path = os.path.abspath(output_html)
        url = f'file://{abs_path}'
        webbrowser.open(url)
        print(f"🌐 已在浏览器中打开")


if __name__ == '__main__':
    main()

