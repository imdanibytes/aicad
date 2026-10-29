"""The wiring diagram (W5 spec §5, Decision 4): a machine's landed wiring as a block diagram a builder wires from, by
destination addressing (as a control panel is documented), laid out with no graph router. Pure: it reads the landings
(`aicad.parts.landing`) and writes `drawing.model.Sheet`s for the drawing module's own SVG, PDF and PNG writers.

- **Boxes.** Each part that owns a landed port (a core lands on one of its pins: matched, declared, or a mains cord's
  unmodelled neutral) is a box titled with its path below the root and its catalogue name (its `spec`'s name, else
  its port's terminal hardware, else its class), listing its landed ports in the order the part declares them and
  each port's pins in the order it prints them (`pins_of`; a junction's pins `1` to `n` as landed; `unused` pins left
  out). Each pin is labelled with each core's destination: `→ drv_x.control PUL+ (x_step 1 BK)`, the far end's port
  and pin (two or more: a bridge there, `PUL-/DIR-`) and the cable, core number and colour; a core landing on two pins
  at this end says `bridged to` the other. A pin no core lands on is marked `open:` with why (`OPEN_TEXT`: an
  `open_ok` pin works unconnected, a rail the part offers is not needed, a contact the switch's wiring leaves, W4's
  single-line neutral). Spare cores are not drawn.
- **Columns by circuit stage** (`stages`), from the circuit walk's ends rather than any class: `mains` (every pin
  landed on it a mains `L`, `N` or `PE`: the inlet and the mains box's parts), `supplies` (a mains `L` or `N` and a
  pin that is not: an AC-in supply or speed controller; with no mains, a part with a DC `Power.out` that nothing
  feeds), then the rest by cables from a supply (breadth first, never through a mains part): stage 1, stage 2 ...,
  and last `loads and sensors`, the parts cabled to one other part only (motors, a spindle, switches). Within a
  column: by the mean place of a part's neighbours in the earlier columns, ties by tree order.
- **Lines.** Each cable is a line from port to port (one per pair of ports its landed cores join: a cord's earth core
  is a line of its own to the earth stud), an orthogonal polyline leaving each box at the row of its first pin
  there, on the side facing the other end. It runs in the channels between columns, each vertical run on a lane of
  its own (interval colouring), and through an intermediate column only in a gap between its boxes, on a track of
  its own, so a line never crosses a box; lines may cross lines. It is labelled with its name and core count
  (`x_step: 3 cores`) along its longest run. A cable whose other end is on another sheet ends in an arrow naming it
  and that sheet.
- **Sheets.** A3 landscape (ISO 5457), a column taller than the drawing area split into columns of the same stage,
  the columns filled onto sheets left to right while they fit, a sheet more where they don't. Each sheet has the
  frame, a title block of the shop drawings' shape (`WIRING_ROWS`: no scale, no projection: a diagram is drawn to
  no scale) and the notes saying how to read it.
- Sizes are the drawing module's text metrics (Helvetica's AFM widths, `drawing.text.width`); the order is the
  landings' (the tree's) and every number goes through the writers' `num`, so the same model writes the same bytes.

`diagram(root, landings=None, fields=None)` returns the `Diagram`: its `sheets`, its `dests` (each destination label
as drawn, read by the tests against the landings and `wiring.md`), its `boxes` and `lines` (sheet mm, for the layout
tests)."""
from dataclasses import dataclass, field
from itertools import pairwise

from aicad.core.pins import pins_of
from aicad.drawing import sheet as sheets
from aicad.drawing import text as metrics
from aicad.drawing.model import (
    Placed,
    Poly,
    Seg,
    Sheet,
    Symbol,
    Text,
    box_of,
    canonical,
)
from aicad.parts.landing import Term

SIZE = "A3"
TEXT = 2.5  # a pin row's text, mm (ISO 3098's 2.5)
TITLE = 3.5  # a box's title
LABEL = 1.8  # a line's label
PITCH = 3.6  # mm between rows
TITLE_PITCH = 5.0
PORT_GAP = 1.2  # extra space above a port's header
PAD = 1.6  # inside a box
PIN_GAP = 2.0  # between a pin's name and its destination
INDENT = 2.0  # a pin row's indent under its port
MIN_BOX = 40.0
LANE = 2.6  # mm between a channel's lanes
EDGE = 3.0  # a channel's margin each side of its lanes
TRACK = 2.4  # mm between the tracks of a gap
GAP = 5.0  # the least gap between boxes in a column
HEADER = 7.0  # a column's header band at the top of the drawing area
STUB = 4.0  # an off-sheet arrow's length
MIN_CHANNEL = 10.0
ARROW = "→"
CAP = metrics.CAP_HEIGHT

