"""`solid.strong_ok` measured: the parts and their screws read from the build, the design's situations as loads, the
stresses solved, and each part's highest held to its limit."""
import math
from dataclasses import dataclass, replace

from aicad.analysis.cases import sims_of
from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.kernel.measure.base import check_result
from aicad.kits.solid.bears import Bears, borne, least_endurance
from aicad.kits.solid.solid_fatigue import screw_amplitude
from aicad.analysis.kernel.mesher import MeshRefused
from aicad.kits.solid.kernel.running import DRAWN_AT, built_of, cases_of, read_joint, under
from aicad.kits.solid.kernel.study import SWING, TIGHT, matters, study
from aicad.analysis.elements import NotSolved
from aicad.strength.fatigue import metal, surface_factor


def _stress_area(d: float, pitch: float) -> float:
    """A screw's stress area (mm², ISO 898-1): the circle midway between its pitch and root diameters."""
    return math.pi / 4 * (d - 0.9382 * pitch) ** 2


def read(node, decl, profile) -> dict:
    """What `study` is asked: the bodies, the screws, the cases, what each body bears in each and the swings between them."""
    asked = read_joint(node, decl, profile, "solid.strong_ok", None if decl.endurance is None else decl.endurance.value)
    bodies = asked.bodies
    if decl.surface is not None:
        screws = {s.screw for s in asked.bolted}
        bodies = [b if i in screws else _finished(b, decl.surface) for i, b in enumerate(bodies)]
    sims = sims_of(node.part)
    unknown = [n for n in (*decl.short, *(n for group in decl.between for n in group)) if n not in {s.name for s in sims}]
    if unknown:
        raise ModelError(f"solid.strong_ok: {node.part.path} has no sim called {unknown[0]!r}; its sims are "
                         f"{', '.join(repr(s.name) for s in sims) or 'none'}", code="bad-check-args", source=decl.source)
    running = cases_of(asked.reader, sims)
    swings = {}
    for name, group in [(s.name, (s.name,)) for s in sims] + [(" and ".join(g), g) for g in decl.between]:
        states = tuple(c.name for c in running.cases if c.sim in group)
        if len(states) > 1:
            swings[name] = states
    bears = {(i, TIGHT): borne(b, DRAWN_AT, "sustained", decl.margin, profile) for i, b in enumerate(bodies)}
    for c in running.cases:
        kind = "short" if c.sim in decl.short else "sustained"
        bears |= {(i, c.name): borne(b.at(data), DRAWN_AT + rise, kind, decl.margin, profile)
                  for i, (b, data, rise) in enumerate(zip(bodies, c.data, c.rises))}

    def borne_in(i: int, name: str) -> Bears:
        return Bears(1.0, decl.margin) if name.startswith(SWING) else bears[i, name]
    return {"bodies": bodies, "bolted": asked.bolted, "held": asked.held, "stops": asked.stops(), "pulls": asked.pulls,
            "as_one": asked.as_one, "running": running, "bears": borne_in, "swings": swings}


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
    return ask, study(ask["bodies"], ask["bolted"], ask["pulls"], ask["running"].cases, ask["bears"],
                      swings=ask["swings"], mu=decl.friction, as_one=ask["as_one"], held=ask["held"], stops=ask["stops"])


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
    """One stress held to its limit: `has` times under it where `needs` are asked for, `why`, in state `name`, at `peak`, in
    `words`."""

    has: float
    needs: float
    why: str
    name: str
    peak: object
    words: str


def _held_to(decl, ask, out) -> list:
    """Every body's highest stress in every state, and its swing through every sim, against what it may be. A screw's
    is its pull over its stress area: its thread and the root of its head are not drawn."""
    screws = {s.screw: (k, s, _stress_area(s.d, s.pitch)) for k, s in enumerate(ask["bolted"])}
    got, bears = [], ask["bears"]
    for name, peaks in out.peaks.items():
        swing = name.startswith(SWING)
        for p in peaks:
            body, most = out.bodies[p.body], bears(p.body, name)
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
                has = most.limit / max(stress, 1e-9)
                across = f" along its layers, or {stress * body.layers[1]:.3g}MPa across them," if body.layers else ""
                words = f"{on} reaches {stress:.0f}MPa{across} in \"{name}\", {f'{has:.2f} times under ' if most.limit else 'and '}{most.of}"
            got.append(_Held(has, most.needs, most.why, name, p, words))
    for sim, names in ask["swings"].items():
        for i, (k, s, size) in screws.items():
            pulls = [out.clamps[n][k] for n in names]
            swing, least = (max(pulls) - min(pulls)) / 2 / size, screw_amplitude(s.d)
            if swing > 0:
                got.append(_Held(least / swing, decl.margin, f"the margin asked for is {decl.margin:g}", f"{SWING}{sim}", out.peaks[names[0]][i],
                                 f"{out.bodies[i].name}'s pull swings by {swing:.0f}MPa either way {SWING}{sim}, "
                                 f"{least / swing:.2f} times under the {least:.0f}MPa it bears endlessly (VDI 2230)"))
    return got


