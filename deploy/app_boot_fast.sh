#!/bin/sh
# Fast boot wrapper for Game Gear Micro (nande:/app).
#
# User decision 2026-12-16: enter our launcher quickly at power-on instead
# of dwelling in the stock app for 10-40s. The stock app is started only to
# hand over known-good panel/audio hardware init. Once the panel reports
# 256x238 plus a short settle, it is killed and the menu is exec'd.
#
# There is deliberately NO fixed long dwell, NO CPU-busy extension and NO
# input-cancel window. The stock system is reached afterwards from the
# menu's STOCK entry; that manually launched app.orig is a child of the menu
# under a blocking waitpid and is never killed by this one-shot wrapper, so
# play inside it is not interrupted. A reboot runs this fast path again.
#
# Tunable:
#   retro/boot.settle   extra seconds after panel mode is seen (default 2)

ROOT=/mnt/UDISK/system/retro
LOG=$ROOT/log/boot.txt
STOCK=/mnt/UDISK/system/app.orig
MENU=$ROOT/menulauncher_arm

log() { echo "$(date +%H:%M:%S) $*" >> "$LOG" 2>/dev/null; }

SETTLE=2
[ -f "$ROOT/boot.settle" ] && SETTLE=$(cat "$ROOT/boot.settle" 2>/dev/null)
case "$SETTLE" in ''|*[!0-9]*) SETTLE=2;; esac

PANEL_MAX=150   # 150 x 0.1s = 15s cap even if the fb node never reports

log "=== boot wrapper fast v4 settle=${SETTLE}s ==="

cd /mnt/UDISK/system || { log "cd /mnt/UDISK/system failed"; exit 1; }
"$STOCK" >/dev/null 2>&1 &
SP=$!
log "stock pid=$SP for hardware hand-off"

# Wait for the panel mode switch (256x238), same detection as v2/v3.
i=0
PX=""
PY=""
while [ $i -lt $PANEL_MAX ]; do
	read -r PX PY < /sys/class/graphics/fb0/virtual_size 2>/dev/null
	if [ "$PX" = "256" ] && [ "$PY" = "238" ]; then break; fi
	kill -0 "$SP" 2>/dev/null || { log "stock exited early during panel wait"; break; }
	usleep 100000 2>/dev/null || sleep 1
	i=$((i+1))
done
log "panel=$PX,$PY after $i polls"

# Short settle so DE/codec state stabilizes right after the mode switch.
s=0
while [ "$s" -lt "$SETTLE" ]; do
	kill -0 "$SP" 2>/dev/null || { log "stock exited during settle"; break; }
	sleep 1
	s=$((s+1))
done

log "handoff done, killing stock and starting menu"
kill -9 "$SP" 2>/dev/null
wait "$SP" 2>/dev/null
usleep 400000 2>/dev/null || sleep 1
sync

exec "$MENU"
