#!/usr/bin/env python3
"""Builds ../bootstrap.html: the seed of FortOS translates A1, and A1 translates a program, on x86CSS.
Also ../x86css.html, the seed with the keyboard, with the same corrections"""
import html
import os
import re
import subprocess
import sys

from faster_css import faster, table
from processor import SCREEN, digits, processor, put_page

HERE = os.path.dirname(os.path.abspath(__file__))
SEED, A1, PROGRAM, NAMES, MEMORY, TAPE = 0x10, 0x60, 0x100, 0x130, 0x170, 0x400
COLUMNS = 32                                    # of the picture of the memory


def read(name):
    with open(os.path.join(HERE, name)) as file:
        return file.read()


def code(line, start, names):
    """Number of bytes of a line"""
    text = digits(line)
    return 0 if text.startswith(":") else len(text.split(">")[0]) // 2 + 2 * (">" in text)


seed = bytes.fromhex("".join(map(digits, read("seed.hex").splitlines())))
a1 = bytes.fromhex("".join(map(digits, read("a1.hex").splitlines())))
assert SEED + len(seed) <= A1 and A1 + len(a1) <= PROGRAM

# The tape: A1 as digits, 16 bytes in a line, the program as text for A1. A zero ends each part
tape_lines = [a1[i:i + 16].hex() for i in range(0, len(a1), 16)] + ["\0"]
tape_lines += [digits(line) for line in read("program.a1").splitlines() if digits(line)] + ["\0"]
tape, places = "", {}
for row, line in enumerate(tape_lines):
    text = line if line == "\0" else line + "\n"
    for column, _ in enumerate(text):
        places[TAPE + len(tape) + column] = [("", 100 * row + column)]
    tape += text

# Where each instruction stands in its source: 1000 * step + line
lines, sources = {}, ""
for step, (name, address) in enumerate((("seed.hex", SEED), ("a1.hex", A1), ("program.a1", PROGRAM)), 1):
    source = read(name).splitlines()
    source = source[next(i for i, line in enumerate(source) if digits(line) or re.match(r"! \w+:$", line)):]
    sources += f"<pre>{html.escape(chr(10).join(source))}</pre>"
    for number, line in enumerate(source):
        size = code(line, address, None)
        if size:
            lines[address] = [("", 1000 * step + number)]
            if "jmp halt" in line:
                lines[address] = [("", 4000 + number)]
                halt = address
            if "call bx" in line:
                lines[0x2000] = lines[address]
        address += size

page = processor(seed, SEED, MEMORY)
read_only = [(TAPE + i, ord(c)) for i, c in enumerate(tape)] + [(SEED + i, byte) for i, byte in enumerate(seed)]
page = faster(page, read_only + SCREEN, [*range(SEED), *range(SEED + len(seed), A1), *range(0x2100, 0x2110)])
cells = ",".join(f"{10 * (i % COLUMNS) + 10}px {10 * (i // COLUMNS)}px rgb(var(--m{A1 + i}), var(--m{A1 + i}), var(--m{A1 + i}))"
                 for i in range(NAMES + 32 - A1))
style = table(lines, "lineOf", ";else:1000") + table(places, "placeOf", ";else:-100") + read("page.css")
style = style.replace("CELLSHEIGHT", f"{10 * -(-(NAMES + 32 - A1) // COLUMNS)}px").replace("CELLS", cells)
body = read("page.html").replace("SOURCES", sources).replace("TAPE", html.escape("\n".join(tape_lines)).replace("\0", "\u00b7"))
body = body.replace("SEED", str(len(seed))).replace("A1BYTES", str(len(a1))).replace("STEPS", "4,900")

page = put_page(page, body, style, halt)
page = re.sub(r"<title>.*?</title>", "<title>A bootstrap in CSS</title>", page)
with open(os.path.join(HERE, "..", "bootstrap.html"), "w") as file:
    file.write(page)

subprocess.run([sys.executable, "-I", "build_css.py"], cwd=os.path.join(HERE, ".."), check=True)
path = os.path.join(HERE, "..", "x86css.html")
with open(path) as file:
    page = file.read()
with open(path, "w") as file:
    file.write(faster(page, []))
