#!/bin/sh
# ============================================================
# KPW1 / 固件 5.3.9 —— 隐藏系统状态栏与浏览器工具栏
# 需 root 执行:由越狱开机 hook (emergency.sh) 调用,或 ;log runme
# 探测与执行结果写入 /mnt/us/fullscreen.log,插 USB 后可查看
# ============================================================
LOG=/mnt/us/fullscreen.log
: > "$LOG"
echo "== fullscreen probe $(date) ==" >> "$LOG"

# --- 1. 探测这台机器上到底有哪些可用的系统工具 ---
for f in /usr/local/bin/altChrome.sh \
         /usr/sbin/lipc-set-prop /usr/bin/lipc-set-prop \
         /usr/bin/wmctrl; do
    if [ -x "$f" ]; then
        echo "FOUND   $f" >> "$LOG"
    else
        echo "MISSING $f" >> "$LOG"
    fi
done

# --- 2. 隐藏系统状态栏(顶部黑条:WiFi / 电量 / 时钟) ---
# 注意:这也会连带禁用搜索框与 Menu,所以做成"有标记文件才执行"。
# 启用:  在 Kindle 盘根目录放一个空文件 fullscreen.enable
# 恢复:  删掉该文件并重启,或把下面的 disable 改成 enable
if [ -f /mnt/us/fullscreen.enable ]; then
    if command -v lipc-set-prop >/dev/null 2>&1; then
        lipc-set-prop com.lab126.pillow disableEnablePillow disable >> "$LOG" 2>&1
        echo "pillow=disabled" >> "$LOG"
    else
        echo "pillow=no lipc-set-prop" >> "$LOG"
    fi
else
    echo "pillow=skipped (no fullscreen.enable)" >> "$LOG"
fi

# --- 3. 浏览器工具栏:altChrome 模式 1 = 双指呼出,平时隐藏 ---
# 这是 PW 系列自带的"替代工具栏"行为,只影响浏览器 chrome,
# 比改系统状态栏安全,探测到就直接启用。
if [ -x /usr/local/bin/altChrome.sh ]; then
    /usr/local/bin/altChrome.sh 1 >> "$LOG" 2>&1
    echo "altChrome=mode1 (two-finger toggle)" >> "$LOG"
fi

echo "== done ==" >> "$LOG"
