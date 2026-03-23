#!/usr/bin/env python3
"""
网络连通性可视化模块

生成 HTML/SVG 格式的可视化图表，显示网络连通性时间线
"""

import os
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from .log_parser import LogEntry, NetworkSession, parse_log_files, group_into_sessions, get_available_dates, filter_entries_by_date, group_sessions_by_date, filter_sessions_by_date


class DayVisualizer:
    """单日可视化器 - 显示单日的0-24小时数据"""

    # 颜色配置
    COLOR_UP = "#4CAF50"
    COLOR_DOWN = "#F44336"
    COLOR_START = "#2196F3"
    COLOR_GRID = "#E0E0E0"
    COLOR_TEXT = "#333333"

    ROW_HEIGHT = 50
    PADDING_LEFT = 100
    PADDING_RIGHT = 30
    PADDING_TOP = 60
    PADDING_BOTTOM = 50

    def __init__(self, sessions: List[NetworkSession], date: str, time_interval: int = 1):
        """
        初始化单日可视化器

        Args:
            sessions: 会话列表
            date: 日期字符串 (YYYY-MM-DD)
            time_interval: 时间轴间隔（小时）- 1, 4, 6, 8, 12
        """
        self.sessions = sessions
        self.date = date
        self.time_interval = time_interval
        self.pixels_per_hour = 100  # 默认每小时100像素
        self.width = self.PADDING_LEFT + 24 * self.pixels_per_hour + self.PADDING_RIGHT
        self.height = self.PADDING_TOP + self.PADDING_BOTTOM + len(sessions) * self.ROW_HEIGHT

        # 计算该日期的起止时间
        self.min_time = datetime.strptime(f"{date} 00:00:00", '%Y-%m-%d %H:%M:%S')
        self.max_time = self.min_time + timedelta(days=1)

    def set_pixels_per_hour(self, pph: float):
        """设置每小时像素数"""
        self.pixels_per_hour = pph
        self.width = self.PADDING_LEFT + 24 * self.pixels_per_hour + self.PADDING_RIGHT

    def time_to_x(self, timestamp: datetime) -> float:
        """将时间转换为X坐标"""
        if timestamp < self.min_time:
            return self.PADDING_LEFT
        if timestamp > self.max_time:
            return self.PADDING_LEFT + 24 * self.pixels_per_hour

        hours_diff = (timestamp - self.min_time).total_seconds() / 3600
        return self.PADDING_LEFT + hours_diff * self.pixels_per_hour

    def generate_svg(self) -> str:
        """生成SVG内容"""
        if not self.sessions:
            return f'<svg width="{self.width}" height="200"><text x="50%" y="50%" text-anchor="middle" dy=".3em" fill="#999">没有数据</text></svg>'

        svg_parts = []
        svg_parts.append(f'<svg width="{self.width}" height="{self.height}" data-date="{self.date}" xmlns="http://www.w3.org/2000/svg">')

        # 背景
        svg_parts.append(f'<rect x="0" y="0" width="{self.width}" height="{self.height}" fill="#fafafa"/>')

        # 绘制网格行
        for i, session in enumerate(self.sessions):
            y = self.PADDING_TOP + i * self.ROW_HEIGHT
            svg_parts.append(f'<rect x="{self.PADDING_LEFT}" y="{y}" width="{24 * self.pixels_per_hour}" height="{self.ROW_HEIGHT}" fill="white" stroke="#f0f0f0" stroke-width="1"/>')

        # 绘制时间网格线
        for hour in range(0, 25, self.time_interval):
            x = self.PADDING_LEFT + hour * self.pixels_per_hour
            # 主网格线（整点）
            stroke_width = 2 if hour % self.time_interval == 0 else 1
            stroke_color = "#999" if hour % self.time_interval == 0 else self.COLOR_GRID
            svg_parts.append(f'<line x1="{int(x)}" y1="{self.PADDING_TOP - 5}" x2="{int(x)}" y2="{self.height - self.PADDING_BOTTOM + 5}" stroke="{stroke_color}" stroke-width="{stroke_width}" stroke-dasharray="4,2"/>')

        # 绘制事件段
        for i, session in enumerate(self.sessions):
            y = self.PADDING_TOP + i * self.ROW_HEIGHT + self.ROW_HEIGHT // 2

            if not session.start_time:
                continue

            sorted_events = sorted(session.events, key=lambda e: e.timestamp)

            # 按状态分组连续的事件
            current_state = None
            state_start = None

            for event in sorted_events:
                event_date = event.timestamp.strftime('%Y-%m-%d')
                if event_date != self.date:
                    continue

                if event.is_start():
                    continue

                if current_state is None:
                    current_state = event.status
                    state_start = event.timestamp
                elif event.status != current_state:
                    # 状态改变，绘制前一段
                    x1 = self.time_to_x(state_start)
                    x2 = self.time_to_x(event.timestamp)
                    bar_width = max(2, x2 - x1)
                    color = self.COLOR_UP if current_state == 'up' else self.COLOR_DOWN

                    start_str = state_start.strftime('%H:%M:%S')
                    end_str = event.timestamp.strftime('%H:%M:%S')
                    duration = (event.timestamp - state_start).total_seconds()
                    duration_str = self._format_duration(duration)

                    svg_parts.append(f'<rect x="{int(x1)}" y="{int(y - 12)}" width="{int(bar_width)}" height="24" fill="{color}" rx="3" class="event-segment" data-type="{current_state}" data-start="{start_str}" data-end="{end_str}" data-duration="{duration_str}"/>')

                    current_state = event.status
                    state_start = event.timestamp

            # 绘制最后一段
            if current_state and state_start:
                # 查找该日期最后一个事件或到24:00
                last_event_time = None
                for e in sorted_events:
                    if e.timestamp.strftime('%Y-%m-%d') == self.date:
                        last_event_time = e.timestamp

                if last_event_time:
                    x1 = self.time_to_x(state_start)
                    x2 = self.time_to_x(last_event_time)
                    bar_width = max(2, x2 - x1)
                    color = self.COLOR_UP if current_state == 'up' else self.COLOR_DOWN

                    start_str = state_start.strftime('%H:%M:%S')
                    end_str = last_event_time.strftime('%H:%M:%S')
                    duration = (last_event_time - state_start).total_seconds()
                    duration_str = self._format_duration(duration)

                    svg_parts.append(f'<rect x="{x1}" y="{y - 12}" width="{bar_width}" height="24" fill="{color}" rx="3" class="event-segment" data-type="{current_state}" data-start="{start_str}" data-end="{end_str}" data-duration="{duration_str}"/>')

            # 绘制START标记
            if session.start_time and session.start_time.strftime('%Y-%m-%d') == self.date:
                x = self.time_to_x(session.start_time)
                start_str = session.start_time.strftime('%H:%M:%S')
                svg_parts.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{self.COLOR_START}" stroke="white" stroke-width="2" class="start-marker" data-time="{start_str}"/>')

            # 会话标签
            if session.start_time:
                label = session.start_time.strftime('%H:%M')
                svg_parts.append(f'<text x="{self.PADDING_LEFT - 10}" y="{y}" text-anchor="end" dominant-baseline="middle" font-size="11" fill="#666">{label}</text>')

        # 绘制时间标签
        for hour in range(0, 25, self.time_interval):
            x = self.PADDING_LEFT + hour * self.pixels_per_hour
            svg_parts.append(f'<text x="{x}" y="{self.height - self.PADDING_BOTTOM + 20}" text-anchor="middle" font-size="11" fill="#666">{hour:02d}:00</text>')

        # 日期标题
        svg_parts.append(f'<text x="{self.width // 2}" y="{self.PADDING_TOP - 25}" text-anchor="middle" font-size="14" fill="#333" font-weight="bold">{self.date}</text>')

        svg_parts.append('</svg>')
        return '\n'.join(svg_parts)

    def _format_duration(self, seconds: float) -> str:
        """格式化持续时间"""
        if seconds < 60:
            return f"{seconds:.0f}秒"
        elif seconds < 3600:
            return f"{seconds / 60:.1f}分钟"
        else:
            return f"{seconds / 3600:.1f}小时"


