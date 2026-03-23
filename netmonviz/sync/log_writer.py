#!/usr/bin/env python3
"""
增量日志写入器模块

提供线程安全的日志文件写入功能。
"""

import os
import time
import logging
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional, List


class IncrementalLogWriter:
    """
    增量日志写入器
    
    职责：
    - 接收新日志行并写入本地文件
    - 管理文件句柄和缓冲区
    - 支持自动刷新和轮转
    - 线程安全写入
    """
    
    def __init__(
        self,
        local_path: str,
        buffer_size: int = 1024,
        flush_interval: int = 5,
        rotate_on_connect: bool = False
    ):
        """
        初始化日志写入器
        
        Args:
            local_path: 本地日志文件路径
            buffer_size: 缓冲区大小（行数）
            flush_interval: 自动刷新间隔（秒）
            rotate_on_connect: 连接时是否轮转日志
        """
        self.local_path = Path(local_path)
        self.buffer_size = buffer_size
        self.flush_interval = flush_interval
        self.rotate_on_connect = rotate_on_connect
        
        self._file: Optional[object] = None
        self._buffer: List[str] = []
        self._lock = threading.Lock()
        self._logger = logging.getLogger(__name__)
        self._last_flush = time.time()
        self._flush_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._is_open = False
        
    def open(self) -> bool:
        """
        打开日志文件
        
        Returns:
            是否成功打开
        """
        try:
            with self._lock:
                # 关闭已打开的文件
                self.close()
                
                # 确保目录存在
                self.local_path.parent.mkdir(parents=True, exist_ok=True)
                
                # 如果需要轮转
                if self.rotate_on_connect and self.local_path.exists():
                    self._rotate_file()
                
                # 追加模式打开
                self._file = open(self.local_path, 'a', encoding='utf-8', buffering=1)
                self._is_open = True
                self._last_flush = time.time()
                
                self._logger.info(f"日志文件已打开: {self.local_path}")
                
            # 启动自动刷新线程
            self._start_flush_thread()
            return True
            
        except Exception as e:
            self._logger.error(f"打开日志文件失败: {e}")
            return False
    
    def _rotate_file(self):
        """轮转旧日志文件"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_path = self.local_path.with_suffix(f'.{timestamp}.log')
            self.local_path.rename(backup_path)
            self._logger.info(f"日志已轮转: {backup_path}")
        except Exception as e:
            self._logger.error(f"轮转日志失败: {e}")
    
    def write(self, line: str) -> bool:
        """
        写入一行日志
        
        Args:
            line: 日志行内容
            
        Returns:
            是否成功写入缓冲区
        """
        with self._lock:
            if not self._is_open or self._file is None:
                self._logger.warning("日志文件未打开，无法写入")
                return False
            
            # 清理行尾换行符
            line = line.rstrip('\n\r')
            
            # 如果原始日志没有时间戳，添加当前时间戳
            # 简单判断：检查是否以20开头（年份）
            if not line or len(line) < 4 or not line[:4].isdigit() or not line.startswith('20'):
                timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                line = f"{timestamp} {line}"
            
            self._buffer.append(line)
            
            # 检查是否需要刷新
            if len(self._buffer) >= self.buffer_size:
                self._flush()
            
            return True
    
    def _flush(self):
        """刷新缓冲区到文件"""
        if not self._buffer or not self._file:
            return
        
        try:
            for line in self._buffer:
                self._file.write(line + '\n')
            self._file.flush()
            self._buffer.clear()
            self._last_flush = time.time()
        except Exception as e:
            self._logger.error(f"刷新日志失败: {e}")
    
    def _start_flush_thread(self):
        """启动定时刷新线程"""
        def flush_loop():
            while not self._stop_event.is_set():
                time.sleep(1)
                
                with self._lock:
                    if time.time() - self._last_flush >= self.flush_interval:
                        self._flush()
        
        self._flush_thread = threading.Thread(target=flush_loop, daemon=True)
        self._flush_thread.start()
        self._logger.debug("自动刷新线程已启动")
    
    def flush(self):
        """立即刷新缓冲区"""
        with self._lock:
            self._flush()
    
    def close(self):
        """关闭文件"""
        self._stop_event.set()
        
        # 等待刷新线程结束
        if self._flush_thread and self._flush_thread.is_alive():
            self._flush_thread.join(timeout=5)
        
        with self._lock:
            self._flush()
            
            if self._file:
                try:
                    self._file.close()
                except Exception as e:
                    self._logger.debug(f"关闭文件时出错: {e}")
                finally:
                    self._file = None
                    self._is_open = False
        
        self._logger.info("日志文件已关闭")
    
    def is_open(self) -> bool:
        """检查文件是否已打开"""
        with self._lock:
            return self._is_open and self._file is not None
    
    def get_stats(self) -> dict:
        """获取写入统计信息"""
        with self._lock:
            return {
                'buffered_lines': len(self._buffer),
                'is_open': self._is_open,
                'file_path': str(self.local_path),
                'last_flush': self._last_flush
            }