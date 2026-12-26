"""What the design's own situations put on a part of it (`cases_of`): each settled state of the checking assembly's
`sims()`, its givens turned into loads on the bodies. A part that moves with a linkage gets, from the linkage's speed
and place, its pins' forces and its own inertia; everything the linkage carries is weighed from the build.

Read in each case: a linkage's `turn` and `speed` (`travel` and `travel_speed`, driven by a slide); a face port's
`pressure` and `force`, on these parts or on what the linkage carries; how far a face port of these parts is `moved`, for an
analysis that follows one (`asked.Joined.follows`); and each part's `temperature`, whether the sim
gives it, an analysis solves it or the part declares it."""
from dataclasses import dataclass, replace
from itertools import combinations

import numpy as np
from OCP.gp import gp_Ax3

from aicad.analysis.entity_keys import EntityKey, PartKey
from aicad.analysis.facets import facet_named
from aicad.analysis.kernel.backbone_reader import backbone_for, reading
from aicad.core.graph import ModelError
from aicad.core.noted import records_of
from aicad.core.part import Port, port_origin
from aicad.core.situation import Case
from aicad.kernel.faces import area, bounds_in, centroid, faces_of, is_planar, plane_normal
from aicad.kernel.mass import mass_inertia, nodes
from aicad.kits.mech.forces import LinkWeight, linkage_forces
from aicad.kits.mech.linkage import Drawn, Linkage
from aicad.kits.solid.kernel.joint import read_bodies
from aicad.kits.solid.kernel.pressed import pressed
from aicad.kits.solid.kernel.study import SolidCase
from aicad.kits.solid.solid_loads import ForceLoad, MovedFace, Moving, PinLoad, PressureLoad
from aicad.process import stated_of
from aicad.run_context import active_case
from aicad.strength.data import ROOM_TEMP

ACROSS = 2  # elements from the middle of where a screw presses two parts together to its edge, on the first mesh
ON_PLANE = 1e-3  # mm: a face this near a mirror lies on it
SQUARE = 1 - 1e-9  # the cosine to an axis of a face square to it
DRAWN_AT = 20.0  # °C: the temperature the model is drawn at (ISO 1)


def linkages(sub) -> list:
    """The entity kind `linkage`: each `mech.Linkage` an assembly of the subtree draws in its build()."""
    return [EntityKey(*d.linkage.entity) for n in sub.nodes for d in records_of(n.part, Drawn)]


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
    """`cases` to solve, and `said` each one's loads in words."""

    cases: list
    said: dict


def local_way(node, vector) -> np.ndarray:
    """A direction in the model's axes, in `node`'s own."""
    return np.array(node.to_local(vector)) - np.array(node.to_local((0.0, 0.0, 0.0)))


def _round(turn: float, v) -> np.ndarray:
    c, s = np.cos(turn), np.sin(turn)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])