class TimeVisualizer:
    """时间可视化器 - 生成网络连通性时间线图表"""

    # 颜色配置
    COLOR_UP = "#4CAF50"
    COLOR_DOWN = "#F44336"
    COLOR_START = "#2196F3"
    COLOR_GRID = "#E0E0E0"
    COLOR_TEXT = "#333333"

    ROW_HEIGHT = 50
    MIN_WIDTH = 800
    PADDING_LEFT = 140
    PADDING_RIGHT = 50
    PADDING_TOP = 80
    PADDING_BOTTOM = 70

    def __init__(self, sessions: List[NetworkSession], view_mode: str = "all", target_date: str = None, time_interval: int = 1, pixels_per_hour: float = 100):
        """
        初始化可视化器

        Args:
            sessions: 会话列表
            view_mode: 视图模式 - "all"(全部日期), "single"(单日期)
            target_date: 目标日期 (YYYY-MM-DD)
            time_interval: 时间轴间隔（小时）
            pixels_per_hour: 每小时像素数（时间密度）
        """
        self.sessions = sessions
        self.view_mode = view_mode
        self.target_date = target_date
        self.time_interval = time_interval
        self.pixels_per_hour = pixels_per_hour
        self.min_time = None
        self.max_time = None
        self.duration_hours = 0
        self.width = self.MIN_WIDTH
        self.height = 0

        self._calculate_dimensions()

    def _calculate_dimensions(self):
        """计算图表尺寸"""
        if not self.sessions:
            return

        if self.view_mode == "single" and self.target_date:
            # 单日期：固定24小时
            self.min_time = datetime.strptime(f"{self.target_date} 00:00:00", '%Y-%m-%d %H:%M:%S')
            self.max_time = self.min_time + timedelta(days=1)
            self.duration_hours = 24
        else:
            # 全部日期：根据数据计算
            all_times = []
            for session in self.sessions:
                if session.start_time:
                    all_times.append(session.start_time)
                for event in session.events:
                    all_times.append(event.timestamp)

            if all_times:
                self.min_time = min(all_times)
                self.max_time = max(all_times)
                self.duration_hours = (self.max_time - self.min_time).total_seconds() / 3600

        # 计算宽度
        if self.duration_hours > 0:
            self.width = self.PADDING_LEFT + int(self.duration_hours * self.pixels_per_hour) + self.PADDING_RIGHT
            self.width = max(self.MIN_WIDTH, self.width)

        self.height = self.PADDING_TOP + self.PADDING_BOTTOM + len(self.sessions) * self.ROW_HEIGHT

    def set_pixels_per_hour(self, pph: float):
        """设置每小时像素数（时间密度）"""
        self.pixels_per_hour = pph
        if self.duration_hours > 0:
            self.width = self.PADDING_LEFT + int(self.duration_hours * pph) + self.PADDING_RIGHT
            self.width = max(self.MIN_WIDTH, self.width)

    def time_to_x(self, timestamp: datetime) -> float:
        """将时间转换为X坐标"""
        if not self.min_time or self.duration_hours == 0:
            return self.PADDING_LEFT

        if timestamp < self.min_time:
            return self.PADDING_LEFT
        if timestamp > self.max_time:
            return self.PADDING_LEFT + self.duration_hours * self.pixels_per_hour

        hours_diff = (timestamp - self.min_time).total_seconds() / 3600
        return self.PADDING_LEFT + hours_diff * self.pixels_per_hour

    def generate_svg(self) -> str:
        """生成SVG内容"""
        if not self.sessions:
            return f'<svg width="{self.width}" height="200"><text x="50%" y="50%" text-anchor="middle" fill="#999">没有数据</text></svg>'

        svg_parts = []
        svg_parts.append(f'<svg width="{self.width}" height="{self.height}" data-date="{self.target_date or ""}" data-interval="{self.time_interval}" xmlns="http://www.w3.org/2000/svg">')

        # 背景
        svg_parts.append(f'<rect x="0" y="0" width="{self.width}" height="{self.height}" fill="#fafafa"/>')

        # 绘制网格行
        for i, session in enumerate(self.sessions):
            y = self.PADDING_TOP + i * self.ROW_HEIGHT
            svg_parts.append(f'<rect x="{self.PADDING_LEFT}" y="{y}" width="{self.width - self.PADDING_LEFT - self.PADDING_RIGHT}" height="{self.ROW_HEIGHT}" fill="white" stroke="#f0f0f0" stroke-width="1"/>')

        # 绘制时间网格线（根据 time_interval）
        if self.view_mode == "single" and self.target_date:
            # 单日视图：绘制 0-24 小时的网格线
            for hour in range(0, 25, self.time_interval):
                x = self.PADDING_LEFT + hour * self.pixels_per_hour
                # 主网格线
                is_main_grid = (hour % self.time_interval == 0)
                stroke_width = 2 if is_main_grid else 1
                stroke_color = "#999" if is_main_grid else self.COLOR_GRID
                svg_parts.append(f'<line x1="{int(x)}" y1="{self.PADDING_TOP - 5}" x2="{int(x)}" y2="{self.height - self.PADDING_BOTTOM + 5}" stroke="{stroke_color}" stroke-width="{stroke_width}" stroke-dasharray="4,2"/>')
        else:
            # 全部视图：绘制整点网格线
            current = self.min_time.replace(minute=0, second=0)
            if current < self.min_time:
                current += timedelta(hours=1)

            while current <= self.max_time:
                x = self.time_to_x(current)
                svg_parts.append(f'<line x1="{int(x)}" y1="{self.PADDING_TOP - 5}" x2="{int(x)}" y2="{self.height - self.PADDING_BOTTOM + 5}" stroke="{self.COLOR_GRID}" stroke-width="1" stroke-dasharray="2,2"/>')
                current += timedelta(hours=1)

        # 绘制日期分隔线（仅全部视图）
        date_markers = []
        if self.view_mode != "single":
            current = self.min_time.replace(hour=0, minute=0, second=0)
            if current < self.min_time:
                current += timedelta(days=1)

            while current <= self.max_time:
                x = self.time_to_x(current)
                svg_parts.append(f'<line x1="{int(x)}" y1="{self.PADDING_TOP - 10}" x2="{int(x)}" y2="{self.height - self.PADDING_BOTTOM + 10}" stroke="#999" stroke-width="2"/>')
                date_markers.append({'x': int(x), 'date': current.strftime('%m/%d')})
                current += timedelta(days=1)

        # 绘制事件段
        for i, session in enumerate(self.sessions):
            y = self.PADDING_TOP + i * self.ROW_HEIGHT + self.ROW_HEIGHT // 2

            if not session.start_time:
                continue

            sorted_events = sorted(session.events, key=lambda e: e.timestamp)

            # 按状态分组连续的事件
            current_state = None
            state_start = None

            for event in sorted_events:
                # 单日视图：只显示目标日期的事件
                if self.view_mode == "single" and self.target_date:
                    event_date = event.timestamp.strftime('%Y-%m-%d')
                    if event_date != self.target_date:
                        continue

                if event.is_start():
                    continue

                if current_state is None:
                    current_state = event.status
                    state_start = event.timestamp
                elif event.status != current_state:
                    # 状态改变，绘制前一段
                    x1 = self.time_to_x(state_start)
                    x2 = self.time_to_x(event.timestamp)
                    bar_width = max(2, x2 - x1)
                    color = self.COLOR_UP if current_state == 'up' else self.COLOR_DOWN

                    if self.view_mode == "single":
                        start_str = state_start.strftime('%H:%M:%S')
                        end_str = event.timestamp.strftime('%H:%M:%S')
                    else:
                        start_str = state_start.strftime('%Y-%m-%d %H:%M:%S')
                        end_str = event.timestamp.strftime('%Y-%m-%d %H:%M:%S')
                    duration = (event.timestamp - state_start).total_seconds()
                    duration_str = self._format_duration(duration)

                    svg_parts.append(f'<rect x="{int(x1)}" y="{int(y - 12)}" width="{int(bar_width)}" height="24" fill="{color}" rx="3" class="event-segment" data-type="{current_state}" data-start="{start_str}" data-end="{end_str}" data-duration="{duration_str}"/>')

                    current_state = event.status
                    state_start = event.timestamp

            # 绘制最后一段
            if current_state and state_start:
                # 找到会话的最后一个事件时间（考虑日期过滤）
                if self.view_mode == "single" and self.target_date:
                    # 单日视图：找到该日期内的最后一个事件
                    last_event_time = None
                    for e in sorted_events:
                        if e.timestamp.strftime('%Y-%m-%d') == self.target_date:
                            last_event_time = e.timestamp
                else:
                    # 全部视图：找到会话的最后一个事件
                    last_event_time = max(e.timestamp for e in sorted_events)

                if last_event_time:
                    x1 = self.time_to_x(state_start)
                    x2 = self.time_to_x(last_event_time)
                    bar_width = max(2, x2 - x1)
                    color = self.COLOR_UP if current_state == 'up' else self.COLOR_DOWN

                    if self.view_mode == "single":
                        start_str = state_start.strftime('%H:%M:%S')
                        end_str = last_event_time.strftime('%H:%M:%S')
                    else:
                        start_str = state_start.strftime('%Y-%m-%d %H:%M:%S')
                        end_str = last_event_time.strftime('%Y-%m-%d %H:%M:%S')
                    duration = (last_event_time - state_start).total_seconds()
                    duration_str = self._format_duration(duration)

                    svg_parts.append(f'<rect x="{int(x1)}" y="{int(y - 12)}" width="{int(bar_width)}" height="24" fill="{color}" rx="3" class="event-segment" data-type="{current_state}" data-start="{start_str}" data-end="{end_str}" data-duration="{duration_str}"/>')

            # 绘制START标记
            if session.start_time:
                # 单日视图：只显示目标日期的START标记
                if self.view_mode == "single" and self.target_date:
                    if session.start_time.strftime('%Y-%m-%d') != self.target_date:
                        continue

                x = self.time_to_x(session.start_time)
                if self.view_mode == "single":
                    start_str = session.start_time.strftime('%H:%M:%S')
                else:
                    start_str = session.start_time.strftime('%Y-%m-%d %H:%M:%S')
                session_label = session.start_time.strftime('%m/%d %H:%M')
                svg_parts.append(f'<circle cx="{int(x)}" cy="{int(y)}" r="6" fill="{self.COLOR_START}" stroke="white" stroke-width="2" class="start-marker" data-time="{start_str}" data-session="{session_label}"/>')

            # 会话标签
            if session.start_time:
                if self.view_mode == "single":
                    # 单日视图：显示时间
                    label = session.start_time.strftime('%H:%M')
                else:
                    # 全部视图：显示日期和时间
                    label = session.start_time.strftime('%m/%d %H:%M')
                svg_parts.append(f'<text x="{self.PADDING_LEFT - 10}" y="{int(y)}" text-anchor="end" dominant-baseline="middle" font-size="11" fill="#666">{label}</text>')

        # 绘制时间标签
        if self.view_mode == "single" and self.target_date:
            # 单日视图：根据 time_interval 绘制时间标签
            for hour in range(0, 25, self.time_interval):
                x = self.PADDING_LEFT + hour * self.pixels_per_hour
                svg_parts.append(f'<text x="{int(x)}" y="{self.height - self.PADDING_BOTTOM + 25}" text-anchor="middle" font-size="11" fill="#666">{hour:02d}:00</text>')
        else:
            # 全部视图：绘制整点时间标签
            current = self.min_time.replace(minute=0, second=0)
            if current < self.min_time:
                current += timedelta(hours=1)

            while current <= self.max_time:
                x = self.time_to_x(current)
                label = current.strftime('%H:%M')
                svg_parts.append(f'<text x="{int(x)}" y="{self.height - self.PADDING_BOTTOM + 25}" text-anchor="middle" font-size="11" fill="#666">{label}</text>')
                current += timedelta(hours=1)

        # 绘制日期标签（仅全部视图）
        for marker in date_markers:
            svg_parts.append(f'<text x="{marker["x"]}" y="{self.PADDING_TOP - 20}" text-anchor="middle" font-size="11" fill="#999">{marker["date"]}</text>')

        svg_parts.append('</svg>')
        return '\n'.join(svg_parts)

    def _format_duration(self, seconds: float) -> str:
        """格式化持续时间"""
        if seconds < 60:
            return f"{seconds:.0f}秒"
        elif seconds < 3600:
            return f"{seconds / 60:.1f}分钟"
        elif seconds < 86400:
            return f"{seconds / 3600:.1f}小时"
        else:
            return f"{seconds / 86400:.1f}天"

    def get_stats(self) -> Dict:
        """获取统计信息"""
        total_up = sum(s.total_up_duration for s in self.sessions)
        total_down = sum(s.total_down_duration for s in self.sessions)
        total_duration = total_up + total_down

        return {
            'total_duration': total_duration,
            'total_up': total_up,
            'total_down': total_down,
            'uptime_ratio': (total_up / total_duration * 100) if total_duration > 0 else 0,
            'session_count': len(self.sessions),
            'event_count': sum(len(s.events) for s in self.sessions)
        }


