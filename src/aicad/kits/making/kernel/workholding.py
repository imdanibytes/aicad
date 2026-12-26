"""What holds the part in a setup, on the material as it stands then: where its clamps stand (height maps the tools must
clear) and where they press (contacts)."""
import math

import numpy as np

from aicad.kits.making.clamping import PressPoint
from aicad.kits.making.route import ScrewedDown, SawnBlock, Vise

WAYS = 8  # a contact patch is read at its furthest points in this many directions
FLAT = 0.999  # a face this near square to the spindle is
LEAN = math.sin(math.radians(5))  # a jaw closes on a face up to this far off upright: a casting's draft, under any friction


def _corners(points, u, v) -> np.ndarray:
    """The patch's furthest points in `WAYS` directions of its plane."""
    turns = [2 * math.pi * k / WAYS + 0.1 for k in range(WAYS)]
    return points[sorted({int(np.argmax(points @ (math.cos(t) * u + math.sin(t) * v))) for t in turns})]


def _stand(grid, centre, along, half, top, onto) -> None:
    """An upright block on the map: `half` its half sizes along `along` and square to it, its top at `top`."""
    x = grid.x0 + np.arange(grid.nx) * grid.h - centre[0]
    y = grid.y0 + np.arange(grid.ny) * grid.h - centre[1]
    a = np.abs(x[None, :] * along[0] + y[:, None] * along[1])
    b = np.abs(-x[None, :] * along[1] + y[:, None] * along[0])
    inside = (a <= half[0] + grid.h / 2) & (b <= half[1] + grid.h / 2)
    onto[inside] = np.maximum(onto[inside], top)


def _place(run, k: int, i: int, n, at) -> tuple:
    """`(where face i's surface is now along n, whether it is still the blank's)`: a casting's marked face not cut yet
    stands proud by its allowance, a block's by its stock."""
    p = float(n @ at)
    if i not in run.needed:
        return p, True
    if run.made_before(i, k):
        return p, False
    blank = run.route.blank
    if not isinstance(blank, SawnBlock):
        return p + run.stock.proud.get(i, 0.0), True
    ends = np.array([[run.box[a][0], run.box[b][1], run.box[c][2]] for a in (0, 1) for b in (0, 1) for c in (0, 1)])
    return float((ends @ n).max()), True


def hold_of(run, k: int, stage) -> None:
    """Fill in `stage`'s clamps: `fixed`, `contacts`, `clamps`, `wrong` and `rough`."""
    hold, turn, h = stage.setup.hold, stage.turn, run.h
    up = turn[2]
    cubes = run.blocks.middles() @ turn.T
    # what it stands on
    floor = None
    for ref in hold.rest:
        i, n, at = run.plane(ref)
        if n @ up > -FLAT:
            stage.wrong.append(f"it stands on {run.piece.said(ref)}, which doesn't look down in this setup")
            continue
        place, rough = _place(run, k, i, n, at)
        if rough:
            stage.rough.append((run.piece.said(ref), n))
        floor = -place if floor is None else min(floor, -place)
    lowest = float(cubes[:, 2].min()) if len(cubes) else 0.0
    if floor is None:
        floor = lowest
    elif lowest < floor - 2 * h:
        stage.wrong.append(f"the part reaches {floor - lowest:.1f}mm below the face it is said to stand on")
        floor = lowest
    patch = cubes[cubes[:, 2] <= floor + 1.5 * h]
    if isinstance(hold, ScrewedDown):
        patch = patch[_near(patch, hold, turn, hold.seat / 2)]
        if not len(patch):
            stage.wrong.append("there is nothing of the part over its seat")
    if len(patch):
        stage.patches.append((patch @ turn, False))
        for p in _corners(patch, np.eye(3)[0], np.eye(3)[1]):
            stage.contacts.append(PressPoint(tuple(np.array([p[0], p[1], floor]) @ turn), tuple(up), hold.friction))
    if isinstance(hold, Vise):
        _vise(run, k, stage, hold, cubes, floor)
    elif isinstance(hold, ScrewedDown):
        _bolted(run, stage, hold, cubes, floor)
    else:
        _straps(run, stage, hold, cubes, floor)


def _across(n, up) -> np.ndarray:
    """`n` as it lies square to the spindle."""
    flat = n - (n @ up) * up
    return flat / max(np.linalg.norm(flat), 1e-9)


