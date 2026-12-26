"""A stress analysis of one part, or several bolted together, in several states (`study`): meshed, its screws
tightened, each state's loads put on it, its peaks read, then meshed finer where the stress is highest and read again,
until the peaks stand still."""
from collections.abc import Mapping
from itertools import combinations
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import partial
from types import MappingProxyType

import numpy as np

from aicad.analysis import elements as el
from aicad.kits.solid.bolted import FRICTION, joined, loaded, tighten
from aicad.kits.solid.bears import Bears, crossing
from aicad.kits.solid.solid_fatigue import used
from aicad.analysis.kernel.mesher import in_parallel, side_by_side
from aicad.kits.solid.peaks import highest, hot, settled, unread
from aicad.kits.solid.solid_statics import one_thread, per_tet, thermal_strain
from aicad.strength.frame import usable_cores

TIGHT = "tightened"
SWING = "through "  # a swing's name after it: the share of its endless strength each body uses in it, not a stress
MESHES = 4
MORE = 2.0  # a stress no mesh has settled may be this many times what it reads: under its limit by that, it is passed


@dataclass(eq=False)
class Study:
    """`mesh` the finer mesh; `joint`; `states` name -> its settled `SolidState`; `peaks` name -> each body's `Peak` (and
    `SWING` + a swing's name -> the share of its endless strength each uses);
    `corners` name -> the peaks that cannot be read; `clamps` name -> each screw's force (N); `joins` name -> what each
    meeting of two parts said to hold each other carries, `(its name, force, moment, area)`; `between` two states' names ->
    the share of its endless strength each body would use going from one to the other and back; `hot` each body's points to
    mesh finer, and `raw` the peaks as this mesh alone reads them."""

    bodies: list
    mesh: object
    joint: object
    states: dict
    peaks: dict
    corners: dict
    clamps: dict
    joins: dict = field(default_factory=dict)
    between: dict = field(default_factory=dict)
    hot: list = ()
    raw: dict = field(default_factory=dict)

    def read(self, name: str) -> np.ndarray:
        """The stress at each node held to its body's limit: von Mises, or, of a print, what crosses its layers where that is
        nearer to what it bears there, over the share of the limit that is."""
        stress = el.at_nodes(self.mesh, self.states[name].stress)
        out = el.von_mises(stress)
        for i, body in enumerate(self.bodies):
            if body.layers:
                on, (up, share) = np.unique(self.mesh.tets[self.mesh.body == i]), body.layers
                out[on] = np.maximum(out[on], crossing(stress[on], up) / share)
        return out


@dataclass(frozen=True)
class SolidCase:
    """One state to solve: its `name`, its `loads` (`solid.loads`), each body's temperature `rises` (K), or (), the
    `sim` whose states it swings between, and each body's material's figures there, `data`."""

    name: str
    loads: tuple = ()
    rises: tuple = ()
    sim: str = ""
    data: tuple = ()


def _heat(mesh, bodies, rises) -> np.ndarray | None:
    if not any(rises):
        return None
    return thermal_strain(per_tet(mesh, [b.expansion or 0.0 for b in bodies]),
                          np.repeat(per_tet(mesh, rises)[:, None], 4, axis=1))


def _solved(ask, points) -> Study:
    bodies, bolted = ask["bodies"], ask["bolted"]
    mesh = side_by_side(in_parallel([partial(b.meshed, tuple(p)) for b, p in zip(bodies, points)]))
    joint = joined(mesh, bodies, bolted, ask["mu"], ask["held"], ask["as_one"], ask["stops"])
    apart = unread(mesh, bodies, joint, ask["held"])
    start = tighten(joint, bodies, bolted, ask["pulls"]) if bolted else None
    out = Study(bodies, mesh, joint, {}, {}, {}, {})

    def settled_in(case) -> tuple:
        own = joint.copied()
        heat = _heat(mesh, bodies, case.rises)
        return own, start if case.name == TIGHT else loaded(own, case.loads, start, heat)

    cases = (*((SolidCase(TIGHT),) if bolted else ()), *ask["cases"])
    with ThreadPoolExecutor(max_workers=min(usable_cores(), len(cases))) as pool:  # a sparse product lets the others run
        solved = list(pool.map(settled_in, cases))
    for case, (own, state) in zip(cases, solved):
        out.states[case.name] = state
        out.clamps[case.name] = [own.clamp(i) for i in range(len(bolted))]
        out.peaks[case.name], out.corners[case.name] = highest(mesh, bodies, out.read(case.name), apart)
        out.joins[case.name] = [(m.name, *m.holds()) for m in own.model.contacts
                                if m.bonded and not any(m is t for t in own.threads)]
    at = np.zeros(len(mesh.points), int)
    at[mesh.tets] = mesh.body[:, None]
    ultimate = np.array([b.ultimate or np.inf for b in bodies])[at]

    def uses(names, endurance: list) -> list:
        return highest(mesh, bodies, used([el.at_nodes(mesh, out.states[n].stress) for n in names],
                                          np.array(endurance)[at], ultimate), apart, "")[0]

    if any(b.endurance for b in bodies):
        for name, names in ask["swings"].items():
            out.peaks[f"{SWING}{name}"] = uses(names, [b.endurance or np.inf for b in bodies])
    for two in combinations([c.name for c in ask["cases"]], 2):
        out.between[two] = uses(two, [b.endurance or b.least_endurance for b in bodies])
    out.raw = dict(out.peaks)
    out.hot = hot(mesh, bodies, [out.read(n) for n in out.states], apart)
    return out


def matters(bears: Bears, value: float) -> bool:
    """Whether a stress that reads `value` could, `MORE` times that, be over what a body `bears` there."""
    return value * bears.needs * MORE > bears.limit


@one_thread
def study(bodies: list, bolted: list, pulls: list, cases: list, bears, *, mu: float = FRICTION, held: tuple = (),
          swings: Mapping = MappingProxyType({}), as_one: Mapping = MappingProxyType({}), stops: tuple = ()) -> Study:
    """`bodies` and `bolted` (`kernel.joint.read_bodies`), each screw tightened to its `pulls` (N), in each of `cases`, the
    faces `held` (each `(body, face)`) fast, those of `stops` in part and the pairs `as_one` one (`joined`): on finer and
    finer meshes until every body's peak that could come near what it `bears(body's number, state)` (`matters`) stands still,
    `MESHES` of them at most. `swings`: a name -> the states the parts go between without end."""
    screws = {b.screw for b in bolted}
    ask = {"bodies": bodies, "bolted": bolted, "pulls": pulls, "cases": cases, "mu": mu, "held": held, "as_one": as_one,
           "stops": stops, "swings": swings}
    points, was = [()] * len(bodies), None
    for _ in range(MESHES):
        now = _solved(ask, points)
        if was is not None:
            now.peaks = {n: settled(was.raw[n], now.raw[n]) for n in now.raw}
            if all(p.reading.resolved or not matters(bears(p.body, n), p.reading.value)
                   for n, peaks in now.peaks.items() for p in peaks if p.body not in screws):
                break
        was, points = now, [(*p, *more) for p, more in zip(points, now.hot)]
        points = [() if i in screws else p for i, p in enumerate(points)]  # its own peak is not read
    return now
