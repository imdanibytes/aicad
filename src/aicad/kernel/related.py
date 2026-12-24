"""Relations resolved on a built tree (W1, relations spec §4): `relations(built)`, every relation of the tree with
the placed geometry its readers need, made once per build (kept on the `Built`, as `kernel.settle` keeps its
settlers), and the filters `between(built, a, b)` and `of_kind(built, kind)`.

In order:

1. **Declared** with the parts: each part's `Part.relations` (its joints with a kind, then its `relate()` calls).
2. **Declared by checks**: each `threads_mate(screw, nut)` an assembly's `checks()` yielded in this run is a
   thread relation of its pair (`kernel.measure.declared_of`: the run's declarations, never a `checks()` read again,
   which is user code that may measure; none outside a run, so a reader before the checks are declared, a lint, sees
   none).
3. **Found** (§4.1): a threaded end coaxial in a tapped hole (or a nut) of its own thread, on another part, their
   spans overlapping along the axis at all (by more than `ENGAGE_LEAST`: a thread barely in is the lint's to warn,
   `kernel.thread_engagement`); left out where a relation above already relates the pair.
4. **Each kit's finders** (`Kit(relation_finders=...)`, §4.3), in the kits' load order, a pair related before
   left out.

Each is a `Related`: the relation, its two ends' parts and placed nodes, and, by kind, `thread` (an `Engaged`: the
axis, the thread, the engaged span, the tapped hole and the threaded end), `rounds` (press, turns and slides: the
shared rounds of the two parts, `connections._overlaps`), `contacts` (rests: the world points where a `rests()`
part touches the support, `kernel.rests`; empty for one only declared by `relate()`).

Threaded ends (§4.1): a part with the trait `threaded` (an `aicad.fastener` `Screw`: its `thread_spec()`, modelled
or not, along its own z over its `thread_span()`), any other part's `Thread` feature (a plug, a stud's end, a spark
plug). Tapped ends: a
tapped `Holes` instance (its thread `thread_spec`, else its bolt's), over `thread_length`, else its depth, else the
material it runs through (from a counterbore's floor, across a cross hole: `_Finder._length`); a part with the trait
`nut` (a `Nut`: its own z over its `thread_span()`, the end its `thread_end()`, a modelled nut's tapped bore), entered
from the side the threaded end comes from (an open nut either way up, a cap nut only at its bearing face). Found when
one thread (`thread.mate_fault` finds no fault), coaxial (both ends of the threaded span within `COAXIAL` of the
tapped axis, the axes parallel within `PARALLEL`), and the spans overlap by more than `ENGAGE_LEAST`; the engaged span
is the overlap, clipped to the tapped length. Each threaded end is read against its thread's tapped ends at once
(`_Near`, numpy), so a tree of hundreds of screws costs milliseconds."""
import math
from dataclasses import dataclass, replace

import numpy as np

from aicad.checks import ThreadsMate
from aicad.core.features import Holes
from aicad.core.graph import Feature, FeatureInstance, ModelError, walk
from aicad.core.part import Part
from aicad.core.relations import Relation, below, end_part
from aicad.core.vec import dot as _dot
from aicad.core.vec import sub as _sub
from aicad.core.vec import unit as _unit
from aicad.errors import AicadError
from aicad.hole.kernel.hole_checks import Rays, hole_as_placed, hole_axes
from aicad.hole.kernel.hole_checks import _off_axis as _off
from aicad.kernel.connections import _overlaps
from aicad.kernel.measure import declared_of
from aicad.kernel.rests import contacts_of
from aicad.kernel.units import fresh
from aicad.kit import function, kits
from aicad.thread import mate_fault, thread_of
from aicad.thread.feature import Thread
from aicad.thread.kernel.thread_checks import _direction as placed
from aicad.thread.kernel.thread_checks import _need as least_engagement
from aicad.traits import has

COAXIAL = 0.2  # mm: a threaded end's span off a tapped hole's axis, at most (screw_fits' own, `connections.COAXIAL`)
PARALLEL = 0.999  # their axes' cosine, at least (`connections.PARALLEL`)
ROUND_TOL = 0.5  # mm: two rounds whose radii differ by at most this are one shared round (`connections.SLIDE`)
ANGLES = 6  # rays about a through tapped hole that measure the material it runs through (`_Finder._length`)
DEPTH_TOL = 1e-3  # mm: a tapped hole drilled to within this of its material's far side runs through it (`_blind`)
ENGAGE_LEAST = 1e-3  # mm: a threaded end overlapping a tapped one along their axis by more than this is engaged
ROUND_KINDS = ("press", "turns", "slides")  # the kinds whose resolved relation carries its shared rounds