MAINS = ("L", "N", "PE")
OPEN_TEXT = {
    "open_ok": "open: works unconnected",
    "offered": "open: rail not needed",
    "contact": "open: contact not wired",
    "neutral": "open: neutral not modelled (W4's single-line mains)",
    "needed": "OPEN: a core must land here",
    "far_open": "open: the far end works unconnected",
    "optional": "open: optional",
    "free": "open",
}
NOTES = (
    ("Each pin names where its cores land: → part.port pin (cable core colour), the far end's terminal; two pins "
    "there (PUL-/DIR-) are bridged at that end."),
    "Spare cores are not drawn: cut back and insulated at both ends (wiring.md lists them).",
    "open: no core lands on the pin, and why. A line is a cable, labelled with its name and core count.",
    "Columns by circuit stage from the sources: mains, supplies, then by cables from a supply; loads and sensors last.",
    "A cable whose other end is on another sheet ends in an arrow naming that sheet.",
)
# the title block (the shop drawings' shape, `sheet.title_block`): no scale, mass or projection on a diagram
WIRING_ROWS = (
    (("title", "Title", 120.0), ("number", "Drawing number", 60.0)),
    (("part", "Machine", 180.0),),
    (("columns", "Columns, left to right", 180.0),),
    (("size", "Size", 22.0), ("sheet", "Sheet", 22.0), ("landed", "Cores landed", 36.0), ("revision", "Revision", 50.0),
     ("version", "Made with", 50.0)),
)


@dataclass(frozen=True)
class Dest:
    """One destination label: the pin `box` `port` `pin` (box and port as paths below the root) on which core `core`
    (`color`) of `cable` lands, its far end's terminals `far` (`("drv_x.control PUL-", ...)`, empty: that end is not
    landed), `how` the core's ("matched", "declared", "unmodelled"), `bridged` the other pins it lands on at this end,
    and `text` the label as drawn."""

    box: str
    port: str
    pin: str
    cable: str
    core: int
    color: str | None
    far: tuple
    how: str
    bridged: tuple
    text: str


@dataclass
class _Row:
    kind: str  # "title", "catalog", "port", "pin", "dest"
    left: str
    right: str = ""
    key: tuple | None = None  # a pin's node
    dest: Dest | None = None
    y: float = 0.0  # its baseline below the box's top, mm (positive down)


@dataclass(eq=False)
class _Box:
    owner: object
    label: str
    catalog: str
    order: tuple
    rows: list = field(default_factory=list)
    width: float = 0.0
    height: float = 0.0
    x: float = 0.0
    top: float = 0.0  # its top edge's y on the sheet
    stage: int = 0
    pin_w: float = 0.0

    @property
    def rect(self) -> tuple:
        return (self.x, self.top - self.height, self.x + self.width, self.top)

    def row_y(self, row: _Row) -> float:
        """The sheet y a line meets `row` at: its text's middle."""
        return self.top - row.y + TEXT * CAP / 2


@dataclass(eq=False)
class _Line:
    cable: object
    label: str
    ends: tuple  # ((box, row), (box, row))
    n: int  # its order


@dataclass(frozen=True)
class Diagram:
    """`sheets` (`Sheet`s, in order), `dests` (each destination label, `Dest`, in the boxes' order), `boxes` `((sheet
    number, (x0, y0, x1, y1), label), ...)` and `lines` `((sheet number, points, label), ...)`, sheet mm."""

    sheets: tuple
    dests: tuple
    boxes: tuple
    lines: tuple
    stages: tuple  # ((label, (box labels...)), ...)


# ---- what is drawn ------------------------------------------------------------------------------------------------

def _below(path: str) -> str:
    return path.split(".", 1)[-1] if "." in path else path


def _port_label(port) -> str:
    return _below(str(port))


def _cable_label(cable) -> str:
    return _below(getattr(cable, "path", None) or "cable")


def _tree_order(root):
    """`order(part)`: the part's place in the tree, a tuple of child indices from the root (children in the order
    their owners added them)."""
    kids: dict = {}

    def order(part) -> tuple:
        chain = []
        p = part
        while p is not None and p is not root:
            chain.append(p)
            p = p.owner
        out = []
        parent = root
        for p in reversed(chain):
            names = kids.get(id(parent))
            if names is None:
                names = kids[id(parent)] = {n: i for i, n in enumerate(parent.children)}
            out.append(names.get(p.name, len(names)))
            parent = p
        return tuple(out)

    return order


def _catalog(owner, ports) -> str:
    name = getattr(getattr(owner, "spec", None), "name", None)
    if isinstance(name, str) and name:
        return name
    for port in ports:
        hw = getattr(getattr(port, "hardware", None), "name", None)
        if isinstance(hw, str) and hw:
            return hw
    return type(owner).__name__


def _far_text(terms) -> str:
    """The far end's terminals: `drv_x.control PUL+`, a bridge `drv_x.control PUL-/DIR-`."""
    out, last = [], None
    for t in terms:
        port = _port_label(t.port)
        if port == last:
            out[-1] += f"/{t.pin.name}"
        else:
            out.append(f"{port} {t.pin.name}")
            last = port
    return ", ".join(out)


