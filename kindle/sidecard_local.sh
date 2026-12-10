#!/bin/sh
# Kindle Side Card - WiFi pull mode + local/USB fallback
# Auto-launched by NiLuJe bridge via emergency.sh at boot.
#
# Primary (WiFi):  reads sidecard.host  -> pulls /kindle/state.txt and /kindle/frame.png
# Fallback (USB):  reads sidecard.ctl   -> same command set as before
# Local image:     sidecard.png         -> used when network is unavailable
#
# Control keys (from WiFi state.txt OR USB ctl file):
#   interval=N   repaint interval seconds (default 30)
#   hide         stop painting, clear screen, restore Kindle UI
#   show         resume painting
#   quit         exit loop entirely
LOG=/mnt/us/sidecard.log
IMG=/mnt/us/sidecard.png
CTL=/mnt/us/sidecard.ctl
HOST=/mnt/us/sidecard.host
PIDFILE=/mnt/us/sidecard.pid
CACHE=/mnt/us/sidecard_cache.png
TMPSTATE=/tmp/sc_state.txt
TMPFRAME=/tmp/sc_frame.png
TMPHB=/tmp/sc_hb.txt

trap '' HUP TERM INT

log() { echo "$(date '+%m-%d %H:%M:%S') $1" >> "$LOG"; }

echo $$ > "$PIDFILE"
log "=== START uid=$(id -u) pid=$$ (wifi+local mode) ==="

EIPS=$(command -v eips 2>/dev/null)
if [ -z "$EIPS" ]; then
    for p in /usr/bin/eips /bin/eips /usr/sbin/eips; do
        [ -x "$p" ] && EIPS="$p" && break
    done
fi
log "eips=$EIPS"
[ -z "$EIPS" ] && { log "NO EIPS, abort"; rm -f "$PIDFILE"; exit 1; }

# --- resolve server base URL ---
BASE=""
if [ -s "$HOST" ]; then
    BASE=$(tr -d '\r\n' < "$HOST" | head -1)
fi
if [ -n "$BASE" ]; then
    STATE_URL="$BASE/kindle/state.txt"
    FRAME_URL="$BASE/kindle/frame.png"
    HB_URL="$BASE/heartbeat"
    log "server=$BASE"
else
    log "no host file -> local-only mode"
fi

# --- own IP for heartbeat ---
MYIP=""
if command -v ifconfig >/dev/null 2>&1; then
    MYIP=$(ifconfig wlan0 2>/dev/null | grep -o 'inet addr:[0-9.]*' | cut -d: -f2)
fi
[ -z "$MYIP" ] && MYIP=$(cat /proc/net/route 2>/dev/null | head -1 | awk '{print $2}')

log "image size=$(wc -c < "$IMG" 2>/dev/null)"

INTERVAL=30
VISIBLE=1
RUN=1
SEQ=0
last_paint=0
hb_tick=0
paint_count=0

lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true
sleep 6

# helper: fetch a URL to file (busybox wget), return 0 on success
fetch() {
    # $1 url, $2 dest
    [ -z "$BASE" ] && return 1
    wget -q -T 3 -t 1 -O "$2" "$1" 2>/dev/null
    return $?
}

