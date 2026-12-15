#!/bin/sh
# Read-only snapshot of live audio/GPIO/PWM state. Run over SSH while the
# stock app is running and making sound. Does not write anything to the device.
echo "===== WHOAMI / UPTIME ====="
id; uptime 2>/dev/null; date 2>/dev/null

echo "===== RUNNING PROCS ====="
ps 2>/dev/null | head -40

echo "===== GPIO SYSFS ====="
ls -la /sys/class/gpio/ 2>&1
for g in /sys/class/gpio/gpio[0-9]*; do
  [ -d "$g" ] || continue
  echo "--- $g"
  cat "$g/direction" 2>&1
  cat "$g/value" 2>&1
  cat "$g/edge" 2>&1
done

echo "===== PWM SYSFS ====="
ls -la /sys/class/pwm/ 2>&1
for p in /sys/class/pwm/pwmchip0/pwm*; do
  [ -d "$p" ] || continue
  echo "--- $p"
  cat "$p/period" 2>&1
  cat "$p/duty_cycle" 2>&1
  cat "$p/enable" 2>&1
  cat "$p/polarity" 2>&1
done

echo "===== CODEC REGS ====="
cat /sys/devices/soc/1c23c00.codec/audio_reg_debug/audio_reg 2>&1

echo "===== DAPM BIAS ====="
cat /sys/kernel/debug/asoc/audiocodec/dapm/bias_level 2>&1

echo "===== MIXER CONTROLS ====="
# no tinymix/amixer on device: use the uploaded probe if present
[ -x /tmp/mixprobe_dyn ] && /tmp/mixprobe_dyn hw:0 2>&1
echo "--- pcm status ---"
cat /proc/asound/card0/pcmC0D0p/status 2>&1
ls /proc/asound/card0/ 2>&1

echo "===== /proc/asound ====="
cat /proc/asound/version 2>&1
cat /proc/asound/cards 2>&1
cat /proc/asound/card0/pcmC0D0p/* 2>&1 | head -40

echo "===== USB / NET ====="
ifconfig 2>&1 | head -30

echo "===== SNAPSHOT DONE ====="
