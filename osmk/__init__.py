"""
osmk — Write x86 operating systems in Python, one instruction at a time.

Usage:
    import osmk
    from osmk import ax, bx

    osmk.start("hello.img")
    osmk.ax(5)
    osmk.bx(5)
    osmk.add(ax, bx)
    osmk.writehex()
    osmk.build()

Every function call emits x86 assembly. build() assembles it into
a bootable disk image you can run in QEMU.
"""

__version__ = "0.1.3"

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Union

from osmk.registers import (
    Register,
    ax, bx, cx, dx,
    si, di, sp, bp,
    al, ah, bl, bh, cl, ch, dl, dh,
    eax, ebx, ecx, edx, esi, edi, esp, ebp,
    cs, ds, es, fs, gs, ss,
)
from osmk.engine import (
    _Program, _require_started, _get_program, _set_program,
    _operand, OSMKError, BuildError, StateError,
)

# Re-export registers at package level so users can do:
#   from osmk import ax, bx
#   osmk.add(ax, bx)

Operand = Union[Register, int, str]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  LIFECYCLE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def start(output: str = "os.img", bits: int = 16, org: int = 0x7C00) -> None:
    """
    Begin a new OS program.

    Args:
        output: Output filename (.img or .iso).
        bits:   CPU mode — 16 (real mode) or 32 (protected mode).
        org:    Origin address (default 0x7C00 for MBR boot).

    Example:
        osmk.start("hello.img")
    """
    prog = _Program(output)
    prog.bits = bits
    prog.org = org
    _set_program(prog)


