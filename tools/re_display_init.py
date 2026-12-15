"""Hunt the display init sequence in the stock Game Gear Micro app.

Finds the string references to /dev/fb0, /dev/disp and
/sys/kernel/screen_update/update, then dumps the surrounding function
with ioctl (svc with r7=54) call sites highlighted.

Usage: python tools/re_display_init.py <app_binary>
"""
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
from elftools.elf.elffile import ELFFile

TARGETS = [b"/dev/fb0", b"/dev/disp", b"/sys/kernel/screen_update/update",
           b"FBIO", b"disp", b"screen_update"]


def load(path):
    with open(path, "rb") as f:
        elf = ELFFile(f)
        secs = []
        for s in elf.iter_sections():
            if s["sh_flags"] & 0x4 and s["sh_size"]:      # SHF_EXECINSTR
                secs.append((s["sh_addr"], s.data()))
        data = elf.get_section_by_name(".rodata")
        ro = data.data() if data else b""
        roaddr = data["sh_addr"] if data else 0
        return secs, ro, roaddr


def main():
    path = sys.argv[1]
    secs, ro, roaddr = load(path)
    print("text sections:", [(hex(a), len(d)) for a, d in secs])
    addrs = {}
    for t in TARGETS:
        i = ro.find(t)
        while i >= 0:
            addrs[roaddr + i] = t.decode("latin1")
            i = ro.find(t, i + 1)
    for a, t in sorted(addrs.items()):
        print("string %-32s @ %#x" % (t, a))

    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    md.skipdata = True
    base, blob = max(secs, key=lambda x: len(x[1]))
    print("disassembling %#x..%#x (%d bytes)" % (base, base + len(blob), len(blob)))

    insns = list(md.disasm(blob, base))
    print("instructions:", len(insns))

    # collect literal loads (ldr rd, [pc, #imm]) that point at our strings
    lits = []
    for i, ins in enumerate(insns):
        if ins.mnemonic == "ldr" and "[pc," in ins.op_str:
            try:
                off = int(ins.op_str.split("#")[-1].rstrip("]"), 0)
            except Exception:
                continue
            litaddr = ins.address + 8 + off
            p = litaddr - base
            if 0 <= p <= len(blob) - 4:
                val = int.from_bytes(blob[p:p + 4], "little")
                if val in addrs:
                    lits.append((i, ins, val, addrs[val]))
    print("literal references:")
    for i, ins, val, name in lits:
        print("  %#x  %s %s   -> %s" % (ins.address, ins.mnemonic, ins.op_str, name))

    # dump +-160 instructions around every reference, marking svc/r7=54
    for i, ins, val, name in lits:
        lo, hi = max(0, i - 160), min(len(insns), i + 200)
        print("\n===== context for %s @ %#x =====" % (name, ins.address))
        prev = []
        for j in range(lo, hi):
            x = insns[j]
            mark = ""
            if x.mnemonic in ("svc", "swi"):
                mark = "   <== SVC  (r7=%s r0=%s r1=%s r2=%s)" % (
                    reg(x, "r7"), reg(x, "r0"), reg(x, "r1"), reg(x, "r2"))
            print("%#010x  %-8s %-28s%s" % (x.address, x.mnemonic, x.op_str, mark))


def reg(ins, want):
    """best effort: walk back for last write to reg."""
    return "?"


if __name__ == "__main__":
    main()