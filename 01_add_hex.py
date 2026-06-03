"""
Example: Add two numbers and print the hex result.
This is exactly the code from the user's original idea.
"""
import osmk
from osmk import ax, bx

osmk.start("hello.img")

osmk.ax(5)            # mov ax, 5
osmk.bx(5)            # mov bx, 5
osmk.add(ax, bx)      # add ax, bx   → ax = 10 (0x000A)
osmk.writehex()        # prints "000A" on screen

osmk.build()           # assembles → hello.img (512 bytes, bootable)

# Run with:  qemu-system-i386 -drive format=raw,file=hello.img