def verdict(node, decl, ask, out):
    screws = {s.screw for s in ask["bolted"]}
    held = _held_to(decl, ask, out)
    worst = min(held, key=lambda h: h.has / h.needs)
    unsettled = [h for h in held if not h.peak.reading.resolved and h.peak.body not in screws
                 and matters(ask["bears"](h.peak.body, h.name), h.peak.reading.value)]
    corners = [(name, p) for name, at in out.corners.items() for p in at
               if "sharp inside corner" in p.reading.why and p.body not in screws
               and matters(ask["bears"](p.body, name), p.reading.value)]
    inputs = [Input(f"loads: {k}", "; ".join(v) or "none", "derived", "this assembly's sims() and the build") for k, v
              in ask["running"].said.items()]
    if ask["swings"] and decl.endurance is None and decl.surface is None:
        inputs.append(Input("fatigue", "not read for the parts, only for their screws: say surface= or endurance=",
                            "assumed", "nothing says how the parts are finished"))
    inputs += [Input("assumed", a, "assumed", "aicad") for a in sorted({a for b in out.bodies for a in b.assumed})]
    inputs += [Input(f"screws' pull: {k}", ", ".join(f"{f / 1000:.1f}kN" for f in forces), "derived", "the solve")
               for k, forces in out.clamps.items() if forces]
    how = {"inputs": tuple(inputs), "location": _world(node, decl, worst.peak.reading.at)}

    def fails(words: str, code: str):
        return check_result(node, decl, FAIL, _short(node, words), round(worst.has, 3), worst.needs, code=code, **how)

    if worst.has < worst.needs:
        return fails(f"{worst.words}: {worst.why}", "over-stressed")
    if corners:
        name, c = max(corners, key=lambda c: c[1].reading.value)
        return fails(f"{worst.words}; but {c.reading.why} reads {c.reading.value:.0f}MPa in \"{name}\" and more on any "
                     f"finer mesh: a sharp corner has no highest stress. Draw its fillet", "stress-unresolved")
    if unsettled:
        least = min(unsettled, key=lambda h: h.has / h.needs)
        return fails(f"{least.words}: {least.peak.reading.why}: not settled", "stress-unresolved")
    unread = [*_swings_unread(decl, ask, out), *_joints_unread(out)]
    words = "; ".join([worst.words, *(text if code == unread[0][0] else f"{text} (also {code})" for code, text in unread)])
    return check_result(node, decl, PASS, _short(node, words), round(worst.has, 3), worst.needs,
                        warns=unread[0][0] if unread else None, **how)


def _swings_unread(decl, ask, out) -> list:
    """`(code, words)` of the worst swing between two states that was not held to what a body bears of one, as nothing says how
    it is finished or that it goes between them, if one that never ends could break it."""
    screws = {s.screw: (k, s) for k, s in enumerate(ask["bolted"])}
    worst = 0.0, "", (), ""
    for two, peaks in out.between.items():
        read = any(set(two) <= set(names) for names in ask["swings"].values())
        for i, body in enumerate(out.bodies):
            if i in screws:
                k, s = screws[i]
                a, b = (out.clamps[name][k] for name in two)
                uses, how, said = abs(a - b) / 2 / _stress_area(s.d, s.pitch) / screw_amplitude(s.d), "", read
            else:
                uses, said = peaks[i].reading.value, read and body.endurance is not None
                how = "" if body.endurance else f", {least_endurance(body.material, body.limit)[1]}"
            if not said and uses * decl.margin > 1 and uses > worst[0]:
                worst = uses, body.name, two, how
    if not worst[1]:
        return []
    uses, name, two, how = worst
    sims = dict.fromkeys(c.sim for c in ask["running"].cases if c.name in two)
    say = [f"between=[({', '.join(map(repr, sims))})]"] * (len(sims) > 1) + ["surface= or endurance="] * bool(how)
    return [("fatigue-unread", f"fatigue is not read: going from \"{two[0]}\" to \"{two[1]}\" and back, {name} may use {uses:.0%} of "
                               f"the swing it bears endlessly{how}. If it does so again and again, say {' and '.join(say)}")]


def _joints_unread(out) -> list:
    """`(code, words)` of each two parts taken to hold each other: with the most they carry, which nothing here judges."""
    most = {}
    for joins in out.joins.values():
        for name, force, moment, area in joins:
            was = most.get(name, (0.0, 0.0, area))
            most[name] = max(was[0], force), max(was[1], moment), area
    if not most:
        return []
    said = ", ".join(f"{name} ({f:.0f}N and {m / 1000:.3g}N·m over {a:.0f}mm²)" for name, (f, m, a) in most.items())
    return [("joint-unread", f"what holds these together is not judged, nor metal a weld has softened: {said}")]


def _world(node, decl, at) -> tuple:
    lk = decl.moves_with
    held = decl.parts[0].owner if lk is None else next(k for k in lk.links if under(built_of(node, k), decl.parts[0]))
    return built_of(node, held).to_world(at)


__all__ = ["measure_strong", "read", "solved", "verdict"]
