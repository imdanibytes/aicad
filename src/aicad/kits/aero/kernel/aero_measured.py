"""`aero.flies_straight` measured: what every part below says is in the air, where the design has put it, and its centre of mass."""
import math

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.core.part_fields import optional
from aicad.core.units import mm
from aicad.kernel.common import moved_xyz
from aicad.kernel.evaluate import placed_direction
from aicad.kernel.faces import bounds
from aicad.kernel.mass import mass_and_centre
from aicad.kernel.measure.base import check_result
from aicad.kits.aero import FASTEST
from aicad.kits.aero.steady_wind import RoundBody, Vane, pushed
from aicad.kits.aero.wash import Wash
from aicad.kits.aero.wing_sections import LEAST_REYNOLDS
from aicad.profile import surroundings

VANE_RATIO = (0.8, 1.1)  # a vane's push, measured over reckoned: tests/aero/test_benchmarks.py
SIDES = 4  # the wind comes from, over half a turn: the other half is its mirror image, near enough
SKEWED = 30.0  # deg
OFF_BODY = 0.05  # of the body's length: how far past it what it says of itself may reach, for a rounded tip or a cut edge
NAMED = 4  # parts that say nothing, by name


def _stands_on_its_body(node, things) -> None:
    """What a part says is in the air is where its body is: a shape said along another axis than the body's would pass unseen."""
    if node.local_body is None:
        return
    box = np.array(bounds(node.local_body.shape)).reshape(2, 3)
    room = OFF_BODY * np.ptp(box, axis=0).max()
    for thing in things:
        low, high = thing.box()
        if (low < box[0] - room).any() or (high > box[1] + room).any():
            raise ModelError(f"{node.part.path}: in_air() gives an aero.{type(thing).__name__} from {_point(low)} to {_point(high)}mm, but the "
                             f"part's body is from {_point(box[0])} to {_point(box[1])}mm, in the part's own axes", code="bad-feature-args",
                             path=node.part.path, source=node.part._source)


def _point(at) -> str:
    return "(" + ", ".join(f"{v:.4g}" for v in at) + ")"


def in_air(node) -> tuple:
    """`([(path, Vane or RoundBody, place), ...], [paths of the bodies that say nothing])` below `node`."""
    found, silent = [], []
    top = len(node.part.path) + 1

    def look(n, told: bool):
        say = optional(n.part, "in_air")
        things = say() if callable(say) else None
        path = n.part.path[top:] or n.part.path
        if things is not None:
            if not isinstance(things, (list, tuple)) or not all(isinstance(t, (Vane, RoundBody, Wash)) for t in things):
                raise ModelError(f"{n.part.path}: in_air() gives a list of aero.Vane, aero.RoundBody and aero.Wash", code="bad-feature-args",
                                 path=n.part.path, source=n.part._source)
            _stands_on_its_body(n, things)
            trsf = n.placement

            def place(points, trsf=trsf):
                return points if trsf is None else np.array([moved_xyz(tuple(map(float, p)), trsf) for p in points])
            found.extend((path, t, place) for t in things if not isinstance(t, Wash))
            if any(isinstance(t, Wash) for t in things):
                silent.append(path)  # the air it drives is not in a steady wind's sums
        elif n.body is not None and not told:
            silent.append(path)
        for child in n.children.values():
            if child.part.kind != "tool":
                look(child, told or things is not None)
    look(node, False)
    return found, silent


def _facing_the_wind(node, things, nose) -> None:
    """A wing the wind meets from behind or from its side is outside what the sums hold for, and is mostly a part placed the wrong way."""
    for path, thing, place in things:
        if isinstance(thing, Vane):
            chord = (np.asarray(place(np.array(thing.trails, float))) - np.asarray(place(np.array(thing.leads, float)))).sum(axis=0)
            off = math.degrees(math.acos(np.clip(-(chord @ nose) / np.linalg.norm(chord), -1, 1)))
            if off > SKEWED:
                raise ModelError(f"aero.flies_straight: the wind meets {path} {off:.0f}deg off the way from its leading edge to its trailing edge, "
                                 f"over {SKEWED:g}: turn the part, or say with nose= which way this flies", code="aero-turned", path=node.part.path)


def _ends(push, at, vane) -> tuple:
    """`(least, most)`: how far behind the centre of mass the sideways pushes `push`, each acting `at`, act together, those of a `vane` anywhere
    in `VANE_RATIO`: the worst is always the ones ahead of some point at one end of it and the ones behind at the other."""
    low, high = VANE_RATIO
    found = []
    for cut in (-math.inf, *at):
        for ahead, behind in ((high, low), (low, high)):
            share = np.where(vane, np.where(at <= cut, ahead, behind), 1.0)
            found.append(float((share * push * at).sum() / (share * push).sum()))
    return min(found), max(found)


