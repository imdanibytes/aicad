"""A STEP file's products and instances, read without OCCT (M6c spec §4): the second reader of the structured STEP,
so a test does not take the kernel's word for the kernel's file.

`count(text)` scans the DATA section of an ISO 10303-21 file (entities `#n = NAME(...);`, quoted strings with `''`
escapes, entities over several lines) and counts `PRODUCT`, `NEXT_ASSEMBLY_USAGE_OCCURRENCE` (NAUO) and
`MANIFOLD_SOLID_BREP`. It follows each NAUO's related `PRODUCT_DEFINITION` through its formation to its `PRODUCT`, so
it tells a part product (one no NAUO relates as a parent) from an assembly, and counts the part instances. A complex
(multi-type) entity is counted by its first type only; the writers aicad uses write products and NAUOs simple.

Names are read as UTF-8, strictly (`count_file`, `count_bytes`): the writer writes a non-ASCII name's UTF-8 bytes,
and a name encoded twice (`GerÃ¤t`) or bytes that are not UTF-8 must show, not be read past.

Pure Python: no OCP import."""
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

COUNTED = ("PRODUCT", "NEXT_ASSEMBLY_USAGE_OCCURRENCE", "MANIFOLD_SOLID_BREP")
_HEAD = re.compile(r"\s*#(\d+)\s*=\s*([A-Z0-9_]*)\s*\(")


@dataclass(frozen=True)
class StepCount:
    """What `count` found. `entities` counts each of `COUNTED`; `products` every product's name in file order,
    `parts` the part products' (no NAUO under them), `assemblies` the rest; `instances` each NAUO's name in file
    order and `part_instances` those that place a part product; `instances_of` maps a product name to its NAUOs."""

    entities: dict[str, int]
    products: tuple[str, ...]
    parts: tuple[str, ...]
    assemblies: tuple[str, ...]
    instances: tuple[str, ...]
    part_instances: tuple[str, ...]
    instances_of: dict[str, int]


def _statements(data: str):
    """Each `;`-ended statement of `data`, a `;` inside a quoted string kept."""
    start, quoted, i, n = 0, False, 0, len(data)
    while i < n:
        c = data[i]
        if c == "'":
            if quoted and i + 1 < n and data[i + 1] == "'":
                i += 2
                continue
            quoted = not quoted
        elif c == ";" and not quoted:
            yield data[start:i]
            start = i + 1
        i += 1


def _args(body: str) -> list[str]:
    """The top-level arguments of `body` (the text inside an entity's outer parentheses), strings unquoted."""
    out, depth, quoted, cur, i = [], 0, False, [], 0
    while i < len(body):
        c = body[i]
        if quoted:
            if c == "'" and i + 1 < len(body) and body[i + 1] == "'":
                cur.append("'")
                i += 2
                continue
            if c == "'":
                quoted = False
            else:
                cur.append(c)
        elif c == "'":
            quoted = True
        elif c == "(":
            depth += 1
            cur.append(c)
        elif c == ")":
            depth -= 1
            cur.append(c)
        elif c == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    out.append("".join(cur).strip())
    return out


def _decode(name: str) -> str:
    """`\\X2\\...\\X0\\` (UTF-16 hex) and `\\X\\hh` (one byte) escapes decoded; other text as written."""
    name = re.sub(r"\\X2\\((?:[0-9A-F]{4})+)\\X0\\",
                  lambda m: "".join(chr(int(m.group(1)[k:k + 4], 16)) for k in range(0, len(m.group(1)), 4)), name)
    return re.sub(r"\\X\\([0-9A-F]{2})", lambda m: chr(int(m.group(1), 16)), name)


def count(text: str) -> StepCount:
    """`text` (a STEP file's) counted: see the module docstring. A file with no DATA section counts nothing."""
    begin = text.find("DATA;")
    end = text.rfind("ENDSEC;")
    data = text[begin + len("DATA;"):end] if begin >= 0 and end > begin else ""
    entities: Counter = Counter()
    products: dict[str, str] = {}  # entity id -> name
    formations: dict[str, str] = {}  # formation id -> product id
    definitions: dict[str, str] = {}  # definition id -> formation id
    nauos: list[tuple[str, str, str]] = []  # (name, relating definition, related definition)
    for statement in _statements(data):
        m = _HEAD.match(statement)
        if m is None:
            continue
        eid, kind = m.group(1), m.group(2)
        if kind in COUNTED:
            entities[kind] += 1
        if kind not in ("PRODUCT", "PRODUCT_DEFINITION", "PRODUCT_DEFINITION_FORMATION",
                        "PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE", "NEXT_ASSEMBLY_USAGE_OCCURRENCE"):
            continue
        body = statement[m.end():statement.rstrip().rfind(")")]
        args = _args(body)
        if kind == "PRODUCT":
            products[eid] = _decode(args[1])
        elif kind == "PRODUCT_DEFINITION":
            definitions[eid] = args[2].lstrip("#")
        elif kind.startswith("PRODUCT_DEFINITION_FORMATION"):
            formations[eid] = args[2].lstrip("#")
        else:
            nauos.append((_decode(args[1]), args[3].lstrip("#"), args[4].lstrip("#")))

    def product(definition: str) -> str | None:
        return formations.get(definitions.get(definition, ""))

    parents = {product(relating) for _, relating, _ in nauos}
    parts = tuple(name for eid, name in products.items() if eid not in parents)
    assemblies = tuple(name for eid, name in products.items() if eid in parents)
    placed = [(name, product(related)) for name, _, related in nauos]
    instances_of = Counter(products.get(p, "") for _, p in placed)
    return StepCount(
        entities={k: entities[k] for k in COUNTED},
        products=tuple(products.values()),
        parts=parts,
        assemblies=assemblies,
        instances=tuple(name for name, _ in placed),
        part_instances=tuple(name for name, p in placed if p is not None and p not in parents),
        instances_of=dict(instances_of),
    )


def count_bytes(data: bytes) -> StepCount:
    """`count` of a STEP file's bytes, decoded as strict UTF-8 (a byte that is not UTF-8 raises)."""
    return count(data.decode("utf-8"))


def count_file(path) -> StepCount:
    """`count_bytes` of the file at `path`."""
    return count_bytes(Path(path).read_bytes())
