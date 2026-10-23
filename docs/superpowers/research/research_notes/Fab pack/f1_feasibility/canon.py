"""F1 §2.2 prototype: make an XCAF STEP byte-reproducible across processes.

STEPCAFControl_Writer orders the colour entities (STYLED_ITEM, PRESENTATION_STYLE_ASSIGNMENT, COLOUR_RGB, ...) by a
map keyed on shape pointers, so their order (and so every later entity number) changes from one process to the next;
everything before them is in a stable order (measured: with SetColorMode(False) two processes write identical bytes).
`canonical_tail(data)` keeps the entities before the first style entity as written and re-emits the rest (the colour
block) in a deterministic order: its roots sorted by their content (refs into the block by a Merkle hash, refs out of
it by number), each root's entities depth-first. `canonical(data)` (a whole-file Merkle sort) is the first attempt,
kept to show why it is not enough: identical entities (two equal PRESENTATION_STYLE_ASSIGNMENTs) keep a process-
dependent tie order. Strings with ';' or '#' are respected.
"""
import hashlib
import re
import sys

REF = re.compile(r"#(\d+)")


def _entities(body: str):
    """[(number, text after '=')] of the DATA section, in file order (a scanner aware of quoted strings)."""
    out, i, n = [], 0, len(body)
    while i < n:
        j = body.find("#", i)
        if j < 0:
            break
        eq = body.find("=", j)
        num = int(body[j + 1:eq].strip())
        k, quoted = eq + 1, False
        while k < n:
            c = body[k]
            if c == "'":
                quoted = not quoted  # '' inside a string toggles twice
            elif c == ";" and not quoted:
                break
            k += 1
        out.append((num, " ".join(body[eq + 1:k].split())))
        i = k + 1
    return out


def _split_refs(text: str):
    """The text in pieces: literal runs (quoted strings kept whole) and ('ref', n)."""
    parts, i, quoted, start = [], 0, False, 0
    while i < len(text):
        c = text[i]
        if c == "'":
            quoted = not quoted
        elif c == "#" and not quoted:
            m = REF.match(text, i)
            parts.append(text[start:i])
            parts.append(("ref", int(m.group(1))))
            i = start = m.end()
            continue
        i += 1
    parts.append(text[start:])
    return parts


def canonical(data: bytes) -> bytes:
    s = data.decode("latin-1")
    a = s.index("DATA;") + len("DATA;")
    b = s.index("ENDSEC;", a)
    ents = _entities(s[a:b])
    pieces = {num: _split_refs(t) for num, t in ents}
    memo = {}

    def h(num):
        if num in memo:
            return memo[num]
        stack = [num]
        while stack:  # iterative post-order (deep B-rep chains)
            top = stack[-1]
            if top in memo:
                stack.pop()
                continue
            kids = [p[1] for p in pieces[top] if isinstance(p, tuple) and p[1] not in memo]
            if kids:
                stack.extend(kids)
                continue
            text = "".join(memo[p[1]] if isinstance(p, tuple) else p for p in pieces[top])
            memo[top] = hashlib.sha1(text.encode("latin-1")).hexdigest()
            stack.pop()
        return memo[num]

    order = sorted(ents, key=lambda e: (h(e[0]), e[0]))
    new = {num: k + 1 for k, (num, _) in enumerate(order)}
    lines = []
    for num, _ in order:
        text = "".join(f"#{new[p[1]]}" if isinstance(p, tuple) else p for p in pieces[num])
        lines.append(f"#{new[num]} ={text};")
    return (s[:a] + "\n" + "\n".join(lines) + "\n" + s[b:]).encode("latin-1")


STYLE = ("STYLED_ITEM", "OVER_RIDING_STYLED_ITEM", "PRESENTATION_STYLE_ASSIGNMENT", "SURFACE_STYLE_USAGE",
         "SURFACE_SIDE_STYLE", "SURFACE_STYLE_FILL_AREA", "FILL_AREA_STYLE", "FILL_AREA_STYLE_COLOUR", "COLOUR_RGB",
         "CURVE_STYLE", "DRAUGHTING_PRE_DEFINED_CURVE_FONT", "DRAUGHTING_PRE_DEFINED_COLOUR",
         "MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION", "PRESENTATION_LAYER_ASSIGNMENT")


def canonical_tail(data: bytes) -> bytes:
    s = data.decode("latin-1")
    a = s.index("DATA;") + len("DATA;")
    b = s.index("ENDSEC;", a)
    ents = _entities(s[a:b])
    first = next(i for i, (_, t) in enumerate(ents) if t.split("(")[0].strip() in STYLE)
    head, tail = ents[:first], ents[first:]
    pieces = {num: _split_refs(t) for num, t in tail}
    memo = {}

    def h(num):  # Merkle over the tail; refs out of it by number (stable)
        if num in memo:
            return memo[num]
        text = "".join((h(p[1]) if p[1] in pieces else f"#{p[1]}") if isinstance(p, tuple) else p
                       for p in pieces[num])
        memo[num] = hashlib.sha1(text.encode("latin-1")).hexdigest()
        return memo[num]

    sys.setrecursionlimit(100000)
    referenced = {p[1] for ps in pieces.values() for p in ps if isinstance(p, tuple) and p[1] in pieces}
    roots = sorted((n for n, _ in tail if n not in referenced), key=lambda n: (h(n), n))
    new, out, nxt = {}, [], (head[-1][0] if head else 0) + 1

    def emit(num):
        nonlocal nxt
        if num in new:
            return
        for p in pieces[num]:
            if isinstance(p, tuple) and p[1] in pieces:
                emit(p[1])
        new[num] = nxt
        nxt += 1
        out.append(num)

    for r in roots:
        emit(r)
    lines = [f"#{n} ={t};" for n, t in head]
    for num in out:
        text = "".join((f"#{new[p[1]]}" if p[1] in pieces else f"#{p[1]}") if isinstance(p, tuple) else p
                       for p in pieces[num])
        lines.append(f"#{new[num]} ={text};")
    return (s[:a] + "\n" + "\n".join(lines) + "\n" + s[b:]).encode("latin-1")


if __name__ == "__main__":
    for path in sys.argv[1:]:
        data = open(path, "rb").read()
        out = canonical_tail(data)
        open(path + ".canon.step", "wb").write(out)
        print(path, hashlib.sha256(out).hexdigest()[:16], len(data), len(out))