def _dest(box_label, port, pin_name, ld, core, end) -> Dest:
    here = core.at(end)
    far = core.at(1 - end)
    cable = _cable_label(ld.cable)
    bridged = tuple(t.pin.name for t in here if t.pin.name != pin_name)
    ref = f"{cable} {core.number}" + (f" {core.color}" if core.color else "")
    if bridged:
        ref += f", bridged to {'/'.join(bridged)}"
    if far:
        where = _far_text(far)
    elif core.how == "unmodelled":
        where = "neutral, not modelled"
    else:
        where = f"{_port_label(ld.ends[1 - end])} (no pins: not landed)"
    text = f"{ARROW} {where} ({ref})"
    return Dest(box_label, port.name, pin_name, cable, core.number, core.color,
                tuple(f"{_port_label(t.port)} {t.pin.name}" for t in far), core.how, bridged, text)


def _open_reason(term, needed_open: bool, optional_open: bool) -> str:
    pin = term.pin
    if needed_open:
        return OPEN_TEXT["neutral"] if pin.role == "N" else OPEN_TEXT["needed"]
    if optional_open:
        if getattr(pin, "open_ok", False):
            return OPEN_TEXT["open_ok"]
        if term.offers:
            return OPEN_TEXT["offered"]
        if pin.role in ("no", "nc", "com"):
            return OPEN_TEXT["contact"]
        if pin.role == "N":
            return OPEN_TEXT["neutral"]
        if pin.role in ("out", "in", "in+", "in-"):
            return OPEN_TEXT["far_open"]
        return OPEN_TEXT["optional"]
    return OPEN_TEXT["free"]


def _natural(name: str):
    return (0, int(name)) if name.isdigit() else (1, name)


def _boxes(root, landings) -> tuple[list, list, dict]:
    """`(boxes, lines, by key)`: a `_Box` per part that owns a landed port, its rows; a `_Line` per pair of ports a
    cable's landed cores join."""
    order = _tree_order(root)
    owners: dict = {}  # id(owner) -> {id(port): port}
    landed_names: dict = {}  # id(port) -> {pin name: Term}
    opens: dict = {}  # node key -> (needed_open, optional_open)
    for ld in landings:
        for core in ld.cores:
            if core.how not in ("matched", "declared", "unmodelled"):
                continue
            for end in (0, 1):
                for t in core.at(end):
                    owners.setdefault(id(t.port.owner), (t.port.owner, {}))[1].setdefault(id(t.port), t.port)
                    landed_names.setdefault(id(t.port), {}).setdefault(t.pin.name, t)
        for end, t in ld.open:
            n, o, _ = opens.get(t.key, (False, False, t))
            opens[t.key] = (True, o, t)
        for end, t in ld.optional_open:
            n, o, _ = opens.get(t.key, (False, False, t))
            opens[t.key] = (n, True, t)
    boxes = []
    rows_of: dict = {}  # node key -> [(box, row)] its dest rows, in order
    for owner, ports in owners.values():
        label = _below(owner.path) if owner is not root else owner.path
        declared = {n: i for i, n in enumerate(owner.ports)}
        plist = sorted(ports.values(), key=lambda p: (declared.get(p.name, len(declared)), p.name))
        box = _Box(owner, label, _catalog(owner, plist), order(owner))
        box.rows.append(_Row("title", label))
        box.rows.append(_Row("catalog", box.catalog))
        for port in plist:
            box.rows.append(_Row("port", port.name))
            pins = [p for p in pins_of(port) if p.role != "unused"]
            names = [p.name for p in pins]
            images = sorted((n for n in landed_names.get(id(port), {}) if n not in names), key=_natural)
            terms = landed_names.get(id(port), {})
            for name in names + images:
                key = (port, name)
                got = landings.at(key)
                if not got:
                    needed_open, optional_open, term = opens.get(key, (False, False, None))
                    if term is None:
                        term = terms.get(name) or Term(port, next(p for p in pins if p.name == name), False)
                    box.rows.append(_Row("pin", name, _open_reason(term, needed_open, optional_open), key))
                    continue
                for i, (ld, core, end) in enumerate(got):
                    d = _dest(label, port, name, ld, core, end)
                    row = _Row("pin" if i == 0 else "dest", name if i == 0 else "", d.text, key, d)
                    box.rows.append(row)
                    rows_of.setdefault((key, id(ld), core.number, end), (box, row))
        _measure(box)
        boxes.append(box)
    boxes.sort(key=lambda b: (b.order, b.label))
    lines = []
    for ld in landings:
        groups: dict = {}
        for core in ld.landed:
            a, b = core.at(0), core.at(1)
            if not a or not b:
                continue
            pk = (id(a[0].port), id(b[0].port))
            if pk not in groups:
                groups[pk] = (rows_of[((a[0].port, a[0].pin.name), id(ld), core.number, 0)],
                              rows_of[((b[0].port, b[0].pin.name), id(ld), core.number, 1)], [])
            groups[pk][2].append(core)
        name = _cable_label(ld.cable)
        n = ld.cable.spec.cores
        for i, (ra, rb, cores) in enumerate(groups.values()):
            if i == 0:
                spare = len(ld.spares)
                label = f"{name}: {n} core{'s' if n != 1 else ''}" + (f", {spare} spare" if spare else "")
            else:
                label = f"{name}: core{'s' if len(cores) > 1 else ''} {', '.join(str(c.number) for c in cores)}"
            lines.append(_Line(ld.cable, label, (ra, rb), len(lines)))
    return boxes, lines, rows_of


