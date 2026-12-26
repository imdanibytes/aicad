"""`feet_ok` measured (R1 spec §2): the machine's weight (its bodies' masses, `kernel.mass`) at its centre of mass,
shared over its feet (`aicad.parts.Foot` units below it, `kernel.access.feet_below`) as equal-stiffness springs under a
rigid machine: R_i = W (1/n + d_i · A⁻¹ e), d_i a foot's offset from the feet's centroid, A = Σ d_i d_iᵀ, e the
centre of mass's offset; the feet on the plane it stands on alone (the lowest foot's bottom, `STAND_TOL`). Feet in a
line, or a share below zero (the machine lifts off a foot: it tips, or rocks on the others), fail."""
import re

from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.core.surroundings import STANDARD_GRAVITY
from aicad.core.units import Quantity
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import bounds
from aicad.kernel.mass import mass_and_centre
from aicad.parts import foot_data as dd
from aicad.profile import gravity_here
from aicad.traits import has

G = STANDARD_GRAVITY  # N per kg: a foot's rating is the weight of so much on Earth


def _kg(newtons: float) -> str:
    return f"{newtons / G:.3g}kg"


def _c(v: float) -> str:
    return f"{v:.1f}" if abs(v) >= 0.05 else "0.0"


STAND_TOL = 0.1  # mm: a foot whose bottom is this close to the lowest foot's stands on the plane the machine does


def _in_order(path: str) -> list:
    """A path's sort key, its numbers read as numbers: feet[2] before feet[10]."""
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", path)]


def _inside(points, centre) -> bool:
    """Whether `centre` (x, y) lies inside the convex hull of `points` [(x, y)] (three or more, not in a line)."""
    pts = sorted(set(points))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    hull = []
    for seq in (pts, pts[::-1]):  # Andrew's monotone chain: the lower, then the upper half, counter-clockwise
        half = []
        for p in seq:
            while len(half) >= 2 and cross(half[-2], half[-1], p) <= 0:
                half.pop()
            half.append(p)
        hull += half[:-1]
    return all(cross(hull[i], hull[(i + 1) % len(hull)], centre) >= -1e-9 for i in range(len(hull)))


def _rated() -> str:
    """The rated feet a refusal names, their windows read from the data."""
    a, b, n = dd.SORBOTHANE_FEET["SORBOTHANE_150_70"], dd.SORBOTHANE_FEET["SORBOTHANE_200_70"], dd.NEWPORT_M_SA2_FT_70
    return (f'rated feet: a Sorbothane hemisphere (Foot("{a.name}"), {a.span()} per foot; Foot("{b.name}"), '
            f'{b.span()}) or a Newport mount (Foot("{n.name}"), {n.span()}, {n.screw.name} stud)')


def shares(points, centre) -> list[float] | None:
    """Each foot's fraction of the weight at `centre` (x, y) over feet at `points` [(x, y)], equal stiffness under a
    rigid machine; None when the feet stand in a line (or are fewer than three)."""
    n = len(points)
    if n < 3:
        return None
    mx, my = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
    d = [(x - mx, y - my) for x, y in points]
    axx, axy, ayy = sum(u * u for u, _ in d), sum(u * v for u, v in d), sum(v * v for _, v in d)
    det = axx * ayy - axy * axy
    if det <= 1e-9 * max(axx, ayy) ** 2:
        return None
    ex, ey = centre[0] - mx, centre[1] - my
    ax, ay = (ayy * ex - axy * ey) / det, (axx * ey - axy * ex) / det
    return [1 / n + u * ax + v * ay for u, v in d]


