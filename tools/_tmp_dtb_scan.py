import re, sys
d = open(sys.argv[1], "rb").read()
keys = ("codec","audio","pwm","gpio","adc","tp_adc","spk","speaker","hp",
        "dac","amp","mic","line","volume","wheel","key","lradc","tpadc")
strs = sorted(set(m.group().decode() for m in re.finditer(rb"[A-Za-z0-9_/.-]{4,}", d)))
for s in strs:
    if any(k in s.lower() for k in keys):
        print(s)
