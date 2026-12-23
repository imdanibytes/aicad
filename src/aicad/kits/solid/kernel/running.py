"""What the design's own situations put on a part of it (`cases_of`): each settled state of the checking assembly's
`sims()`, its givens turned into loads on the bodies. A part that moves with a linkage gets, from the linkage's speed
and place, its pins' forces and its own inertia; everything the linkage carries is weighed from the build.

Read of a sim: a linkage's `turn` (or `travel`) and `speed`; a face port's `pressure`, wherever it is among what the
linkage carries, and its `force`; a part's `temperature`. A given nothing here reads is listed, never dropped."""
from dataclasses import dataclass

import numpy as np

from aicad.core.graph import ModelError
from aicad.core.part import Part, Port, port_origin
from aicad.core.units import Quantity
from aicad.kernel.faces import area, centroid, faces_of, is_planar, plane_normal
from aicad.kernel.mass import mass_inertia, nodes
from aicad.kits.mech.forces import LinkWeight, linkage_forces
from aicad.kits.mech.linkage import Linkage
from aicad.kits.solid.kernel.study import SolidCase
from aicad.kits.solid.solid_loads import PinLoad, Moving, PressureLoad, ForceLoad

DRAWN_AT = 20.0  # °C: the temperature the model is drawn at (ISO 1)


def _value(v) -> float:
    return v.value if isinstance(v, Quantity) else float(v)


def built_of(node, part):
    """The evaluated node of `part` in `node`'s tree."""
    found = next((n for n in nodes(node) if n.part is part), None)
    if found is None:
        raise ModelError(f"{part.path} is not a part of {node.part.path}", code="bad-check-args")
    return found


def under(node, part) -> bool:
    """Whether `part` is in the evaluated `node`'s tree."""
    return any(n.part is part for n in nodes(node))


def _faces(node, port) -> tuple:
    """`(evaluated owner, its faces)` a face port names, as placed."""
    ref = port_origin(port).ref
    owner = node.owner_of(ref)
    faces = [k.face for k in owner.faces(ref)]
    if not faces:
        raise ModelError(owner.no_face_message(ref), code="bad-check-args")
    return owner, faces


@dataclass(eq=False)
class Running:
    """`cases` to solve, `said` each one's loads in words, and the givens `unread` here, in words."""

    cases: list
    said: dict
    unread: list


def _in(node, vector) -> np.ndarray:
    """A direction in the model's axes, in `node`'s own."""
    return np.array(node.to_local(vector)) - np.array(node.to_local((0.0, 0.0, 0.0)))


def _round(turn: float, v) -> np.ndarray:
    c, s = np.cos(turn), np.sin(turn)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])


class Situation:
    """One settled state's givens, taken one by one by what reads them; `left` those nothing has."""

    def __init__(self, givens):
        self.left = list(givens)

    def take(self, wanted) -> list:
        """The givens `wanted(given)` holds for, no longer left."""
        got = [g for g in self.left if wanted(g)]
        self.left = [g for g in self.left if g not in got]
        return got

    def one(self, subject, facet: str, default: float) -> float:
        got = self.take(lambda g: g.subject is subject and g.facet == facet)
        return _value(got[0].value) if got else default


