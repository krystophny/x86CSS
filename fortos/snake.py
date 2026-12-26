#!/usr/bin/env python3
"""Builds ../snake.html: a game in A1 on x86CSS. The board is memory, and nothing else is written"""
import html
import os
import re

from faster_css import faster, table
from processor import HERE, SCREEN, digits, processor, put_page

PROGRAM, KEYS, WALL = 0x100, 0x200, 3
BOARD = [16 * row + column for row in range(1, 13) for column in range(1, 13)]
ARROWS = """
  const ways = {ArrowRight: 1, ArrowLeft: 255, ArrowDown: 16, ArrowUp: 240};
  let released = 0;
  document.onkeydown = (event) => {
    if (!ways[event.key]) return;
    event.preventDefault();
    released = 0;
    document.body.style.setProperty("--press", ways[event.key]);
  };
  // A short press stays for two instructions, so that the processor sees it
  document.onkeyup = () => { released = 2; };
  function release() {
    if (released && --released == 0) document.body.style.removeProperty("--press");
  }
"""


def read(name):
    with open(os.path.join(HERE, name)) as file:
        return file.read()


def assemble(source, names):
    """A1. Also the address of each line"""
    output, places = b"", {}
    for number, line in enumerate(source):
        text = digits(line)
        if text.startswith(":"):
            names[text[1:]] = len(output)
        elif text:
            places[PROGRAM + len(output)] = [("", number)]
            code, distance, name = text.partition(">")
            output += bytes.fromhex(code)
            if distance:
                output += ((names.get(name, 0) - len(output) - 2) & 0xFFFF).to_bytes(2, "little")
    return output, places


source = read("snake.a1").splitlines()
source = source[source.index(":start"):]
names = {}
assemble(source, names)
program, lines = assemble(source, names)
assert PROGRAM + len(program) <= KEYS

read_only = [(address, WALL) for address in range(PROGRAM) if address not in BOARD]
read_only += [(PROGRAM + i, byte) for i, byte in enumerate(program)] + SCREEN + [(KEYS + 2, "var(--press)")]
page = processor(program, PROGRAM, KEYS + 2)
page = faster(page, read_only, [*range(PROGRAM + len(program), KEYS), *range(0x2100, 0x2110)])
for place, value in ((KEYS, 1), (KEYS + 1, 255)):         # the snake looks to the right
    page = page.replace(f"--__1m{place}: var(--__2m{place}, 0)", f"--__1m{place}: var(--__2m{place}, {value})")
    page = page.replace(f"--__2m{place}: var(--__0m{place}, 0)", f"--__2m{place}: var(--__0m{place}, {value})")

squares = ",".join(f"calc({a % 16} * var(--size)) calc({a // 16 - 1} * var(--size)) --tint(var(--m{a}))" for a in BOARD)
first, last = PROGRAM + names["wait"], PROGRAM + names["wait"] + 7
style = table(lines, "lineOf", ";else:0") + read("snake.css").replace("SQUARES", squares)
style = style.replace("WAITMIDDLE", str((first + last) / 2)).replace("WAITHALF", str((last - first) / 2))
body = read("snake.html").replace("SOURCE", html.escape("\n".join(source))).replace("BYTES", str(len(program)))
page = put_page(page, body, style, -1)
page = re.sub(r"<title>.*?</title>", "<title>Snake in CSS</title>", page)
page = page.replace("  function animate() {\n    tickInstruction();", ARROWS + "\n  function animate() {\n    tickInstruction();\n    release();")
with open(os.path.join(HERE, "..", "snake.html"), "w") as file:
    file.write(page)
print(len(program), "bytes")