@dataclass(frozen=True)
class Engaged:
    """A thread relation's placed thread: `point` (world) on the axis at the tapped end's mouth, the unit `axis` into
    it, the `spec` (`ThreadSpec`), the engaged span `start`..`end` along the axis from `point` (mm), the tapped end's
    length `tapped` (mm, inf where unknown), the tapped `hole` (`(Holes, its pattern index or None, its number in
    at)`, None for a plain nut), the `threaded` end (a `threaded` part, a `Thread` feature), whether its thread is
    `modelled` (a true helix: a lead screw unscrews along its axis, `kernel.states.guides`), and `reach`, how far along
    the axis from `point` the threaded end's thread runs (its far end, mm: past `tapped` it bottoms out in a blind
    hole, and stands out of a nut's far face); `blind`, whether the tapped hole is drilled to a depth that ends inside
    its material, read only where `reach` passes `tapped` (else False): a depth reaching the material's far side (a
    plate's thickness) is a through hole (`_Finder._blind`)."""

    point: tuple
    axis: tuple
    spec: object
    start: float
    end: float
    tapped: float
    hole: tuple | None
    threaded: object
    modelled: bool
    reach: float
    blind: bool = False
    near: float = 0.0  # where the threaded end's thread begins along the axis from `point`, before the mouth or past it

    def moved(self, along: float) -> float:
        """The engaged length (mm) with the threaded end moved `along` mm along the axis."""
        return max(0.0, min(self.reach + along, self.tapped) - max(self.near + along, 0.0))

    @property
    def length(self) -> float:
        """The engaged length (mm)."""
        return self.end - self.start

    def at(self, t: float) -> tuple:
        """The world point `t` mm along the axis from `point`."""
        return tuple(p + t * d for p, d in zip(self.point, self.axis))


@dataclass(frozen=True)
class Round:
    """A round two related parts share: `point` (world) on the axis, unit `axis`, `ra` and `rb` the two parts'
    radii (end a's, end b's), the overlap `lo`..`hi` along the axis from `point` (mm)."""

    point: tuple
    axis: tuple
    ra: float
    rb: float
    lo: float
    hi: float


@dataclass(frozen=True, eq=False)
class Related:
    """One relation of a built tree, resolved: the `relation`; `a` and `b` its ends' parts and `node_a`, `node_b`
    their placed nodes; `thread` its `Engaged` (a thread relation's; None where the two are not on one axis);
    `rounds` its shared `Round`s (press, turns, slides); `contacts` its contact points, world, on the support (a
    `rests()` relation's, `kernel.rests`; empty for a `relate()` one); `along` a declared relation's `along` in the
    world (the unit way end a settled onto end b, turned by its recording assembly's placement), else None."""

    relation: Relation
    a: object
    b: object
    node_a: object
    node_b: object
    thread: Engaged | None = None
    rounds: tuple = ()
    contacts: tuple = ()
    along: tuple | None = None
    least: tuple | None = None  # a `threads_mate`'s least engagement, `(mm, why)`; None: `thread_engagement.least_of`

    @property
    def kind(self) -> str:
        return self.relation.kind

    @property
    def found(self) -> bool:
        return self.relation.found


def relations(built) -> list:
    """Every relation of `built`'s tree, resolved (`Related`), in the module's order. What the parts declare, what
    is found and what the kits find are made once per build (kept on the `Built`; `kernel.units.fresh()` reads
    afresh); the relations the checks declare are this run's (`kernel.measure.declared_of`: a run reads every part's
    checks() before it measures them; none outside a run), each made once, and a found relation of a pair they
    declare is left out. A node of a tree already read (a sub-assembly's, `screwed` per pair in
    the build order) reads its root's, those between two parts below it."""
    root = vars(built).get("_relation_root")
    if root is not None and not fresh():
        inside = vars(built).get("_relation_parts")
        if inside is None:
            inside = vars(built)["_relation_parts"] = {id(n.part) for n in walk(built)}
        return [r for r in relations(root) if id(r.a) in inside and id(r.b) in inside]
    finder = _finder(built)
    declared, found = finder.made()
    checked = finder.checked()
    if not checked:
        return [*declared, *found]
    pairs = {_pair(r) for r in checked}
    return [*declared, *checked, *(r for r in found if _pair(r) not in pairs)]