class LoadReader:
    """Reads the situations of the checking assembly `node` as loads on `parts` (`kernel.joint.SolidBody`s of them in the
    frame of the evaluated part `frame`), which move with linkage `lk` as its link `link`, or stand still (None);
    `follows`: for an analysis that takes a face moved by a distance."""

    def __init__(self, node, frame, parts: list, profile, lk: Linkage | None = None, link=None, follows: bool = False):
        self.node, self.frame, self.parts, self.profile, self.lk, self.link = node, frame, parts, profile, lk, link
        self.follows = follows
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

    def numbers(self, port) -> tuple | None:
        """`(body, faces)` by number where `port` is on one of the parts, else None."""
        owner, faces = _faces(self.node, port)
        i = next((i for i, p in enumerate(self.parts) if owner.part is p), None)
        if i is None:
            return None
        every = faces_of(owner.body.shape)
        return i, tuple(k for k, f in enumerate(every) if any(f.IsSame(g) for g in faces))

    def _on_a_link(self, port, value, facet: str) -> tuple | None:
        """The push of a `pressure` or a `force` on `port`, on the link that carries it: `(link, point, force)`, both in
        its frame; None where no link carries it."""
        owner, faces = _faces(self.node, port)
        link = next((k for k in self.lk.links if under(built_of(self.node, k), owner.part)), None)
        if link is None:
            return None
        if facet == "pressure" and not all(is_planar(f) for f in faces):
            raise ModelError(f"{port}: a pressure on a face that is not flat is read only on the parts whose stress is "
                             f"asked for", code="bad-check-args")
        own = built_of(self.node, link)
        size = sum(area(f) for f in faces)
        middle = sum(np.array(centroid(f)) * area(f) for f in faces) / size
        force = local_way(own, value) if facet == "force" else sum(-value * area(f) * local_way(own, plane_normal(f)) for f in faces)
        return link, np.array(own.to_local(middle))[:2], force[:2]

    def case(self, sim: str, case: Case | None) -> tuple:
        """`(SolidCase, words)` of one settled state of `sim`, `case`, or of the design at rest (None)."""
        token = active_case.set(case)
        try:
            return self._case(sim, "at rest" if case is None else case.label, () if case is None else case.givens)
        finally:
            active_case.reset(token)

    def _case(self, sim: str, name: str, givens) -> tuple:
        loads, said, elsewhere = [], [], []
        for g in (g for g in givens if isinstance(g.subject, Port) and g.facet in ("pressure", "force", "moved")):
            on, value = self.numbers(g.subject), facet_named(g.facet).value_of(g.value)
            if g.facet == "moved" and (self.lk is not None or on is not None and not self.follows):
                raise ModelError(f"{g.subject} is moved by a distance, which this analysis cannot follow: give the force on it "
                                 f"(force=), or ask overload.push how much it takes", code="bad-check-args")
            if on is None:
                if self.lk is not None:
                    elsewhere.append((g, value))
            elif g.facet == "pressure":
                loads.append(PressureLoad(*on, value))
                said.append(f"{value:g}MPa on {g.subject}")
            elif g.facet == "moved":
                loads.append(MovedFace(*on, tuple(map(float, local_way(self.frame, value)))))
                said.append(f"{g.subject} moved {np.linalg.norm(value):g}mm")
            else:
                force = tuple(local_way(self.frame, value))
                loads.append(ForceLoad(*on, force))
                said.append(f"{np.linalg.norm(force):.0f}N on {g.subject}")
        if self.lk is not None:
            loads += self._running(elsewhere, said)
        temps = [self._temperature(p, said) for p in self.parts]
        rises = [0.0 if t is None else t - DRAWN_AT for t in temps]
        data = tuple(stated_of(p, self.profile)[1].at(ROOM_TEMP if t is None else t) for p, t in zip(self.parts, temps))
        return SolidCase(name, tuple(loads), tuple(rises), sim, data), said

    def _temperature(self, part, said: list) -> float | None:
        """`part`'s, °C: as it is given, solved or declared; None where nothing says."""
        got = reading(PartKey(part.path), "temperature", part, self.profile)
        if got.origins.get(PartKey(part.path)) == "project":
            return None
        at = got.values[PartKey(part.path)]
        said.append(f"{part.path} at {at:g}°C")
        return at

    def _of_linkage(self, facet: str, otherwise: float) -> float:
        """What this case gives of the linkage, else `otherwise`."""
        given = backbone_for(self.lk.holder, self.profile).given().get(facet, {})
        return given.get(EntityKey(*self.lk.entity), (otherwise, ""))[0]

    def _running(self, pressed: list, said: list) -> list:
        """The link's pins and its own inertia, the linkage where and as fast as the case says, `pressed` what pushes on
        its other links."""
        lk = self.lk
        turning = lk.unit == "deg"
        place = self._of_linkage("turn" if turning else "travel", lk.at)
        speed = self._of_linkage("speed", 0.0) * 6.0 if turning else self._of_linkage("travel_speed", 0.0)  # deg/s, mm/s
        poses, pushes = lk.closes(place), []
        for g, value in pressed:
            on = self._on_a_link(g.subject, value, g.facet)
            if on is None:
                continue
            link, point, force = on
            u, v, turn = poses[id(link)]
            pushes.append((link, np.array([u, v]) + _round(turn, point), _round(turn, force)))
            said.append(f"{np.linalg.norm(force):.0f}N of {g.facet} on {g.subject}")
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


@dataclass(eq=False)
class AskedJoint:
    """What an analysis of the kit is asked about (`asked.Joined`), read from the build: `bodies` and `bolted`
    (`kernel.joint.read_bodies`), each screw's `pulls` (N), the faces `held` (each `(body, face)`), those on each of its
    `mirrors` and those that are `slides` (each `(body, face, the axis it faces along)`), their `friction`, the pairs that
    are `as_one` (`bolted.joined`), and the `reader` of the cases' loads on them."""

    bodies: list
    bolted: list
    pulls: list
    held: tuple
    friction: float
    as_one: dict
    reader: LoadReader
    mirrors: tuple = ()
    slides: tuple = ()

    def stops(self, opposite: tuple = ()) -> tuple:
        """What the mirrors and slides stop (`bolted.fast`): the parts alike across each mirror, or opposite across those
        numbered `opposite`, whose points move only straight through it."""
        out = [(b, f, tuple((k == way) != (i in opposite) for way in range(3)))
               for i, plane in enumerate(self.mirrors) for b, f, k in plane]
        return (*out, *((b, f, tuple(k != way for way in range(3))) for b, f, k in self.slides))


