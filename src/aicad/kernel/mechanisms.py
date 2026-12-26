"""An assembly's mechanical joints (`aicad.mechanism.joints.moves`) as a system of bodies that moves
(`aicad.mechanism.spatial`), with the masses and inertias of its own parts, and what runs into what as it does.

A mechanism is worked out once for its definition (`kernel.occurrences`), however many copies of it a design holds:
two stations running one program are one run. Its lengths are the model's (mm) at this module's edge and SI inside."""
from dataclasses import dataclass, replace

import numpy as np
from OCP.TopLoc import TopLoc_Location

from aicad.core.noted import records_of
from aicad.kernel import overlaps
from aicad.kernel.boxes import overlapping_pairs
from aicad.kernel.faces import exact_volume
from aicad.kernel.mass import mass_inertia
from aicad.kernel.nondestructive import nd_common
from aicad.kernel.occurrences import Definition, boxes_in, inverted, overlapping_pairs_of, trsf_of
from aicad.mechanism.joints import Moves
from aicad.mechanism.spatial import MotionState, SpatialBody, SpatialJoint, SpatialSystem
from aicad.profile import gravity_here


@dataclass(frozen=True)
class Clash:
    """Two bodies, by their paths below the mechanism, that share `volume` (mm³) at time `t` (s)."""

    t: float
    a: str
    b: str
    volume: float


@dataclass(frozen=True)
class MovingAssembly:
    """`system` and its state as built, for definition `of`: body `i` is its child `movers[i]`."""

    of: Definition
    system: SpatialSystem
    built: MotionState
    movers: tuple

    def places(self, s: MotionState) -> np.ndarray:
        """Where every child stands in state `s`: `of.places` with the movers moved."""
        out = self.of.places.copy()
        move = np.tile(np.eye(4), (len(self.movers), 1, 1))
        move[:, :3, :3] = s.r @ self.built.r.transpose(0, 2, 1)
        move[:, :3, 3] = 1e3 * (s.x - np.einsum("nij,nj->ni", move[:, :3, :3], self.built.x))
        at = [self.of.index[m] for m in self.movers]
        out[at] = move @ out[at]
        return out


def mechanism(d: Definition, profile, *, drives: dict | None = None, load=None, down=(0.0, 0.0, -1.0)) -> MovingAssembly:
    """The mechanism the joints of `d`'s own build() make. `drives`: a joint's name -> a function of time (s) giving
    its coordinate past where it was built (m or rad), its rate and its second rate."""
    notes = records_of(d.part, Moves)
    named = {end.name for m in notes for end in (m.a, m.b) if end is not d.part}
    movers = tuple(name for name in d.names if name in named)
    at = {name: i for i, name in enumerate(movers)}
    bodies, x = [], []
    for name in movers:
        grams, centre, inertia = mass_inertia([d.built.children[name]], profile)
        bodies.append(SpatialBody(name, grams * 1e-3, np.array(inertia) * 1e-9))
        x.append(np.array(centre) * 1e-3)
    x = np.array(x).reshape(-1, 3)
    joints, drives = [], dict(drives or {})
    for k, m in enumerate(notes):
        frame = d.built.frame_of(m.at)
        origin, axes = np.array(frame.origin) * 1e-3, np.array([frame.u, frame.v, frame.n]).T
        a, b = at.get(m.a.name), at.get(m.b.name)
        name = m.name or f"{m.kind} {k}"
        joints.append(SpatialJoint(name, m.kind, a, b, origin - (0 if a is None else x[a]), axes,
                            origin - (0 if b is None else x[b]), axes, drive=drives.pop(name, None)))
    if drives:
        raise KeyError(f"no joint named {', '.join(drives)}")  # builtin-ok: a caller's bug
    still = np.zeros_like(x)
    state = MotionState(x, np.tile(np.eye(3), (len(x), 1, 1)), still, still)
    return MovingAssembly(d, SpatialSystem(bodies, joints, gravity=gravity_here() * np.asarray(down, float), load=load), state, movers)


def clashes(m: MovingAssembly, times, states, *, least: float = 1.0) -> tuple[list[Clash], int]:
    """What shares more than `least` mm³ in any of `states`, and how many exact booleans that took: the movers against
    each other and against what stands still, two that a joint joins too (a ball that hits its socket's rim)."""
    d = m.of
    moving = set(m.movers)
    out, booleans = [], 0
    boxes = np.array([h.box for h in d.held])
    for t, s in zip(times, states):
        places = m.places(s)
        for i, j in overlapping_pairs(boxes_in(places, boxes), tol=-overlaps.TOUCH):
            a, b = d.names[i], d.names[j]
            if not {a, b} & moving:
                continue
            for (p, da, pa), (q, db, pb) in leaf_pairs(d.held[i], d.held[j], places[i], places[j]):
                booleans += 1
                shape = nd_common(*(leaf.built.local_body.shape.Moved(_location(place))
                                    for leaf, place in ((da, pa), (db, pb)))).Shape()
                volume = exact_volume(shape)
                if volume > least:
                    out.append(Clash(float(t), ".".join((a, *p)), ".".join((b, *q)), volume))
    return out, booleans


def leaf_pairs(a: Definition, b: Definition, pa: np.ndarray, pb: np.ndarray):
    """The leaf pairs of two placed definitions whose boxes meet in the axes of either, `(path, leaf, placement)`
    each."""
    if not a.held and not b.held:
        if _apart(a.box, b.box, inverted(pa) @ pb):
            return
        yield ((), a, pa), ((), b, pb)
    elif a.held and (not b.held or a.count >= b.count):
        other = boxes_in((inverted(pa) @ pb)[None], b.box[None])
        for i, _ in overlapping_pairs_of(a.boxes, other):
            for (p, *x), y in leaf_pairs(a.held[i], b, pa @ a.places[i], pb):
                yield ((a.names[i], *p), *x), y
    else:
        for y, x in leaf_pairs(b, a, pb, pa):
            yield x, y


def _apart(a: np.ndarray, b: np.ndarray, relative: np.ndarray) -> bool:
    """Whether box `b`, standing at `relative` in box `a`'s frame, is clear of it: by the fifteen axes that can part
    two boxes."""
    ha, hb = (a[3:] - a[:3]) / 2, (b[3:] - b[:3]) / 2
    r = relative[:3, :3]
    t = r @ (b[:3] + b[3:]) / 2 + relative[:3, 3] - (a[:3] + a[3:]) / 2
    axes = np.concatenate([np.eye(3), r.T, np.cross(np.eye(3)[:, None], r.T[None]).reshape(-1, 3)])
    reach = np.abs(axes) @ ha + np.abs(axes @ r) @ hb
    return bool((np.abs(axes @ t) > reach - overlaps.TOUCH * np.linalg.norm(axes, axis=1)).any())


def _location(place: np.ndarray) -> TopLoc_Location:
    return TopLoc_Location(trsf_of(place))


def driven(m: MovingAssembly, drives: dict) -> MovingAssembly:
    """`m` with other `drives`, its masses and joints as they are."""
    joints = [replace(j, drive=drives.get(j.name)) for j in m.system.joints]
    return replace(m, system=SpatialSystem(m.system.bodies, joints, gravity=m.system.gravity, load=m.system.load))
