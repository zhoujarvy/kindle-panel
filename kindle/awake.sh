#!/bin/sh
# ============================================================
# 保持 Kindle 不进屏保 / 不休眠,用于常驻信息屏(浏览器模式也可)
# 需要 root:由越狱开机 hook (emergency.sh) 后台调用,或 ;log runme
#
# 启用:  在 Kindle 盘根目录放一个空文件 awake.enable
# 停用:  删掉 awake.enable (脚本会把属性设回 0 并自动退出)
# 日志:  /mnt/us/awake.log
#
# 原理: com.lab126.powerd 的 preventScreenSaver 是运行时属性,
#       重启后会被清零,部分固件在状态切换时也会重置,所以周期性补设。
#       副作用:WiFi 会一直保持连接,耗电明显高于休眠状态。
# ============================================================
LOG=/mnt/us/awake.log
FLAG=/mnt/us/awake.enable

LIPC=""
for p in /usr/sbin/lipc-set-prop /usr/bin/lipc-set-prop /usr/local/bin/lipc-set-prop; do
    [ -x "$p" ] && LIPC="$p" && break
done
[ -z "$LIPC" ] && LIPC=$(command -v lipc-set-prop 2>/dev/null)

echo "== awake $(date) ==" > "$LOG"
if [ -z "$LIPC" ]; then
    echo "lipc-set-prop NOT FOUND, abort" >> "$LOG"
    exit 1
fi
if [ ! -f "$FLAG" ]; then
    echo "no awake.enable, skip" >> "$LOG"
    exit 0
fi

keep_on()  { "$LIPC" com.lab126.powerd preventScreenSaver 1 >> "$LOG" 2>&1; }
restore()  { "$LIPC" com.lab126.powerd preventScreenSaver 0 >> "$LOG" 2>&1; }

echo "lipc=$LIPC enabled" >> "$LOG"
keep_on
if [ -x /usr/sbin/lipc-get-prop ]; then
    /usr/sbin/lipc-get-prop com.lab126.powerd status >> "$LOG" 2>&1
fi

trap 'restore; echo "$(date) signal, restored" >> "$LOG"; exit 0' HUP TERM INT

while [ -f "$FLAG" ]; do
    keep_on
    sleep 60
done

restore
echo "$(date) flag removed, screensaver restored" >> "$LOG"
exit 0
