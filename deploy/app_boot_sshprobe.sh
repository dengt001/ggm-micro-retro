#!/bin/sh
# boot wrapper for the Game Gear Micro (nande:/app)
# 1. optional: bring up RNDIS + dropbear SSH BEFORE the stock app (live snapshot)
# 2. start the stock SEGA app so the panel gets its known-good init
# 3. let the user watch / play the stock menu for D seconds (retro/boot.delay)
# 4. kill it and start our launcher
# Busy rule: only keep waiting while the stock app is REALLY burning CPU
# (>= 50 ticks per second) and never longer than MAXS seconds in total.
ROOT=/mnt/UDISK/system/retro
LOG=$ROOT/log/boot.txt
STOCK=/mnt/UDISK/system/app.orig
MENU=/mnt/UDISK/system/retro/menulauncher_arm
DBEAR=$ROOT/tools/dropbear
DBKEY=$ROOT/tools/dropbear_ed25519_host_key

log() { echo "$(date +%H:%M:%S) $*" >> $LOG 2>/dev/null; }

# --- optional SSH probe channel (remove $ROOT/sshprobenable to disable) ---
ssh_probe() {
  [ -x "$DBEAR" ] || { log "ssh: dropbear missing, skip"; return; }
  [ -f "$ROOT/sshprobenable" ] || { log "ssh: probe disabled (no sshprobenable)"; return; }
  local G=/sys/class/android_usb/android0
  log "ssh: bringing up rndis gadget"
  echo "rndis" > $G/functions 2>/dev/null
  echo "1" > $G/f_rndis/wceis 2>/dev/null
  echo "1" > $G/enable 2>/dev/null
  ifconfig rndis0 169.254.215.100 netmask 255.255.0.0 2>/dev/null
  mkdir -p /var/run/dropbear 2>/dev/null
  chmod 600 "$DBKEY" 2>/dev/null
  $DBEAR -B -r "$DBKEY" -P /var/run/dropbear.pid 2>>$LOG &
  log "ssh: dropbear started pid=$!"
}

D=10
[ -f $ROOT/boot.delay ] && D=$(cat $ROOT/boot.delay)
case "$D" in ''|*[!0-9]*) D=10;; esac
MAXS=10
BUSY=50

log "=== boot wrapper v3 D=${D}s max=${MAXS}s busy>=${BUSY}t ==="

ssh_probe

cd /mnt/UDISK/system
$STOCK >/dev/null 2>&1 &
SP=$!
log "stock pid=$SP, holding panel"

# wait for the panel mode switch (256x238), max 15 s
i=0
while [ $i -lt 150 ]; do
  read x y < /sys/class/graphics/fb0/virtual_size 2>/dev/null
  [ "$x" = "256" ] && [ "$y" = "238" ] && break
  kill -0 $SP 2>/dev/null || { log "stock exited early rc=$?"; break; }
  usleep 100000 2>/dev/null || sleep 1
  i=$((i+1))
done
log "panel=$x,$y after $i polls"

# dwell: D seconds base, extended only while stock is genuinely busy
elapsed=0
while [ $elapsed -lt $D ]; do
  sleep 1
  elapsed=$((elapsed+1))
done

busy_ext=0
while [ $busy_ext -lt $((MAXS - D)) ]; do
  set -- $(awk '{print $14+$15}' /proc/$SP/stat 2>/dev/null)
  [ -z "$1" ] && break
  a=$1
  sleep 1
  set -- $(awk '{print $14+$15}' /proc/$SP/stat 2>/dev/null)
  [ -z "$1" ] && break
  d=$(( $1 - a ))
  [ $d -lt $BUSY ] && break
  busy_ext=$((busy_ext+1))
done
log "dwell total ${D}s + busy ${busy_ext}s"

kill -9 $SP 2>/dev/null
wait $SP 2>/dev/null
usleep 400000 2>/dev/null || sleep 1

log "starting menu"
exec $MENU
