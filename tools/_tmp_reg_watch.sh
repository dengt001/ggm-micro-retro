#!/bin/sh
killall fillprobe_dyn 2>/dev/null
/tmp/fillprobe_dyn default 48000 >/tmp/fill.log 2>&1 &
PID=$!
sleep 1
echo "=== regs while playing ==="
cat /sys/devices/soc/1c23c00.codec/audio_reg_debug/audio_reg 2>/dev/null
echo "=== dapm ==="
cat /sys/devices/soc/sound.2/audiocodec/dapm_widget 2>/dev/null
kill $PID 2>/dev/null
sleep 1
echo "=== regs after stop ==="
cat /sys/devices/soc/1c23c00.codec/audio_reg_debug/audio_reg 2>/dev/null
echo "=== fill tail ==="
tail -3 /tmp/fill.log