def read_joint(node, decl, profile, where: str, endurance: float | None = None) -> AskedJoint:
    """`decl`'s parts in the evaluated assembly `node` that asks; `where` names it in a refusal."""
    parts = list(decl.parts)
    holders = {id(p.owner): p.owner for p in parts}
    if len(holders) != 1:
        raise ModelError(f"{where}'s parts are children of one assembly", code="bad-check-args")
    [holder] = holders.values()
    lk = decl.moves_with
    link = None if lk is None else next((k for k in lk.links if all(under(built_of(node, k), p) for p in parts)), None)
    if lk is not None and link is None:
        raise ModelError(f"{where}'s parts are not all in one link of {lk.name}", code="bad-check-args")
    frame = built_of(node, holder if link is None else link)
    bodies, bolted = read_bodies(built_of(node, holder if len(parts) > 1 else parts[0]), parts, profile, frame, endurance,
                                (*decl.as_one, *decl.gripped))
    order = [next(p for p in parts if p.path == b.name) for b in bodies]
    if bolted and decl.follows:
        raise ModelError(f"{where}: {len(bolted)} screws join these parts, and what one is tightened to is not followed here: name "
                         f"those parts one at a time, or ask solid.strong_ok, which reads their screws", code="bad-check-args")
    if bolted and decl.preload is None:
        raise ModelError(f"{where}: {len(bolted)} screws join these parts: say what each is tightened to pull "
                         f"(preload=20000 * N)", code="bad-check-args")
    number = {id(p): i for i, p in enumerate(order)}
    as_one = {}
    for group in decl.gripped:
        rings = pressed(built_of(node, holder), frame, group)
        as_one |= {frozenset(number[id(p)] for p in two): rings.get(frozenset(map(id, two))) for two in combinations(group, 2)}
    as_one |= {frozenset(number[id(p)] for p in two): () for group in decl.as_one for two in combinations(group, 2)}
    bodies = [replace(b, fine=tuple((*map(float, p), r.out / ACROSS) for two, rings in as_one.items() if i in two
                                    for r in rings or () for p in r.edge())) for i, b in enumerate(bodies)]
    reader = LoadReader(node, frame, order, profile, lk, link, decl.follows)
    held = tuple((i, f) for p in decl.held for i, faces in [_on(reader, p, where, "held")] for f in faces)
    planes = {(k, round(at, 3)): at for (_, _, k), at in _facing(reader, bodies, decl.mirrors, where, "mirrors")}
    return AskedJoint(bodies, bolted, [decl.preload.value for _ in bolted], held, decl.friction, as_one, reader,
                      tuple(_cut(bodies, k, at, where) for (k, _), at in planes.items()),
                      tuple(face for face, _ in _facing(reader, bodies, decl.slides, where, "slides")))


def _on(reader: LoadReader, port, where: str, name: str) -> tuple:
    on = reader.numbers(port)
    if on is None:
        raise ModelError(f"{where}({name}=): {port} is not on one of its parts", code="bad-check-args")
    return on


def _cut(bodies: list, k: int, at: float, where: str) -> tuple:
    """`(body, face, k)` of every face of `bodies` on the plane `at` along axis `k`: what a mirror there cuts, whichever of
    them the design names."""
    out = []
    for i, body in enumerate(bodies):
        box = bounds_in(body.shape, gp_Ax3())
        if min(at - box[k], box[k + 3] - at) > ON_PLANE:
            raise ModelError(f"{where}(mirrors=): {body.name} reaches past the plane at {'xyz'[k]} = {at:.4g}mm on both sides: a "
                             f"mirror is an end of what is drawn", code="bad-check-args")
        out += [(i, f, k) for f, face in enumerate(faces_of(body.shape))
                if is_planar(face) and abs(plane_normal(face)[k]) > SQUARE and abs(centroid(face)[k] - at) < ON_PLANE]
    return tuple(out)


def _facing(reader: LoadReader, bodies: list, ports, where: str, name: str) -> list:
    """`((body, face, the axis it faces along), how far along it)` of each face of `ports`, flat and square to an axis."""
    out = []
    for port in ports:
        i, numbers = _on(reader, port, where, name)
        every = faces_of(bodies[i].shape)
        for f in numbers:
            way = np.abs(plane_normal(every[f])) if is_planar(every[f]) else np.zeros(3)
            if way.max() < SQUARE:
                raise ModelError(f"{where}({name}=): {port} is not a flat face square to x, y or z of the parts' assembly",
                                 code="bad-check-args")
            k = int(way.argmax())
            out.append(((i, f, k), centroid(every[f])[k]))
    return out


def cases_of(reader: LoadReader, sims) -> Running:
    """Every phase of `sims`, as cases, settled: of a sim in time what it starts from and each of its stages; the design at
    rest, where there is none."""
    out = Running([], {})
    states = {c.label: (sim.name, c) for sim in sims for case in sim.cases()
              for c in ((*((case.start,) if case.start else ()), *(c for _, c in case.stages)) if case.stages else (case,))}
    for sim, case in states.values() or [("at rest", None)]:
        solid, said = reader.case(sim, case)
        out.cases.append(solid)
        out.said[solid.name] = said
    return out


__all__ = ["AskedJoint", "LoadReader", "Running", "built_of", "cases_of", "linkages", "local_way", "read_joint", "under"]
