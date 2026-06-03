"""
Example: Using custom/raw assembly when osmk doesn't cover what you need.
"""
import osmk
from osmk import ax, bx

osmk.start("custom.img")

osmk.prints("Custom assembly demo")
osmk.newline()

# ── Use the high-level API for simple stuff ──
osmk.ax(0x42)
osmk.writehex()
osmk.newline()

# ── Drop to raw assembly for anything exotic ──
osmk.comment("Set video mode to 80x25 color text")
osmk.asm("""
    mov ah, 0x00
    mov al, 0x03
    int 0x10
""")

# ── Inject raw bytes directly ──
osmk.comment("NOP sled")
osmk.raw(b"\x90\x90\x90\x90")  # 4x NOP

# ── Define data manually ──
osmk.data("my_var", "dw 0x1234")

# ── Mix and match freely ──
osmk.prints("Done!")
osmk.halt()

osmk.build()
