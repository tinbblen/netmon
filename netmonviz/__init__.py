"""
网络连通性可视化工具包

提供网络监控日志的解析和可视化功能。
"""

__version__ = "1.0.0"
__author__ = "NetMon Team"

from .log_parser import (
    LogEntry,
    NetworkSession,
    parse_log_file,
    parse_log_files,
    group_into_sessions,
    get_file_duration_stats
)

from .visualizer import (
    TimeVisualizer,
    generate_visualization
)

from .config_loader import (
    load_config,
    get_remote_config,
    get_local_config,
    get_viz_config
)

__all__ = [
    'LogEntry',
    'NetworkSession',
    'parse_log_file',
    'parse_log_files',
    'group_into_sessions',
    'get_file_duration_stats',
    'TimeVisualizer',
    'generate_visualization',
    'load_config',
    'get_remote_config',
    'get_local_config',
    'get_viz_config'
]
