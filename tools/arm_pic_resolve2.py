# -*- coding: ascii -*-
# v2: resolve ARM/Thumb PIC references using capstone operand details.
import struct, collections
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
from capstone.arm import ARM_OP_REG, ARM_OP_IMM, ARM_OP_MEM, ARM_REG_PC

APP = r"prepared\cfw\app"
fh = open(APP, "rb")
data = fh.read()
elf = ELFFile(fh)
secs = []
for s in elf.iter_sections():
    if s['sh_addr'] and s['sh_size']:
        secs.append((s.name, s['sh_addr'], s['sh_addr'] + s['sh_size'], s['sh_offset']))

def find_sec(addr):
    for n, a, b, off in secs:
        if a <= addr < b:
            return n
    return None

def rd32(addr):
    for n, a, b, off in secs:
        if a <= addr <= b - 4:
            return struct.unpack_from("<I", data, off + (addr - a))[0]
    return None

def rdstr(addr, maxlen=80):
    for n, a, b, off in secs:
        if a <= addr < b:
            p = off + (addr - a)
            out = bytearray()
            while p < len(data) and len(out) < maxlen:
                c = data[p]
                if c == 0:
                    break
                if c < 0x20 or c > 0x7e:
                    return None
                out.append(c)
                p += 1
            return out.decode("ascii") if len(out) >= 3 else None
    return None

tname, tstart, tend, toff = [s for s in secs if s[0] == ".text"][0]
code_all = data[toff:toff + (tend - tstart)]
print("text 0x%x-0x%x" % (tstart, tend))

KEEP = (".got", ".data", ".bss", ".data.rel.ro", ".rodata")
hits = []
accs = []

def run(name, md, step):
    st = {}
    cur = tstart
    while cur < tend:
        chunk = code_all[cur - tstart: cur - tstart + 4]
        if len(chunk) < 4:
            break
        got = list(md.disasm(chunk, cur, count=1))
        if not got:
            st.clear()
            cur += step
            continue
        I = got[0]
        ops = I.operands
        pcval = cur + (8 if name == "ARM" else 4)
        # literal load: ldr Rd, [pc, #imm]
        if (I.mnemonic == "ldr" and len(ops) == 2 and ops[0].type == ARM_OP_REG
                and ops[1].type == ARM_OP_MEM and ops[1].mem.base == ARM_REG_PC
                and ops[1].mem.index == 0):
            base = pcval if name == "ARM" else ((cur + 4) & ~3)
            lit = (base + ops[1].mem.disp) & 0xFFFFFFFF
            if tstart <= lit < tend:
                st[ops[0].reg] = ("lit", lit)
            else:
                st.pop(ops[0].reg, None)
            cur += I.size
            continue
        # add Rd, Rn, Rm with one PC
        if I.mnemonic == "add" and len(ops) == 3 and all(o.type == ARM_OP_REG for o in ops):
            rd, rn, rm = ops[0].reg, ops[1].reg, ops[2].reg
            src = None
            if rn == ARM_REG_PC:
                src = rm
            elif rm == ARM_REG_PC:
                src = rn
            if src is not None and src in st and st[src][0] == "lit":
                v = rd32(st[src][1])
                if v is not None:
                    t = (v + pcval) & 0xFFFFFFFF
                    k = find_sec(t)
                    st[rd] = ("abs", t)
                    if k in KEEP:
                        hits.append((cur, name, t, k, rdstr(t)))
                cur += I.size
                continue
            # pointer arithmetic with immediate
            if rn in st and st[rn][0] == "abs" and ops[2].type == ARM_OP_IMM:
                st[rd] = ("abs", (st[rn][1] + ops[2].imm) & 0xFFFFFFFF)
                cur += I.size
                continue
            if rm in st and st[rm][0] == "abs" and ops[1].type == ARM_OP_IMM:
                st[rd] = ("abs", (st[rm][1] + ops[1].imm) & 0xFFFFFFFF)
                cur += I.size
                continue
        # memory access off a known abs base
        if I.mnemonic in ("ldr", "str", "ldrb", "strb", "ldrh", "strh", "ldrsb", "ldrsh") \
                and len(ops) >= 2 and ops[1].type == ARM_OP_MEM:
            m = ops[1].mem
            if m.base in st and st[m.base][0] == "abs" and m.index == 0:
                a = (st[m.base][1] + m.disp) & 0xFFFFFFFF
                k = find_sec(a)
                if k in KEEP:
                    accs.append((cur, name, st[m.base][1], m.disp, a))
            cur += I.size
            continue
        # mov Rd, Rn copies pointer knowledge
        if I.mnemonic in ("mov", "movw") and len(ops) == 2 and all(o.type == ARM_OP_REG for o in ops):
            if ops[1].reg in st:
                st[ops[0].reg] = st[ops[1].reg]
            else:
                st.pop(ops[0].reg, None)
            cur += I.size
            continue
        if I.mnemonic in ("bl", "b", "bx", "blx", "pop", "cbz", "cbnz", "tbb", "tbh"):
            st.clear()
        cur += I.size

md_a = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
md_t = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
md_a.detail = md_t.detail = True
run("ARM", md_a, 4)
run("THUMB", md_t, 2)

print("\n=== ABS refs: %d ===" % len(hits))
seen = set()
for site, mode, t, k, s in hits:
    if (site, t) in seen:
        continue
    seen.add((site, t))
    print("  0x%06x %-5s -> 0x%06x %-12s %s" % (site, mode, t, k, repr(s) if s else ""))
print("\n=== base-reg accesses: %d ===" % len(accs))
for site, mode, base, disp, a in accs:
    print("  0x%06x %-5s base=0x%06x +0x%x -> 0x%06x %s" % (site, mode, base, disp, a, find_sec(a)))