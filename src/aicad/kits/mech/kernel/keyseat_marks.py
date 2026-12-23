"""What the mech kit puts on a part's drawing (`Kit(drawing_marks=...)`): its keyseats."""
import numpy as np

from aicad.core import iso286 as tolerance
from aicad.drawing.kernel.drawing_auto import AXES, FACE_VIEWS
from aicad.kits.mech.fits import keyseats_of


def keyseats(a, node) -> None:
    """Each `mech.keyseat` (hardware-fits spec §1): its width with its class (P9 or N9) and its depth from the far
    side of the diameter, `d - t1` with DIN 6885-1's tolerance, on a leader to its floor in the first drawn view that
    sees the floor end on (its plan and depth are the pocket's own records)."""
    for ks in keyseats_of(node.part):
        path = f"{node.part.path}.{ks.name}"
        floor = a.measured(f"{path}.end.normal")
        if floor is None:
            a.notes.append(f"not placed: the keyseat {path}'s width and depth: measure finds no floor of it")
            continue
        u = a.shop.direction(floor["value"])
        k = int(np.argmax(np.abs(u)))
        face = ("+" if u[k] > 0 else "-") + AXES[k].upper()
        view = a.view_for(FACE_VIEWS[face]) or a.view_for(list(a.views))
        if view is None:
            a.notes.append(f"not placed: the keyseat {path}'s width and depth: no orthographic view is drawn")
            continue
        try:
            text = f"keyseat {ks.width_text()}, {ks.depth_text()} (⌀{a.num(ks.d)} - t1)"
        except tolerance.ToleranceError as err:
            text = f"keyseat {a.num(ks.key.b.value)} {ks.width_fit}, {ks.depth_text()} (⌀{a.num(ks.d)} - t1)"
            a.notes.append(err.message)
        a.callout(view, a.shop.point(floor["location"]), text, 0.0, path, covers=(f"sized {path}",), sized=(path,),
                  keyseat=ks.key.name, fit=ks.width_fit, depth=ks.depth)
