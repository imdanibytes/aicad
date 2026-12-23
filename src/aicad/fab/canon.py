"""Canonical STEP text for the fab pack's XCAF assembly (F1 spec §2.2, plan Task 5): the same document gives the same
bytes from any process. Pure text work on a written ISO 10303-21 file; `kernel/xcaf.py` calls it.

- `renumber_nauo`: `STEPCAFControl_Writer` numbers each NEXT_ASSEMBLY_USAGE_OCCURRENCE's id from a process-wide counter
  (OCCT-065), so they are numbered again from 1 in file order.
- `canonical_tail`: the writer emits the colour block (STYLED_ITEM, PRESENTATION_STYLE_ASSIGNMENT, COLOUR_RGB, ...)
  from a map keyed on shape pointers, so its order and every later entity number change between processes
  (OCCT-066); everything before it is in a stable order. The entities before the first style entity are kept as
  written; the rest are emitted again from their roots, sorted by a Merkle hash of their content (refs into the block
  by their hash, refs out of it by number), each root's entities depth-first. A whole-file sort is not enough:
  identical entities (two equal PRESENTATION_STYLE_ASSIGNMENTs) would keep a tie order that depends on the process.

Each entity's text is unwrapped (every whitespace character outside a quoted string removed, and every line break
inside one, so where the writer broke its lines does not matter): one entity per line. Quoted strings, with their
';', '#' and spaces, are kept whole."""
import hashlib
import re

STYLE = ("STYLED_ITEM", "OVER_RIDING_STYLED_ITEM", "PRESENTATION_STYLE_ASSIGNMENT", "SURFACE_STYLE_USAGE",
         "SURFACE_SIDE_STYLE", "SURFACE_STYLE_FILL_AREA", "FILL_AREA_STYLE", "FILL_AREA_STYLE_COLOUR", "COLOUR_RGB",
         "CURVE_STYLE", "DRAUGHTING_PRE_DEFINED_CURVE_FONT", "DRAUGHTING_PRE_DEFINED_COLOUR",
         "MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION", "PRESENTATION_LAYER_ASSIGNMENT")

_REF = re.compile(r"#(\d+)")
_SECTION = re.compile(r"'[^']*'|/\*.*?\*/|\bDATA;|\bENDSEC;", re.DOTALL)  # a string ('' two in a row), a comment, a mark
_NAUO = re.compile(r"(NEXT_ASSEMBLY_USAGE_OCCURRENCE\s*\(\s*')(\d+)(')")


def renumber_nauo(text: str) -> str:
    """`text` with each NEXT_ASSEMBLY_USAGE_OCCURRENCE's id numbered 1, 2, ... in file order (OCCT-065)."""
    counter = iter(range(1, 1 << 62))
    return _NAUO.sub(lambda m: f"{m.group(1)}{next(counter)}{m.group(3)}", text)


def _unwrapped(text: str) -> str:
    """`text` with every whitespace character outside a quoted string removed, and every line break inside one.
    Whitespace is not significant in ISO 10303-21 outside strings, nor is a line break inside a string (a newline in
    a string's value is written `\\N\\`), and the writer wraps its lines at a column, so a NAUO id one digit longer
    moves every later break in its entity (measured on the router: `#3510 ,$` against `#3510, $`), inside a long
    instance name too."""
    out, quoted = [], False
    for c in text:
        if c == "'":
            quoted = not quoted  # '' inside a string toggles twice
        elif c in "\r\n" or (not quoted and c.isspace()):
            continue
        out.append(c)
    return "".join(out)


def data_span(text: str) -> tuple[int, int] | None:
    """The DATA section of a STEP file's `text`: from just after its `DATA;` to its `ENDSEC;`, neither read inside a
    quoted string or a comment (a part may be named `plate ENDSEC; DATA; v1`); None when it has none."""
    start = None
    for m in _SECTION.finditer(text):
        if start is None and m.group() == "DATA;":
            start = m.end()
        elif start is not None and m.group() == "ENDSEC;":
            return start, m.start()
    return None


def _entities(body: str) -> list[tuple[int, str]]:
    """`[(number, text after '=')]` of a DATA section, in file order (a scanner aware of quoted strings)."""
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
                quoted = not quoted
            elif c == ";" and not quoted:
                break
            k += 1
        out.append((num, _unwrapped(body[eq + 1:k])))
        i = k + 1
    return out


def _split(text: str) -> list:
    """`text` in pieces: literal runs (quoted strings kept whole) and `int` entity references."""
    parts, i, quoted, start = [], 0, False, 0
    while i < len(text):
        c = text[i]
        if c == "'":
            quoted = not quoted
        elif c == "#" and not quoted:
            m = _REF.match(text, i)
            if m:
                parts.append(text[start:i])
                parts.append(int(m.group(1)))
                i = start = m.end()
                continue
        i += 1
    parts.append(text[start:])
    return parts


def _kind(text: str) -> str:
    return text.split("(", 1)[0].strip()


