"""
Example: A simple keyboard echo loop + custom subroutine.
"""
import osmk
from osmk import ax, bx, cx, al

osmk.start("echo.img")

osmk.prints("Type anything (it echoes back):")
osmk.newline()

# ── Define a custom function ──
with osmk.function("print_star") as fn:
    fn.asm("mov ah, 0x0E")
    fn.asm("mov al, '*'")
    fn.asm("int 0x10")

# Print a star border
osmk.cx(10)
osmk.label("star_loop")
osmk.call("print_star")
osmk.dec(cx)
osmk.jnz("star_loop")
osmk.newline()

# ── Main echo loop ──
osmk.label("echo_loop")
osmk.readchar()           # key → AL
osmk.writechar()          # echo it back
osmk.jmp("echo_loop")    # repeat forever

osmk.build()
