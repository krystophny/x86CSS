#!/usr/bin/env python3
"""Builds ../bootstrap.html: the seed of FortOS translates A1, and A1 translates a program, on x86CSS.
Also ../x86css.html, the seed with the keyboard, with the same corrections"""
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile

from faster_css import faster, table

HERE = os.path.dirname(os.path.abspath(__file__))
SEED, A1, PROGRAM, NAMES, MEMORY, TAPE = 0x10, 0x60, 0x100, 0x130, 0x170, 0x400
COLUMNS = 32                                    # of the picture of the memory


def read(name):
    with open(os.path.join(HERE, name)) as file:
        return file.read()


def digits(line):
    return "".join(line.split("!")[0].split())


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

with tempfile.TemporaryDirectory() as work:
    for name in ("build_css.py", "base_template.html", "x86-instructions-rebane.json"):
        shutil.copy(os.path.join(HERE, "..", name), work)
    path = os.path.join(work, "build_css.py")
    with open(path) as file:
        builder = file.read()
    builder = re.sub(r"(?m)^PROG_OFFSET = .*", f"PROG_OFFSET = {SEED}", builder)
    builder = re.sub(r"(?m)^MEM_SIZE = .*", f"MEM_SIZE = {MEMORY}", builder)
    with open(path, "w") as file:
        file.write(builder)
    with open(os.path.join(work, "program.bin"), "wb") as file:
        file.write(seed)
    with open(os.path.join(work, "program.start"), "w") as file:
        file.write("0")
    subprocess.run([sys.executable, "-I", "build_css.py"], cwd=work, check=True)
    with open(os.path.join(work, "x86css.html")) as file:
        page = file.read()

page = faster(page, [(TAPE + i, ord(c)) for i, c in enumerate(tape)])
cells = ",".join(f"{10 * (i % COLUMNS) + 10}px {10 * (i // COLUMNS)}px rgb(var(--m{A1 + i}), var(--m{A1 + i}), var(--m{A1 + i}))"
                 for i in range(NAMES + 32 - A1))
style = table(lines, "lineOf", ";else:1000") + table(places, "placeOf", ";else:-100") + read("page.css")
style = style.replace("CELLSHEIGHT", f"{10 * -(-(NAMES + 32 - A1) // COLUMNS)}px").replace("CELLS", cells)
body = read("page.html").replace("SOURCES", sources).replace("TAPE", html.escape("\n".join(tape_lines)).replace("\0", "\u00b7"))
body = body.replace("SEED", str(len(seed))).replace("A1BYTES", str(len(a1))).replace("STEPS", "4,900")

first, last = page.index("<page-title>"), page.index("</info-box>") + len("</info-box>")
page = page[:first] + body + page[last:]
page = page.replace('<p style="text-align:right"><i>Feb 2026</i></p>\n', "").replace("href=#browserSupport", 'href="https://lyra.horse/x86css/#browserSupport"')
page = page.replace("<script>\n  // A script tag", f"<style>\n{style}</style>\n<script>\n  // A script tag").replace("if (IP == 0x0)", f"if (IP == {halt})")
page = re.sub(r"(?s)\.cpu::after \{\s*white-space: pre;.*?\}", "", page, count=1)
page = re.sub(r"<title>.*?</title>", "<title>A bootstrap in CSS</title>", page)
with open(os.path.join(HERE, "..", "bootstrap.html"), "w") as file:
    file.write(page)

subprocess.run([sys.executable, "-I", "build_css.py"], cwd=os.path.join(HERE, ".."), check=True)
path = os.path.join(HERE, "..", "x86css.html")
with open(path) as file:
    page = file.read()
with open(path, "w") as file:
    file.write(faster(page, []))