def _finder(built) -> "_Finder":
    """`built`'s finder, made once (kept on the `Built`; `kernel.units.fresh()` makes it afresh)."""
    finder = vars(built).get("_relation_finder")
    if finder is None or fresh():
        finder = vars(built)["_relation_finder"] = _Finder(built)
        for node in walk(built):  # its nodes read this tree's relations, filtered (`relations`)
            if node is not built:
                vars(node)["_relation_root"] = built
    return finder


def resolve(built, relation: Relation) -> "Related | None":
    """`relation` resolved on `built`'s tree (a check's, read after its run: `kernel.overlaps.measured_by_checks`
    reads a `threads_mate`'s thread so), else None where an end is not in the tree."""
    return _finder(built).resolved(relation)


def _pair(r: "Related") -> frozenset:
    return frozenset((id(r.a), id(r.b)))


def between(built, a, b) -> list:
    """`built`'s resolved relations between `a` and `b` (parts, or ends of them), either way round: each end's part
    `a`'s (or below it) and the other's `b`'s (or below it)."""
    pa, pb = end_part(a), end_part(b)

    def on(part, p) -> bool:
        return part is p or below(p, part)

    return [r for r in relations(built) if (on(r.a, pa) and on(r.b, pb)) or (on(r.a, pb) and on(r.b, pa))]


def of_kind(built, kind: str) -> list:
    """`built`'s resolved relations of `kind`."""
    return [r for r in relations(built) if r.kind == kind]


def of_units(node, a, b) -> list:
    """`node`'s resolved relations between units `a` and `b` (placed children of `node`, or of its flat view: each
    holding one end's part, at any depth), either way round, each as `(Related, flipped)`: `flipped` True where `a`
    holds the relation's end b."""
    out = []
    for r in relations(node):
        if _holds(a, r.a) and _holds(b, r.b):
            out.append((r, False))
        elif _holds(a, r.b) and _holds(b, r.a):
            out.append((r, True))
    return out


def screwed(node, a, b) -> tuple | None:
    """`(its `Engaged`, the threaded unit)` of a thread relation between units `a` and `b` (placed children of
    `node`, or parts at any depth below them) whose threaded end is a modelled thread: a made screw in its tapped hole
    (or nut), which a turn takes out along its axis (`kernel.states.guides`, the build order's thread guide); else
    None."""
    for r in of_kind(node, "thread"):
        e = r.thread
        if e is None or not e.modelled:
            continue
        threaded = end_part(e.threaded)
        tapped = r.b if threaded is r.a else r.a
        for male, female in ((a, b), (b, a)):
            if _holds(male, threaded) and _holds(female, tapped):
                return e, male
    return None


def _holds(unit, part) -> bool:
    return unit.part is part or below(unit.part, part)


# --- finding -----------------------------------------------------------------------------------------------------


@dataclass
class _End:
    """One threaded or tapped end, placed: its part's `node`, the relation end it is (`end`), its `spec`, a world
    `point` and unit `axis` (a tapped end's into it), its span `lo`..`hi` along the axis from `point` (mm; a tapped
    end's from its mouth, `hi` resolved on first use, `_length`), `hole` (a tapped hole's `(Holes, index, number)`),
    `modelled` (a threaded end's thread a true helix) and `local` (a tapped hole's `HoleAxis`, to measure its run)."""

    node: object
    end: object
    spec: object
    point: tuple
    axis: tuple
    lo: float
    hi: float | None
    hole: tuple | None = None
    modelled: bool = False
    local: object = None
    owner: object = None  # a tapped hole's Holes
    run: object = False  # a tapped hole's material run from its face, `(lo, hi)` or None (`_run`; False: unread)
    nut: str | None = None  # a nut's end: "cap" (open at its bearing face only), else "open" (enters either way up)

    @property
    def part(self):
        return self.node.part