def _measure(box: _Box) -> None:
    """The rows' baselines and the box's size by Helvetica's widths."""
    pin_w = max((metrics.width(r.left, TEXT) for r in box.rows if r.kind in ("pin", "dest")), default=0.0)
    y = PAD
    width = 0.0
    for r in box.rows:
        if r.kind == "title":
            y += TITLE * CAP
            r.y = y
            width = max(width, metrics.width(r.left, TITLE))
            y += TITLE_PITCH - TITLE * CAP
        elif r.kind == "port":
            y += PORT_GAP + TEXT * CAP
            r.y = y
            width = max(width, metrics.width(r.left, TEXT))
            y += PITCH - TEXT * CAP
        else:
            y += TEXT * CAP
            r.y = y
            if r.kind == "catalog":
                width = max(width, metrics.width(r.left, TEXT))
            else:
                width = max(width, INDENT + pin_w + PIN_GAP + metrics.width(r.right, TEXT))
            y += PITCH - TEXT * CAP
    box.height = y - (PITCH - TEXT * CAP) + PAD + 0.6
    box.width = max(MIN_BOX, width + 2 * PAD)
    box.pin_w = pin_w


# ---- columns by stage ---------------------------------------------------------------------------------------------

def _neighbours(boxes, lines) -> dict:
    out = {id(b): [] for b in boxes}
    for ln in lines:
        (a, _), (b, _) = ln.ends
        if a is not b:
            if b not in out[id(a)]:
                out[id(a)].append(b)
            if a not in out[id(b)]:
                out[id(b)].append(a)
    return out


def stages(boxes, lines, landings) -> list:
    """`[(label, [boxes])]`: the columns by circuit stage (the module docstring), each in its order."""
    roles: dict = {id(b): set() for b in boxes}
    owner_box = {id(b.owner): b for b in boxes}
    for ld in landings:
        for core in ld.cores:
            if core.how not in ("matched", "declared", "unmodelled"):
                continue
            for end in (0, 1):
                for t in core.at(end):
                    b = owner_box.get(id(t.port.owner))
                    if b is not None:
                        roles[id(b)].add(t.pin.role)
    near = _neighbours(boxes, lines)
    mains = [b for b in boxes if roles[id(b)] and roles[id(b)] <= set(MAINS)]
    supplies = [b for b in boxes if b not in mains and roles[id(b)] & {"L", "N"}]
    if not supplies:
        supplies = [b for b in boxes if b not in mains and _unfed_source(b)]
    dist: dict = {id(b): 0 for b in supplies}
    frontier = list(supplies)
    mains_ids = {id(b) for b in mains}
    while frontier:
        nxt = []
        for b in frontier:
            for n in near[id(b)]:
                if id(n) not in dist and id(n) not in mains_ids:
                    dist[id(n)] = dist[id(b)] + 1
                    nxt.append(n)
        frontier = nxt
    rest = [b for b in boxes if id(b) not in mains_ids and id(b) not in dist]
    while rest:  # a part reached from no supply (an unpowered run): its component from its first part
        first = rest[0]
        dist[id(first)] = 1
        frontier = [first]
        while frontier:
            nxt = []
            for b in frontier:
                for n in near[id(b)]:
                    if id(n) not in dist and id(n) not in mains_ids:
                        dist[id(n)] = dist[id(b)] + 1
                        nxt.append(n)
            frontier = nxt
        rest = [b for b in rest if id(b) not in dist]
    supply_ids = {id(b) for b in supplies}
    loads = [b for b in boxes if id(b) not in mains_ids and id(b) not in supply_ids and len(near[id(b)]) <= 1]
    load_ids = {id(b) for b in loads}
    middle: dict = {}
    for b in boxes:
        if id(b) in mains_ids or id(b) in supply_ids or id(b) in load_ids:
            continue
        middle.setdefault(dist[id(b)], []).append(b)
    columns = []
    if mains:
        columns.append(("Mains", mains))
    if supplies:
        columns.append(("Supplies", supplies))
    for d in sorted(middle):
        columns.append((f"Stage {d}", middle[d]))
    if loads:
        columns.append(("Loads and sensors", loads))
    # order: the first column by tree order, each later one by the mean place of its neighbours in the earlier ones
    place: dict = {}
    out = []
    for i, (label, col) in enumerate(columns):
        def key(b):
            seen = [place[id(n)] for n in near[id(b)] if id(n) in place]
            return (sum(seen) / len(seen) if seen else 2.0, b.order, b.label)
        col = sorted(col, key=key) if i else sorted(col, key=lambda b: (b.order, b.label))
        for j, b in enumerate(col):
            place[id(b)] = i + (j + 0.5) / len(col)
            b.stage = i
        out.append((label, col))
    return out


