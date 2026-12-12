#!/bin/sh
# ============================================================
# KPW1 / 固件 5.3.9 —— 隐藏系统状态栏与浏览器工具栏
# 需要 root:由越狱开机 hook (emergency.sh) 后台调用
#
# 启用:  在 Kindle 盘根目录放一个空文件 fullscreen.enable
# 停用:  删掉 fullscreen.enable (脚本会恢复 chrome 并自动退出)
# 日志:  /mnt/us/fullscreen.log、/mnt/us/lipc-probe.log
#
# 背景:5.3.9 上没有 /usr/local/bin/altChrome.sh(那是较新固件的东西),
#       但 /usr/bin/lipc-set-prop 可用。因此走 LIPC 原生属性:
#         com.lab126.pillow disableEnablePillow disable  -> 隐藏顶部状态栏
#       若存在 wmctrl,再把 titleBar 窗口高度压到 1px 隐藏浏览器工具栏。
#       首次启动会把 lipc-probe -a 的完整输出写到 /mnt/us/lipc-probe.log,
#       插 USB 即可查看这台设备到底支持哪些 chrome 属性,便于后续精准适配。
# ============================================================
LOG=/mnt/us/fullscreen.log
PROBE=/mnt/us/lipc-probe.log
FLAG=/mnt/us/fullscreen.enable

LIPC=""
for p in /usr/sbin/lipc-set-prop /usr/bin/lipc-set-prop /usr/local/bin/lipc-set-prop; do
    [ -x "$p" ] && LIPC="$p" && break
done
[ -z "$LIPC" ] && LIPC=$(command -v lipc-set-prop 2>/dev/null)
WM=$(command -v wmctrl 2>/dev/null)

: > "$LOG"
echo "== fullscreen probe $(date) ==" >> "$LOG"

# --- 1. 探测这台机器上到底有哪些可用的系统工具 ---
for f in /usr/local/bin/altChrome.sh /usr/bin/wmctrl /usr/bin/xdotool \
         /etc/xdg/awesome/rc.lua /usr/bin/lipc-probe; do
    if [ -x "$f" ] || [ -f "$f" ]; then
        echo "FOUND   $f" >> "$LOG"
    else
        echo "MISSING $f" >> "$LOG"
    fi
done
echo "lipc-set-prop=${LIPC:-NOT FOUND}" >> "$LOG"
echo "wmctrl=${WM:-NOT FOUND}" >> "$LOG"

# --- 2. 导出 LIPC 属性表,只把 chrome 相关的行同时写进主日志 ---
if command -v lipc-probe >/dev/null 2>&1; then
    lipc-probe -a > "$PROBE" 2>&1
    echo "lipc-probe lines=$(wc -l < "$PROBE")" >> "$LOG"
    grep -iE 'chrome|pillow|titlebar|browser|com\.lab126\.chromebar' "$PROBE" >> "$LOG" 2>/dev/null
    if grep -q 'com.lab126.chromebar' "$PROBE" 2>/dev/null; then
        echo "chromebar=service present" >> "$LOG"
    else
        echo "chromebar=service absent" >> "$LOG"
    fi
else
    echo "lipc-probe NOT FOUND" >> "$LOG"
fi

if [ -z "$LIPC" ]; then
    echo "lipc-set-prop NOT FOUND, abort" >> "$LOG"
    exit 1
fi
if [ ! -f "$FLAG" ]; then
    echo "no fullscreen.enable, skip" >> "$LOG"
    exit 0
fi

# --- 3. 隐藏 chrome:属性值可能被唤醒/状态切换重置,所以每 60 秒补设 ---
hide() {
    "$LIPC" com.lab126.pillow disableEnablePillow disable >> "$LOG" 2>&1
    # Awesome WM 有时需要执行两次才生效;KPW1 屏宽 758
    if [ -n "$WM" ]; then
        "$WM" -r L:C_N:titleBar_ID:system -e '0,0,0,758,1' >> "$LOG" 2>&1
        "$WM" -r L:C_N:titleBar_ID:system -e '0,0,0,758,1' >> "$LOG" 2>&1
    fi
}
restore() {
    "$LIPC" com.lab126.pillow disableEnablePillow enable >> "$LOG" 2>&1
    if [ -n "$WM" ]; then
        "$WM" -r L:C_N:titleBar_ID:system -e '0,0,0,758,30' >> "$LOG" 2>&1
    fi
}

echo "$(date) applying: pillow=disable wmctrl=${WM:-none}" >> "$LOG"
hide
echo "== done, entering guard loop ==" >> "$LOG"

trap 'restore; echo "$(date) signal, chrome restored" >> "$LOG"; exit 0' HUP TERM INT

while [ -f "$FLAG" ]; do
    hide
    sleep 60
done

restore
echo "$(date) flag removed, chrome restored" >> "$LOG"
exit 0
