"""`feet_ok` measured (R1 spec §2): the machine's weight (its bodies' masses, `kernel.mass`) at its centre of mass,
shared over its feet (`aicad.parts.Foot` units below it, `kernel.access._feet`) as equal-stiffness springs under a
rigid machine: R_i = W (1/n + d_i · A⁻¹ e), d_i a foot's offset from the feet's centroid, A = Σ d_i d_iᵀ, e the
centre of mass's offset. Feet in a line, or a share below zero (the machine lifts off a foot), fail."""
from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.core.units import Quantity
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import bounds
from aicad.kernel.mass import mass_and_centre
from aicad.parts import drive_data as dd

G = dd.G.value / 1000  # m/s², N per kg


def _kg(newtons: float) -> str:
    return f"{newtons / G:.3g}kg"


def _c(v: float) -> str:
    return f"{v:.1f}" if abs(v) >= 0.05 else "0.0"


def _span(spec) -> str:
    """`"6.35kg to 13.6kg"`: a rated foot's window, without its source."""
    lo = f"{spec.load_min.value / 1000:.3g}kg to " if spec.load_min is not None else "up to "
    return f"{lo}{spec.load_max.value / 1000:.3g}kg"


def _rated() -> str:
    """The rated feet a refusal names, their windows read from the data."""
    a, b, n = dd.SORBOTHANE_FEET["SORBOTHANE_150_70"], dd.SORBOTHANE_FEET["SORBOTHANE_200_70"], dd.NEWPORT_M_SA2_FT_70
    return (f'rated feet: a Sorbothane hemisphere (Foot("{a.name}"), {_span(a)} per foot; Foot("{b.name}"), '
            f'{_span(b)}) or a Newport mount (Foot("{n.name}"), {_span(n)}, {n.screw.name} stud)')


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
    from aicad.kernel.access import _feet
    from aicad.kernel.measure import _result
    from aicad.kernel.units import rel

    path = node.part.path
    if decl.machine is not node.part:
        raise ModelError(f"feet_ok({short_name(decl.machine)}) checks the machine it is yielded in: yield "
                         f"feet_ok(self) in that machine's checks()", path=path, code="bad-check-args")
    feet = sorted(_feet(node), key=lambda u: rel(node, u.part))
    if not feet:
        raise ModelError(f"{path} stands on no aicad.parts.Foot: add {_rated()}", path=path, code="bad-check-args")
    specs = {}  # by name, in the feet's order: each spec once
    for f in feet:
        specs.setdefault(f.part.spec.name, f.part.spec)
    unrated = [s for s in specs.values() if s.load_max is None]
    if unrated:
        raise ModelError(f"{'; '.join(f'{s.name} has {s.window()}' for s in unrated)}, so "
                         f"{'its' if len(unrated) == 1 else 'their'} load cannot be checked: {_rated()}", path=path,
                         code="bad-check-args")
    grams, centre = mass_and_centre([node], profile)
    weight = grams / 1000 * G
    names, points = [], []
    for f in feet:
        x0, y0, _, x1, y1, _ = bounds(f.shape)
        names.append(rel(node, f.part))
        points.append(((x0 + x1) / 2, (y0 + y1) / 2))
    where = f"its centre of mass at ({_c(centre[0])}, {_c(centre[1])})mm"
    inputs = [Input("mass", Quantity(grams, "mass"), "measured", "its bodies' volumes times their densities"),
              Input("feet", str(len(feet)), "measured", ", ".join(names))]
    for s in specs.values():  # each foot's window, with its maker's page
        src = getattr(s.load_max, "source", None)
        inputs.append(Input(f"{s.name} window", s.window(), "typical" if getattr(src, "kind", "") == "typical" else
                            "datasheet", getattr(src, "url", None) or s.source or "your own (no source given)"))
    fractions = shares(points, centre)
    if fractions is None:
        return _result(node, decl, FAIL, f"{path}'s {len(feet)} feet stand in a line, so the machine "
                       f"tips: at least three feet not in a line, round {where}", inputs=inputs)
    loads = [weight * s for s in fractions]
    lifted = [n for n, r in zip(names, loads) if r < 0]
    if lifted:
        return _result(node, decl, FAIL, f"{where} lies outside its feet: {', '.join(lifted)} lift off "
                       f"(the machine tips): move the feet out round the centre of mass, or add one under it",
                       inputs=inputs)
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
        return _result(node, decl, FAIL, f"{shared}; {listed(over, 'over')}: a foot rated higher, or more feet",
                       Quantity(hi / G * 1000, "mass"), inputs=inputs)
    if under:
        return _result(node, decl, PASS, f"{shared}; {listed(under, 'under')}: it barely deflects, so it isolates "
                       f"poorly (Sorbothane: 20 to 30% deflection under load): a smaller or softer foot, or fewer "
                       f"feet", Quantity(lo / G * 1000, "mass"), warns="foot-load", inputs=inputs)
    return _result(node, decl, PASS, f"{shared}, within " + ", ".join(f"{n}'s {s.window()}" for n, s in specs.items()),
                   Quantity(hi / G * 1000, "mass"), inputs=inputs)
