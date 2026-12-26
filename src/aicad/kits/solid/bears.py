"""What a body of a stress analysis bears (`borne`): its material's strength at its temperature, along and across the
layers of a print and for as long as its load stays, from the figures every strength check of aicad reads
(`aicad.strength.data`). Arrays and figures in, figures out: nothing here knows of a design."""
from dataclasses import dataclass

import numpy as np

from aicad.strength.data import UNHEATED, Printed, safety
from aicad.strength.fatigue import SURFACES, metal, surface_factor

FELT = 0.05  # of its strength: the least swing worth a word where nothing says what a material bears of one


@dataclass(frozen=True)
class Bears:
    """The stress a body bears in one state, `limit` (MPa), how many times under it is asked for, `needs`, and both in words."""

    limit: float
    needs: float
    of: str = ""
    why: str = ""


def borne(body, temp: float, kind: str, margin: float, profile) -> Bears:
    """What `body` (a `kernel.joint.SolidBody`, `at` its temperature `temp`, °C) bears of a load that is there for a while
    ("short") or stays ("sustained"), `margin` the design's own. A print also needs aicad's safety factor for such a load."""
    warm, asked = body.data.warm, f"the margin asked for is {margin:g}"
    if body.data.melted:
        say = ": give its max_service_temp in project.toml" if body.data.heat.source is UNHEATED else ""
        return Bears(0.0, margin, f"{body.material} bears nothing at {temp:g}°C, as its figures hold to {body.data.heat.gone}{say}", asked)
    if not isinstance(body.data, Printed):
        return Bears(body.limit, margin, f"its yield of {body.limit:g}MPa ({body.material}{warm})", asked)
    least = safety(kind, profile).value
    if least > margin:
        asked = (f"a print needs {least:g} under a load that {'stays' if kind == 'sustained' else 'is soon gone'} ([fdm] safety"
                 f"{', or short= where it is soon gone' if kind == 'sustained' else ''})")
    return Bears(body.limit, max(least, margin), f"the {body.limit:.3g}MPa it bears along its layers, {body.limit * body.layers[1]:.3g}MPa "
                 f"across them ({body.material}{warm})", asked)


def crossing(stress: np.ndarray, up) -> np.ndarray:
    """The stress (n,) that parts a print's layers, stacked along the unit `up` (one, or one a row), or slides them on each other, of `stress`
    (n, 6): its pull on them and its shear along them as von Mises weighs the two. A push on them parts nothing."""
    xx, yy, zz, xy, yz, xz = stress.T
    up = np.broadcast_to(up, (len(stress), 3))
    pull = np.einsum("ijn,nj->ni", np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]]), up)
    straight = (pull * up).sum(axis=1)
    shear = np.maximum((pull ** 2).sum(axis=1) - straight ** 2, 0.0)
    return np.sqrt(np.maximum(straight, 0.0) ** 2 + 3 * shear)


def least_endurance(material: str, limit: float) -> tuple:
    """`(MPa, words)`: the least `material` may bear reversed without end where nobody said how it is finished: its own figure
    with the roughest finish there is, or, where it has none, so little that any swing it feels is over it."""
    figures = metal(material)
    if figures is None:
        return FELT * limit, f"{material} has no endurance_strength"
    return min((figures.endurance * surface_factor(s, figures.ultimate), f"finished {s}") for s in SURFACES)


__all__ = ["Bears", "borne", "crossing", "least_endurance"]
