#!/usr/bin/env python3
"""
网络日志下载模块

从远程设备通过SSH/SCP下载网络监控日志文件。
支持自动密码认证（sshpass）和交互式认证。

配置说明:
- 修改 config.yaml 文件中的连接信息以适配不同设备
- 或复制 config.example.yaml 为 config.yaml 并修改
"""

import os
import subprocess
import sys
import shutil
from pathlib import Path

# 导入新的配置加载器
try:
    from .config_loader import get_remote_config, get_local_config, load_config
except ImportError:
    # 如果作为独立脚本运行
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from netmonviz.config_loader import get_remote_config, get_local_config, load_config


def get_local_path() -> str:
    """获取本地日志文件完整路径"""
    local_config = get_local_config()
    data_dir = local_config.get('data_dir', './data')
    log_file = local_config.get('log_file', 'net_status.log')
    return os.path.join(data_dir, log_file)


def check_sshpass() -> bool:
    """检查是否有 sshpass 命令"""
    return shutil.which("sshpass") is not None


def download_with_sshpass(remote_config: dict, local_path: str) -> bool:
    """使用 sshpass 自动提供密码下载"""
    host = remote_config.get('host', '192.168.31.1')
    user = remote_config.get('user', 'root')
    password = remote_config.get('password', '')
    remote_path = remote_config.get('path', '/data/netlog/net_status.log')
    
    # 确保本地目录存在
    local_dir = os.path.dirname(local_path)
    os.makedirs(local_dir, exist_ok=True)
    
    remote_file = f"{user}@{host}:{remote_path}"
    print(f"Downloading {remote_file} to {local_path}...")
    
    try:
        result = subprocess.run(
            ["sshpass", "-p", password, "scp", "-O", "-o", "StrictHostKeyChecking=no", 
             "-o", "HostKeyAlgorithms=+ssh-rsa", remote_file, local_path],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        if result.returncode == 0:
            print(f"✅ Successfully downloaded to {local_path}")
            return True
        else:
            print(f"❌ scp failed: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        print("❌ Error: Connection timed out")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def download_interactive(remote_config: dict, local_path: str) -> bool:
    """交互式下载（需要用户手动输入密码）"""
    host = remote_config.get('host', '192.168.31.1')
    user = remote_config.get('user', 'root')
    remote_path = remote_config.get('path', '/data/netlog/net_status.log')
    
    # 确保本地目录存在
    local_dir = os.path.dirname(local_path)
    os.makedirs(local_dir, exist_ok=True)
    
    remote_file = f"{user}@{host}:{remote_path}"
    print(f"\nDownloading {remote_file} to {local_path}...")
    print("Please enter the password when prompted.")
    print("-" * 40)
    
    try:
        result = subprocess.run(
            ["scp", "-O", "-o", "StrictHostKeyChecking=no", 
             "-o", "HostKeyAlgorithms=+ssh-rsa", remote_file, local_path],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0:
            print(f"✅ Successfully downloaded to {local_path}")
            return True
        else:
            print(f"❌ scp failed: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        print("❌ Error: Connection timed out")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def download_ssh_cat(remote_config: dict, local_path: str) -> bool:
    """使用 ssh cat 命令下载（交互式）"""
    host = remote_config.get('host', '192.168.31.1')
    user = remote_config.get('user', 'root')
    remote_path = remote_config.get('path', '/data/netlog/net_status.log')
    
    # 确保本地目录存在
    local_dir = os.path.dirname(local_path)
    os.makedirs(local_dir, exist_ok=True)
    
    print(f"\nTrying alternative method: ssh cat...")
    print("Please enter the password when prompted.")
    print("-" * 40)
    
    try:
        result = subprocess.run(
            ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "HostKeyAlgorithms=+ssh-rsa", 
             f"{user}@{host}", f"cat {remote_path}"],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0:
            with open(local_path, "w") as f:
                f.write(result.stdout)
            print(f"✅ Successfully downloaded to {local_path}")
            return True
        else:
            print(f"❌ ssh failed: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        print("❌ Error: Connection timed out")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def download_file(config_path: str = None) -> bool:
    """
    下载文件的主函数
    
    Args:
        config_path: 配置文件路径，None则自动查找
        
    Returns:
        下载是否成功
    """
    # 加载配置
    config = load_config(config_path)
    remote_config = get_remote_config(config)
    local_path = get_local_path()
    
    # 确保本地目录存在
    local_dir = os.path.dirname(local_path)
    os.makedirs(local_dir, exist_ok=True)
    
    # 检查是否有 sshpass
    if check_sshpass():
        print("🔑 Using sshpass for automatic password authentication...")
        if download_with_sshpass(remote_config, local_path):
            return True
        print("⚠️  sshpass method failed, trying interactive mode...")
    else:
        print("ℹ️  sshpass not found, will use interactive mode.")
        print("   You will be prompted to enter the password.")
    
    # 尝试交互式 scp
    if download_interactive(remote_config, local_path):
        return True
    
    # 尝试 ssh cat 方法
    return download_ssh_cat(remote_config, local_path)


def print_config_info():
    """打印配置信息"""
    remote = get_remote_config()
    local_path = get_local_path()
    
    print("=" * 50)
    print("NetLog Downloader")
    print(f"Remote: {remote.get('user', 'root')}@{remote.get('host', '192.168.31.1')}:{remote.get('path', '/data/netlog/net_status.log')}")
    print(f"Local: {local_path}")
    print("=" * 50)


if __name__ == "__main__":
    print_config_info()
    
    success = download_file()
    
    if success:
        print("\n✅ Download completed successfully!")
        sys.exit(0)
    else:
        remote = get_remote_config()
        local_path = get_local_path()
        
        print("\n❌ Download failed.")
        print("\n" + "=" * 50)
        print("Please run the following command manually:")
        print("=" * 50)
        print(f"\nscp -O -o HostKeyAlgorithms=+ssh-rsa \\")
        print(f"    {remote.get('user', 'root')}@{remote.get('host', '192.168.31.1')}:{remote.get('path', '/data/netlog/net_status.log')} \\")
        print(f"    {local_path}")
        print(f"\nPassword: {remote.get('password', '')}")
        print("=" * 50)
        sys.exit(1)
