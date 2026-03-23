#!/usr/bin/env python3
"""
网络连通性日志解析模块

解析 /data/netlog/net_status.log 格式的日志文件
日志格式：YYYY-MM-DD HH:MM:SS STATUS
其中 STATUS 可以是：START, up, down
"""

import re
from datetime import datetime
from typing import List, Dict, Optional


class LogEntry:
    """日志条目类"""

    def __init__(self, timestamp: datetime, status: str, raw_line: str = ""):
        self.timestamp = timestamp
        self.status = status.lower() if status else ""
        self.raw_line = raw_line

    def is_start(self) -> bool:
        return self.status == "start"

    def is_up(self) -> bool:
        return self.status == "up"

    def is_down(self) -> bool:
        return self.status == "down"

    def __repr__(self):
        return f"LogEntry({self.timestamp}, {self.status})"


class NetworkSession:
    """网络会话类，表示一次 START 到下一次 START 或文件结束之间的连通性记录"""

    def __init__(self, start_time: Optional[datetime] = None):
        self.start_time = start_time
        self.events: List[LogEntry] = []
        self.total_up_duration = 0  # 总在线时间（秒）
        self.total_down_duration = 0  # 总离线时间（秒）
        self.up_count = 0  # up 事件次数
        self.down_count = 0  # down 事件次数

    def add_event(self, entry: LogEntry):
        self.events.append(entry)

        # 计算持续时间
        if len(self.events) >= 2:
            last_entry = self.events[-2]
            duration = (entry.timestamp - last_entry.timestamp).total_seconds()

            if last_entry.is_up():
                self.total_up_duration += duration
                self.up_count += 1
            elif last_entry.is_down():
                self.total_down_duration += duration
                self.down_count += 1

    def get_status_at_time(self, target_time: datetime) -> Optional[str]:
        """获取目标时间点的状态"""
        last_status = None
        for entry in self.events:
            if entry.timestamp > target_time:
                break
            last_status = entry.status
        return last_status

    def get_durations(self) -> Dict[str, float]:
        """获取各状态的持续时间字典"""
        return {
            "up": self.total_up_duration,
            "down": self.total_down_duration,
        }

    def get_stats(self) -> Dict:
        """获取统计信息"""
        duration = 0
        if self.start_time and self.events:
            last_event = self.events[-1]
            duration = (last_event.timestamp - self.start_time).total_seconds()

        return {
            "start_time": self.start_time,
            "event_count": len(self.events),
            "up_count": self.up_count,
            "down_count": self.down_count,
            "up_duration": self.total_up_duration,
            "down_duration": self.total_down_duration,
            "total_duration": duration,
            "uptime_ratio": self.total_up_duration / duration if duration > 0 else 0
        }


def parse_log_file(filepath: str) -> List[LogEntry]:
    """
    解析单个日志文件

    Args:
        filepath: 日志文件路径

    Returns:
        LogEntry 列表
    """
    entries = []
    pattern = r'^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\s+(START|up|down)\s*$'

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue

                match = re.match(pattern, line)
                if match:
                    timestamp_str = match.group(1)
                    status = match.group(2)

                    try:
                        timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                        entry = LogEntry(timestamp, status, line)
                        entries.append(entry)
                    except ValueError:
                        continue
    except FileNotFoundError:
        print(f"警告: 文件不存在 - {filepath}")
    except Exception as e:
        print(f"错误: 读取文件 {filepath} 时出错: {e}")

    return entries


def parse_log_files(filepaths: List[str]) -> List[LogEntry]:
    """
    解析多个日志文件并合并排序

    Args:
        filepaths: 日志文件路径列表

    Returns:
        按时间排序的 LogEntry 列表
    """
    all_entries = []

    for filepath in filepaths:
        entries = parse_log_file(filepath)
        all_entries.extend(entries)

    # 按时间排序
    all_entries.sort(key=lambda x: x.timestamp)

    return all_entries


