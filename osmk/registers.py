"""x86 register representations for the osmk DSL."""

from __future__ import annotations


class Register:
    """
    Represents an x86 CPU register.
    
    Registers are both objects and callable:
        osmk.add(ax, bx)   # use ax as operand
        osmk.ax(5)         # call ax to set it: mov ax, 5
    """

    def __init__(self, name: str, size: int = 16):
        self.name = name
        self.size = size  # 8, 16, or 32 bits
        self._emit_fn = None  # set by engine after init

    def __call__(self, val):
        """Set this register: ax(5) → mov ax, 5"""
        if self._emit_fn is None:
            raise RuntimeError(
                "Register setter not wired. Use osmk.ax(5) instead of bare ax(5), "
                "or make sure osmk is imported."
            )
        self._emit_fn(self, val)

    def __repr__(self) -> str:
        return self.name

    def __str__(self) -> str:
        return self.name


# ── 16-bit General Purpose Registers ──
ax = Register("ax", 16)
bx = Register("bx", 16)
cx = Register("cx", 16)
dx = Register("dx", 16)

# ── 16-bit Index / Pointer Registers ──
si = Register("si", 16)
di = Register("di", 16)
sp = Register("sp", 16)
bp = Register("bp", 16)

# ── 8-bit Registers ──
al = Register("al", 8)
ah = Register("ah", 8)
bl = Register("bl", 8)
bh = Register("bh", 8)
cl = Register("cl", 8)
ch = Register("ch", 8)
dl = Register("dl", 8)
dh = Register("dh", 8)

# ── 32-bit Extended Registers ──
eax = Register("eax", 32)
ebx = Register("ebx", 32)
ecx = Register("ecx", 32)
edx = Register("edx", 32)
esi = Register("esi", 32)
edi = Register("edi", 32)
esp = Register("esp", 32)
ebp = Register("ebp", 32)

# ── Segment Registers ──
cs = Register("cs", 16)
ds = Register("ds", 16)
es = Register("es", 16)
fs = Register("fs", 16)
gs = Register("gs", 16)
ss = Register("ss", 16)

# All registers for easy import
ALL_REGISTERS = {
    "ax": ax, "bx": bx, "cx": cx, "dx": dx,
    "si": si, "di": di, "sp": sp, "bp": bp,
    "al": al, "ah": ah, "bl": bl, "bh": bh,
    "cl": cl, "ch": ch, "dl": dl, "dh": dh,
    "eax": eax, "ebx": ebx, "ecx": ecx, "edx": edx,
    "esi": esi, "edi": edi, "esp": esp, "ebp": ebp,
    "cs": cs, "ds": ds, "es": es, "fs": fs, "gs": gs, "ss": ss,
}