def generate_visualization(filepaths: List[str], output_html: str = None, title: str = "网络连通性图表", target_date: str = None, time_interval: int = 1, pixels_per_hour: float = 100) -> str:
    """
    生成可视化图表

    Args:
        filepaths: 日志文件路径列表
        output_html: 输出 HTML 文件路径
        title: 图表标题
        target_date: 指定日期 (YYYY-MM-DD)，None表示全部
        time_interval: 时间轴间隔（小时）- 1, 4, 6, 8, 12
        pixels_per_hour: 每小时像素数（时间密度）

    Returns:
        HTML 内容字符串
    """
    entries = parse_log_files(filepaths)
    available_dates = get_available_dates(filepaths)
    all_sessions = group_into_sessions(entries)

    # 按日期分组会话
    sessions_by_date = {}
    for session in all_sessions:
        for event in session.events:
            date_str = event.timestamp.strftime('%Y-%m-%d')
            if date_str not in sessions_by_date:
                sessions_by_date[date_str] = []
            if session not in sessions_by_date[date_str]:
                sessions_by_date[date_str].append(session)

    if target_date:
        # 单日期视图
        sessions = sessions_by_date.get(target_date, [])
        visualizer = TimeVisualizer(sessions, view_mode="single", target_date=target_date, time_interval=time_interval, pixels_per_hour=pixels_per_hour)
        svg_content = visualizer.generate_svg()
        stats = visualizer.get_stats()

        html = generate_single_day_html(title, target_date, svg_content, stats, available_dates, visualizer.width, visualizer.height, time_interval, pixels_per_hour)
    else:
        # 全部日期视图：每天分别显示 + 总时间轴
        html = generate_all_days_html(title, sessions_by_date, available_dates, all_sessions)

    if output_html:
        with open(output_html, 'w', encoding='utf-8') as f:
            f.write(html)

    return html


