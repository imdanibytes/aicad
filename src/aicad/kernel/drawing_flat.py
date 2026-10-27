"""A sheet-metal part's flat view on its drawing (the PC case's finding 8: its drawing showed the formed part only):
the flat pattern (`kernel.unfold`, as `kernel.fab_sheet.flat_view` draws it for `sheet/`'s DXF: the cut outline, each
bend's centre line with its note, the louvres thin), out of projection and labelled `Flat pattern, <t>mm`, with the
blank's two overall sizes and each bend line's ordinate from the blank's lower left corner. Kernel.

A bend line at a slant has no ordinate: a note says so. The holes and cut-outs are on the blank as the DXF cuts them;
their positions on the formed part are the drawing's other views'. The records are automatic (`Sheet.auto`, `kind`
`size` and `ordinate`, view `flat`) and cover nothing the `undimensioned-feature` lint asks of."""
import math

from aicad.drawing import tolerance
from aicad.drawing.dimension import DimMark, OrdinateMark

KEY = "flat"
SLANT = 1e-6  # a bend line this far off square to an edge, over its length, is at a slant


def _num(x: float) -> str:
    return tolerance.num(x, 3)


def flat_view(node, profile):
    """`(View2D, flat)` of `node`'s flat pattern, or `(None, note)` when it does not unfold."""
    from aicad.kernel.fab_sheet import flat_view as view_of
    from aicad.kernel.sheet_lints import flat_of
    from aicad.kernel.unfold import NotASheet

    flat = flat_of(node, profile)
    if isinstance(flat, NotASheet):
        return None, f"no flat pattern: {flat.message}"
    view = view_of(flat, KEY)
    return type(view)(view.name, view.prims, view.box, f"Flat pattern, {_num(flat.thickness)}mm"), flat


def flat_dims(view, flat, first: int) -> tuple[list, list, list]:
    """`(records, marks, notes)`: the flat's overall sizes and its bend lines' ordinates on `view` (the module
    docstring), each mark's `ref` `("auto", first + i)`."""
    box = view.box
    if box is None:
        return [], [], []
    x0, y0, x1, y1 = box
    records, marks, notes = [], [], []

    def add(rec, mark):
        records.append({"auto": True, "view": KEY, "located": (), "sized": (), "covers": (), **rec})
        marks.append(mark(("auto", first + len(records) - 1)))

    for k, (a, b, along) in enumerate((((x0, y1), (x1, y1), (1.0, 0.0)), ((x1, y0), (x1, y1), (0.0, 1.0)))):
        value = (x1 - x0, y1 - y0)[k]
        text = _num(value)
        add({"kind": "size", "what": "flat", "expr": "flat", "axis": "xy"[k], "world_axis": None, "value": value,
             "text": text, "a_pt": (*a, 0.0), "b_pt": (*b, 0.0), "direction": (*along, 0.0), "basis": {}},
            lambda ref, a=a, b=b, along=along, text=text: DimMark("linear", text, a, b, along, expr="flat", ref=ref))
    slots: dict = {}  # (edge, value) -> the start nearest that edge
    for bend in flat.bends:
        (ax, ay), (bx, by) = bend.line
        length = math.hypot(bx - ax, by - ay)
        if abs(bx - ax) <= SLANT * max(length, 1.0):
            edge, at, start = "bottom", (ax + bx) / 2, ((ax + bx) / 2, min(ay, by))
        elif abs(by - ay) <= SLANT * max(length, 1.0):
            edge, at, start = "left", (ay + by) / 2, (min(ax, bx), (ay + by) / 2)
        else:
            notes.append(f"flat: the bend line from ({_num(ax)}, {_num(ay)}) to ({_num(bx)}, {_num(by)}) is at a "
                         f"slant: it has no ordinate (the DXF places it)")
            continue
        key = (edge, round(at, 6) + 0.0)
        got = slots.get(key)
        i = 0 if edge == "bottom" else 1
        if got is None or start[1 - i] < got[1 - i]:
            slots[key] = start
    for edge in sorted({e for e, _ in slots}):
        base = x0 if edge == "bottom" else y0
        slots.setdefault((edge, round(base, 6) + 0.0), None)
    for (edge, at), start in sorted(slots.items()):
        base = x0 if edge == "bottom" else y0
        value = at - base
        text = _num(value)
        add({"kind": "ordinate", "edge": edge, "axis": "x" if edge == "bottom" else "y", "value": value,
             "text": text, "holes": (), "origin": abs(value) < 1e-9, "what": "bend line"},
            lambda ref, edge=edge, at=at, text=text, start=start: OrdinateMark(
                edge, at, text, start, 0.0, (), True, "x" if edge == "bottom" else "y", ref))
    return records, marks, notes
