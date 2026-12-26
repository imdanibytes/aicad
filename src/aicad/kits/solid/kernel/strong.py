"""`solid.strong_ok` measured: the parts and their screws read from the build, the design's situations as loads, the
stresses solved, and each part's highest held to its limit."""
import math
from dataclasses import dataclass, replace

from aicad.analysis.cases import sims_of
from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.kernel.measure.base import check_result
from aicad.kits.solid.solid_fatigue import screw_amplitude
from aicad.analysis.kernel.mesher import MeshRefused
from aicad.kits.solid.kernel.running import built_of, cases_of, read_joint, under
from aicad.kits.solid.kernel.study import SWING, matters, study
from aicad.analysis.elements import NotSolved
from aicad.strength.fatigue import metal, surface_factor


def _stress_area(d: float, pitch: float) -> float:
    """A screw's stress area (mm², ISO 898-1): the circle midway between its pitch and root diameters."""
    return math.pi / 4 * (d - 0.9382 * pitch) ** 2


def read(node, decl, profile) -> dict:
    """What `study` is asked: the bodies, the screws, the cases."""
    asked = read_joint(node, decl, profile, "solid.strong_ok", None if decl.endurance is None else decl.endurance.value)
    bodies = asked.bodies
    if decl.surface is not None:
        screws = {s.screw for s in asked.bolted}
        bodies = [b if i in screws else _finished(b, decl.surface) for i, b in enumerate(bodies)]
    return {"bodies": bodies, "bolted": asked.bolted, "held": asked.held, "stops": asked.stops(), "pulls": asked.pulls,
            "as_one": asked.as_one, "running": cases_of(asked.reader, sims_of(node.part))}


def _finished(body, surface: str):
    """`body` with what its metal bears reversed without end, finished as `surface`."""
    figures = metal(body.material)
    if figures is None:
        raise ModelError(f"{body.name}: its material {body.material} has no endurance_strength, endurance_cycles and "
                         f"ultimate_strength to read its fatigue by; give them in project.toml, under "
                         f"[materials.{body.material}]", code="unknown-material")
    return replace(body, endurance=figures.endurance * surface_factor(surface, figures.ultimate))


def solved(node, decl, profile) -> tuple:
    ask = read(node, decl, profile)
    return ask, study(ask["bodies"], ask["bolted"], ask["pulls"], ask["running"].cases, mu=decl.friction, as_one=ask["as_one"],
                      held=ask["held"], stops=ask["stops"], margin=decl.margin)


def measure_strong(node, decl, call):
    try:
        ask, out = solved(node, decl, call.profile)
    except (MeshRefused, NotSolved) as err:
        return check_result(node, decl, FAIL, f"not solved: {err}", code="not-solved")
    return verdict(node, decl, ask, out)


def _short(node, text: str) -> str:
    return text.replace(node.part.path + ".", "")


@dataclass(frozen=True)
class _Held:
    """One stress held to its limit: `has` times under it, in state `name`, at `peak`, in `words`."""

    has: float
    name: str
    peak: object
    words: str


