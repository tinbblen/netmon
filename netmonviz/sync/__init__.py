#!/usr/bin/env python3
"""
实时同步模块

提供通过SSH实时同步远程日志文件的功能。
"""

# 延迟导入，避免在缺少依赖时立即报错
def __getattr__(name):
    if name in ('SyncService', 'SyncServiceConfig'):
        from .sync_service import SyncService, SyncServiceConfig
        return SyncService if name == 'SyncService' else SyncServiceConfig
    elif name in ('SSHClient', 'SSHConfig'):
        from .ssh_client import SSHClient, SSHConfig
        return SSHClient if name == 'SSHClient' else SSHConfig
    elif name == 'TailStreamReader':
        from .stream_reader import TailStreamReader
        return TailStreamReader
    elif name == 'IncrementalLogWriter':
        from .log_writer import IncrementalLogWriter
        return IncrementalLogWriter
    elif name == 'ReconnectManager':
        from .reconnect_manager import ReconnectManager
        return ReconnectManager
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


__all__ = [
    'SyncService',
    'SyncServiceConfig',
    'SSHClient',
    'SSHConfig',
    'TailStreamReader',
    'IncrementalLogWriter',
    'ReconnectManager',
]