def _given(h) -> float | None:
    """A tapped `Holes`' thread length from its mouth as it states it (mm): its `thread_length`, else its depth (its
    own, else its spec's segments'); None for a hole through the material it starts in."""
    if h.spec.thread_length is not None:
        return float(h.spec.thread_length.value)
    return None if h.depth is None else float(h.depth)


def _key(spec) -> tuple:
    return round(spec.major_d.value, 3), round(spec.pitch.value, 4)


def _turned(f: _End) -> _End:
    """A nut's end entered from its other face: its mouth at its far end, its axis turned over."""
    return replace(f, point=tuple(p + f.hi * d for p, d in zip(f.point, f.axis)), axis=tuple(-d for d in f.axis))


def _direction(node, d) -> tuple:
    return _unit(placed(node, d))


class _Finder:
    """The relations of one built tree, found and resolved (`relations`)."""

    def __init__(self, built):
        self.built = built
        self.nodes = {}  # id(part) -> its placed node
        for node in walk(built):
            if node.part.kind != "tool":
                self.nodes.setdefault(id(node.part), node)
        self._threaded: list | None = None
        self._tapped: dict = {}  # key -> its tapped ends (`tapped`)
        self._tapped_keys: set = set()  # the keys `_tapped` holds whole
        self._rays: dict = {}
        self._made: tuple | None = None
        self._checked: dict = {}  # id(a threads_mate) -> (it, its Related)
        self._holders: list | None = None  # the nodes with two children or more

    # the ends ------------------------------------------------------------------------------------------------------

    def threaded(self) -> list:
        """Every threaded end of the tree (`_End`), in tree order."""
        if self._threaded is None:
            out = []
            for node in self.nodes.values():
                part = node.part
                if node.body is None:
                    continue
                if has(part, "threaded"):
                    try:
                        spec = part.thread_spec()
                    except AicadError:  # no thread aicad names
                        continue
                    if spec is None:
                        continue
                    lo, hi = part.thread_span()
                    out.append(_End(node, part, spec, node.to_world((0.0, 0.0, 0.0)),
                                    _direction(node, (0.0, 0.0, 1.0)), lo, hi, modelled=bool(part.modelled)))
                    continue
                for t in part.features:
                    if not isinstance(t, Thread):
                        continue
                    frame = node.drilled.get((t, None))
                    if frame is None:
                        continue
                    out.append(_End(node, t, t.spec, node.to_world(frame.origin), _direction(node, frame.n), 0.0,
                                    float(t.length), modelled=True))
            self._threaded = out
        return self._threaded

    def tapped(self, keys: set) -> dict:
        """Every tapped end of the tree of a thread in `keys` (`_key`), by key: tapped `Holes` instances and nuts.
        Each key's ends are found once, on the first call that asks for it (a declared relation's keys first, the
        found search's after: each key whole)."""
        missing = set(keys) - self._tapped_keys
        if missing:
            for key, ends in self._tapped_of(missing).items():
                self._tapped.setdefault(key, []).extend(ends)
            self._tapped_keys |= missing
        return {k: self._tapped[k] for k in keys if k in self._tapped}

    def _tapped_of(self, keys: set) -> dict:
        out: dict = {}
        for node in self.nodes.values():
            part = node.part
            if node.body is None:
                continue
            if has(part, "nut"):
                try:
                    spec = part.thread_spec()
                except AicadError:  # no thread aicad names
                    continue
                if spec is None or _key(spec) not in keys:
                    continue
                end = part.thread_end()
                lo, hi = part.thread_span()
                out.setdefault(_key(spec), []).append(_End(
                    node, end, spec, node.to_world((0.0, 0.0, lo)), _direction(node, (0.0, 0.0, 1.0)), 0.0,
                    hi - lo, hole=(end, None, 0) if isinstance(end, Holes) else None,
                    nut="cap" if part.spec.style == "cap" else "open"))  # a `nut` is a fastener Nut
                continue
            for h in part.features:
                if not isinstance(h, Holes) or h.spec is None or h.spec.purpose != "tapped":
                    continue
                try:
                    spec = h.spec.thread_spec if h.spec.thread_spec is not None else thread_of(h.spec.item)
                except AicadError:  # a tapped hole with no thread aicad can name: no relation
                    continue
                if _key(spec) not in keys:
                    continue
                try:
                    axes = hole_axes(node, h)
                except ModelError:  # not drilled in this build (a hand-built tree)
                    continue
                given = _given(h)
                for ax in axes:
                    point, direction, _ = hole_as_placed(node, ax)
                    end = h if ax.index is None else FeatureInstance(h, ax.index)
                    out.setdefault(_key(spec), []).append(_End(
                        node, end, spec, point, _unit(direction), 0.0, given,
                        hole=(h, ax.index, ax.number), local=ax, owner=h))
        return out

    def _length(self, f: _End) -> float:
        """A tapped end's length from its mouth (mm): as the hole states it (`_given`: its thread length, else its
        depth), else, for a hole through the material it starts in, that material's run along it (`_run`); a mouth
        sunk more than a pitch below the drilled face (a counterbore) moves the end's `point` down to it; else inf."""
        if f.hi is not None:
            return f.hi
        f.hi = math.inf
        run = self._run(f)
        if run is None:
            return f.hi
        lo, hi = run
        if lo > f.spec.pitch.value:  # its thread starts below a counterbore: the mouth there
            f.point = tuple(p + lo * d for p, d in zip(f.point, f.axis))
            hi -= lo
        f.hi = hi
        return f.hi

    def _run(self, f: _End) -> tuple | None:
        """The material a tapped hole starts in, along its axis from its drilled face (mm, `(lo, hi)`; None where it
        has no `HoleAxis` or body): rays beside the hole, just past its thread's major diameter at `ANGLES` turns
        about it, through its part's body as modelled, the material they cross together from the mouth (a cross hole
        one ray meets is bridged by the others). Read once per end."""
        if f.run is not False:
            return f.run
        f.run = None
        ax = f.local
        if ax is None or f.node.local_body is None:
            return None
        rays = self._rays.get(id(f.node))
        if rays is None:
            rays = self._rays[id(f.node)] = Rays(f.node.local_body.shape)
        lead = 1.0  # from just outside the mouth
        runs = []
        for k in range(ANGLES):
            hits = rays.params(ax.at(-lead, f.spec.major_d.value / 2 + 0.2, 2 * math.pi * k / ANGLES), ax.direction)
            runs += [(hits[i] - lead, hits[i + 1] - lead) for i in range(0, len(hits) - 1, 2)]
        if not runs:
            return None
        runs.sort()
        lo, hi = runs[0]
        for a, b in runs[1:]:
            if a > hi + 1e-6:
                break  # past the material the hole starts in: a through hole stops there
            hi = max(hi, b)
        f.run = (lo, hi)
        return f.run

    def _blind(self, f: _End) -> bool:
        """Whether a tapped hole is blind: drilled to a stated depth that ends inside the material it starts in (its
        drill stops short of the far side, `_run`). A depth that reaches the far side (a plate's thickness) is a
        through hole; a hole with no depth runs through."""
        if f.owner is None or f.owner.depth is None:
            return False
        run = self._run(f)
        return run is None or float(f.owner.depth) < run[1] - DEPTH_TOL

    # matching ------------------------------------------------------------------------------------------------------

    def engaged(self, m: _End, f: _End, least: float | None) -> Engaged | None:
        """`m` (threaded) in `f` (tapped), resolved: one thread, coaxial, their spans overlapping by more than
        `least` (mm; None: any overlap, or none, for a declared pair); else None. A nut is entered from the side `m`
        comes from (its far end along `m`'s axis, the way its thread runs to its tip, is its far face): an open nut
        either way up, a cap nut only at its open end (else None)."""
        if m.part is f.part or mate_fault(m.spec, f.spec) is not None:
            return None
        if abs(_dot(m.axis, f.axis)) < PARALLEL:
            return None
        if f.nut is not None and _dot(m.axis, f.axis) < 0.0:
            if f.nut == "cap":
                return None  # into a cap nut's dome: its thread is open at its bearing face only
            f = _turned(f)
        p0 = m.point if m.lo == 0.0 else tuple(p + m.lo * d for p, d in zip(m.point, m.axis))
        p1 = tuple(p + m.hi * d for p, d in zip(m.point, m.axis))
        if max(_off(f.point, f.axis, p0), _off(f.point, f.axis, p1)) > COAXIAL + 1e-9:
            return None
        s0, s1 = sorted((_dot(_sub(p0, f.point), f.axis), _dot(_sub(p1, f.point), f.axis)))
        if least is not None and (s1 <= 0.0 or s0 >= (f.hi if f.hi is not None else math.inf)):
            return None  # not reaching the mouth, or past a given length: no ray needed
        mouth = f.point
        length = self._length(f)
        if f.point is not mouth:  # the mouth moved down a counterbore: the spans read from there
            s0, s1 = sorted((_dot(_sub(p0, f.point), f.axis), _dot(_sub(p1, f.point), f.axis)))
        lo, hi = max(s0, 0.0), min(s1, length)
        if least is not None and hi - lo <= least:
            return None
        blind = s1 > length + DEPTH_TOL and self._blind(f)  # read only where the thread runs past the tapped one
        return Engaged(f.point, f.axis, f.spec, lo, max(hi, lo), length, f.hole, m.end, m.modelled, s1, blind, s0)

    def found_threads(self) -> list:
        """The found thread relations (§4.1), each `(Relation, Engaged, threaded _End, tapped _End)`. Each threaded
        end is read against its key's tapped ends at once (`_near`: numpy, the parallel, coaxial ones whose span
        meets its own), only those few matched exactly (`engaged`)."""
        males = self.threaded()
        if not males:
            return []
        females = self.tapped({_key(m.spec) for m in males})
        near = {key: _Near(ends) for key, ends in females.items()}
        out = []
        for m in males:
            got_near = near.get(_key(m.spec))
            if got_near is None:
                continue
            for f in got_near.of(m):
                got = self.engaged(m, f, ENGAGE_LEAST)
                if got is None:
                    continue
                r = Relation("thread", m.end, f.end, found=True)
                object.__setattr__(r, "_how", "found")
                object.__setattr__(r, "_source", (f.owner or f.part)._source)
                out.append((r, got, m, f))
        return out

    def declared_thread(self, rel: Relation) -> Engaged | None:
        """A declared thread relation's placed thread: its threaded end in its tapped end, the pair on one axis
        (any overlap), the ends narrowed to the features the relation names; None where they are not."""
        ends = (rel.a, rel.b)
        parts = [end_part(e) for e in ends]
        males = [m for m in self.threaded() if any(m.part is p and _names(e, m) for p, e in zip(parts, ends))]
        if not males:
            return None
        females = self.tapped({_key(m.spec) for m in males})
        best = None
        for m in males:
            for f in females.get(_key(m.spec), ()):
                if not any(f.part is p and _names(e, f) for p, e in zip(parts, ends)) or f.part is m.part:
                    continue
                got = self.engaged(m, f, None)
                if got is not None and (best is None or got.length > best.length):
                    best = got
        return best

    # resolving -----------------------------------------------------------------------------------------------------

    def resolved(self, rel: Relation, thread: Engaged | None = None, frame=None) -> Related | None:
        """`rel` resolved on the tree, else None; `frame` the placed node of the assembly that recorded it (its
        `along` is in that one's axes)."""
        pa, pb = end_part(rel.a), end_part(rel.b)
        na, nb = self.nodes.get(id(pa)), self.nodes.get(id(pb))
        if na is None or nb is None:
            return None  # an end outside this tree (a sub-assembly's own build read alone)
        rounds: tuple = ()
        contacts: tuple = ()
        if rel.kind == "thread" and thread is None:
            thread = self.declared_thread(rel)
        elif rel.kind in ROUND_KINDS:
            rounds = _rounds(na, nb)
        elif rel.kind == "rests":  # a `rests()` solve's contacts, kept by the assembly that solved it
            holder = self.nodes.get(id(vars(pa).get("_owner")))
            contacts = () if holder is None else contacts_of(holder, rel)
        along = None if rel.along is None or frame is None else _direction(frame, rel.along)
        return Related(rel, pa, pb, na, nb, thread, rounds, contacts, along)

    def made(self) -> tuple[list, list]:
        """`(declared, found)`: the relations the parts declare (`Part.relations`), and those found (§4.1) and the
        kits' finders find (§4.3), a pair declared, or related by an earlier finder, left out; made once."""
        if self._made is None:
            declared: list = []
            for node in walk(self.built):
                for rel in node.part.relations:
                    got = self.resolved(rel, frame=node)
                    if got is not None:
                        declared.append(got)
            pairs = {_pair(r) for r in declared}
            found: list = []
            for rel, engaged, m, f in self.found_threads():
                if frozenset((id(m.part), id(f.part))) not in pairs:
                    found.append(Related(rel, m.part, f.part, m.node, f.node, engaged))
            pairs |= {_pair(r) for r in found}
            for finder in _finders():
                for rel in finder(self.built):
                    got = None if frozenset((id(end_part(rel.a)), id(end_part(rel.b)))) in pairs else \
                        self.resolved(rel)
                    if got is not None:
                        found.append(got)
                        pairs.add(_pair(got))
            self._made = (declared, found)
        return self._made

    def checked(self) -> list:
        """The thread relations this run's `threads_mate`s declare (§4.2), each resolved once (by its declaration),
        a pair the parts declare left out."""
        declared = {_pair(r) for r in self.made()[0]}
        if self._holders is None:  # a threads_mate pairs two children
            self._holders = [n for n in walk(self.built) if len(n.children) > 1]
        out = []
        for node in self._holders:
            for d in declared_of(node, ThreadsMate):
                kept = self._checked.get(id(d))
                if kept is None or kept[0] is not d:
                    rel = Relation("thread", d.screw, d.nut)
                    object.__setattr__(rel, "_how", "threads_mate()")
                    object.__setattr__(rel, "_source", d.source)
                    found = self.resolved(rel)
                    if found is not None:
                        found = replace(found, least=least_engagement(d.screw.spec, d.engagement))
                    kept = self._checked[id(d)] = (d, found)  # the declaration kept: its id holds
                if kept[1] is not None and _pair(kept[1]) not in declared:
                    out.append(kept[1])
        return out