def _held_to(ask, out) -> list:
    """Every body's highest stress in every state, and its swing through every sim, against what it may be. A screw's
    is its pull over its stress area: its thread and the root of its head are not drawn."""
    screws = {s.screw: (k, s, _stress_area(s.d, s.pitch)) for k, s in enumerate(ask["bolted"])}
    got = []
    for name, peaks in out.peaks.items():
        swing = name.startswith(SWING)
        for p in peaks:
            body = out.bodies[p.body]
            on = f"{body.name}'s {p.face.removeprefix(body.name + '.')}" if p.face else body.name
            if swing:
                if body.endurance is None:
                    continue
                has = 1 / max(p.reading.value, 1e-9)
                words = (f"{on} uses {p.reading.value:.0%} of the swing it bears endlessly {name} (Goodman, "
                         f"{body.endurance:g}MPa reversed)")
            else:
                stress = p.reading.value
                if p.body in screws:
                    k, _, size = screws[p.body]
                    stress, on = out.clamps[name][k] / size, body.name
                has = body.limit / max(stress, 1e-9)
                words = (f"{on} reaches {stress:.0f}MPa in \"{name}\", {has:.2f} times under its yield of "
                         f"{body.limit:g}MPa ({body.material})")
            got.append(_Held(has, name, p, words))
    sims = {}
    for case in ask["running"].cases:
        sims.setdefault(case.sim, []).append(case.name)
    for sim, names in sims.items():
        for i, (k, s, size) in screws.items():
            pulls = [out.clamps[n][k] for n in names]
            swing, bears = (max(pulls) - min(pulls)) / 2 / size, screw_amplitude(s.d)
            if swing > 0:
                got.append(_Held(bears / swing, f"{SWING}{sim}", out.peaks[names[0]][i],
                                 f"{out.bodies[i].name}'s pull swings by {swing:.0f}MPa either way {SWING}{sim}, "
                                 f"{bears / swing:.2f} times under the {bears:.0f}MPa it bears endlessly (VDI 2230)"))
    return got


def verdict(node, decl, ask, out):
    screws = {s.screw for s in ask["bolted"]}
    held = _held_to(ask, out)
    worst = min(held, key=lambda h: h.has)
    unsettled = [h for h in held if not h.peak.reading.resolved and h.peak.body not in screws
                 and matters(out.bodies[h.peak.body], h.name, h.peak.reading.value, decl.margin)]
    corners = [(name, p) for name, at in out.corners.items() for p in at
               if "sharp inside corner" in p.reading.why and p.body not in screws
               and matters(out.bodies[p.body], name, p.reading.value, decl.margin)]
    inputs = [Input(f"loads: {k}", "; ".join(v) or "none", "derived", "this assembly's sims() and the build") for k, v
              in ask["running"].said.items()]
    sims = [case.sim for case in ask["running"].cases]
    if len(set(sims)) < len(sims) and decl.endurance is None and decl.surface is None:
        inputs.append(Input("fatigue", "not read for the parts, only for their screws: say surface= or endurance=",
                            "assumed", "nothing says how the parts are finished"))
    inputs += [Input("assumed", a, "assumed", "aicad") for a in sorted({a for b in out.bodies for a in b.assumed})]
    inputs += [Input(f"screws' pull: {k}", ", ".join(f"{f / 1000:.1f}kN" for f in forces), "derived", "the solve")
               for k, forces in out.clamps.items() if forces]
    how = {"inputs": tuple(inputs), "location": _world(node, decl, worst.peak.reading.at)}

    def fails(words: str, code: str):
        return check_result(node, decl, FAIL, _short(node, words), round(worst.has, 3), decl.margin, code=code, **how)

    if worst.has < decl.margin:
        return fails(f"{worst.words}: the margin asked for is {decl.margin:g}", "over-stressed")
    if corners:
        name, c = max(corners, key=lambda c: c[1].reading.value)
        return fails(f"{worst.words}; but {c.reading.why} reads {c.reading.value:.0f}MPa in \"{name}\" and more on any "
                     f"finer mesh: a sharp corner has no highest stress. Draw its fillet", "stress-unresolved")
    if unsettled:
        least = min(unsettled, key=lambda h: h.has)
        return fails(f"{least.words}: {least.peak.reading.why}: not settled", "stress-unresolved")
    return check_result(node, decl, PASS, _short(node, worst.words), round(worst.has, 3), decl.margin, **how)


def _world(node, decl, at) -> tuple:
    lk = decl.moves_with
    held = decl.parts[0].owner if lk is None else next(k for k in lk.links if under(built_of(node, k), decl.parts[0]))
    return built_of(node, held).to_world(at)


__all__ = ["measure_strong", "read", "solved", "verdict"]