def _vise(run, k, stage, hold, cubes, floor) -> None:
    turn, grid, h = stage.turn, stage.grid, run.h
    np.maximum(stage.fixed, floor - (hold.height - hold.grip), out=stage.fixed)
    normals = []
    for ref, name in ((hold.fixed, None), (hold.moving, "jaw")):
        i, n, at = run.plane(ref)
        normals.append(n)
        if abs(n @ turn[2]) > LEAN:
            stage.wrong.append(f"a jaw is set on {run.piece.said(ref)}, which doesn't stand upright in this setup")
            continue
        place, rough = _place(run, k, i, n, at)
        if rough and name is None:  # the fixed jaw places the part; the moving one follows it
            stage.rough.append((run.piece.said(ref), n))
        m = turn @ n  # in the setup's axes
        along = cubes @ m
        low = (cubes[:, 2] >= floor - h) & (cubes[:, 2] <= floor + hold.grip)
        near = low & (np.abs(along - place) <= 1.5 * h)
        if not near.any():
            stage.wrong.append(f"the jaw on {run.piece.said(ref)} has nothing to press on in the lowest {hold.grip:g}mm")
            continue
        across = np.cross(turn[2] @ turn.T, m)
        middle = float((cubes[near] @ across).max() + (cubes[near] @ across).min()) / 2
        in_jaw = low & (np.abs(cubes @ across - middle) <= hold.width / 2)
        proud = float(along[in_jaw].max() - place) if in_jaw.any() else 0.0
        if proud > 2 * h:
            stage.wrong.append(f"the jaw on {run.piece.said(ref)} meets something {proud:.1f}mm proud of it first")
        touch = cubes[near & in_jaw]
        stage.patches.append((touch @ turn, True))
        centre = place * m + middle * across + hold.thick / 2 * m
        _stand(grid, centre, m, (hold.thick / 2, hold.width / 2), floor + hold.grip, stage.fixed)
        for p in _corners(touch, across, np.array([0.0, 0.0, 1.0])):
            on = p + (place - p @ m) * m
            stage.contacts.append(PressPoint(tuple(on @ turn), tuple(-n), hold.friction, name))
    if len(normals) == 2 and _across(normals[0], turn[2]) @ _across(normals[1], turn[2]) > -math.sqrt(1 - LEAN ** 2):
        stage.wrong.append(f"the jaws' faces {run.piece.said(hold.fixed)} and {run.piece.said(hold.moving)} aren't parallel "
                           f"and opposite")
    stage.clamps["jaw"] = hold.force


def _straps(run, stage, hold, cubes, floor) -> None:
    turn, grid, h = stage.turn, stage.grid, run.h
    np.maximum(stage.fixed, floor - hold.raised, out=stage.fixed)
    for i, (at, away) in enumerate(zip(hold.at, hold.away)):
        p, way = turn @ np.asarray(at, float), turn @ np.asarray(away, float)
        flat = math.hypot(way[0], way[1])
        if flat < 0.5:
            stage.wrong.append(f"strap {i + 1} leads off up or down, not across the part")
            continue
        way = way / flat
        top, _ = _top(stage.start, grid, p)
        if top < p[2] - 2 * h or not np.isfinite(top):
            stage.wrong.append(f"strap {i + 1} presses on nothing at its point")
            continue
        if top > p[2] + 2 * h + _proud(run):
            stage.wrong.append(f"strap {i + 1}'s point is {top - p[2]:.1f}mm under the part's surface there")
            continue
        foot = 8.0  # mm: the strap's nose past the point it presses at
        centre = p[:2] + way[:2] * (hold.length / 2 - foot)
        _stand(grid, centre, way, (hold.length / 2, hold.width / 2), max(top, p[2]) + hold.thick, stage.fixed)
        stage.contacts.append(PressPoint(tuple(np.array([p[0], p[1], p[2]]) @ turn), tuple(-turn[2]), hold.friction,
                                      f"strap {i + 1}"))
        near = cubes[(np.abs(cubes[:, 2] - p[2]) <= 1.5 * h) & (np.hypot(*(cubes[:, :2] - p[:2]).T) <= foot)]
        stage.patches.append((near @ turn if len(near) else (p @ turn)[None], True))
        stage.clamps[f"strap {i + 1}"] = hold.force


def _near(points, hold, turn, r: float) -> np.ndarray:
    """Which of `points` are within `r` of a screw's axis."""
    on = np.zeros(len(points), bool)
    for at in hold.at:
        on |= np.hypot(*(points[:, :2] - (turn @ np.asarray(at, float))[:2]).T) <= r
    return on


def _bolted(run, stage, hold, cubes, floor) -> None:
    turn, grid, h = stage.turn, stage.grid, run.h
    np.maximum(stage.fixed, floor - hold.raised, out=stage.fixed)
    x, y = (o + np.arange(n) * h for o, n in ((grid.x0, grid.nx), (grid.y0, grid.ny)))
    for i, at in enumerate(hold.at):
        p, name = turn @ np.asarray(at, float), f"screw {i + 1}"
        off = np.hypot(x[None, :] - p[0], y[:, None] - p[1])
        under = off <= hold.washer / 2 + h / 2
        if not (stage.start[off <= h] < floor).all():
            stage.wrong.append(f"{name} has no hole through the part at its point yet")
        top = float(stage.start[under].max(initial=-math.inf))
        near = cubes[(np.abs(cubes[:, 2] - p[2]) <= 1.5 * h) & (np.hypot(*(cubes[:, :2] - p[:2]).T) <= hold.washer / 2)]
        if not len(near):
            stage.wrong.append(f"{name}'s washer presses on nothing at its point")
            continue
        if top > p[2] + 2 * h:
            stage.wrong.append(f"{name}'s washer meets something {top - p[2]:.1f}mm proud of its point first")
            continue
        stage.fixed[under] = np.maximum(stage.fixed[under], p[2] + hold.head)
        if hold.raised:
            seat = off <= min(hold.seat / 2, 1e6) + h / 2
            stage.fixed[seat] = np.maximum(stage.fixed[seat], floor)
        for c in _corners(near, np.eye(3)[0], np.eye(3)[1]):
            stage.contacts.append(PressPoint(tuple(np.array([c[0], c[1], p[2]]) @ turn), tuple(-turn[2]), hold.friction, name))
        stage.patches.append((near @ turn, True))
        stage.clamps[name] = hold.force


def _proud(run) -> float:
    blank = run.route.blank
    return max(max(e) for e in blank.extra) if isinstance(blank, SawnBlock) else max(run.stock.proud.values(), default=0.0)


def _top(field_, grid, p) -> tuple:
    i, j, ok = grid.cells(p[:2])
    return (float(field_[int(j), int(i)]) if ok else -math.inf), ok
