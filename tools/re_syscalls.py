"""Find every syscall site in the stock app and the constants fed into it.

Reports ioctl() cmd values (r1) so we can spot the disp-layer commands the
stock app uses to light the panel.
"""
import collections
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
from capstone.arm import ARM_OP_IMM, ARM_OP_REG
from elftools.elf.elffile import ELFFile

PATH = sys.argv[1] if len(sys.argv) > 1 else r"prepared\cfw\app"

with open(PATH, "rb") as fh:
    elf = ELFFile(fh)
    t = elf.get_section_by_name(".text")
    fh.seek(t["sh_offset"])
    code = fh.read(t["sh_size"])
    base = t["sh_addr"]

NAMES = {3: "read", 4: "write", 5: "open", 6: "close", 54: "ioctl", 45: "brk",
         192: "mmap2", 91: "munmap", 162: "nanosleep"}

for mode, tag in ((CS_MODE_ARM, "ARM"), (CS_MODE_THUMB, "THUMB")):
    md = Cs(CS_ARCH_ARM, mode)
    md.detail = True
    md.skipdata = True
    ins = list(md.disasm(code, base))
    sites = []
    for i, x in enumerate(ins):
        if not x.mnemonic.startswith("svc") and not x.mnemonic.startswith("swi"):
            continue
        # look back for r7 setup
        num = None
        for j in range(i - 1, max(-1, i - 14), -1):
            y = ins[j]
            if not y.mnemonic.startswith("mov"):
                continue
            ops = y.op_str.replace(" ", "").split(",")
            if ops and ops[0] == "r7" and len(ops) == 2:
                try:
                    num = int(ops[1], 0)
                except ValueError:
                    num = None
                break
        if num is None:
            continue
        # constants loaded into r0/r1/r2 in the preceding window
        args = {}
        for j in range(i - 1, max(-1, i - 16), -1):
            y = ins[j]
            for reg in ("r0", "r1", "r2"):
                if reg in args:
                    continue
                ops = y.op_str.replace(" ", "").split(",")
                if ops and ops[0] == reg and y.mnemonic.startswith("mov") and len(ops) >= 2:
                    try:
                        args[reg] = int(ops[1], 0)
                    except ValueError:
                        args[reg] = ops[1]
                elif ops and ops[0] == reg and y.mnemonic.startswith("ldr"):
                    args[reg] = "mem"
        sites.append((x.address, tag, num, dict(args)))

    print("===== %s: %d syscall sites" % (tag, len(sites)))
    calls = collections.Counter(n for _, _, n, _ in sites)
    for n, c in sorted(calls.items(), key=lambda kv: -kv[1])[:12]:
        print("   %-10s (#%d) x%d" % (NAMES.get(n, "?"), n, c))

    io = [(a, tg, ar) for a, tg, n, ar in sites if n == 54]
    print("ioctl cmd values (r1):")
    cmds = collections.Counter()
    for a, tg, ar in io:
        r1 = ar.get("r1")
        cmds[str(r1)] += 1
    for v, c in sorted(cmds.items(), key=lambda kv: -kv[1])[:25]:
        print("   r1=%-12s x%d" % (v, c))
    print("first ioctl sites:")
    for a, tg, ar in io[:25]:
        print("   %#08x %-5s r0=%s r1=%s r2=%s" % (a, tg, ar.get("r0"), ar.get("r1"), ar.get("r2")))