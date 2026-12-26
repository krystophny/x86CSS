"""The page of x86CSS with another program, and other contents around its processor"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


SCREEN = [(address, 0xC3) for address in range(0x2000, 0x2010)]      # procedures of the page: only a return


def digits(line):
    return "".join(line.split("!")[0].split())


def processor(program, offset, memory):
    with tempfile.TemporaryDirectory() as work:
        for name in ("build_css.py", "base_template.html", "x86-instructions-rebane.json"):
            shutil.copy(os.path.join(HERE, "..", name), work)
        path = os.path.join(work, "build_css.py")
        with open(path) as file:
            builder = file.read()
        builder = re.sub(r"(?m)^PROG_OFFSET = .*", f"PROG_OFFSET = {offset}", builder)
        builder = re.sub(r"(?m)^MEM_SIZE = .*", f"MEM_SIZE = {memory}", builder)
        builder = builder.replace("0x90 if i < PROG_OFFSET else 0", "0")            # memory is empty at the start
        with open(path, "w") as file:
            file.write(builder)
        with open(os.path.join(work, "program.bin"), "wb") as file:
            file.write(program)
        with open(os.path.join(work, "program.start"), "w") as file:
            file.write("0")
        subprocess.run([sys.executable, "-I", "build_css.py"], cwd=work, check=True)
        with open(os.path.join(work, "x86css.html")) as file:
            return file.read()


def put_page(page, body, style, halt):
    page = re.sub(r"(?m)^\s*&:has\(key-board .*\n", "", page)                    # its keyboard is not used
    if "<key-board" not in body and 'class="screen"' not in body:
        page = page[:page.index("  --strPointer:")] + page[page.index("  --clock2:"):]
    first, last = page.index("<page-title>"), page.index("</info-box>") + len("</info-box>")
    page = page[:first] + body + page[last:]
    page = page.replace('<p style="text-align:right"><i>Feb 2026</i></p>\n', "")
    page = page.replace("href=#browserSupport", 'href="https://lyra.horse/x86css/#browserSupport"')
    page = page.replace("<script>\n  // A script tag", f"<style>\n{style}</style>\n<script>\n  // A script tag")
    page = page.replace("if (IP == 0x0)", f"if (IP == {halt})")
    return re.sub(r"(?s)\.cpu::after \{\s*white-space: pre;.*?\}", "", page, count=1)