def generate_single_day_html(title: str, date: str, svg_content: str, stats: Dict, available_dates: List[str], svg_width: int, svg_height: int, time_interval: int = 1, pixels_per_hour: float = 100) -> str:
    """生成单日视图的HTML"""

    date_buttons = []
    for d in available_dates:
        is_active = "active" if d == date else ""
        date_buttons.append(f'<button class="date-btn {is_active}" onclick="showDate(\'{d}\')">{d}</button>')

    date_selector = f'''
    <div class="date-selector">
        <div class="date-selector-label">📅 选择日期:</div>
        <div class="date-buttons">
            <button class="date-btn" onclick="showDate('all')">📊 全部</button>
            {''.join(date_buttons)}
        </div>
    </div>
    ''' if len(available_dates) > 1 else ''

    # 生成时间间隔按钮
    interval_buttons = []
    for interval in [1, 4, 6, 8, 12]:
        is_active = "active" if interval == time_interval else ""
        interval_buttons.append(f'<button class="interval-btn {is_active}" data-interval="{interval}" onclick="setInterval({interval})">{interval}小时</button>')

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} - {date}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }}
        .container {{
            max-width: 1600px;
            margin: 0 auto;
            background: white;
            border-radius: 16px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 25px 30px;
        }}
        .header h1 {{ font-size: 24px; font-weight: 600; margin-bottom: 8px; }}
        .header p {{ opacity: 0.9; font-size: 13px; }}
        .date-selector {{
            padding: 15px 30px;
            background: #fafafa;
            border-bottom: 1px solid #e0e0e0;
        }}
        .date-selector-label {{ font-size: 13px; color: #666; margin-bottom: 10px; font-weight: 500; }}
        .date-buttons {{ display: flex; flex-wrap: wrap; gap: 8px; }}
        .date-btn {{
            padding: 6px 14px;
            border: 2px solid #667eea;
            background: white;
            color: #667eea;
            border-radius: 16px;
            cursor: pointer;
            font-size: 12px;
            transition: all 0.2s ease;
        }}
        .date-btn:hover {{ background: #667eea; color: white; }}
        .date-btn.active {{ background: #667eea; color: white; }}
        .controls {{
            padding: 15px 30px;
            background: #f5f5f5;
            border-bottom: 1px solid #e0e0e0;
            display: flex;
            align-items: center;
            gap: 30px;
            flex-wrap: wrap;
        }}
        .zoom-control {{ display: flex; align-items: center; gap: 12px; }}
        .zoom-control label {{ font-size: 14px; color: #333; font-weight: 500; }}
        .zoom-slider-wrapper {{
            display: flex;
            align-items: center;
            gap: 10px;
            background: white;
            padding: 8px 15px;
            border-radius: 20px;
            border: 1px solid #ddd;
        }}
        .zoom-control input[type="range"] {{ width: 200px; cursor: pointer; }}
        .zoom-control .zoom-value {{ font-size: 13px; color: #666; min-width: 50px; font-weight: 500; }}
        .interval-control {{ display: flex; align-items: center; gap: 12px; }}
        .interval-control label {{ font-size: 14px; color: #333; font-weight: 500; }}
        .interval-buttons {{ display: flex; gap: 5px; }}
        .interval-btn {{
            padding: 5px 12px;
            border: 1px solid #ddd;
            background: white;
            color: #666;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
        }}
        .interval-btn:hover {{ background: #f0f0f0; }}
        .interval-btn.active {{ background: #667eea; color: white; border-color: #667eea; }}
        .stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 15px;
            padding: 20px 30px;
            background: #fafafa;
        }}
        .stat-card {{
            background: white;
            padding: 15px;
            border-radius: 10px;
            box-shadow: 0 2px 6px rgba(0,0,0,0.06);
        }}
        .stat-card h3 {{ font-size: 11px; color: #666; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 8px; }}
        .stat-card .value {{ font-size: 22px; font-weight: 600; color: #333; }}
        .stat-card .value.up {{ color: #4CAF50; }}
        .stat-card .value.down {{ color: #F44336; }}
        .stat-card .subtext {{ font-size: 11px; color: #999; margin-top: 4px; }}
        .chart-outer-wrapper {{
            position: relative;
            background: #f8f9fa;
        }}
        .chart-scroll-container {{
            overflow-x: auto;
            overflow-y: hidden;
            padding: 30px 0;
            background: #f8f9fa;
            border-bottom: 1px solid #e0e0e0;
        }}
        .chart-scroll-container::-webkit-scrollbar {{ height: 16px; }}
        .chart-scroll-container::-webkit-scrollbar-track {{ background: #e0e0e0; border-radius: 8px; }}
        .chart-scroll-container::-webkit-scrollbar-thumb {{ background: #888; border-radius: 8px; border: 3px solid #e0e0e0; }}
        .chart-scroll-container::-webkit-scrollbar-thumb:hover {{ background: #666; }}
        .chart-inner-wrapper {{ padding: 0 30px; min-width: fit-content; }}
        .legend {{
            display: flex;
            gap: 30px;
            justify-content: center;
            padding: 15px 30px;
            background: #fafafa;
            border-bottom: 1px solid #e0e0e0;
            flex-wrap: wrap;
        }}
        .legend-item {{ display: flex; align-items: center; gap: 8px; font-size: 13px; color: #333; }}
        .legend-color {{ width: 18px; height: 18px; border-radius: 3px; border: 2px solid rgba(0,0,0,0.1); }}
        .event-segment {{ cursor: pointer; transition: opacity 0.15s ease; }}
        .event-segment:hover {{ opacity: 0.8; stroke: rgba(0,0,0,0.3); stroke-width: 2px; }}
        .start-marker {{ cursor: pointer; }}
        .start-marker:hover {{ r: 8; }}
        .tooltip {{
            position: fixed;
            background: rgba(0,0,0,0.9);
            color: white;
            padding: 12px 16px;
            border-radius: 8px;
            font-size: 12px;
            pointer-events: none;
            display: none;
            z-index: 10000;
            box-shadow: 0 4px 20px rgba(0,0,0,0.4);
            max-width: 300px;
            line-height: 1.5;
        }}
        .tooltip.show {{ display: block; }}
        .tooltip .status {{ font-weight: 600; margin-bottom: 6px; font-size: 13px; padding-bottom: 6px; border-bottom: 1px solid rgba(255,255,255,0.2); }}
        .tooltip .status.up {{ color: #81C784; }}
        .tooltip .status.down {{ color: #E57373; }}
        .tooltip .row {{ margin: 4px 0; }}
        .tooltip .label {{ color: #aaa; margin-right: 6px; }}
        .tooltip .duration {{ margin-top: 6px; padding-top: 6px; border-top: 1px solid rgba(255,255,255,0.2); color: #FFD54F; font-weight: 500; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{title} - {date}</h1>
            <p>📊 单日网络连通性可视化 | 00:00 - 24:00 完整时间轴</p>
        </div>

        {date_selector}

        <div class="controls">
            <div class="zoom-control">
                <label>🔍 时间密度:</label>
                <div class="zoom-slider-wrapper">
                    <input type="range" id="zoom-slider" min="50" max="300" step="10" value="{pixels_per_hour}">
                    <span class="zoom-value" id="zoom-value">{pixels_per_hour}px/h</span>
                </div>
            </div>
            <div class="interval-control">
                <label>⏰ 时间间隔:</label>
                <div class="interval-buttons">
                    {''.join(interval_buttons)}
                </div>
            </div>
        </div>

        <div class="stats">
            <div class="stat-card">
                <h3>监控时间</h3>
                <div class="value">24小时</div>
                <div class="subtext">{date}</div>
            </div>
            <div class="stat-card">
                <h3>在线时间</h3>
                <div class="value up">{_format_duration(stats['total_up'])}</div>
                <div class="subtext">{stats['uptime_ratio']:.1f}% 可用率</div>
            </div>
            <div class="stat-card">
                <h3>离线时间</h3>
                <div class="value down">{_format_duration(stats['total_down'])}</div>
                <div class="subtext">{stats['session_count']} 个会话</div>
            </div>
            <div class="stat-card">
                <h3>事件总数</h3>
                <div class="value">{stats['event_count']}</div>
                <div class="subtext">up/down 状态变化</div>
            </div>
        </div>

        <div class="chart-outer-wrapper">
            <div class="chart-scroll-container" id="chart-scroll-container">
                <div class="chart-inner-wrapper" id="chart-inner-wrapper">
                    {svg_content}
                </div>
            </div>
        </div>

        <div class="legend">
            <div class="legend-item">
                <div class="legend-color" style="background: #4CAF50"></div>
                <span>✅ 网络连接正常 (up)</span>
            </div>
            <div class="legend-item">
                <div class="legend-color" style="background: #F44336"></div>
                <span>❌ 网络连接断开 (down)</span>
            </div>
            <div class="legend-item">
                <div class="legend-color" style="background: #2196F3"></div>
                <span>🔵 监控开始 (START)</span>
            </div>
        </div>
    </div>

    <div id="tooltip" class="tooltip"></div>

    <script>
        (function() {{
            const tooltip = document.getElementById('tooltip');
            const zoomSlider = document.getElementById('zoom-slider');
            const zoomValue = document.getElementById('zoom-value');
            const svgElement = document.querySelector('svg');
            const currentInterval = {time_interval};
            const currentDate = '{date}';

            // 格式化持续时间
            function formatDuration(seconds) {{
                if (seconds < 60) return Math.round(seconds) + '秒';
                if (seconds < 3600) return (seconds / 60).toFixed(1) + '分钟';
                return (seconds / 3600).toFixed(1) + '小时';
            }}

            // 缩放功能 - 重新计算SVG
            zoomSlider.addEventListener('input', function() {{
                const pph = parseInt(this.value);
                zoomValue.textContent = pph + 'px/h';
                regenerateSvg(pph, currentInterval);
            }});

            // 重新生成SVG
            function regenerateSvg(pixelsPerHour, interval) {{
                const svg = document.querySelector('svg');
                const date = svg.getAttribute('data-date') || currentDate;

                // 重新计算宽度
                const paddingLeft = 140;
                const paddingRight = 50;
                const newWidth = paddingLeft + 24 * pixelsPerHour + paddingRight;

                // 更新SVG宽度
                svg.setAttribute('width', newWidth);

                // 重新计算所有x坐标
                const minTime = new Date(date + 'T00:00:00');

                function timeToX(timestamp) {{
                    const hours = (timestamp - minTime) / (1000 * 60 * 60);
                    return paddingLeft + hours * pixelsPerHour;
                }}

                // 清除并重新绘制网格线
                const oldLines = svg.querySelectorAll('line');
                oldLines.forEach(line => line.remove());

                // 重新绘制网格线（根据interval）
                const chartHeight = parseInt(svg.getAttribute('height'));
                const paddingTop = 80;
                const paddingBottom = 70;

                for (let hour = 0; hour <= 24; hour += interval) {{
                    const x = paddingLeft + hour * pixelsPerHour;
                    const isMainGrid = (hour % interval === 0);
                    const strokeWidth = isMainGrid ? 2 : 1;
                    const strokeColor = isMainGrid ? '#999' : '#E0E0E0';

                    const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
                    line.setAttribute('x1', x);
                    line.setAttribute('y1', paddingTop - 5);
                    line.setAttribute('x2', x);
                    line.setAttribute('y2', chartHeight - paddingBottom + 5);
                    line.setAttribute('stroke', strokeColor);
                    line.setAttribute('stroke-width', strokeWidth);
                    line.setAttribute('stroke-dasharray', '4,2');
                    svg.insertBefore(line, svg.firstChild.nextSibling);
                }}

                // 更新事件段
                const segments = svg.querySelectorAll('.event-segment');
                segments.forEach(segment => {{
                    const startTime = segment.getAttribute('data-start');
                    const endTime = segment.getAttribute('data-end');
                    const startDate = new Date(date + 'T' + startTime);
                    const endDate = new Date(date + 'T' + endTime);
                    const x1 = timeToX(startDate);
                    const x2 = timeToX(endDate);
                    segment.setAttribute('x', x1);
                    segment.setAttribute('width', Math.max(2, x2 - x1));
                }});

                // 更新START标记
                const markers = svg.querySelectorAll('.start-marker');
                markers.forEach(marker => {{
                    const time = marker.getAttribute('data-time');
                    const markerDate = new Date(date + 'T' + time);
                    const x = timeToX(markerDate);
                    marker.setAttribute('cx', x);
                }});

                // 清除并重新绘制时间标签
                const oldTexts = svg.querySelectorAll('text');
                oldTexts.forEach(text => text.remove());

                // 重新绘制时间标签
                for (let hour = 0; hour <= 24; hour += interval) {{
                    const x = paddingLeft + hour * pixelsPerHour;
                    const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
                    text.setAttribute('x', x);
                    text.setAttribute('y', chartHeight - paddingBottom + 25);
                    text.setAttribute('text-anchor', 'middle');
                    text.setAttribute('font-size', '11');
                    text.setAttribute('fill', '#666');
                    text.textContent = hour.toString().padStart(2, '0') + ':00';
                    svg.appendChild(text);
                }}
            }}

            // 设置时间间隔
            window.setInterval = function(interval) {{
                document.querySelectorAll('.interval-btn').forEach(btn => {{
                    btn.classList.remove('active');
                    if (parseInt(btn.getAttribute('data-interval')) === interval) {{
                        btn.classList.add('active');
                    }}
                }});

                // 重新加载页面以应用新的间隔
                const url = new URL(window.location.href);
                url.searchParams.set('interval', interval);
                window.location.href = url.toString();
            }};

            // 日期选择
            window.showDate = function(date) {{
                const url = new URL(window.location.href);
                if (date === 'all') {{
                    url.searchParams.delete('date');
                }} else {{
                    url.searchParams.set('date', date);
                }}
                window.location.href = url.toString();
            }};

            // 设置提示框
            function setupTooltips() {{
                const segments = document.querySelectorAll('.event-segment');
                segments.forEach(segment => {{
                    segment.addEventListener('mouseenter', function(e) {{
                        const type = this.getAttribute('data-type');
                        const start = this.getAttribute('data-start');
                        const end = this.getAttribute('data-end');
                        const duration = this.getAttribute('data-duration');

                        let statusClass = type === 'up' ? 'up' : 'down';
                        let statusText = type === 'up' ? '✅ 网络正常' : '❌ 网络断开';

                        tooltip.innerHTML = `
                            <div class="status ${{statusClass}}">${{statusText}}</div>
                            <div class="row"><span class="label">开始:</span>${{start}}</div>
                            <div class="row"><span class="label">结束:</span>${{end}}</div>
                            <div class="duration">⏱️ ${{duration}}</div>
                        `;
                        tooltip.classList.add('show');
                        updateTooltipPosition(e);
                    }});

                    segment.addEventListener('mousemove', updateTooltipPosition);
                    segment.addEventListener('mouseleave', () => tooltip.classList.remove('show'));
                }});

                const markers = document.querySelectorAll('.start-marker');
                markers.forEach(marker => {{
                    marker.addEventListener('mouseenter', function(e) {{
                        const time = this.getAttribute('data-time');
                        tooltip.innerHTML = `
                            <div class="status">🔵 监控开始</div>
                            <div class="row"><span class="label">时间:</span>${{time}}</div>
                        `;
                        tooltip.classList.add('show');
                        updateTooltipPosition(e);
                    }});

                    marker.addEventListener('mousemove', updateTooltipPosition);
                    marker.addEventListener('mouseleave', () => tooltip.classList.remove('show'));
                }});
            }}

            function updateTooltipPosition(e) {{
                const rect = tooltip.getBoundingClientRect();
                let left = e.clientX + 15;
                let top = e.clientY - rect.height - 15;

                if (left + rect.width > window.innerWidth - 10) left = e.clientX - rect.width - 15;
                if (top < 10) top = e.clientY + 15;
                if (top + rect.height > window.innerHeight - 10) top = window.innerHeight - rect.height - 20;

                tooltip.style.left = left + 'px';
                tooltip.style.top = top + 'px';
            }}

            setupTooltips();
        }})();
    </script>
</body>
</html>'''


def generate_all_days_html(title: str, sessions_by_date: Dict[str, List[NetworkSession]], available_dates: List[str], all_sessions: List[NetworkSession]) -> str:
    """生成全部日期视图的HTML"""

    # 生成每天的小图表
    day_charts = []
    for date in sorted(sessions_by_date.keys()):
        sessions = sessions_by_date[date]
        visualizer = DayVisualizer(sessions, date, time_interval=4)
        svg = visualizer.generate_svg()

        # 计算统计
        total_up = sum(s.total_up_duration for s in sessions)
        total_down = sum(s.total_down_duration for s in sessions)
        total = total_up + total_down
        uptime_pct = (total_up / total * 100) if total > 0 else 0

        day_charts.append(f'''
        <div class="day-section" data-date="{date}">
            <div class="day-header">
                <h3>📅 {date}</h3>
                <div class="day-stats">
                    <span class="stat up">✅ {_format_duration(total_up)} ({uptime_pct:.1f}%)</span>
                    <span class="stat down">❌ {_format_duration(total_down)}</span>
                    <button class="view-detail-btn" onclick="showDate('{date}')">查看详情</button>
                </div>
            </div>
            <div class="day-chart-wrapper">
                <div class="day-chart-scroll">
                    {svg}
                </div>
            </div>
        </div>
        ''')

    # 生成总时间轴
    total_visualizer = TimeVisualizer(all_sessions, view_mode="all")
    total_svg = total_visualizer.generate_svg()
    total_stats = total_visualizer.get_stats()

    date_buttons = []
    for d in available_dates:
        date_buttons.append(f'<button class="date-btn" onclick="showDate(\'{d}\')">{d}</button>')

    return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title} - 全部日期</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }}
        .container {{
            max-width: 1600px;
            margin: 0 auto;
            background: white;
            border-radius: 16px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 25px 30px;
        }}
        .header h1 {{ font-size: 24px; font-weight: 600; margin-bottom: 8px; }}
        .header p {{ opacity: 0.9; font-size: 13px; }}
        .date-selector {{
            padding: 15px 30px;
            background: #fafafa;
            border-bottom: 1px solid #e0e0e0;
        }}
        .date-selector-label {{ font-size: 13px; color: #666; margin-bottom: 10px; font-weight: 500; }}
        .date-buttons {{ display: flex; flex-wrap: wrap; gap: 8px; }}
        .date-btn {{
            padding: 6px 14px;
            border: 2px solid #667eea;
            background: white;
            color: #667eea;
            border-radius: 16px;
            cursor: pointer;
            font-size: 12px;
            transition: all 0.2s ease;
        }}
        .date-btn:hover {{ background: #667eea; color: white; }}
        .date-btn.active {{ background: #667eea; color: white; }}
        .stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 15px;
            padding: 20px 30px;
            background: #fafafa;
        }}
        .stat-card {{
            background: white;
            padding: 15px;
            border-radius: 10px;
            box-shadow: 0 2px 6px rgba(0,0,0,0.06);
        }}
        .stat-card h3 {{ font-size: 11px; color: #666; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 8px; }}
        .stat-card .value {{ font-size: 22px; font-weight: 600; color: #333; }}
        .stat-card .value.up {{ color: #4CAF50; }}
        .stat-card .value.down {{ color: #F44336; }}
        .stat-card .subtext {{ font-size: 11px; color: #999; margin-top: 4px; }}
        .total-timeline {{
            padding: 30px;
            background: #f8f9fa;
            border-bottom: 2px solid #e0e0e0;
        }}
        .total-timeline h2 {{
            font-size: 18px;
            color: #333;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #667eea;
        }}
        .total-chart-wrapper {{
            overflow-x: auto;
            overflow-y: hidden;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        .total-chart-wrapper::-webkit-scrollbar {{ height: 16px; }}
        .total-chart-wrapper::-webkit-scrollbar-track {{ background: #e0e0e0; border-radius: 8px; }}
        .total-chart-wrapper::-webkit-scrollbar-thumb {{ background: #888; border-radius: 8px; border: 3px solid #e0e0e0; }}
        .total-chart-wrapper::-webkit-scrollbar-thumb:hover {{ background: #666; }}
        .total-chart-inner {{ padding: 20px; min-width: fit-content; }}
        .days-section {{
            padding: 30px;
        }}
        .days-section h2 {{
            font-size: 18px;
            color: #333;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #667eea;
        }}
        .day-section {{
            margin-bottom: 30px;
            background: white;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.08);
            overflow: hidden;
        }}
        .day-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 15px 20px;
            background: linear-gradient(135deg, #f5f5f5 0%, #e8e8e8 100%);
            border-bottom: 1px solid #ddd;
        }}
        .day-header h3 {{ font-size: 16px; color: #333; }}
        .day-stats {{ display: flex; gap: 15px; align-items: center; }}
        .day-stats .stat {{ font-size: 13px; }}
        .day-stats .stat.up {{ color: #4CAF50; }}
        .day-stats .stat.down {{ color: #F44336; }}
        .view-detail-btn {{
            padding: 5px 12px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
        }}
        .view-detail-btn:hover {{ background: #5a6fd6; }}
        .day-chart-wrapper {{
            overflow-x: auto;
            overflow-y: hidden;
            padding: 20px;
            background: #fafafa;
        }}
        .day-chart-wrapper::-webkit-scrollbar {{ height: 12px; }}
        .day-chart-wrapper::-webkit-scrollbar-track {{ background: #e0e0e0; border-radius: 6px; }}
        .day-chart-wrapper::-webkit-scrollbar-thumb {{ background: #888; border-radius: 6px; }}
        .day-chart-scroll {{ min-width: fit-content; }}
        .legend {{
            display: flex;
            gap: 30px;
            justify-content: center;
            padding: 15px 30px;
            background: #fafafa;
            border-top: 1px solid #e0e0e0;
            flex-wrap: wrap;
        }}
        .legend-item {{ display: flex; align-items: center; gap: 8px; font-size: 13px; color: #333; }}
        .legend-color {{ width: 18px; height: 18px; border-radius: 3px; border: 2px solid rgba(0,0,0,0.1); }}
        .event-segment {{ cursor: pointer; }}
        .event-segment:hover {{ opacity: 0.8; }}
        .start-marker {{ cursor: pointer; }}
        .tooltip {{
            position: fixed;
            background: rgba(0,0,0,0.9);
            color: white;
            padding: 12px 16px;
            border-radius: 8px;
            font-size: 12px;
            pointer-events: none;
            display: none;
            z-index: 10000;
            box-shadow: 0 4px 20px rgba(0,0,0,0.4);
            max-width: 300px;
            line-height: 1.5;
        }}
        .tooltip.show {{ display: block; }}
        .tooltip .status {{ font-weight: 600; margin-bottom: 6px; font-size: 13px; padding-bottom: 6px; border-bottom: 1px solid rgba(255,255,255,0.2); }}
        .tooltip .status.up {{ color: #81C784; }}
        .tooltip .status.down {{ color: #E57373; }}
        .tooltip .row {{ margin: 4px 0; }}
        .tooltip .label {{ color: #aaa; margin-right: 6px; }}
        .tooltip .duration {{ margin-top: 6px; padding-top: 6px; border-top: 1px solid rgba(255,255,255,0.2); color: #FFD54F; font-weight: 500; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{title} - 全部日期</h1>
            <p>📊 网络连通性可视化总览 | {len(available_dates)} 天数据</p>
        </div>

        <div class="date-selector">
            <div class="date-selector-label">📅 选择日期查看详情:</div>
            <div class="date-buttons">
                <button class="date-btn active">📊 全部</button>
                {''.join(date_buttons)}
            </div>
        </div>

        <div class="stats">
            <div class="stat-card">
                <h3>总监控时间</h3>
                <div class="value">{_format_duration(total_stats['total_duration'])}</div>
                <div class="subtext">{len(available_dates)} 天</div>
            </div>
            <div class="stat-card">
                <h3>总在线时间</h3>
                <div class="value up">{_format_duration(total_stats['total_up'])}</div>
                <div class="subtext">{total_stats['uptime_ratio']:.1f}% 可用率</div>
            </div>
            <div class="stat-card">
                <h3>总离线时间</h3>
                <div class="value down">{_format_duration(total_stats['total_down'])}</div>
                <div class="subtext">{total_stats['session_count']} 个会话</div>
            </div>
            <div class="stat-card">
                <h3>总事件数</h3>
                <div class="value">{total_stats['event_count']}</div>
                <div class="subtext">状态变化次数</div>
            </div>
        </div>

        <div class="total-timeline">
            <h2>📈 总时间轴</h2>
            <div class="total-chart-wrapper">
                <div class="total-chart-inner">
                    {total_svg}
                </div>
            </div>
        </div>

        <div class="days-section">
            <h2>📅 每日详情</h2>
            {''.join(day_charts)}
        </div>

        <div class="legend">
            <div class="legend-item">
                <div class="legend-color" style="background: #4CAF50"></div>
                <span>✅ 网络连接正常 (up)</span>
            </div>
            <div class="legend-item">
                <div class="legend-color" style="background: #F44336"></div>
                <span>❌ 网络连接断开 (down)</span>
            </div>
            <div class="legend-item">
                <div class="legend-color" style="background: #2196F3"></div>
                <span>🔵 监控开始 (START)</span>
            </div>
        </div>
    </div>

    <div id="tooltip" class="tooltip"></div>

    <script>
        (function() {{
            const tooltip = document.getElementById('tooltip');

            function formatDuration(seconds) {{
                if (seconds < 60) return Math.round(seconds) + '秒';
                if (seconds < 3600) return (seconds / 60).toFixed(1) + '分钟';
                return (seconds / 3600).toFixed(1) + '小时';
            }}

            window.showDate = function(date) {{
                const url = new URL(window.location.href);
                url.searchParams.set('date', date);
                window.location.href = url.toString();
            }};

            function setupTooltips() {{
                const segments = document.querySelectorAll('.event-segment');
                segments.forEach(segment => {{
                    segment.addEventListener('mouseenter', function(e) {{
                        const type = this.getAttribute('data-type');
                        const start = this.getAttribute('data-start');
                        const end = this.getAttribute('data-end');
                        const duration = this.getAttribute('data-duration');

                        let statusClass = type === 'up' ? 'up' : 'down';
                        let statusText = type === 'up' ? '✅ 网络正常' : '❌ 网络断开';

                        tooltip.innerHTML = `
                            <div class="status ${{statusClass}}">${{statusText}}</div>
                            <div class="row"><span class="label">开始:</span>${{start}}</div>
                            <div class="row"><span class="label">结束:</span>${{end}}</div>
                            <div class="duration">⏱️ ${{duration}}</div>
                        `;
                        tooltip.classList.add('show');
                        updateTooltipPosition(e);
                    }});

                    segment.addEventListener('mousemove', updateTooltipPosition);
                    segment.addEventListener('mouseleave', () => tooltip.classList.remove('show'));
                }});

                const markers = document.querySelectorAll('.start-marker');
                markers.forEach(marker => {{
                    marker.addEventListener('mouseenter', function(e) {{
                        const time = this.getAttribute('data-time');
                        const session = this.getAttribute('data-session') || '';
                        tooltip.innerHTML = `
                            <div class="status">🔵 监控开始</div>
                            <div class="row"><span class="label">时间:</span>${{time}}</div>
                            ${{session ? '<div class="row"><span class="label">会话:</span>' + session + '</div>' : ''}}
                        `;
                        tooltip.classList.add('show');
                        updateTooltipPosition(e);
                    }});

                    marker.addEventListener('mousemove', updateTooltipPosition);
                    marker.addEventListener('mouseleave', () => tooltip.classList.remove('show'));
                }});
            }}

            function updateTooltipPosition(e) {{
                const rect = tooltip.getBoundingClientRect();
                let left = e.clientX + 15;
                let top = e.clientY - rect.height - 15;

                if (left + rect.width > window.innerWidth - 10) left = e.clientX - rect.width - 15;
                if (top < 10) top = e.clientY + 15;
                if (top + rect.height > window.innerHeight - 10) top = window.innerHeight - rect.height - 20;

                tooltip.style.left = left + 'px';
                tooltip.style.top = top + 'px';
            }}

            setupTooltips();
        }})();
    </script>
</body>
</html>'''


def _format_duration(seconds: float) -> str:
    """格式化持续时间"""
    if seconds < 60:
        return f"{seconds:.0f}秒"
    elif seconds < 3600:
        return f"{seconds / 60:.1f}分钟"
    elif seconds < 86400:
        return f"{seconds / 3600:.1f}小时"
    else:
        return f"{seconds / 86400:.1f}天"


def main():
    """命令行入口"""
    import sys

    if len(sys.argv) < 2:
        print("用法: python -m netmonviz.visualizer <日志文件路径> [输出文件路径] [标题]")
        print("示例: python -m netmonviz.visualizer /data/netlog/net_status.log output.html")
        sys.exit(1)

    filepaths = sys.argv[1:-2] if len(sys.argv) > 3 else sys.argv[1:]
    output_html = None
    title = "网络连通性图表"

    if len(sys.argv) >= 3:
        last_arg = sys.argv[-1]
        if last_arg.endswith('.html'):
            output_html = last_arg
            filepaths = sys.argv[1:-1]
        elif len(sys.argv) >= 4:
            title = sys.argv[-1]
            output_html = sys.argv[-2]
            filepaths = sys.argv[1:-2]

    if not filepaths:
        filepaths = ['/data/netlog/net_status.log']

    html = generate_visualization(filepaths, output_html, title)

    if output_html:
        print(f"可视化图表已生成: {output_html}")
    else:
        print(html)


if __name__ == '__main__':
    main()
