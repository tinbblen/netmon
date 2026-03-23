#!/usr/bin/env python3
"""
自动重连管理器模块

提供指数退避重连策略。
"""

import time
import logging
import threading
from typing import Callable, Optional


class ReconnectManager:
    """
    自动重连管理器
    
    职责：
    - 监控连接状态
    - 实现指数退避重连策略
    - 限制最大重试次数
    - 提供状态回调
    """
    
    def __init__(
        self,
        max_retries: int = 10,
        initial_delay: float = 1.0,
        max_delay: float = 60.0,
        backoff_multiplier: float = 2.0,
        on_reconnect: Optional[Callable[[int], None]] = None,
        on_giveup: Optional[Callable[[], None]] = None
    ):
        """
        初始化重连管理器
        
        Args:
            max_retries: 最大重试次数
            initial_delay: 初始重连延迟（秒）
            max_delay: 最大重连延迟（秒）
            backoff_multiplier: 退避倍数
            on_reconnect: 重连回调，参数为重试次数
            on_giveup: 放弃重连回调
        """
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.backoff_multiplier = backoff_multiplier
        self.on_reconnect = on_reconnect
        self.on_giveup = on_giveup
        
        self._logger = logging.getLogger(__name__)
        self._retry_count = 0
        self._current_delay = initial_delay
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        
    def should_retry(self) -> bool:
        """检查是否应该重试"""
        with self._lock:
            return self._retry_count < self.max_retries
    
    def get_next_delay(self) -> float:
        """计算下次重连延迟"""
        with self._lock:
            delay = self._current_delay
            self._current_delay = min(
                self._current_delay * self.backoff_multiplier,
                self.max_delay
            )
            return delay
    
    def reset(self):
        """重置重连状态"""
        with self._lock:
            self._retry_count = 0
            self._current_delay = self.initial_delay
            self._stop_event.clear()
    
    def on_connection_success(self):
        """连接成功时调用"""
        with self._lock:
            if self._retry_count > 0:
                self._logger.info(f"重连成功（尝试 {self._retry_count} 次）")
            self.reset()
    
    def on_connection_failure(self) -> bool:
        """
        连接失败时调用
        
        Returns:
            是否应该继续重试
        """
        with self._lock:
            self._retry_count += 1
            
            if self._retry_count >= self.max_retries:
                self._logger.error(
                    f"达到最大重试次数 {self.max_retries}，放弃重连"
                )
                if self.on_giveup:
                    try:
                        self.on_giveup()
                    except Exception as e:
                        self._logger.error(f"放弃回调错误: {e}")
                return False
            
            delay = self._current_delay
            self._logger.warning(
                f"连接失败，{delay:.1f}秒后第 {self._retry_count} 次重试..."
            )
        
        if self.on_reconnect:
            try:
                self.on_reconnect(self._retry_count)
            except Exception as e:
                self._logger.error(f"重连回调错误: {e}")
        
        return True
    
    def wait_before_retry(self) -> bool:
        """
        等待重连间隔
        
        Returns:
            是否继续（未被停止）
        """
        delay = self.get_next_delay()
        
        # 分段等待以便响应停止信号
        waited = 0.0
        check_interval = 0.5
        
        while waited < delay:
            if self._stop_event.is_set():
                return False
            time.sleep(min(check_interval, delay - waited))
            waited += check_interval
        
        return not self._stop_event.is_set()
    
    def stop(self):
        """停止重连"""
        self._stop_event.set()
    
    def is_stopped(self) -> bool:
        """检查是否已停止"""
        return self._stop_event.is_set()
    
    def get_status(self) -> dict:
        """获取重连状态"""
        with self._lock:
            return {
                'retry_count': self._retry_count,
                'max_retries': self.max_retries,
                'current_delay': self._current_delay,
                'is_stopped': self._stop_event.is_set()
            }