def build() -> str:
    """
    Assemble everything and create the bootable image.

    Returns the path to the generated image file.
    Requires NASM to be installed on the system.

    Example:
        osmk.build()  # creates the .img file
    """
    prog = _require_started()

    if not shutil.which("nasm"):
        raise BuildError(
            "NASM not found. Install it:\n"
            "  Ubuntu/Debian: sudo apt install nasm\n"
            "  macOS:         brew install nasm\n"
            "  Windows:       https://nasm.us"
        )

    asm_source = prog.generate_asm()

    with tempfile.TemporaryDirectory() as tmpdir:
        asm_path = os.path.join(tmpdir, "program.asm")
        bin_path = os.path.join(tmpdir, "program.bin")

        with open(asm_path, "w") as f:
            f.write(asm_source)

        # Assemble with NASM
        result = subprocess.run(
            ["nasm", "-f", "bin", asm_path, "-o", bin_path],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise BuildError(f"NASM assembly failed:\n{result.stderr}")

        # Copy to output path
        output_path = os.path.abspath(prog.output)
        shutil.copy2(bin_path, output_path)

    size = os.path.getsize(output_path)
    print(f"✓ Built {output_path} ({size} bytes)")
    _set_program(None)
    return output_path


def dump_asm() -> str:
    """
    Return the generated NASM source code (without building).
    Useful for debugging or learning what your Python code produces.

    Example:
        print(osmk.dump_asm())
    """
    prog = _require_started()
    return prog.generate_asm()


def run(memory: int = 128) -> None:
    """
    Build (if needed) and launch in QEMU.

    Args:
        memory: VM RAM in MB.
    """
    prog = _require_started()
    output = prog.output

    if not os.path.exists(output):
        build()
    else:
        # Already built; prog may be cleared, just run
        pass

    qemu = "qemu-system-i386" if prog.bits <= 16 else "qemu-system-x86_64"
    if not shutil.which(qemu):
        qemu = "qemu-system-x86_64" if qemu == "qemu-system-i386" else "qemu-system-i386"
    if not shutil.which(qemu):
        raise BuildError("QEMU not found. Install: sudo apt install qemu-system-x86")

    print(f"🚀 Launching {output} in QEMU...")
    subprocess.run([
        qemu, "-drive", f"format=raw,file={output}",
        "-m", str(memory), "-no-reboot", "-no-shutdown",
    ])


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  REGISTER SETTERS  (mov reg, value)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _set_reg(reg: Register, val: Union[int, Register]) -> None:
    """Emit: mov <reg>, <val>"""
    prog = _require_started()
    prog.emit(f"mov {reg.name}, {_operand(val)}")


# Wire every register's __call__ to _set_reg
# so that osmk.ax(5) calls ax.__call__(5) → _set_reg(ax, 5)
for _robj in [
    ax, bx, cx, dx, si, di, sp, bp,
    al, ah, bl, bh, cl, ch, dl, dh,
    eax, ebx, ecx, edx, esi, edi, esp, ebp,
]:
    _robj._emit_fn = _set_reg


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  MOV (explicit)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def mov(dest: Operand, src: Operand) -> None:
    """
    MOV instruction.  →  mov dest, src

    Example:
        osmk.mov(ax, 0x0E)
        osmk.mov(bx, ax)
    """
    prog = _require_started()
    prog.emit(f"mov {_operand(dest)}, {_operand(src)}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  ARITHMETIC
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def add(dest: Operand, src: Operand) -> None:
    """ADD instruction.  →  add dest, src"""
    prog = _require_started()
    prog.emit(f"add {_operand(dest)}, {_operand(src)}")


def sub(dest: Operand, src: Operand) -> None:
    """SUB instruction.  →  sub dest, src"""
    prog = _require_started()
    prog.emit(f"sub {_operand(dest)}, {_operand(src)}")


def mul(src: Operand) -> None:
    """MUL instruction (unsigned AX = AL * src).  →  mul src"""
    prog = _require_started()
    prog.emit(f"mul {_operand(src)}")


def div(src: Operand) -> None:
    """DIV instruction (unsigned AX / src → AL=quotient, AH=remainder).  →  div src"""
    prog = _require_started()
    prog.emit(f"div {_operand(src)}")


def inc(dest: Operand) -> None:
    """INC instruction.  →  inc dest"""
    prog = _require_started()
    prog.emit(f"inc {_operand(dest)}")


def dec(dest: Operand) -> None:
    """DEC instruction.  →  dec dest"""
    prog = _require_started()
    prog.emit(f"dec {_operand(dest)}")


def neg(dest: Operand) -> None:
    """NEG instruction (two's complement).  →  neg dest"""
    prog = _require_started()
    prog.emit(f"neg {_operand(dest)}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  BITWISE / LOGIC
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def and_(dest: Operand, src: Operand) -> None:
    """AND instruction.  →  and dest, src"""
    prog = _require_started()
    prog.emit(f"and {_operand(dest)}, {_operand(src)}")


def or_(dest: Operand, src: Operand) -> None:
    """OR instruction.  →  or dest, src"""
    prog = _require_started()
    prog.emit(f"or {_operand(dest)}, {_operand(src)}")


def xor(dest: Operand, src: Operand) -> None:
    """XOR instruction.  →  xor dest, src"""
    prog = _require_started()
    prog.emit(f"xor {_operand(dest)}, {_operand(src)}")


def not_(dest: Operand) -> None:
    """NOT instruction.  →  not dest"""
    prog = _require_started()
    prog.emit(f"not {_operand(dest)}")


def shl(dest: Operand, count: Operand) -> None:
    """Shift left.  →  shl dest, count"""
    prog = _require_started()
    prog.emit(f"shl {_operand(dest)}, {_operand(count)}")


def shr(dest: Operand, count: Operand) -> None:
    """Shift right.  →  shr dest, count"""
    prog = _require_started()
    prog.emit(f"shr {_operand(dest)}, {_operand(count)}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  COMPARE / JUMP / CONTROL FLOW
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def cmp(a: Operand, b: Operand) -> None:
    """CMP instruction.  →  cmp a, b"""
    prog = _require_started()
    prog.emit(f"cmp {_operand(a)}, {_operand(b)}")


def label(name: str) -> None:
    """
    Define a label at the current position.

    Regular labels are global. Prefix with '.' for NASM local labels
    (scoped to the nearest global label above them).

    Example:
        osmk.label("main")          # global label
        osmk.label(".loop")         # local to 'main'
        osmk.dec(cx)
        osmk.jnz(".loop")           # jumps to main's .loop

        osmk.label("other")         # new global scope
        osmk.label(".loop")         # different .loop, local to 'other'
    """
    prog = _require_started()
    # Labels go at column 0 (no indent) — we mark them specially
    prog.instructions.append(f"\n{name}:")


def jmp(target: str) -> None:
    """Unconditional jump.  →  jmp target"""
    prog = _require_started()
    prog.emit(f"jmp {target}")


def je(target: str) -> None:
    """Jump if equal (ZF=1).  →  je target"""
    prog = _require_started()
    prog.emit(f"je {target}")


def jne(target: str) -> None:
    """Jump if not equal.  →  jne target"""
    prog = _require_started()
    prog.emit(f"jne {target}")


def jl(target: str) -> None:
    """Jump if less (signed).  →  jl target"""
    prog = _require_started()
    prog.emit(f"jl {target}")


def jg(target: str) -> None:
    """Jump if greater (signed).  →  jg target"""
    prog = _require_started()
    prog.emit(f"jg {target}")


def jle(target: str) -> None:
    """Jump if less or equal.  →  jle target"""
    prog = _require_started()
    prog.emit(f"jle {target}")


def jge(target: str) -> None:
    """Jump if greater or equal.  →  jge target"""
    prog = _require_started()
    prog.emit(f"jge {target}")


def jz(target: str) -> None:
    """Jump if zero.  →  jz target"""
    prog = _require_started()
    prog.emit(f"jz {target}")


def jnz(target: str) -> None:
    """Jump if not zero.  →  jnz target"""
    prog = _require_started()
    prog.emit(f"jnz {target}")


def jc(target: str) -> None:
    """Jump if carry.  →  jc target"""
    prog = _require_started()
    prog.emit(f"jc {target}")


def call(target: str) -> None:
    """CALL a subroutine.  →  call target"""
    prog = _require_started()
    prog.emit(f"call {target}")


def ret() -> None:
    """Return from subroutine.  →  ret"""
    prog = _require_started()
    prog.emit("ret")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  STACK
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def push(src: Operand) -> None:
    """PUSH to stack.  →  push src"""
    prog = _require_started()
    prog.emit(f"push {_operand(src)}")


def pop(dest: Operand) -> None:
    """POP from stack.  →  pop dest"""
    prog = _require_started()
    prog.emit(f"pop {_operand(dest)}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  INTERRUPTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def interrupt(num: int) -> None:
    """
    Software interrupt.  →  int <num>

    Common BIOS interrupts:
        0x10 — Video services
        0x13 — Disk services
        0x16 — Keyboard services
    """
    prog = _require_started()
    prog.emit(f"int 0x{num:02X}")


def cli() -> None:
    """Clear interrupt flag (disable interrupts)."""
    prog = _require_started()
    prog.emit("cli")


def sti() -> None:
    """Set interrupt flag (enable interrupts)."""
    prog = _require_started()
    prog.emit("sti")


def hlt() -> None:
    """Halt the CPU until next interrupt."""
    prog = _require_started()
    prog.emit("hlt")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  OUTPUT — HIGH-LEVEL HELPERS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def writehex() -> None:
    """
    Print AX as a 4-digit hex string (e.g. "000A").
    Uses BIOS int 0x10 teletype output.

    Example:
        osmk.ax(255)
        osmk.writehex()   # prints "00FF"
    """
    prog = _require_started()
    prog._has_writehex = True
    prog.emit("call __writehex__")


def writechar(char: Union[str, int, None] = None) -> None:
    """
    Print a single character.

    - No arg: prints whatever is currently in AL.
    - str:    prints that character.
    - int:    prints the ASCII character for that code.

    Example:
        osmk.writechar("A")
        osmk.writechar(0x41)   # also prints 'A'
    """
    prog = _require_started()
    prog._has_writechar = True
    if char is not None:
        if isinstance(char, str):
            prog.emit(f"mov al, '{char[0]}'")
        else:
            prog.emit(f"mov al, {char}")
    prog.emit("call __writechar__")


def prints(text: str) -> None:
    """
    Print a string to the screen.

    Defines the string in the data section and calls
    the built-in print subroutine.

    Example:
        osmk.prints("Hello, World!")
    """
    prog = _require_started()
    prog._has_print = True
    lbl = prog.unique_label("str")
    # Escape for NASM
    safe = text.replace("'", "',0x27,'")
    prog.emit_data(f"{lbl}: db '{safe}', 0")
    prog.emit(f"mov si, {lbl}")
    prog.emit("call __print__")


def newline() -> None:
    """Print a CR+LF newline."""
    prog = _require_started()
    prog._has_newline = True
    prog.emit("call __newline__")


def readchar() -> None:
    """
    Wait for a keypress. The ASCII code goes into AL.

    Example:
        osmk.readchar()     # AL now has the key
        osmk.writechar()    # echo it back
    """
    prog = _require_started()
    prog._has_readchar = True
    prog.emit("call __readchar__")


def halt() -> None:
    """
    Halt the CPU in an infinite loop (cli + hlt).
    If you don't call this, osmk adds one automatically at the end.
    """
    prog = _require_started()
    prog._has_halt = True
    prog.emit("cli")
    prog.emit(".__halt_user:")
    prog.emit("hlt")
    prog.emit("jmp .__halt_user")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#  CUSTOM / ESCAPE HATCH
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def asm(code: str) -> None:
    """
    Inject raw NASM assembly. One or more lines.

    Example:
        osmk.asm("mov ah, 0x0E")
        osmk.asm("int 0x10")

        # Multi-line:
        osmk.asm(\"\"\"
            mov ah, 0x0E
            mov al, 'X'
            int 0x10
        \"\"\")
    """
    prog = _require_started()
    for line in code.strip().splitlines():
        stripped = line.strip()
        if stripped:
            # If it's a label (ends with ':'), don't indent
            if stripped.endswith(":"):
                prog.instructions.append(f"\n{stripped}")
            else:
                prog.emit(stripped)


def raw(data: bytes) -> None:
    """
    Inject raw bytes into the binary.

    Example:
        osmk.raw(b"\\xEB\\xFE")  # infinite loop: jmp $
    """
    prog = _require_started()
    hex_str = ", ".join(f"0x{b:02X}" for b in data)
    prog.emit(f"db {hex_str}")


def data(name: str, value: str) -> None:
    """
    Define a named data variable.

    Example:
        osmk.data("greeting", "db 'Hello!', 0")
        osmk.asm("mov si, greeting")
    """
    prog = _require_started()
    prog.emit_data(f"{name}: {value}")


def function(name: str) -> "_FunctionBuilder":
    """
    Define a callable subroutine.

    Example:
        with osmk.function("beep") as fn:
            fn.asm("mov ah, 0x0E")
            fn.asm("mov al, 0x07")
            fn.asm("int 0x10")

        osmk.call("beep")
    """
    prog = _require_started()
    return _FunctionBuilder(prog, name)


class _FunctionBuilder:
    """
    Context manager for building subroutines.

    Labels inside a function are automatically scoped using NASM's
    local label syntax (.prefix), so you can reuse names like '.loop'
    across different functions without collisions.

    The `ret` instruction is appended automatically on exit.

    Example:
        with osmk.function("count_down") as fn:
            fn.label(".loop")        # becomes .loop (local to count_down)
            fn.dec(cx)
            fn.jnz(".loop")
            # ret is auto-added here
    """

    def __init__(self, prog: _Program, name: str):
        self.prog = prog
        self.name = name
        self.body: list[str] = []

    def __enter__(self) -> "_FunctionBuilder":
        return self

    def __exit__(self, *_) -> None:
        self.prog.subroutines[self.name] = self.body

    # ── Raw assembly ──

    def asm(self, code: str) -> None:
        """Add raw assembly to this function."""
        for line in code.strip().splitlines():
            stripped = line.strip()
            if stripped:
                self.body.append(stripped)

    def emit(self, instruction: str) -> None:
        """Add a single instruction."""
        self.body.append(instruction)

    # ── Labels & jumps ──

    def label(self, name: str) -> None:
        """Add a label (auto-prefixed with '.' if not already local)."""
        if not name.startswith("."):
            name = f".{name}"
        self.body.append(f"\n{name}:")

    def jmp(self, target: str) -> None:
        self.body.append(f"jmp {target}")

    def je(self, target: str) -> None:
        self.body.append(f"je {target}")

    def jne(self, target: str) -> None:
        self.body.append(f"jne {target}")

    def jz(self, target: str) -> None:
        self.body.append(f"jz {target}")

    def jnz(self, target: str) -> None:
        self.body.append(f"jnz {target}")

    def jl(self, target: str) -> None:
        self.body.append(f"jl {target}")

    def jg(self, target: str) -> None:
        self.body.append(f"jg {target}")

    # ── Arithmetic ──

    def add(self, dest: Operand, src: Operand) -> None:
        self.body.append(f"add {_operand(dest)}, {_operand(src)}")

    def sub(self, dest: Operand, src: Operand) -> None:
        self.body.append(f"sub {_operand(dest)}, {_operand(src)}")

    def inc(self, dest: Operand) -> None:
        self.body.append(f"inc {_operand(dest)}")

    def dec(self, dest: Operand) -> None:
        self.body.append(f"dec {_operand(dest)}")

    def cmp(self, a: Operand, b: Operand) -> None:
        self.body.append(f"cmp {_operand(a)}, {_operand(b)}")

    # ── Registers ──

    def mov(self, dest: Operand, src: Operand) -> None:
        self.body.append(f"mov {_operand(dest)}, {_operand(src)}")

    def push(self, src: Operand) -> None:
        self.body.append(f"push {_operand(src)}")

    def pop(self, dest: Operand) -> None:
        self.body.append(f"pop {_operand(dest)}")

    # ── I/O ──

    def interrupt(self, num: int) -> None:
        self.body.append(f"int 0x{num:02X}")

    def call(self, target: str) -> None:
        self.body.append(f"call {target}")

    def comment(self, text: str) -> None:
        self.body.append(f"; {text}")


def comment(text: str) -> None:
    """Add a comment to the assembly output."""
    prog = _require_started()
    prog.emit(f"; {text}")
