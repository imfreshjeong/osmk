"""
Example: Print Hello World on screen.
"""
import osmk

osmk.start("hello_world.img")

osmk.prints("Hello, World!")
osmk.newline()
osmk.prints("Welcome to my OS!")

osmk.halt()
osmk.build()