while true; do
    # ---------- 1) process WiFi state.txt ----------
    if [ -n "$BASE" ] && fetch "$STATE_URL" "$TMPSTATE"; then
        newint=$(grep '^interval=' "$TMPSTATE" 2>/dev/null | head -1 | cut -d= -f2)
        newvis=$(grep '^visible=' "$TMPSTATE" 2>/dev/null | head -1 | cut -d= -f2)
        newrun=$(grep '^run=' "$TMPSTATE" 2>/dev/null | head -1 | cut -d= -f2)
        newseq=$(grep '^seq=' "$TMPSTATE" 2>/dev/null | head -1 | cut -d= -f2)
        case "$newint" in ''|*[!0-9]*) ;; *) if [ "$newint" != "$INTERVAL" ]; then INTERVAL=$newint; log "interval=$INTERVAL (wifi)"; last_paint=0; fi ;; esac
        if [ -n "$newvis" ] && [ "$newvis" != "$VISIBLE" ]; then
            VISIBLE=$newvis
            if [ "$VISIBLE" = "0" ]; then
                "$EIPS" -c >> "$LOG" 2>&1
                lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null || true
                log "HIDDEN (wifi)"
            else
                lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true
                last_paint=0
                log "SHOWN (wifi)"
            fi
        fi
        if [ -n "$newrun" ] && [ "$newrun" != "$RUN" ]; then
            RUN=$newrun
            log "run=$RUN (wifi)"
        fi
        if [ -n "$newseq" ] && [ "$newseq" != "$SEQ" ]; then
            SEQ=$newseq
            log "state seq=$SEQ applied"
        fi
    fi

    # ---------- 2) process USB ctl file (fallback) ----------
    if [ -s "$CTL" ]; then
        tr -d '\r' < "$CTL" > /tmp/sidecard.ctl.clean
        while read -r cmd; do
            case "$cmd" in
                interval=*)
                    v=${cmd#interval=}
                    case "$v" in
                        ''|*[!0-9]*) log "bad interval: $v" ;;
                        *) INTERVAL=$v; log "interval=$INTERVAL (usb)"; last_paint=0 ;;
                    esac
                    ;;
                hide)
                    VISIBLE=0
                    "$EIPS" -c >> "$LOG" 2>&1
                    lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null || true
                    log "HIDDEN (usb)"
                    ;;
                show)
                    VISIBLE=1
                    lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true
                    last_paint=0
                    log "SHOWN (usb)"
                    ;;
                quit)
                    log "QUIT by usb ctl"
                    lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null || true
                    rm -f "$PIDFILE" "$CTL"
                    exit 0
                    ;;
                *) log "unknown cmd: $cmd" ;;
            esac
        done < /tmp/sidecard.ctl.clean
        : > "$CTL"
    fi

    # ---------- 3) quit? ----------
    if [ "$RUN" != "1" ]; then
        log "QUIT by wifi state (run=0)"
        lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null || true
        rm -f "$PIDFILE"
        exit 0
    fi

    # ---------- 4) paint ----------
    now=$(date +%s)
    if [ "$VISIBLE" -eq 1 ] && [ $((now - last_paint)) -ge "$INTERVAL" ]; then
        mode="local"
        # try WiFi frame first
        if [ -n "$BASE" ] && fetch "$FRAME_URL" "$TMPFRAME"; then
            if [ -s "$TMPFRAME" ]; then
                cp "$TMPFRAME" "$CACHE"
                "$EIPS" -g "$CACHE" >> "$LOG" 2>&1
                mode="wifi"
            fi
        else
            # network failed: repaint cached (or local) frame
            if [ -s "$CACHE" ]; then
                "$EIPS" -g "$CACHE" >> "$LOG" 2>&1
                mode="cache"
            elif [ -s "$IMG" ]; then
                "$EIPS" -g "$IMG" >> "$LOG" 2>&1
                mode="local"
            fi
        fi
        rc=$?
        last_paint=$now
        paint_count=$((paint_count + 1))
        log "paint#$paint_count rc=$rc interval=${INTERVAL}s mode=$mode"
    fi

    # ---------- 5) heartbeat (every ~10s) ----------
    hb_tick=$((hb_tick + 1))
    if [ "$hb_tick" -ge 10 ]; then
        hb_tick=0
        if [ -n "$BASE" ]; then
            wget -q -T 3 -t 1 -O "$TMPHB" \
                "$HB_URL?seq=$SEQ&ip=$MYIP&paint=$paint_count&interval=$INTERVAL&mode=$mode" \
                2>/dev/null || true
        fi
    fi

    sleep 1
done