def _unfed_source(box) -> bool:
    """Whether the part has a DC `Power.out` with volts and no landed port it is fed by (a supply with no mains)."""
    owner = box.owner
    ports = owner.ports.values()
    gives = any(getattr(getattr(p, "power", None), "role", None) == "out" and getattr(p.power, "volts", None)
                is not None for p in ports)
    fed = any(getattr(getattr(p, "power", None), "role", None) == "into" for p in ports
              if any(r.key is not None and r.key[0] is p and r.dest is not None for r in box.rows))
    return gives and not fed


# ---- layout -------------------------------------------------------------------------------------------------------

@dataclass(eq=False)
class _Col:
    label: str
    boxes: list
    width: float = 0.0
    x: float = 0.0
    gaps: list = field(default_factory=list)  # tracks per gap: gap i is above box i, the last below the last box


def _split(columns, height) -> list:
    """The stage columns as drawn columns, one cut into several where it is taller than `height`."""
    out = []
    for label, col in columns:
        cur, used, first = [], 0.0, True
        for b in col:
            need = b.height + (GAP if cur else 0.0)
            if cur and used + need > height:
                out.append(_Col(label if first else f"{label} (cont.)", cur))
                first, cur, used = False, [], 0.0
                need = b.height
            cur.append(b)
            used += need
        if cur:
            out.append(_Col(label if first else f"{label} (cont.)", cur))
    for c in out:
        c.width = max(b.width for b in c.boxes)
    return out


@dataclass(eq=False)
class _Route:
    line: _Line
    kind: str  # "both", "stub"
    end: int = 0  # a stub's end on this sheet
    to_sheet: int = 0
    passes: list = field(default_factory=list)  # [(col index, gap index, track)]
    points: list = field(default_factory=list)


