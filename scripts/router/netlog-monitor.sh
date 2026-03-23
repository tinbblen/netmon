#!/bin/sh

LOG_FILE="/data/netlog/net_status.log"
PIDFILE="/tmp/netlog-monitor.pid"

mkdir -p /data/netlog 2>/dev/null
[ -f "$PIDFILE" ] && kill $(cat $PIDFILE) 2>/dev/null
echo $$ > $PIDFILE

echo "$(date '+%Y-%m-%d %H:%M:%S') START" >> $LOG_FILE

LAST_STATE=""

while true; do
    # 直接读取LED状态（反映led_srv的检测结果）
    BLUE=$(cat /sys/class/leds/led_blue/brightness 2>/dev/null)
    YELLOW=$(cat /sys/class/leds/led_yellow/brightness 2>/dev/null)
    
    if [ "$BLUE" = "1" ] && [ "$YELLOW" = "0" ]; then
        CURRENT_STATE="up"
    elif [ "$BLUE" = "0" ] && [ "$YELLOW" = "1" ]; then
        CURRENT_STATE="down"
    else
        CURRENT_STATE="unknown"
    fi
    
    if [ "$CURRENT_STATE" != "$LAST_STATE" ] && [ "$CURRENT_STATE" != "unknown" ]; then
        echo "$(date '+%Y-%m-%d %H:%M:%S') $CURRENT_STATE" >> $LOG_FILE
        LAST_STATE=$CURRENT_STATE
    fi
    
    sleep 5
done