class _Near:
    """One thread key's tapped ends as arrays, to find the few a threaded end may be engaged in at once: parallel,
    both ends of its span within `COAXIAL` (and a margin) of the tapped axis, its span reaching the mouth and not
    past a stated length. A superset of what `engaged` keeps: it decides."""

    def __init__(self, ends: list):
        self.ends = ends
        self.point = np.array([f.point for f in ends], dtype=float)
        self.axis = np.array([f.axis for f in ends], dtype=float)
        self.hi = np.array([math.inf if f.hi is None else f.hi for f in ends], dtype=float)

    def of(self, m: _End) -> list:
        p0 = np.array(m.point) + m.lo * np.array(m.axis)
        p1 = np.array(m.point) + m.hi * np.array(m.axis)
        keep = np.abs(self.axis @ np.array(m.axis)) >= PARALLEL - 1e-9
        s = []
        for p in (p0, p1):
            v = p - self.point
            t = np.einsum("ij,ij->i", v, self.axis)
            off = np.linalg.norm(v - t[:, None] * self.axis, axis=1)
            keep &= off <= COAXIAL + 1e-3
            s.append(t)
        s0, s1 = np.minimum(*s), np.maximum(*s)
        keep &= (s1 > -1e-6) & (s0 < self.hi + 1e-6)  # a nut either way up: [0, hi] along its own axis
        return [self.ends[i] for i in np.flatnonzero(keep)]


