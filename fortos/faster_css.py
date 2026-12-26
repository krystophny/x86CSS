"""Changes the CSS of the processor without changing what it computes.

1. The arguments of a CSS function are evaluated inside it. If they call the same function, the value is lost. So lowerBytes, rightShift and
   leftShift by a constant are written out where they are used. shl, mov al and others need this.
2. 0 counted as negative in the flags.
3. A register keeps 16 bits: ffff + 1 is 0.
4. A table with one condition per memory cell or instruction is searched from the start for every access. Here the block of 16 is found first.
5. Memory that nobody writes needs no variables."""
import re


def closing(text, start):                       # place of the parenthesis that ends the one before start
    depth = 0
    for i in range(start, len(text)):
        depth += text[i] == "("
        if text[i] == ")":
            if depth == 0:
                return i
            depth -= 1


def split(text, separator):                     # outside of parentheses
    parts, depth, first = [], 0, 0
    for i, c in enumerate(text):
        depth += (c == "(") - (c == ")")
        if c == separator and depth == 0:
            parts.append(text[first:i])
            first = i + 1
    return parts + [text[first:]]


def write_out(css, name, form):
    at = 0
    while (at := css.find(f"--{name}(", at)) >= 0:
        first = at + len(name) + 3
        last = closing(css, first)
        arguments = split(css[first:last], ",")
        if arguments[-1].strip().isdigit():
            css = css[:at] + form.format(arguments[0], 2 ** int(arguments[-1])) + css[last + 1:]
        else:
            at = first
    return css


def table(cases, name, other="", extra=""):
    """Functions that choose among cases {number: [(rest of the condition, value)]}. The call is --name(key, block)"""
    parameter, argument = (f", {extra} <integer>", f", var({extra})") if extra else ("", "")
    blocks, text = {}, ""
    for number in cases:
        blocks.setdefault(number // 16, []).append(number)
    label = lambda block: str(block).replace("-", "m")
    for block, numbers in blocks.items():
        body = ";".join(f"style(--key:{n}){rest}:{value}" for n in numbers for rest, value in cases[n])
        text += f"@function --{name}{label(block)}(--key <integer>{parameter}) returns <integer> {{ result: if({body}{other}); }}\n"
    body = ";".join(f"style(--block:{b}):--{name}{label(b)}(var(--key){argument})" for b in blocks)
    return text + f"@function --{name}(--key <integer>, --block <integer>{parameter}) returns <integer> {{ result: if({body}{other}); }}\n"


def replace_table(css, before, key, name, extra="", more=()):
    """The table behind the text before becomes functions in front of the part about instructions"""
    at = css.index(before) + len(before)
    at = css.index("if(", at)
    last = closing(css, at + 3)
    cases, other = {}, ""
    for part in split(css[at + 3:last], ";"):
        part = part.strip()
        if part.startswith("else:"):
            other = ";" + part
        elif part:
            number, rest, value = re.match(rf"style\(--{key}:(-?\d+)\)([^:]*(?:style\([^)]*\))?):\s*(.*)", part, re.S).groups()
            cases.setdefault(int(number), []).append((rest, value))
    for number, value in more:
        cases[number] = [("", value)]
    argument = f", var({extra})" if extra else ""
    css = css[:at] + f"--{name}(var(--{key}), round(down, var(--{key}) / 16){argument})" + css[last + 1:]
    mark = "/* MEMORY */"
    return css.replace(mark, table(cases, name, other, extra) + mark, 1)


def faster(css, read_only, unused=()):
    """read_only: pairs of address and value. unused: more addresses without memory"""
    without = "|".join(str(address) for address in {address for address, _ in read_only} | set(unused))
    css = re.sub(rf"@property --m({without}) \{{[^}}]*\}}\n?", "", css)
    css = re.sub(rf"(?m)^--(__[012])?m({without}):.*\n?", "", css)
    css = re.sub(rf"style\(--at:({without})\):var\(--__1m\1\);?", "", css)
    for register, place in (("SP", 5), ("BP", 6), ("SI", 7), ("DI", 8)):
        css, count = re.subn(rf"(\n--{register}: calc\(if\(style\(--addrDestA:-{place}\):)var\(--addrValA\)", r"\1mod(var(--addrValA), 65536)", css)
        assert count == 1
    for place in range(1, 5):
        css, count = re.subn(rf"(style\(--addrDestA:-{place}\):)var\(--addrValA\)(;style\(--addrDestB:-{place}\))", r"\1mod(var(--addrValA), 65536)\2", css)
        assert count == 1
    css = write_out(css, "lowerBytes", "mod({}, {})")
    css = write_out(css, "rightShift", "round(down, ({}) / {})")
    css = write_out(css, "leftShift", "calc(({}) * {})")
    sign = "(1 - max(0, sign(--u2s2(var(--addrValA))))) * 128"
    assert sign in css
    css = css.replace(sign, "max(0, 0 - sign(--u2s2(var(--addrValA)))) * 128")
    css = replace_table(css, "@function --readMem(", "at", "cell", more=read_only)
    css = replace_table(css, "@function --getInstId(", "inst0", "instruction")
    css = replace_table(css, "--baseLen:", "instId", "length")
    css = replace_table(css, "@function --getMoveStack(", "instId", "stack")
    css = replace_table(css, "@function --getDest(", "instId", "target", "--w")
    css = replace_table(css, "@function --getVal(", "instId", "value", "--w")
    css = replace_table(css, "@function --getInstSetFlags(", "instId", "setsFlags")
    css = replace_table(css, "@function --getInstArg1Type(", "instId", "argument1")
    css = replace_table(css, "@function --getInstArg2Type(", "instId", "argument2")
    return replace_table(css, "--isModRm:", "instId", "hasModRm")
