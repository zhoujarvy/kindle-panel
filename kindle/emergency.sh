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

# 隐藏浏览器工具栏:altChrome 模式 1(双指呼出,平时隐藏)
# 只有存在 /mnt/us/fullscreen.enable 时才额外禁用系统状态栏,默认跳过
if [ -f /mnt/us/fullscreen.sh ]; then
    /bin/sh /mnt/us/fullscreen.sh >> "$LOG" 2>&1 &
    echo "$(date) launched fullscreen.sh pid=$!" >> "$LOG"
fi

# 保持屏幕常亮:仅在存在 /mnt/us/awake.enable 时生效,删掉标记即恢复休眠
# 见 docs/deployment.md「防止自动休眠」
if [ -f /mnt/us/awake.sh ]; then
    /bin/sh /mnt/us/awake.sh >> "$LOG" 2>&1 &
    echo "$(date) launched awake.sh pid=$!" >> "$LOG"
fi

exit 0
