#!/bin/sh
# Auto-run by NiLuJe bridge at boot. Launch local sidecard loop in background.
LOG=/mnt/us/emergency.log
# NOTE: do NOT self-delete. Keep this hook active so every boot shows the panel.
# sidecard_local.sh has its own duplicate-loop guard, so re-launch is harmless.

echo "$(date) boot hook fired uid=$(id -u)" > "$LOG"

# 5.3.9 busybox has no nohup/setsid; plain '&' works (non-interactive sh sends no SIGHUP)
if [ -f /mnt/us/sidecard_local.sh ]; then
    /bin/sh /mnt/us/sidecard_local.sh >> "$LOG" 2>&1 &
    echo "$(date) launched sidecard_local.sh pid=$!" >> "$LOG"
else
    echo "$(date) sidecard_local.sh NOT FOUND" >> "$LOG"
fi

# 可选:保持屏幕常亮(需要 /mnt/us/awake.enable),见 docs/deployment.md
# 浏览器模式想长期挂着不休眠时,把下面这行的注释去掉:
# /bin/sh /mnt/us/awake.sh >> "$LOG" 2>&1 &

exit 0