class _Sheet:
    """One sheet's columns laid out and its lines routed (`layout()`): its width needed, or None when its columns
    do not fit the drawing area's height."""

    def __init__(self, cols, area, lines, sheet_of, number):
        self.cols, self.area, self.number = cols, area, number
        self.col_of = {}
        for i, c in enumerate(cols):
            for b in c.boxes:
                self.col_of[id(b)] = i
        self.routes = []
        for ln in lines:
            (a, _), (b, _) = ln.ends
            ina, inb = id(a) in self.col_of, id(b) in self.col_of
            if ina and inb:
                self.routes.append(_Route(ln, "both"))
            elif ina or inb:
                e = 0 if ina else 1
                other = ln.ends[1 - e][0]
                self.routes.append(_Route(ln, "stub", e, sheet_of[id(other)]))

    def _stack(self) -> bool:
        """Each column's boxes from the top down, each gap tall enough for its tracks; whether they fit."""
        y0, y1 = self.area[1], self.area[3]
        ok = True
        for c in self.cols:
            need = [len(t) for t in c.gaps] if c.gaps else [0] * (len(c.boxes) + 1)
            top = y1 - HEADER - max(0.0, (need[0] + 1) * TRACK - 2.0) if need[0] else y1 - HEADER
            for i, b in enumerate(c.boxes):
                if i:
                    top -= max(GAP, (need[i] + 1) * TRACK)
                b.top = top
                top -= b.height
            if top - (need[-1] + 1) * TRACK * (1 if need[-1] else 0) < y0 - 1e-9:
                ok = False
        return ok

    def _gap_y(self, c: _Col, g: int, track: int) -> float:
        """The y of track `track` of gap `g` of column `c`."""
        if g == 0:  # above the first box (`_stack` leaves room under the header)
            return c.boxes[0].top + TRACK * (track + 1)
        upper = c.boxes[g - 1].top - c.boxes[g - 1].height  # the bottom of the box above
        return upper - TRACK * (track + 1)

    def _gaps_of(self, c: _Col) -> list:
        """`[(y_lo, y_hi)]` of each gap of `c` as stacked now."""
        out = [(c.boxes[0].top, self.area[3] - HEADER)]
        for i in range(1, len(c.boxes)):
            out.append((c.boxes[i].top, c.boxes[i - 1].top - c.boxes[i - 1].height))
        last = c.boxes[-1]
        out.append((self.area[1], last.top - last.height))
        return out

    def layout(self, force: bool = False):
        for c in self.cols:
            c.gaps = []
        self._stack()
        # the gaps each line passes through, on its way through the columns between its ends
        for c in self.cols:
            c.gaps = [[] for _ in range(len(c.boxes) + 1)]
        for r in self.routes:
            if r.kind != "both":
                continue
            (a, ra), (b, rb) = r.line.ends
            ca, cb = self.col_of[id(a)], self.col_of[id(b)]
            if abs(ca - cb) < 2:
                continue
            step = 1 if cb > ca else -1
            target = b.row_y(rb)
            for k in range(ca + step, cb, step):
                c = self.cols[k]
                gaps = self._gaps_of(c)
                g = min(range(len(gaps)), key=lambda i: (abs((gaps[i][0] + gaps[i][1]) / 2 - target), i))
                c.gaps[g].append(r)
                r.passes.append((k, g, len(c.gaps[g]) - 1))
        fits = self._stack()
        if not fits and not force:
            return None
        # each route's points, its x left to the lanes (filled in below)
        n = len(self.cols)
        lanes: dict = {k: [] for k in range(-1, n)}  # channel k is right of column k: [(lo, hi, route, index)]
        stubs: dict = {k: [0.0, 0.0] for k in range(-1, n)}  # the stub texts' room: [left side, right side]
        for r in self.routes:
            (a, ra), (b, rb) = r.line.ends
            if r.kind == "stub":
                box, row = r.line.ends[r.end]
                right = r.to_sheet > self.number
                k = self.col_of[id(box)] if right else self.col_of[id(box)] - 1
                w = STUB + 1.0 + metrics.width(self._stub_text(r), LABEL)
                side = 0 if right else 1
                stubs[k][side] = max(stubs[k][side], w)
                continue
            ca, cb = self.col_of[id(a)], self.col_of[id(b)]
            ya, yb = a.row_y(ra), b.row_y(rb)
            if ca == cb:
                lanes[ca].append((min(ya, yb), max(ya, yb), r, 0, ((ya, "L"), (yb, "L"))))
                continue
            step = 1 if cb > ca else -1
            ys = [ya] + [self._gap_y(self.cols[k], g, t) for k, g, t in r.passes] + [yb]
            ks = [ca if step > 0 else ca - 1]
            for k, _, _ in r.passes:
                ks.append(k if step > 0 else k - 1)
            come, go = ("L", "R") if step > 0 else ("R", "L")
            for i, k in enumerate(ks):
                lo, hi = sorted((ys[i], ys[i + 1]))
                lanes[k].append((lo, hi, r, i, ((ys[i], come), (ys[i + 1], go))))
        lane_x: dict = {}
        widths, count = {}, {}
        for k, segs in lanes.items():
            segs.sort(key=lambda s: (s[0], s[1], s[2].line.n, s[3]))
            ends: list = []  # per lane, the last segment's top
            got = []
            for lo, hi, r, i, attach in segs:
                for j, top in enumerate(ends):
                    if lo > top + 1.2:
                        ends[j] = hi
                        break
                else:
                    j = len(ends)
                    ends.append(hi)
                got.append((j, r, i, attach))
            perm = _lane_order(len(ends), got)
            for j, r, i, _ in got:
                lane_x[(id(r), i)] = (k, perm[j])
            count[k] = len(ends)
            widths[k] = max(MIN_CHANNEL, stubs[k][0] + stubs[k][1] + 2 * EDGE + max(0, len(ends) - 1) * LANE)
        total = sum(c.width for c in self.cols) + sum(widths.values())
        room = self.area[2] - self.area[0]
        if total > room + 1e-9 and not force:
            return False
        slack = max(0.0, (room - total) / len(widths))
        x = self.area[0]
        chan_x = {}
        for k in range(-1, n):
            if k >= 0:
                self.cols[k].x = x
                for b in self.cols[k].boxes:
                    b.x = x
                x += self.cols[k].width
            w = widths[k] + min(slack, 40.0)
            chan_x[k] = (x, w)
            x += w
        # centre the whole in the area
        used = x - self.area[0]
        shift = max(0.0, (room - used) / 2)
        for c in self.cols:
            c.x += shift
            for b in c.boxes:
                b.x += shift
        chan_x = {k: (cx + shift, w) for k, (cx, w) in chan_x.items()}
        self.chan_x = chan_x
        self.stubs = stubs

        def lx(r, i):
            k, j = lane_x[(id(r), i)]
            cx, w = chan_x[k]
            nl = max(1, count[k])
            inner0 = cx + stubs[k][0] + EDGE
            inner1 = cx + w - stubs[k][1] - EDGE
            span = (nl - 1) * LANE
            start = (inner0 + inner1) / 2 - span / 2
            return start + j * LANE

        for r in self.routes:
            (a, ra), (b, rb) = r.line.ends
            if r.kind == "stub":
                box, row = r.line.ends[r.end]
                right = r.to_sheet > self.number
                y = box.row_y(row)
                x0 = box.x + (box.width if right else 0.0)
                x1 = x0 + (STUB if right else -STUB)
                r.points = [(x0, y), (x1, y)]
                continue
            ca, cb = self.col_of[id(a)], self.col_of[id(b)]
            ya, yb = a.row_y(ra), b.row_y(rb)
            if ca == cb:
                x = lx(r, 0)
                r.points = [(a.x + a.width, ya), (x, ya), (x, yb), (b.x + b.width, yb)]
                continue
            right = cb > ca
            pts = [(a.x + (a.width if right else 0.0), ya)]
            ys = [ya] + [self._gap_y(self.cols[k], g, t) for k, g, t in r.passes] + [yb]
            for i in range(len(ys) - 1):
                x = lx(r, i)
                pts += [(x, ys[i]), (x, ys[i + 1])]
            pts.append((b.x + (0.0 if right else b.width), yb))
            r.points = _clean(pts)
        return True

    def _stub_text(self, r) -> str:
        far, _ = r.line.ends[1 - r.end]
        return f"{r.line.label} to {far.label}, sheet {r.to_sheet}"


