#!/usr/bin/env python3
"""
实时同步服务主模块

协调SSH连接、流读取、日志写入和自动重连。
"""

import logging
import threading
import time
from dataclasses import dataclass
from typing import Optional, Callable, Dict, Any
from pathlib import Path

from .ssh_client import SSHClient, SSHConfig
from .stream_reader import TailStreamReader
from .log_writer import IncrementalLogWriter
from .reconnect_manager import ReconnectManager


@dataclass
class SyncServiceConfig:
    """同步服务配置"""
    # SSH配置
    host: str
    port: int = 22
    user: str = "root"
    password: Optional[str] = None
    
    # 路径配置
    remote_path: str = "/data/netlog/net_status.log"
    local_path: str = "./data/net_status.log"
    
    # 连接配置
    timeout: int = 30
    keepalive_interval: int = 30
    
    # 重连配置
    reconnect_enabled: bool = True
    max_retries: int = 10
    initial_delay: float = 1.0
    max_delay: float = 60.0
    
    # 写入配置
    buffer_size: int = 1024
    flush_interval: int = 5
    
    # 回调
    on_line: Optional[Callable[[str], None]] = None
    on_status_change: Optional[Callable[[str, Dict[str, Any]], None]] = None


class SyncService:
    """
    实时同步服务主类
    
    职责：
    - 协调SSH连接、流读取、日志写入
    - 管理连接生命周期
    - 处理自动重连
    - 提供服务状态查询
    """
    
    # 状态常量
    STATUS_DISCONNECTED = "disconnected"
    STATUS_CONNECTING = "connecting"
    STATUS_CONNECTED = "connected"
    STATUS_SYNCING = "syncing"
    STATUS_ERROR = "error"
    STATUS_STOPPED = "stopped"
    
    def __init__(self, config: SyncServiceConfig):
        """
        初始化同步服务
        
        Args:
            config: 同步服务配置
        """
        self.config = config
        self._logger = logging.getLogger(__name__)
        
        # 组件
        self._ssh_client: Optional[SSHClient] = None
        self._stream_reader: Optional[TailStreamReader] = None
        self._log_writer: Optional[IncrementalLogWriter] = None
        self._reconnect_manager: Optional[ReconnectManager] = None
        
        # 状态
        self._status = self.STATUS_DISCONNECTED
        self._status_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._sync_thread: Optional[threading.Thread] = None
        
        # 统计
        self._stats = {
            'lines_synced': 0,
            'start_time': None,
            'last_line_time': None
        }
        self._stats_lock = threading.Lock()
        
    def _set_status(self, status: str, **kwargs):
        """设置状态并触发回调"""
        with self._status_lock:
            old_status = self._status
            self._status = status
        
        if old_status != status:
            self._logger.info(f"状态变更: {old_status} -> {status}")
            if self.config.on_status_change:
                try:
                    info = {'old_status': old_status, **kwargs}
                    self.config.on_status_change(status, info)
                except Exception as e:
                    self._logger.error(f"状态回调错误: {e}")
    
    def get_status(self) -> str:
        """获取当前状态"""
        with self._status_lock:
            return self._status
    
    def is_running(self) -> bool:
        """检查服务是否运行中"""
        return self._sync_thread is not None and self._sync_thread.is_alive()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取同步统计"""
        with self._stats_lock:
            return self._stats.copy()
    
    def start(self):
        """启动同步服务"""
        if self.is_running():
            self._logger.warning("服务已在运行中")
            return
        
        self._stop_event.clear()
        self._sync_thread = threading.Thread(target=self._sync_loop, daemon=True)
        self._sync_thread.start()
        self._logger.info("同步服务已启动")
    
    def _sync_loop(self):
        """主同步循环"""
        # 初始化组件
        ssh_config = SSHConfig(
            host=self.config.host,
            port=self.config.port,
            user=self.config.user,
            password=self.config.password,
            timeout=self.config.timeout,
            keepalive_interval=self.config.keepalive_interval
        )
        
        self._ssh_client = SSHClient(ssh_config)
        self._log_writer = IncrementalLogWriter(
            self.config.local_path,
            buffer_size=self.config.buffer_size,
            flush_interval=self.config.flush_interval
        )
        
        if self.config.reconnect_enabled:
            self._reconnect_manager = ReconnectManager(
                max_retries=self.config.max_retries,
                initial_delay=self.config.initial_delay,
                max_delay=self.config.max_delay,
                on_reconnect=lambda n: self._set_status(
                    self.STATUS_CONNECTING,
                    retry_count=n
                ),
                on_giveup=lambda: self._set_status(self.STATUS_ERROR)
            )
        
        # 重置统计
        with self._stats_lock:
            self._stats['lines_synced'] = 0
            self._stats['start_time'] = time.time()
            self._stats['last_line_time'] = None
        
        # 连接循环
        while not self._stop_event.is_set():
            self._set_status(self.STATUS_CONNECTING)
            
            if self._ssh_client.connect():
                self._set_status(self.STATUS_CONNECTED)
                
                if self._reconnect_manager:
                    self._reconnect_manager.on_connection_success()
                
                # 打开日志文件
                if not self._log_writer.open():
                    self._logger.error("无法打开日志文件，停止服务")
                    break
                
                # 启动流读取
                self._stream_reader = TailStreamReader(
                    self._ssh_client,
                    self.config.remote_path,
                    line_callback=self._on_new_line,
                    error_callback=self._on_read_error
                )
                
                if not self._stream_reader.start():
                    self._logger.error("无法启动流读取器")
                    self._log_writer.close()
                    break
                
                self._set_status(self.STATUS_SYNCING)
                
                # 等待读取线程结束（连接断开）
                while self._stream_reader.is_running():
                    if self._stop_event.is_set():
                        break
                    time.sleep(0.5)
                
                # 清理
                self._stream_reader.stop()
                self._log_writer.close()
                
                if self._stop_event.is_set():
                    break
                
                # 尝试重连
                if self._reconnect_manager and self._reconnect_manager.on_connection_failure():
                    if not self._reconnect_manager.wait_before_retry():
                        break
                else:
                    break
            else:
                # 连接失败
                if self._reconnect_manager and self._reconnect_manager.on_connection_failure():
                    if not self._reconnect_manager.wait_before_retry():
                        break
                else:
                    break
        
        self._set_status(self.STATUS_STOPPED)
        self._logger.info("同步服务已停止")
    
    def _on_new_line(self, line: str):
        """处理新日志行"""
        # 写入本地文件
        if self._log_writer:
            self._log_writer.write(line)
        
        # 更新统计
        with self._stats_lock:
            self._stats['lines_synced'] += 1
            self._stats['last_line_time'] = time.time()
        
        # 触发用户回调
        if self.config.on_line:
            try:
                self.config.on_line(line)
            except Exception as e:
                self._logger.error(f"行回调错误: {e}")
    
    def _on_read_error(self, error: Exception):
        """处理读取错误"""
        self._logger.error(f"读取错误: {error}")
        self._set_status(self.STATUS_ERROR, error=str(error))
    
    def stop(self, timeout: float = 10.0):
        """
        停止同步服务
        
        Args:
            timeout: 等待服务停止的超时时间（秒）
        """
        self._logger.info("正在停止同步服务...")
        self._stop_event.set()
        
        # 停止重连管理器
        if self._reconnect_manager:
            self._reconnect_manager.stop()
        
        # 停止流读取器
        if self._stream_reader:
            self._stream_reader.stop()
        
        # 关闭日志写入器
        if self._log_writer:
            self._log_writer.close()
        
        # 断开SSH连接
        if self._ssh_client:
            self._ssh_client.disconnect()
        
        # 等待同步线程结束
        if self._sync_thread and self._sync_thread.is_alive():
            self._sync_thread.join(timeout=timeout)
            if self._sync_thread.is_alive():
                self._logger.warning("同步线程未能在超时时间内停止")
        
        self._logger.info("同步服务已停止")
    
    def __enter__(self):
        """上下文管理器入口"""
        self.start()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.stop()
        return False