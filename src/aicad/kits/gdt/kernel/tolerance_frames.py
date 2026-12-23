"""What the gdt kit puts on a part's drawing (`Kit(drawing_marks=...)`): its datums and tolerance frames (ISO 1101, ISO
5459), each on a leader to its surface. A tolerance on an axis carries Ⓐ, so its leader may meet the round's surface
rather than its diameter's dimension line (ISO 1101)."""
import numpy as np

from aicad.core.iso286 import num, signed
from aicad.errors import AicadError
from aicad.kits.gdt import FORMS, OF_AXIS, tolerances
from aicad.kits.gdt.kernel.toleranced import Surfaces

SIGNS = {"position": "⌖", "profile": "⌓", "perpendicular": "⊥", "parallel": "∥", "angular": "∠", "runout": "⌰",
         "flat": "⏥", "round": "⌭"}
VIEWS = ("front", "top", "right", "back", "bottom", "left")
IN = 0.1  # how far along a face, of its width, its leader stands from its end


def frame_text(tol, on_round: bool) -> str:
    """A tolerance's frame: `│⌖│⌀0.03Ⓜ Ⓐ│A│B│`."""
    axis = on_round and tol.kind in OF_AXIS
    width = f"{'⌀' if axis else ''}{num(tol.t)}"
    if tol.shift:
        width += f" UZ{signed(tol.shift)}"
    width += ("Ⓜ" if tol.mmc else "") + ("Ⓐ" if axis else "")
    return "│" + "│".join((SIGNS[tol.kind], width, *tol.to)) + "│"


def _lead(auto, surface) -> tuple | None:
    """`(view, shop point, circle radius)` of the leader to `surface`: a hole seen end on, else a view that shows the
    surface as a line."""
    points = np.array([auto.shop.point(p) for p in surface.points])
    way = auto.shop.direction(surface.axis)
    k = int(np.argmax(np.abs(way)))
    middle = points.mean(axis=0)
    if surface.kind == "cylinder" and surface.inner:
        view = auto.view_for([v for v in VIEWS if v in auto.views and not auto.views[v].shows(k)])
        if view is not None:
            return view, middle, surface.radius
    view = auto.view_for([v for v in VIEWS if v in auto.views and auto.views[v].shows(k)])
    if view is None:
        return None
    across = next(i for i in range(3) if i != k and auto.views[view].shows(i))
    at = middle.copy()
    at[across] = middle[across] + surface.radius if surface.kind == "cylinder" else \
        points[:, across].max() - IN * np.ptp(points[:, across])  # in from the corner, where faces meet
    return view, at, 0.0


def _holes(auto) -> dict:
    """The hole table's ids by the feature or instance each hole is of: `{"housing.bore": ["C1"]}`."""
    found: dict = {}
    for slot in auto.ordinates.values():
        for item in slot["items"]:
            for name in {item["path"], item["feature"]} if "hole" in item else ():
                ids = found.setdefault(name, [])
                if item["hole"] not in ids:
                    ids.append(item["hole"])
    return found


def marks(auto, node) -> None:
    letters, tols = tolerances(node.part)
    if not (letters or tols):
        return
    found, holes = Surfaces(node), _holes(auto)
    asked = [(m.target, lambda _, m=m: f"│{m.letter}│", "datum", {"datum": m.letter}) for m in letters.values()]
    asked += [(t.target, lambda is_round, t=t: frame_text(t, is_round), "arrow",
               {"tolerance": t.kind, "t": t.t, "to": t.to, "form": t.kind in FORMS}) for t in tols]
    for target, text, head, more in asked:
        try:
            surface = found.every(target)[0]  # a pattern's callout names all its holes and points at one
        except AicadError as err:
            auto.notes.append(f"not placed: {text(False)} of {target}: {err.message}")
            continue
        said = text(surface.kind == "cylinder")
        if head == "datum" and surface.kind == "cylinder":
            said += f" axis of ⌀{auto.num(2 * surface.radius)}"
        if str(target) in holes:  # bores in line are one circle on the sheet: say which of them is meant
            said = f"{', '.join(holes[str(target)])} {said}"
        lead = _lead(auto, surface)
        if lead is None:
            auto.notes.append(f"not placed: {said} of {target}: no drawn view shows it")
            continue
        auto.callout(lead[0], lead[1], said, lead[2], str(target), covers=(), head=head, **more)
