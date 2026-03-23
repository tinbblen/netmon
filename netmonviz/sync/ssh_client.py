#!/usr/bin/env python3
"""
SSH客户端管理模块

提供SSH连接管理和命令执行功能。
"""

import logging
import threading
import time
from dataclasses import dataclass
from typing import Optional, Callable, List

try:
    import paramiko
    HAS_PARAMIKO = True
except ImportError:
    HAS_PARAMIKO = False


@dataclass
class SSHConfig:
    """SSH配置数据类"""
    host: str
    port: int = 22
    user: str = "root"
    password: Optional[str] = None
    timeout: int = 30
    keepalive_interval: int = 30
    compress: bool = True


class SSHClient:
    """
    SSH客户端管理类
    
    职责：
    - 建立和维护SSH连接
    - 执行远程命令
    - 处理连接保活
    - 提供连接状态查询
    """
    
    def __init__(self, config: SSHConfig):
        if not HAS_PARAMIKO:
            raise ImportError(
                "paramiko is required for SSH sync. "
                "Install it with: pip install paramiko"
            )
        
        self.config = config
        self._client: Optional[paramiko.SSHClient] = None
        self._transport: Optional[paramiko.Transport] = None
        self._logger = logging.getLogger(__name__)
        self._lock = threading.Lock()
        
    def connect(self) -> bool:
        """建立SSH连接"""
        try:
            with self._lock:
                # 关闭旧连接
                self.disconnect()
                
                self._client = paramiko.SSHClient()
                self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                
                self._logger.info(
                    f"Connecting to {self.config.host}:{self.config.port} "
                    f"as {self.config.user}..."
                )
                
                self._client.connect(
                    hostname=self.config.host,
                    port=self.config.port,
                    username=self.config.user,
                    password=self.config.password,
                    timeout=self.config.timeout,
                    compress=self.config.compress,
                    look_for_keys=False,
                    allow_agent=False
                )
                
                # 配置保活
                self._transport = self._client.get_transport()
                self._transport.set_keepalive(self.config.keepalive_interval)
                
                self._logger.info(f"SSH连接成功: {self.config.host}:{self.config.port}")
                return True
                
        except paramiko.AuthenticationException as e:
            self._logger.error(f"SSH认证失败: {e}")
            return False
        except paramiko.SSHException as e:
            self._logger.error(f"SSH连接错误: {e}")
            return False
        except Exception as e:
            self._logger.error(f"SSH连接失败: {e}")
            return False
    
    def execute_stream(
        self, 
        command: str, 
        line_callback: Callable[[str], None],
        error_callback: Optional[Callable[[Exception], None]] = None
    ) -> threading.Thread:
        """
        执行命令并流式读取输出
        
        Args:
            command: 远程命令
            line_callback: 每行数据的回调函数
            error_callback: 异常回调函数
            
        Returns:
            读取线程对象
        """
        if not self.is_connected():
            raise ConnectionError("SSH未连接")
        
        def read_stream():
            try:
                stdin, stdout, stderr = self._client.exec_command(command)
                
                # 读取标准输出
                for line in stdout:
                    line = line.rstrip('\n\r')
                    if line:
                        try:
                            line_callback(line)
                        except Exception as e:
                            self._logger.error(f"行回调错误: {e}")
                
                # 检查错误输出
                err_output = stderr.read().decode('utf-8', errors='ignore')
                if err_output:
                    self._logger.warning(f"远程命令错误输出: {err_output}")
                    
            except Exception as e:
                self._logger.error(f"读取流错误: {e}")
                if error_callback:
                    try:
                        error_callback(e)
                    except Exception:
                        pass
        
        thread = threading.Thread(target=read_stream, daemon=True)
        thread.start()
        return thread
    
    def execute(self, command: str) -> tuple:
        """
        执行命令并返回结果
        
        Args:
            command: 远程命令
            
        Returns:
            (stdout, stderr, return_code)
        """
        if not self.is_connected():
            raise ConnectionError("SSH未连接")
        
        stdin, stdout, stderr = self._client.exec_command(command)
        
        exit_code = stdout.channel.recv_exit_status()
        out = stdout.read().decode('utf-8', errors='ignore')
        err = stderr.read().decode('utf-8', errors='ignore')
        
        return out, err, exit_code
    
    def is_connected(self) -> bool:
        """检查连接状态"""
        with self._lock:
            if self._transport is None:
                return False
            try:
                return self._transport.is_active()
            except Exception:
                return False
    
    def disconnect(self):
        """断开连接"""
        with self._lock:
            if self._client:
                try:
                    self._client.close()
                except Exception as e:
                    self._logger.debug(f"关闭连接时出错: {e}")
                finally:
                    self._client = None
                    self._transport = None
                    self._logger.info("SSH连接已断开")
    
    def __enter__(self):
        """上下文管理器入口"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.disconnect()
        return False