def group_into_sessions(entries: List[LogEntry]) -> List[NetworkSession]:
    """
    将日志条目分组为会话

    每个 START 标记开始一个新的会话

    Args:
        entries: 已排序的 LogEntry 列表

    Returns:
        NetworkSession 列表
    """
    sessions = []
    current_session = None

    for entry in entries:
        if entry.is_start():
            # 保存之前的会话
            if current_session:
                sessions.append(current_session)
            # 开始新的会话
            current_session = NetworkSession(entry.timestamp)
        elif current_session:
            current_session.add_event(entry)

    # 添加最后一个会话
    if current_session:
        sessions.append(current_session)

    return sessions


def get_file_duration_stats(filepaths: List[str]) -> Dict:
    """
    获取文件的总体统计信息

    Args:
        filepaths: 日志文件路径列表

    Returns:
        统计信息字典
    """
    entries = parse_log_files(filepaths)
    sessions = group_into_sessions(entries)

    total_up = sum(s.total_up_duration for s in sessions)
    total_down = sum(s.total_down_duration for s in sessions)
    total_duration = total_up + total_down

    return {
        "sessions": len(sessions),
        "total_events": len(entries),
        "total_up_duration": total_up,
        "total_down_duration": total_down,
        "total_duration": total_duration,
        "uptime_ratio": total_up / total_duration if total_duration > 0 else 0,
        "sessions_detail": [s.get_stats() for s in sessions]
    }


def get_available_dates(filepaths: List[str]) -> List[str]:
    """
    获取日志中所有可用的日期列表

    Args:
        filepaths: 日志文件路径列表

    Returns:
        日期字符串列表 (格式: YYYY-MM-DD)，按日期排序
    """
    entries = parse_log_files(filepaths)
    dates = set()

    for entry in entries:
        date_str = entry.timestamp.strftime('%Y-%m-%d')
        dates.add(date_str)

    return sorted(list(dates))


def filter_entries_by_date(entries: List[LogEntry], target_date: str) -> List[LogEntry]:
    """
    过滤出指定日期的日志条目

    Args:
        entries: 所有日志条目列表
        target_date: 目标日期 (格式: YYYY-MM-DD)

    Returns:
        过滤后的日志条目列表
    """
    filtered = []
    for entry in entries:
        date_str = entry.timestamp.strftime('%Y-%m-%d')
        if date_str == target_date:
            filtered.append(entry)
    return filtered


def group_sessions_by_date(sessions: List[NetworkSession]) -> Dict[str, List[NetworkSession]]:
    """
    将会话按日期分组

    Args:
        sessions: NetworkSession 列表

    Returns:
        按日期分组的会话字典 {日期: [会话列表]}
    """
    grouped = {}
    for session in sessions:
        if session.start_time:
            date_str = session.start_time.strftime('%Y-%m-%d')
            if date_str not in grouped:
                grouped[date_str] = []
            grouped[date_str].append(session)
    return grouped


def filter_sessions_by_date(sessions: List[NetworkSession], target_date: str) -> List[NetworkSession]:
    """
    过滤出包含指定日期事件的会话
    
    与 filter_entries_by_date 不同，这个函数保持会话结构完整，
    只过滤出包含目标日期事件的会话，但保留会话中的所有事件。

    Args:
        sessions: 所有会话列表
        target_date: 目标日期 (格式: YYYY-MM-DD)

    Returns:
        过滤后的会话列表
    """
    filtered_sessions = []
    for session in sessions:
        # 检查会话中是否有任何事件在目标日期
        has_target_date = False
        for event in session.events:
            date_str = event.timestamp.strftime('%Y-%m-%d')
            if date_str == target_date:
                has_target_date = True
                break
        
        # 如果会话包含目标日期的事件，保留整个会话
        if has_target_date:
            filtered_sessions.append(session)
    
    return filtered_sessions