def canonical_tail(text: str) -> str:
    """`text` (a STEP file) with its colour block written in an order that depends only on its content (OCCT-066).
    Idempotent; a file with no style entity comes back unchanged."""
    a, b = data_span(text)
    ents = _entities(text[a:b])
    first = next((i for i, (_, t) in enumerate(ents) if _kind(t) in STYLE), None)
    if first is None:
        return text
    head, tail = ents[:first], ents[first:]
    pieces = {num: _split(t) for num, t in tail}

    memo: dict[int, str] = {}
    for root, _ in tail:  # Merkle over the tail, post-order without recursion; refs out of it by number (stable)
        stack = [root]
        while stack:
            top = stack[-1]
            if top in memo:
                stack.pop()
                continue
            kids = [p for p in pieces[top] if isinstance(p, int) and p in pieces and p not in memo]
            if kids:
                stack.extend(kids)
                continue
            body = "".join((memo[p] if p in pieces else f"#{p}") if isinstance(p, int) else p for p in pieces[top])
            memo[top] = hashlib.sha1(body.encode("latin-1", "backslashreplace")).hexdigest()
            stack.pop()

    referenced = {p for ps in pieces.values() for p in ps if isinstance(p, int) and p in pieces}
    roots = sorted((n for n, _ in tail if n not in referenced), key=lambda n: (memo[n], n))
    new: dict[int, int] = {}
    order: list[int] = []
    nxt = (head[-1][0] if head else 0) + 1
    for root in roots:  # each root's entities depth-first, children first
        stack = [(root, False)]
        while stack:
            num, expanded = stack.pop()
            if num in new:
                continue
            if expanded:
                new[num] = nxt
                nxt += 1
                order.append(num)
                continue
            stack.append((num, True))
            kids = [p for p in pieces[num] if isinstance(p, int) and p in pieces and p not in new]
            stack.extend((k, False) for k in reversed(kids))

    def ref(p) -> str:
        return f"#{new.get(p, p)}"

    lines = ["#{} ={};".format(num, "".join(ref(p) if isinstance(p, int) else p for p in _split(t))) for num, t in head]
    for num in order:
        lines.append("#{} ={};".format(new[num], "".join(ref(p) if isinstance(p, int) else p for p in pieces[num])))
    return text[:a] + "\n" + "\n".join(lines) + "\n" + text[b:]


# M6c spec §4: the plain STEP of an assembly is held to 1.3x a STEP per part class; the writer gives every placement
# its own point and directions and every pcurve its own 2D context, which outweigh the instances themselves.
SHARED = ("CARTESIAN_POINT", "DIRECTION", "VECTOR")
_CONTEXT_2D = "(GEOMETRIC_REPRESENTATION_CONTEXT(2)PARAMETRIC_REPRESENTATION_CONTEXT()REPRESENTATION_CONTEXT("
_NEGATIVE_ZERO = re.compile(r"(?<![\w.])-(0\.0*(?:E[+-]?0+)?)(?![\w.])")


def positive_zeros(text: str) -> str:
    """`text` (an entity's) with each negative zero real (`-0.`) written `0.`, quoted strings untouched. A built
    body's coordinates come out `-0.` or `0.` by the path it took (computed, or read back from the build cache), and
    the two are the same number."""
    parts = text.split("'")  # even pieces are outside strings ('' inside one splits into an empty odd piece)
    return "'".join(_NEGATIVE_ZERO.sub(r"\1", t) if k % 2 == 0 else t for k, t in enumerate(parts))


def share_values(text: str) -> str:
    """`text` (a STEP file) with its negative zeros written positive (`positive_zeros`) and each repeated value
    entity written once: a `CARTESIAN_POINT`, `DIRECTION` or `VECTOR`, or a 2D parametric context, whose text (its
    references made shared first) equals an earlier one's is dropped and every reference to it points at the earlier
    one. These are values, not topology: sharing one changes no shape, only the file's size. Entity numbers are left
    as written (a gap is legal), every entity unwrapped, one per line. Idempotent."""
    a, b = data_span(text)
    ents = [(num, positive_zeros(t)) for num, t in _entities(text[a:b])]
    pieces = {num: _split(t) for num, t in ents}
    values = [num for num, t in ents if _kind(t) in SHARED or t.startswith(_CONTEXT_2D)]
    alias: dict[int, int] = {}

    def to(p: int) -> int:
        while p in alias:
            p = alias[p]
        return p

    def body(num) -> str:
        return "".join(f"#{to(p)}" if isinstance(p, int) else p for p in pieces[num])

    changed = True
    while changed:  # a VECTOR is written before its DIRECTION: pass again until nothing more is shared
        changed, seen = False, {}
        for num in values:
            if num in alias:
                continue
            first = seen.setdefault(body(num), num)
            if first != num:
                alias[num] = first
                changed = True
    lines = [f"#{num} ={body(num)};" for num, _ in ents if num not in alias]
    return text[:a] + "\n" + "\n".join(lines) + "\n" + text[b:]