def _names(end, e: _End) -> bool:
    """Whether a relation's `end` (on `e`'s part) names the threaded or tapped end `e`: the part, a port or a face of
    it (any of its ends); its feature (a screw's own `Thread` among them), or one instance of its pattern feature."""
    if isinstance(end, FeatureInstance):
        return e.hole is not None and e.hole[0] is end.feature and e.hole[1] == end.index
    if isinstance(end, Feature) and not isinstance(end, Part):
        return e.end is end or e.end is e.part or (e.hole is not None and e.hole[0] is end)
    return True


def _rounds(na, nb) -> tuple:
    """The rounds `na` and `nb` share (`connections._overlaps`, radii within `ROUND_TOL`), along a's axes."""
    out = []
    for lo, hi, o, d, _, ra, rb, *_ in _overlaps(na, nb, ROUND_TOL):
        out.append(Round(tuple(float(c) for c in o), tuple(float(c) for c in d), float(ra), float(rb), float(lo),
                         float(hi)))
    return tuple(out)


def _finders() -> list:
    """Every registered kit's relation finders, in the kits' load order, each a callable `finder(built)`."""
    return [function(f) if isinstance(f, str) else f for kit in kits() for f in kit.relation_finders]


__all__ = ["Engaged", "Related", "Round", "between", "of_kind", "of_units", "relations", "resolve", "screwed"]