def measure_feet(node: Built, decl, profile):
    from aicad.checks import short_name
    from aicad.kernel.access import feet_below
    from aicad.kernel.measure import check_result
    from aicad.kernel.units import rel, units

    path = node.part.path
    if decl.machine is not node.part:
        raise ModelError(f"feet_ok({short_name(decl.machine)}) checks the machine it is yielded in: yield "
                         f"feet_ok(self) in that machine's checks()", path=path, code="bad-check-args")
    every = sorted(feet_below(node), key=lambda u: _in_order(rel(node, u.part)))
    if not every:
        raise ModelError(f"{path} stands on no aicad.parts.Foot: add {_rated()}", path=path, code="bad-check-args")
    #: only the feet on the plane it stands on (the lowest foot's bottom, as reach's desk
    # reads it) carry it; a bumper on a lid or a side is no support
    z0 = min(bounds(f.shape)[2] for f in every)
    feet = [f for f in every if bounds(f.shape)[2] <= z0 + STAND_TOL]
    above = [rel(node, f.part) for f in every if f not in feet]
    # a part reaching below the feet's plane is what the machine stands on, not its feet
    low = [(bounds(u.shape)[2], name) for name, u in units(node).items()
           if not has(u.part, "foot") and u.solids() and bounds(u.shape)[2] < z0 - STAND_TOL]
    if low:
        z, name = min(low)
        return check_result(node, decl, FAIL, f"{name} reaches {z0 - z:.3g}mm below the feet's plane: the machine stands "
                       f"on it, not its feet: longer feet, or raise {name}")
    specs = {}  # by name, in the feet's order: each spec once
    for f in feet:
        specs.setdefault(f.part.spec.name, f.part.spec)
    unrated = [s for s in specs.values() if s.load_max is None]
    if unrated:
        raise ModelError(f"{'; '.join(f'{s.name} has {s.window()}' for s in unrated)}, so "
                         f"{'its' if len(unrated) == 1 else 'their'} load cannot be checked: {_rated()}", path=path,
                         code="bad-check-args")
    grams, centre = mass_and_centre([node], profile)
    weight = grams / 1000 * gravity_here()
    names, points = [], []
    for f in feet:
        x0, y0, _, x1, y1, _ = bounds(f.shape)
        names.append(rel(node, f.part))
        points.append(((x0 + x1) / 2, (y0 + y1) / 2))
    own = node.to_local(centre)  # B14: named in the machine's own axes (L1), not the world's
    where = f"its centre of mass at ({_c(own[0])}, {_c(own[1])})mm"
    inputs = [Input("mass", Quantity(grams, "mass"), "measured", "its bodies' volumes times their densities"),
              Input("feet", str(len(feet)), "measured", ", ".join(names))]
    for s in specs.values():  # each foot's window, with its maker's page (one of your own: declared)
        src = getattr(s.load_max, "source", None)
        kind = getattr(src, "kind", None)
        inputs.append(Input(f"{s.name} window", s.window(), "typical" if kind == "typical" else "declared"
                            if src is None else "datasheet",
                            getattr(src, "url", None) or s.source or "your own (no source given)"))
    left = (f"; {', '.join(above)} {'is' if len(above) == 1 else 'are'} above the plane it stands on: not a support"
            if above else "")
    fractions = shares(points, centre)
    if fractions is None:
        return check_result(node, decl, FAIL, f"{path}'s {len(feet)} feet stand in a line, so the machine "
                       f"tips: at least three feet not in a line, round {where}{left}", inputs=inputs)
    loads = [weight * s for s in fractions]
    lifted = [n for n, r in zip(names, loads) if r < 0]
    if lifted and not _inside(points, centre[:2]):
        return check_result(node, decl, FAIL, f"{where} lies outside its feet: {', '.join(lifted)} lift off "
                       f"(the machine tips): move the feet out round the centre of mass, or add one under it{left}",
                       inputs=inputs)
    if lifted:  #: inside the feet, it rocks on the others rather than tipping
        mx, my, _ = node.to_local(tuple(sum(p[i] for p in points) / len(points) for i in (0, 1)) + (z0,))
        return check_result(node, decl, FAIL, f"{where} lies inside its feet, but far off their middle: shared as "
                       f"equal-stiffness feet under a rigid machine, {', '.join(lifted)} would have to pull (a share "
                       f"below zero), so it lifts off and the machine rocks on the others, which then carry more than "
                       f"their shares: centre the feet round the centre of mass (their middle is at ({_c(mx)}, "
                       f"{_c(my)})mm), or add one under it{left}", inputs=inputs)
    over, under = {}, {}
    for n, f, r in zip(names, feet, loads):
        s = f.part.spec
        if r > s.load_max.value / 1000 * G:
            over.setdefault(s.name, []).append(f"{n} {_kg(r)}")
        elif s.load_min is not None and r < s.load_min.value / 1000 * G:
            under.setdefault(s.name, []).append(f"{n} {_kg(r)}")
    lo, hi = min(loads), max(loads)
    shared = (f"{_kg(weight)} on {len(feet)} feet, {where}: {_kg(lo)} to {_kg(hi)} per foot (equal-stiffness feet "
              f"under a rigid machine)")

    def listed(found, word):
        return "; ".join(f"{', '.join(fs)} {word} {name}'s {specs[name].window()}" for name, fs in found.items())

    if over:
        return check_result(node, decl, FAIL, f"{shared}; {listed(over, 'over')}: a foot rated higher, or more feet{left}",
                       Quantity(hi / G * 1000, "mass"), inputs=inputs)
    if under:
        return check_result(node, decl, PASS, f"{shared}; {listed(under, 'under')}: it barely deflects, so it isolates "
                       f"poorly (Sorbothane: 20 to 30% deflection under load): a smaller or softer foot, or fewer "
                       f"feet{left}", Quantity(lo / G * 1000, "mass"), warns="foot-load", inputs=inputs)
    within = ", ".join(f"{n}'s {s.window()}" for n, s in specs.items())
    return check_result(node, decl, PASS, f"{shared}, within {within}{left}", Quantity(hi / G * 1000, "mass"),
                   inputs=inputs)


def run_feet(node, decl, call):
    """`feet_ok`'s measurer (`aicad.checks.Measured`)."""
    return measure_feet(node, decl, call.profile)