def _lane_order(n: int, got) -> list:
    """A channel's lanes reordered so that where a run comes in from the left at the y another leaves to the right,
    the first's lane is left of the second's (else their horizontals lie on one another): `perm[lane]`, the lanes'
    new places (a topological order, ties by lane; a cycle keeps the rest in order)."""
    after: dict = {j: set() for j in range(n)}
    lefts = [(y, j) for j, _, _, att in got for y, side in att if side == "L"]
    rights = [(y, j) for j, _, _, att in got for y, side in att if side == "R"]
    for yl, jl in lefts:
        for yr, jr in rights:
            if jl != jr and abs(yl - yr) < 0.5:
                after[jl].add(jr)
    before = {j: sum(1 for k in after if j in after[k]) for j in range(n)}
    order, ready = [], sorted(j for j in range(n) if before[j] == 0)
    while len(order) < n:
        if not ready:  # a cycle: the lowest left
            ready = [min(j for j in range(n) if j not in order)]
        j = ready.pop(0)
        if j in order:
            continue
        order.append(j)
        for k in sorted(after[j]):
            before[k] -= 1
            if before[k] == 0 and k not in order:
                ready.append(k)
        ready.sort()
    return {j: place for place, j in enumerate(order)}


def _clean(pts) -> list:
    out = []
    for p in pts:
        p = (round(p[0], 6), round(p[1], 6))
        if out and abs(out[-1][0] - p[0]) < 1e-9 and abs(out[-1][1] - p[1]) < 1e-9:
            continue
        out.append(p)
    # drop a middle point of three in line
    i = 1
    while i < len(out) - 1:
        a, b, c = out[i - 1], out[i], out[i + 1]
        if (abs(a[0] - b[0]) < 1e-9 and abs(b[0] - c[0]) < 1e-9) or (abs(a[1] - b[1]) < 1e-9 and abs(b[1] - c[1]) < 1e-9):
            out.pop(i)
        else:
            i += 1
    return out


def _paginate(cols, area, lines) -> list:
    """The columns onto sheets in order, as few sheets as hold them and, among those, the fewest cables running
    from sheet to sheet (ties: the earlier breaks): `[_Sheet]`, each laid out. A column too wide for a sheet on its
    own is drawn on one anyway."""
    n = len(cols)
    fits: dict = {}  # (i, j) -> the cables off a sheet of cols[i:j], or None where it does not fit
    for i in range(n):
        for j in range(i + 1, n + 1):
            sheet_of = {}
            for k, c in enumerate(cols):
                for bx in c.boxes:
                    sheet_of[id(bx)] = 1 if k < i else 2 if k < j else 3
            sh = _Sheet(cols[i:j], area, lines, sheet_of, 2)
            if sh.layout() is True or (j == i + 1 and sh.layout(force=True)):
                fits[(i, j)] = sum(1 for r in sh.routes if r.kind == "stub")
            else:
                break  # a column more is only wider
    best: dict = {0: (0, 0, ())}
    for j in range(1, n + 1):
        options = []
        for i in range(j):
            if i in best and (i, j) in fits:
                sheets_, stubs, breaks = best[i]
                options.append((sheets_ + 1, stubs + fits[(i, j)], breaks + (j,)))
        best[j] = min(options)
    groups, start = [], 0
    for end in best[n][2]:
        groups.append(cols[start:end])
        start = end
    # the stubs' far sheets, now that every sheet is known: laid out again where a stub's sheet number changed
    final = {id(b): k for k, group in enumerate(groups, 1) for c in group for b in c.boxes}
    out = []
    for k, group in enumerate(groups, 1):
        sh = _Sheet(group, area, lines, final, k)
        sh.layout(force=True)  # drawn as laid out, even one column too wide for its sheet
        out.append(sh)
    return out


# ---- primitives ---------------------------------------------------------------------------------------------------

def _box_prims(b: _Box) -> list:
    x0, y0, x1, y1 = b.rect
    out = [Poly(((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)), "visible")]
    title_bottom = None
    for r in b.rows:
        y = b.top - r.y
        if r.kind == "title":
            out.append(Text((x0 + PAD, y), r.left, TITLE))
        elif r.kind == "catalog":
            out.append(Text((x0 + PAD, y), r.left, TEXT))
            title_bottom = y - (PITCH - TEXT * CAP) / 2 - 0.3
        elif r.kind == "port":
            sep = y + TEXT * CAP + PORT_GAP / 2 + 0.2
            out.append(Seg((x0, sep), (x1, sep), "thin"))
            out.append(Text((x0 + PAD, y), r.left, TEXT))
        else:
            if r.left:
                out.append(Text((x0 + PAD + INDENT, y), r.left, TEXT))
            out.append(Text((x0 + PAD + INDENT + b.pin_w + PIN_GAP, y), r.right, TEXT))
    if title_bottom is not None:
        out.append(Seg((x0, title_bottom), (x1, title_bottom), "visible"))
    return out


