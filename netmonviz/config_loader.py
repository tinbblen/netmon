#!/usr/bin/env python3
"""
配置加载模块

支持从YAML配置文件加载配置，并提供默认值。
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any

# 尝试导入yaml，如果失败则使用内置的JSON作为备选
try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False
    import json


# 默认配置
DEFAULT_CONFIG = {
    'remote': {
        'host': '192.168.31.1',
        'user': 'root',
        'password': '',
        'path': '/data/netlog/net_status.log'
    },
    'local': {
        'data_dir': './data',
        'output_dir': './output',
        'log_file': 'net_status.log'
    },
    'visualization': {
        'default_title': '网络连通性图表',
        'time_interval': 1,
        'pixels_per_hour': 100
    },
    'sync': {
        'enabled': True,
        'mode': 'stream',
        'ssh': {
            'port': 22,
            'timeout': 30,
            'keepalive_interval': 30,
            'compress': True
        },
        'reconnect': {
            'enabled': True,
            'max_retries': 10,
            'initial_delay': 1.0,
            'max_delay': 60.0,
            'backoff_multiplier': 2.0
        },
        'writer': {
            'buffer_size': 1024,
            'flush_interval': 5,
            'rotate_on_connect': False
        }
    }
}


def get_project_root() -> Path:
    """获取项目根目录"""
    # 从当前文件位置向上查找
    current_file = Path(__file__).resolve()
    # netmonviz/config_loader.py -> 项目根目录
    return current_file.parent.parent


def load_yaml_config(config_path: Path) -> Dict[str, Any]:
    """加载YAML配置文件"""
    if not HAS_YAML:
        raise ImportError("PyYAML is required. Install it with: pip install pyyaml")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f) or {}


def load_config(config_path: Path = None) -> Dict[str, Any]:
    """
    加载配置文件
    
    优先级：
    1. 指定的配置文件路径
    2. 项目根目录的 config.yaml
    3. 使用默认配置
    
    Args:
        config_path: 配置文件路径，None则自动查找
        
    Returns:
        配置字典
    """
    project_root = get_project_root()
    
    # 确定配置文件路径
    if config_path is None:
        # 按优先级查找配置文件
        possible_paths = [
            project_root / 'config.yaml',
            project_root / 'config.yml',
        ]
        for path in possible_paths:
            if path.exists():
                config_path = path
                break
    
    # 加载配置
    config = DEFAULT_CONFIG.copy()
    
    if config_path and Path(config_path).exists():
        try:
            if HAS_YAML:
                user_config = load_yaml_config(Path(config_path))
            else:
                # 如果没有yaml，尝试JSON格式
                with open(config_path, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
            
            # 合并配置
            _deep_update(config, user_config)
            print(f"✅ 已加载配置文件: {config_path}")
        except Exception as e:
            print(f"⚠️  加载配置文件失败: {e}")
            print("   使用默认配置")
    else:
        print("⚠️  未找到配置文件，使用默认配置")
        print(f"   请复制 config.example.yaml 为 config.yaml 并修改配置")
    
    return config


def _deep_update(base_dict: Dict, update_dict: Dict) -> None:
    """深度更新字典"""
    for key, value in update_dict.items():
        if key in base_dict and isinstance(base_dict[key], dict) and isinstance(value, dict):
            _deep_update(base_dict[key], value)
        else:
            base_dict[key] = value


def get_remote_config(config: Dict[str, Any] = None) -> Dict[str, str]:
    """获取远程设备配置"""
    if config is None:
        config = load_config()
    return config.get('remote', DEFAULT_CONFIG['remote'])


def get_local_config(config: Dict[str, Any] = None) -> Dict[str, str]:
    """获取本地配置"""
    if config is None:
        config = load_config()
    return config.get('local', DEFAULT_CONFIG['local'])


def get_viz_config(config: Dict[str, Any] = None) -> Dict[str, Any]:
    """获取可视化配置"""
    if config is None:
        config = load_config()
    return config.get('visualization', DEFAULT_CONFIG['visualization'])


def get_sync_config(config: Dict[str, Any] = None) -> Dict[str, Any]:
    """获取同步配置"""
    if config is None:
        config = load_config()
    return config.get('sync', DEFAULT_CONFIG['sync'])


# 向后兼容：提供与旧config.py相同的接口
_config = None

def _get_config():
    """获取全局配置（延迟加载）"""
    global _config
    if _config is None:
        _config = load_config()
    return _config


# 导出配置变量（保持与旧代码兼容）
@property
def REMOTE_HOST() -> str:
    return get_remote_config().get('host', '192.168.31.1')

@property
def REMOTE_USER() -> str:
    return get_remote_config().get('user', 'root')

@property
def REMOTE_PASSWORD() -> str:
    return get_remote_config().get('password', '')

@property
def REMOTE_PATH() -> str:
    return get_remote_config().get('path', '/data/netlog/net_status.log')

@property
def LOCAL_DIR() -> str:
    return get_local_config().get('data_dir', './data')

@property
def OUTPUT_DIR() -> str:
    return get_local_config().get('output_dir', './output')


# 为了完全兼容旧代码，提供直接访问方式
def get_config_values():
    """获取所有配置值（兼容旧代码）"""
    remote = get_remote_config()
    local = get_local_config()
    return {
        'REMOTE_HOST': remote.get('host', '192.168.31.1'),
        'REMOTE_USER': remote.get('user', 'root'),
        'REMOTE_PASSWORD': remote.get('password', ''),
        'REMOTE_PATH': remote.get('path', '/data/netlog/net_status.log'),
        'LOCAL_DIR': local.get('data_dir', './data'),
        'OUTPUT_DIR': local.get('output_dir', './output'),
    }


if __name__ == '__main__':
    # 测试配置加载
    config = load_config()
    print("\n当前配置:")
    print(f"  远程主机: {get_remote_config(config)['host']}")
    print(f"  远程用户: {get_remote_config(config)['user']}")
    print(f"  数据目录: {get_local_config(config)['data_dir']}")
    print(f"  输出目录: {get_local_config(config)['output_dir']}")
