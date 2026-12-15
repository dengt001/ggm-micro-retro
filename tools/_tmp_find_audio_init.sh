#!/bin/sh
echo "=== rcS.d ==="
ls /etc/rcS.d/ 2>/dev/null
echo "=== init.d audio-ish ==="
ls /etc/init.d/ 2>/dev/null
echo "=== grep gpio/pwm/speaker/amp/dac/headphone in init scripts ==="
grep -rilE 'gpio|pwm|speaker|amp|dac|headphone|hp_|spker|shdn|export|duty' /etc/init.d/ /etc/rcS.d/ /etc/rc*.d /etc/profile 2>/dev/null
echo "=== dump matches ==="
grep -rinE 'gpio|pwm|duty_cycle|speaker|headphone|spker|shdn|export' /etc/init.d/ /etc/rcS.d/ 2>/dev/null
