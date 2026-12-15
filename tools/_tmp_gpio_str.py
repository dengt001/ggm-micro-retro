import re, sys, struct
d = open(sys.argv[1], "rb").read()
# print all ascii strings containing gpio/pwm/duty/screen or pure small ints near gpio
strs = sorted(set(m.group().decode() for m in re.finditer(rb"[\x20-\x7e]{3,}", d)))
for s in strs:
    if re.search(r"gpio|pwm|duty|screen|export|value|enable|amp|speaker|shdn|power", s, re.I):
        print(s)
