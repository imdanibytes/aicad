"""`solid.strong_ok` measured: the parts and their screws read from the build, the design's situations as loads, the
stresses solved, and each part's highest held to its limit."""
import math
from dataclasses import dataclass, replace

from aicad.analysis.cases import sims_of
from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.kernel.measure.base import _result
from aicad.kits.solid.solid_fatigue import screw_amplitude
from aicad.kits.solid.kernel.joint import read_bodies
from aicad.kits.solid.kernel.mesher import MeshRefused
from aicad.kits.solid.kernel.running import LoadReader, built_of, cases_of, under
from aicad.kits.solid.kernel.study import SWING, matters, study
from aicad.kits.solid.elements import NotSolved
from aicad.structure.fatigue import metal, surface_factor


def _stress_area(d: float, pitch: float) -> float:
    """A screw's stress area (mm², ISO 898-1): the circle midway between its pitch and root diameters."""
    return math.pi / 4 * (d - 0.9382 * pitch) ** 2


def read(node, decl, profile) -> dict:
    """What `study` is asked: the bodies, the screws, the cases."""
    parts = list(decl.parts)
    holders = {id(p.owner): p.owner for p in parts}
    if len(holders) != 1:
        raise ModelError("solid.strong_ok's parts are children of one assembly", code="bad-check-args")
    [holder] = holders.values()
    lk = decl.moves_with
    link = None if lk is None else next((k for k in lk.links if all(under(built_of(node, k), p) for p in parts)), None)
    if lk is not None and link is None:
        raise ModelError(f"solid.strong_ok's parts are not all in one link of {lk.name}", code="bad-check-args")
    frame = built_of(node, holder if link is None else link)
    bodies, bolted = read_bodies(built_of(node, holder if len(parts) > 1 else parts[0]), parts, profile, frame,
                                 None if decl.endurance is None else decl.endurance.value)
    if decl.surface is not None:
        screws = {s.screw for s in bolted}
        bodies = [b if i in screws else _finished(b, decl.surface) for i, b in enumerate(bodies)]
    order = [next(p for p in parts if p.path == b.name) for b in bodies]
    if bolted and decl.preload is None:
        raise ModelError(f"solid.strong_ok: {len(bolted)} screws join these parts: say what each is tightened to pull "
                         f"(preload=20000 * N)", code="bad-check-args")
    reader = LoadReader(node, frame, order, profile, lk, link)
    held = tuple((i, f) for p in decl.held for i, faces in [_held(reader, p)] for f in faces)
    running = cases_of(reader, sims_of(node.part))
    return {"bodies": bodies, "bolted": bolted, "held": held, "running": running,
            "pulls": [decl.preload.value for _ in bolted]}


def _finished(body, surface: str):
    """`body` with what its metal bears reversed without end, finished as `surface`."""
    figures = metal(body.material)
    if figures is None:
        raise ModelError(f"{body.name}: its material {body.material} has no endurance_strength, endurance_cycles and "
                         f"ultimate_strength to read its fatigue by; give them in project.toml, under "
                         f"[materials.{body.material}]", code="unknown-material")
    return replace(body, endurance=figures.endurance * surface_factor(surface, figures.ultimate))


def _held(reader, port):
    on = reader._numbers(port)
    if on is None:
        raise ModelError(f"solid.strong_ok(held=): {port} is not on one of its parts", code="bad-check-args")
    return on


def solved(node, decl, profile) -> tuple:
    ask = read(node, decl, profile)
    return ask, study(ask["bodies"], ask["bolted"], ask["pulls"], ask["running"].cases, mu=decl.friction,
                      held=ask["held"], margin=decl.margin)


def measure_strong(node, decl, call):
    try:
        ask, out = solved(node, decl, call.profile)
    except (MeshRefused, NotSolved) as err:
        return _result(node, decl, FAIL, f"not solved: {err}", code="not-solved")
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
        return _result(node, decl, FAIL, _short(node, words), round(worst.has, 3), decl.margin, code=code, **how)

    if worst.has < decl.margin:
        return fails(f"{worst.words}: the margin asked for is {decl.margin:g}", "over-stressed")
    if corners:
        name, c = max(corners, key=lambda c: c[1].reading.value)
        return fails(f"{worst.words}; but {c.reading.why} reads {c.reading.value:.0f}MPa in \"{name}\" and more on any "
                     f"finer mesh: a sharp corner has no highest stress. Draw its fillet", "stress-unresolved")
    if unsettled:
        least = min(unsettled, key=lambda h: h.has)
        return fails(f"{least.words}: {least.peak.reading.why}: not settled", "stress-unresolved")
    return _result(node, decl, PASS, _short(node, worst.words), round(worst.has, 3), decl.margin, **how)


def _world(node, decl, at) -> tuple:
    lk = decl.moves_with
    held = decl.parts[0].owner if lk is None else next(k for k in lk.links if under(built_of(node, k), decl.parts[0]))
    return built_of(node, held).to_world(at)


__all__ = ["measure_strong", "read", "solved", "verdict"]
