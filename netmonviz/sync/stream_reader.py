#!/usr/bin/env python3
"""
日志流读取器模块

通过SSH执行 tail -f 命令并实时读取输出。
"""

import logging
import threading
import time
from typing import Callable, Optional


class TailStreamReader:
    """
    日志流读取器
    
    职责：
    - 通过SSH执行 tail -f 命令
    - 实时读取新增日志行
    - 将数据推送到回调
    - 处理读取异常
    """
    
    def __init__(
        self,
        ssh_client,
        remote_path: str,
        line_callback: Callable[[str], None],
        error_callback: Optional[Callable[[Exception], None]] = None
    ):
        """
        初始化流读取器
        
        Args:
            ssh_client: SSH客户端实例
            remote_path: 远程日志文件路径
            line_callback: 每行数据的回调函数
            error_callback: 异常回调函数
        """
        self.ssh_client = ssh_client
        self.remote_path = remote_path
        self.line_callback = line_callback
        self.error_callback = error_callback
        self._logger = logging.getLogger(__name__)
        self._read_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._is_running = False
        self._lock = threading.Lock()
        
    def start(self) -> bool:
        """
        启动流读取
        
        Returns:
            是否成功启动
        """
        with self._lock:
            if self._is_running:
                self._logger.warning("流读取器已在运行中")
                return True
            
            self._stop_event.clear()
            
            try:
                # 使用 tail -F 选项（支持文件轮转）
                command = f"tail -F -n 0 {self.remote_path}"
                
                self._read_thread = self.ssh_client.execute_stream(
                    command,
                    line_callback=self._on_line,
                    error_callback=self._on_error
                )
                
                self._is_running = True
                self._logger.info(f"开始读取远程日志: {self.remote_path}")
                return True
                
            except Exception as e:
                self._logger.error(f"启动流读取失败: {e}")
                return False
    
    def _on_line(self, line: str):
        """处理新行"""
        if self._stop_event.is_set():
            return
        
        try:
            self.line_callback(line)
        except Exception as e:
            self._logger.error(f"行回调错误: {e}")
    
    def _on_error(self, error: Exception):
        """处理错误"""
        self._logger.error(f"读取流错误: {error}")
        
        with self._lock:
            self._is_running = False
        
        if self.error_callback:
            try:
                self.error_callback(error)
            except Exception:
                pass
    
    def stop(self, timeout: float = 5.0):
        """
        停止读取
        
        Args:
            timeout: 等待线程结束的超时时间（秒）
        """
        self._logger.debug("正在停止流读取器...")
        self._stop_event.set()
        
        with self._lock:
            self._is_running = False
            
            if self._read_thread and self._read_thread.is_alive():
                self._read_thread.join(timeout=timeout)
                if self._read_thread.is_alive():
                    self._logger.warning("流读取线程未能在超时时间内停止")
        
        self._logger.info("流读取器已停止")
    
    def is_running(self) -> bool:
        """检查是否正在运行"""
        with self._lock:
            if not self._is_running:
                return False
            
            # 检查线程状态
            if self._read_thread is None:
                return False
            
            return self._read_thread.is_alive()
    
    def wait(self, timeout: Optional[float] = None) -> bool:
        """
        等待读取线程结束
        
        Args:
            timeout: 超时时间（秒），None表示无限等待
            
        Returns:
            线程是否已结束
        """
        with self._lock:
            if self._read_thread is None:
                return True
            
            if not self._read_thread.is_alive():
                return True
        
        self._read_thread.join(timeout=timeout)
        return not self._read_thread.is_alive()