def _turning(things, centre, nose, aside, wind_speed: float, angle: float, air) -> tuple:
    """`(least, likely, most, each thing's push N)`: how far behind the centre of mass the air's push acts (m), on the worst
    side: the first is `aside`."""
    up = np.cross(nose, aside)
    worst, vanes = None, np.array([isinstance(t, Vane) for _, t, _ in things])
    for k in range(SIDES):
        side = math.cos(math.pi * k / SIDES) * aside + math.sin(math.pi * k / SIDES) * up
        wind = wind_speed * (-math.cos(angle) * nose + math.sin(angle) * side)
        axis = np.cross(-nose, side)
        rows, likely, pushes = [], [], np.zeros(len(things))
        for case in pushed([(t, place) for _, t, place in things], wind, air):
            both = [own + lent for own, lent in case]
            push = np.array([p.force @ side for p in both])
            turns = np.array([(p.moment - np.cross(centre, p.force)) @ axis for p in both])
            pushes += np.array([np.linalg.norm(own.force) for own, _ in case]) / 2
            if not push.sum() > 0:
                raise ModelError("aero.flies_straight: the air does not push it aside, so there is nothing to turn it", code="aero-nothing")
            felt = np.abs(push) > 1e-6 * np.abs(push).max()
            rows += _ends(push[felt], turns[felt] / push[felt], vanes[felt])
            likely.append(turns.sum() / push.sum())
        got = min(rows), float(np.mean(likely)), max(rows), pushes
        worst = got if worst is None or got[0] < worst[0] else worst
    return worst


def measure_straight(node, decl, call):
    things, silent = in_air(node)

    def result(status, said, measured=None, expected=None, code=None, inputs=()):
        return check_result(node, decl, status, said, measured, expected, code=code, inputs=inputs)
    if not things:
        return result(FAIL, "no part below says what of it is in the air: give one a method in_air() that returns a list of aero.RoundBody and "
                            "aero.Vane, or use the wing kit's parts", code="aero-nothing")
    around, chords = surroundings(), [np.linalg.norm(np.subtract(t.trails, t.leads), axis=1).mean() / 1000 for _, t, _ in things if isinstance(t, Vane)]
    air = around.air_past(min(chords, default=1.0))
    if decl.speed > FASTEST * air.sound:
        return result(FAIL, f"{decl.speed:.0f}m/s is {decl.speed / air.sound:.2f} of the speed of sound, over {FASTEST:g}, where these sums no "
                            f"longer hold", round(decl.speed / air.sound, 3), FASTEST, "aero-too-fast")
    slowest = min(chords, default=math.inf) * decl.speed * air.density / air.viscosity
    if slowest < LEAST_REYNOLDS:
        return result(FAIL, f"not shown: at {decl.speed:g}m/s the air is too thin, or its smallest wing too small, for these sums: a Reynolds "
                            f"number of {slowest:.0f}, under {LEAST_REYNOLDS}", round(slowest), LEAST_REYNOLDS, "aero-thin-air")
    grams, centre = mass_and_centre([node], call.profile)
    if centre is None:
        raise ModelError("aero.flies_straight: the assembly has no mass", code="bad-check-args", source=decl.source)
    aside = np.cross(decl.nose, np.eye(3)[np.argmin(np.abs(decl.nose))])  # by its own axes, so it reads the same however it stands
    nose, aside = (np.array(placed_direction(node, tuple(map(float, v / np.linalg.norm(v))))) for v in (np.array(decl.nose), aside))
    _facing_the_wind(node, things, nose)
    least, likely, most, pushes = (1000 * np.asarray(v) if k < 3 else v for k, v in enumerate(
        _turning(things, np.array(centre) / 1000, nose, aside, decl.speed, math.radians(decl.angle), air)))
    hardest = int(np.argmax([p if isinstance(t, Vane) else 0 for p, (_, t, _) in zip(pushes, things)]))
    said = (f"at {decl.speed:g}m/s and {decl.angle:g}deg off its way the air's push acts {likely:.0f}mm ({least:.0f} to {most:.0f}) behind the "
            f"centre of mass")
    if isinstance(things[hardest][1], Vane):
        said += f"; it pushes hardest on {things[hardest][0]}, {pushes[hardest]:.2g}N"
    if silent:
        said += (f". Not in these sums, for they say nothing of the air: {', '.join(silent[:NAMED])}"
                 + (f" and {len(silent) - NAMED} more" if len(silent) > NAMED else ""))
    inputs = (Input("air", f"{air.density:.3f}kg/m³", "derived", around.said() or "the standard atmosphere"),
              Input("mass", f"{grams:.4g}g", "derived", "the parts' bodies and materials"),
              Input("a vane's push measured over reckoned", "{:g} to {:g}".format(*VANE_RATIO), "derived",
                    "a rocket with three sets of fins and nine wings on bodies, measured by NASA and NACA"))
    held = round(float(least), 1) * mm, round(decl.margin, 1) * mm
    if least < decl.margin:
        return result(FAIL, f"{said}. It must be sure of {decl.margin:g}mm: larger wings at the back, or more weight at the nose", *held,
                      "aero-turns-away", inputs)
    return result(PASS, said, *held, None, inputs)


__all__ = ["VANE_RATIO", "in_air", "measure_straight"]
