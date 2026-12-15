#!/bin/sh
echo "=== pwmchip0 ==="
ls /sys/devices/soc/1c21000.pwm/pwm/pwmchip0/ 2>/dev/null
echo "=== pwm0 ==="
ls /sys/devices/soc/1c21000.pwm/pwm/pwmchip0/pwm0/ 2>/dev/null
for f in duty_cycle period enable polarity; do
  echo -n "pwm0/$f="
  cat /sys/devices/soc/1c21000.pwm/pwm/pwmchip0/pwm0/$f 2>/dev/null
  echo
done
echo "=== pwm1 ==="
ls /sys/devices/soc/1c21000.pwm/pwm/pwmchip0/pwm1/ 2>/dev/null
echo "=== gpio debug ==="
cat /sys/kernel/debug/gpio 2>/dev/null | head -50
echo "=== class gpio ==="
ls /sys/class/gpio/ 2>/dev/null