def _label_prims(r: _Route) -> list:
    """The line's label along its longest run: above a horizontal one, beside (turned) a vertical one."""
    best = None
    for a, b in pairwise(r.points):
        length = abs(a[0] - b[0]) + abs(a[1] - b[1])
        vertical = abs(a[0] - b[0]) < 1e-9
        if best is None or length > best[0] + 1e-9:
            best = (length, a, b, vertical)
    if best is None:
        return []
    _, a, b, vertical = best
    if vertical:
        x = a[0] - 0.5
        y = (a[1] + b[1]) / 2
        return [Text((x, y), r.line.label, LABEL, "middle", 90.0)]
    x = (a[0] + b[0]) / 2
    return [Text((x, a[1] + 0.6), r.line.label, LABEL, "middle")]


def _stub_prims(sh: _Sheet, r: _Route) -> list:
    (x0, y), (x1, _) = r.points
    d = 1 if x1 > x0 else -1
    out = [Seg((x0, y), (x1, y), "thin"), Seg((x1, y), (x1 - d * 1.2, y + 0.7), "thin"),
           Seg((x1, y), (x1 - d * 1.2, y - 0.7), "thin")]
    text = sh._stub_text(r)
    if d > 0:
        out.append(Text((x1 + 1.0, y - LABEL * CAP / 2), text, LABEL, "start"))
    else:
        out.append(Text((x1 - 1.0, y - LABEL * CAP / 2), text, LABEL, "end"))
    return out


def diagram(root, landings=None, fields=None) -> Diagram:
    """The wiring diagram of every cable below `root` (the module docstring), from `landings` (default
    `landing.landings(root)`; a check run's `kernel.measure.landings_for(root)`), its title block's `fields` (`title`,
    `number`, `revision`, `version`; the rest filled in)."""
    if landings is None:
        from aicad.parts.landing import landings as land

        landings = land(root)
    boxes, lines, _ = _boxes(root, landings)
    columns = stages(boxes, lines, landings)
    area = sheets.drawing_area(SIZE)
    cols = _split(columns, area[3] - area[1] - HEADER)
    laid = _paginate(cols, area, lines) if cols else []
    total = max(1, len(laid))
    root_name = getattr(root, "path", "machine")
    n_cores = sum(len(ld.landed) for ld in landings)
    base = {"title": "Wiring diagram", "number": f"{root_name}-WIR",
            "part": f"{root_name}: {len(boxes)} parts with landed ports, {len(lines)} cable runs "
                    f"({sum(1 for _ in landings)} cables)",
            "columns": ", ".join(label for label, _ in columns) or "-",
            "landed": str(n_cores), **(fields or {})}
    w, h = sheets.size_of(SIZE)
    _, fy0, fx1, _ = sheets.frame_box(SIZE)
    out_sheets, out_boxes, out_lines = [], [], []
    for n, sh in enumerate(laid or [None], 1):
        views = []
        if sh is not None:
            for c in sh.cols:
                prims = [Text((c.x, area[3] - TITLE * CAP), c.label, TITLE)]
                views.append(_placed(f"column {c.label}", prims))
                for b in c.boxes:
                    views.append(_placed(f"box {b.label}", _box_prims(b)))
                    out_boxes.append((n, b.rect, b.label))
            prims = []
            for r in sh.routes:
                if r.kind == "stub":
                    prims += _stub_prims(sh, r)
                    out_lines.append((n, tuple(r.points), r.line.label))
                    continue
                prims.append(Poly(tuple(r.points), "thin"))
                for p in (r.points[0], r.points[-1]):
                    prims.append(Symbol("dot", (p[0] - 0.5, p[1] - 0.5), 1.0))
                prims += _label_prims(r)
                out_lines.append((n, tuple(r.points), r.line.label))
            views.append(_placed("cables", prims))
        filled = {**base, "size": SIZE, "sheet": f"{n}/{total}"}
        written, _ = sheets.note_prims(list(NOTES), SIZE)
        frame = canonical(sheets.frame(SIZE) + sheets.title_block(filled, fx1, fy0, rows=WIRING_ROWS) + written)
        out_sheets.append(Sheet(SIZE, w, h, "none", tuple(views), frame, n, total))
    dests = tuple(r.dest for b in boxes for r in b.rows if r.dest is not None)
    return Diagram(tuple(out_sheets), dests, tuple(out_boxes), tuple(out_lines),
                   tuple((label, tuple(b.label for b in col)) for label, col in columns))


def _placed(key, prims) -> Placed:
    prims = canonical(prims)
    return Placed(key, "", (0.0, 0.0), 1.0, prims, box_of(prims))


__all__ = ["Dest", "Diagram", "diagram", "stages"]