class LoadReader:
    """Reads the situations of the checking assembly `node` as loads on `parts` (`kernel.joint.SolidBody`s of them in the
    frame of the evaluated part `frame`), which move with linkage `lk` as its link `link`, or stand still (None)."""

    def __init__(self, node, frame, parts: list, profile, lk: Linkage | None = None, link=None):
        self.node, self.frame, self.parts, self.profile, self.lk, self.link = node, frame, parts, profile, lk, link
        self.weights = {} if lk is None else self._weigh()

    def _weigh(self) -> dict:
        """Each moving link's `LinkWeight`, weighed from the build: the link and what it carries."""
        out = {}
        for link in self.lk.links:
            if link is self.lk.ground:
                continue
            own = built_of(self.node, link)
            every = [own, *(built_of(self.node, p) for p in self.lk.carried.get(id(link), ()) if not under(own, p))]
            grams, centre, inertia = mass_inertia(every, self.profile)
            n, c = np.asarray(self.lk.n), own.to_local(centre)
            out[id(link)] = LinkWeight(grams * 1e-6, (c[0], c[1]), float(n @ np.asarray(inertia) @ n) * 1e-6)
        return out

    def _numbers(self, port) -> tuple | None:
        """`(body, faces)` by number where `port` is on one of the parts, else None."""
        owner, faces = _faces(self.node, port)
        i = next((i for i, p in enumerate(self.parts) if owner.part is p), None)
        if i is None:
            return None
        every = faces_of(owner.body.shape)
        return i, tuple(k for k, f in enumerate(every) if any(f.IsSame(g) for g in faces))

    def _on_a_link(self, port, pressure: float) -> tuple | None:
        """The push of `pressure` on `port`, on the link that carries it: `(link, point, force)`, both in its frame."""
        owner, faces = _faces(self.node, port)
        link = next((k for k in self.lk.links if under(built_of(self.node, k), owner.part)), None)
        if link is None:
            return None
        if not all(is_planar(f) for f in faces):
            raise ModelError(f"{port}: a pressure on a face that is not flat is read only on the parts whose stress is "
                             f"asked for", code="bad-check-args")
        own = built_of(self.node, link)
        size = sum(area(f) for f in faces)
        middle = sum(np.array(centroid(f)) * area(f) for f in faces) / size
        force = sum(-pressure * area(f) * _in(own, plane_normal(f)) for f in faces)
        return link, np.array(own.to_local(middle))[:2], force[:2]

    def case(self, sim: str, name: str, givens) -> tuple:
        """`(SolidCase, words, givens nothing read)` of one settled state of `sim`."""
        at, loads, said = Situation(givens), [], []
        faces = {}
        for g in at.take(lambda g: isinstance(g.subject, Port) and g.facet in ("pressure", "force")):
            on = self._numbers(g.subject)
            if on is None and (self.lk is None or g.facet == "force"):
                at.left.append(g)
            elif on is None:
                faces[id(g)] = (g, self._on_a_link(g.subject, _value(g.value)))
            elif g.facet == "pressure":
                loads.append(PressureLoad(*on, _value(g.value)))
                said.append(f"{_value(g.value):g}MPa on {g.subject}")
            else:
                force = tuple(_in(self.frame, tuple(map(_value, g.value))))
                loads.append(ForceLoad(*on, force))
                said.append(f"{np.linalg.norm(force):.0f}N on {g.subject}")
        if self.lk is not None:
            loads += self._running(at, faces, said)
        rises = [0.0] * len(self.parts)
        for g in at.take(lambda g: isinstance(g.subject, Part) and g.facet == "temperature"):
            own = built_of(self.node, g.subject)
            for i, p in enumerate(self.parts):
                if under(own, p):
                    rises[i] = _value(g.value) - DRAWN_AT
            said.append(f"{g.subject.path} at {_value(g.value):g}°C")
        return SolidCase(name, tuple(loads), tuple(rises), sim), said, at.left

    def _running(self, at: Situation, pressed: dict, said: list) -> list:
        """The link's pins and its own inertia, the linkage where and as fast as the state says."""
        lk = self.lk
        turning = lk.unit == "deg"
        place = at.one(lk, "turn" if turning else "travel", lk.at)
        speed = at.one(lk, "speed", 0.0) * (6.0 if turning else 1.0)  # rpm to deg/s
        poses, pushes = lk.closes(place), []
        for g, on in pressed.values():
            if on is None:
                at.left.append(g)
                continue
            link, point, force = on
            u, v, turn = poses[id(link)]
            pushes.append((link, np.array([u, v]) + _round(turn, point), _round(turn, force)))
            said.append(f"{_value(g.value):g}MPa on {g.subject}")
        got = linkage_forces(lk, place, speed, self.weights, pushes)
        motion = got.motion[id(self.link)]
        if any(self.link in (s.a, s.b) for s in lk.slides):
            raise ModelError(f"{self.link.path} slides in {lk.name}: how its guide presses on it is not read here",
                             code="bad-check-args")
        out = []
        for p in lk.pins:
            if self.link not in (p.a, p.b):
                continue
            force = _round(-motion.turn, np.array(got.pins[p.name]) * (1 if p.b is self.link else -1))
            point = p.pb if p.b is self.link else p.pa
            out.append(PinLoad((*point, 0.0), (0.0, 0.0, 1.0), (*map(float, force), 0.0)))
            said.append(f"{np.linalg.norm(force):.0f}N from pin {p.name}")
        a = _round(-motion.turn, motion.a)
        out.append(Moving((*map(float, a), 0.0), (0.0, 0.0, motion.rate), (0.0, 0.0, motion.spin_up)))
        said.insert(0, f"{lk.name} at {lk.text(place)}" + (f", {speed / 6:g}rpm" if turning else f", {speed:g}mm/s"))
        return out


def cases_of(reader: LoadReader, sims) -> Running:
    """Every settled state of `sims`, as cases; at rest where there are none."""
    out = Running([], {}, [])
    states = [(sim.name, *state) for sim in sims or () for state in sim.settled()]
    for sim, name, givens in states or [("at rest", "at rest", ())]:
        case, said, left = reader.case(sim, name, givens)
        out.cases.append(case)
        out.said[name] = said
        out.unread += [f"{name}: {g.facet} of {g.subject}" for g in left]
    return out


__all__ = ["LoadReader", "Running", "built_of", "cases_of", "under"]
