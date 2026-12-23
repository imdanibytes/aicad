"""Naming the edges a fillet or chamfer fails on (L1 spec §5). OCCT says which contour of a fillet failed (and its
`StripeStatus` can segfault, OCCT-002) and nothing at all for a chamfer (OCCT-041), so on a failure, and only then,
aicad retries. First the whole set again, as a trial: if that builds, what failed came after the build (naming the
new faces), and the edges are not blamed. Then edge by edge, to name each edge that fails alone; then the edges
that work alone, together, halving a set that fails until each piece works (those fail only together, and are
reported so: OCCT-041, an edge can fail alone and work among its neighbours); then it bisects the size on a 0.01mm
grid, at most 8 tries, for the largest that works on every edge. The edges that work are offered as code to paste,
one feature per face pair (`edges_between` takes one pair), checked by one more build. Every build counts toward
`MAX_OPS` and the time toward `MAX_SECONDS`, the bisection's share kept back from the edges; past either, the
report says so and gives what it found. The builds are the op's own (`ops.chamfer(..., trial=True)`), so a crash
in one is in the frames the fuzz harness knows (`tests/kernel/fuzz_isolation.py` `KNOWN_SITES`)."""
import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap

from aicad.core.features import _EdgeFeature
from aicad.diagnostics import coord_text, point_text
from aicad.kernel.explain import face_name
from aicad.kernel.faces import FaceKey
from aicad.kernel.history import shapes_of
from aicad.refs.tags import display_role, most_specific

MAX_OPS = 64  # builds per failure (spec §5)
MAX_TRIES = 8  # bisection steps for the size (spec §5)
MAX_SECONDS = 10.0  # wall-clock time per failure: a heavy body's builds would reach the worker's timeout first
GRID = 0.01  # mm: the sizes the bisection tries
_EDGE_SHARE = 0.75  # of `MAX_SECONDS`, what the edges may use before the bisection
SHOWN = 6  # failing edges named in full, then "and N more"
_clock = time.monotonic  # replaced in tests


@dataclass(frozen=True)
class EdgeInfo:
    """One edge: its midpoint (by parameter, in the part's own frame), its length and the two faces it joins."""

    mid: tuple[float, float, float]
    length: float
    faces: tuple[str, str]
    codes: tuple = (None, None)  # each face as the part's own code names it (`self.body.top`), or None

    def text(self) -> str:
        return f"{point_text(self.mid)}, {coord_text(self.length)}mm long, between {self.faces[0]} and {self.faces[1]}"


@dataclass
class EdgeReport:
    """What the retries found (see the module docstring)."""

    total: int
    failing: list = field(default_factory=list)  # EdgeInfo: each fails alone
    together: list = field(default_factory=list)  # lists of EdgeInfo: each list fails only together
    untried: int = 0  # edges the cap left untried
    works: float | None = None  # the largest size tried that works on every edge
    smallest_failed: float | None = None  # the smallest size tried that did not
    leave_out: list = field(default_factory=list)  # (a, b): code for each face pair whose every edge works
    ops: int = 0
    capped: bool = False
    kept: int = 0  # edges the `leave_out` pairs hold
    working: int = 0  # edges known to work
    rewrite: tuple | None = None  # (kind, name, size): the feature as its code reads, `("Chamfer", "rim", "0.4")`
    builds: bool = False  # the whole set built when retried: the failure came after the build
    timed_out: bool = False  # stopped by `MAX_SECONDS`, not `MAX_OPS`

    def text(self, head: str, cause: str | None) -> str:
        n = self.total
        edges = f"edge{'' if n == 1 else 's'}"
        if self.builds:
            return (f"{head}" + (f": {cause}" if cause else "") + f"; it builds on all {n} {edges} when retried, so "
                    "the edges are not at fault: what failed came after the build, naming the new faces (an aicad bug)")
        k = len(self.failing) + sum(len(group) for group in self.together)
        named = "; ".join(e.text() for e in self.failing[:SHOWN])
        if len(self.failing) > SHOWN:
            named += f"; and {len(self.failing) - SHOWN} more"
        on = f"on {k} of {n} {edges}" if k else f"on {n} {edges}"  # nothing found before the cap
        parts = [f"{head} {on}" + (f": {named}" if named else "")]
        for group in self.together:
            parts.append(f"these {len(group)} fail only together: " + "; ".join(e.text() for e in group[:SHOWN]))
        if cause:
            parts.append(cause)
        if self.works is not None:
            parts.append(f"{coord_text(self.works)}mm works on all {n}")
        elif self.smallest_failed is not None:
            parts.append(f"no size down to {coord_text(self.smallest_failed)}mm works on all {n}")
        if self.leave_out and self.rewrite is not None:
            parts.append(self._keep_text())
        text = "; ".join(parts)
        if self.capped:
            untried = f": {self.untried} edges not tried" if self.untried else ""
            if self.timed_out:
                text += f" (stopped after {MAX_SECONDS:g}s, {self.ops} operations{untried})"
            else:
                text += f" (stopped at {MAX_OPS} operations{untried})"
        return text

    def _keep_text(self) -> str:
        """The working edges as code to paste in place of the feature: `edges_between` takes one face pair, so
        several pairs are one feature each."""
        kind, name, size = self.rewrite
        some = f"the {self.working}" if self.kept == self.working else f"{self.kept} of the {self.working}"
        what = f"{some} edge that works" if self.working == 1 else f"{some} edges that work"
        if len(self.leave_out) == 1:
            (a, b), = self.leave_out
            return f"or keep {what}: self.{name} = {kind}({size} * mm, edges_between=({a}, {b}))"
        pairs = ", ".join(f"({a}, {b})" for a, b in self.leave_out)
        return (f"or keep {what}, one {kind} per face pair in place of self.{name}: for i, (a, b) in "
                f"enumerate(({pairs})): self.add(f\"{name}_{{i}}\", {kind}({size} * mm, edges_between=(a, b)))")


def named_tags(feature) -> tuple:
    """The face tags a fillet or chamfer `feature` picks its edges by (`edges_of`, `edges_between`): the name a
    face carrying several tags goes by in its report (the rim of a body whose bosses' tops merged into its top is
    the body's top, as the feature named it). Empty for a feature that is not one (a kernel test's string)."""
    if not isinstance(feature, _EdgeFeature):
        return ()
    refs = [*(feature.edges_of or ()), *(ref for side in feature.sides for ref in side)]
    tags = []
    for ref in refs:
        try:
            tags.append(ref.tag)
        except AttributeError:  # no ref, or one with no plain tag (a selector)
            continue
    return tuple(tags)


def _rewrite(feature, size: float) -> tuple | None:
    """`(kind, name, size)` of a fillet or chamfer assigned in a part (`self.rim = Chamfer(...)`), else None."""
    name = getattr(feature, "name", None)
    if getattr(feature, "edges_of", None) is None and getattr(feature, "edges_between", None) is None:
        return None
    if not isinstance(name, str) or getattr(feature, "owner", None) is None:
        return None
    return type(feature).__name__, name, f"{size:g}"


def _code(tag, feature) -> str | None:
    """`tag` as the code of `feature`'s part names it: `self.body.top`, `self.upper.side["-u"]`,
    `self.pilots[0].wall`; None for a tag that code cannot name so (a derived face's, another part's)."""
    if tag is None or tag.source is not None:
        return None
    node, owner = tag.feature, getattr(feature, "owner", None)
    if owner is None or getattr(node, "owner", None) is not owner or not isinstance(getattr(node, "name", None), str):
        return None
    role = display_role(node, tag.role, tag.key)
    if role is None:
        role = tag.role if tag.key is None else f'{tag.role}["{tag.key}"]' if isinstance(tag.key, str) \
            else f"{tag.role}[{tag.key}]"
    return f"self.{node.name}{'' if tag.index is None else f'[{tag.index}]'}.{role}"


def _face(table, face, named: tuple, feature) -> tuple:
    """`(is named, name, code)` of `face`: by its tag among `named` when it has one, else `face_name`."""
    tags = table.faces.get(FaceKey(face), ())
    chosen = most_specific([t for t in tags if any(q.matches(t) for q in named)])
    if chosen is not None:
        return True, str(chosen), _code(chosen, feature)
    best = most_specific(tags)
    return False, face_name(table, face) or "(untagged)", _code(best, feature)


def edge_info(edge, table, ancestors, named: tuple, feature) -> EdgeInfo:
    curve = BRepAdaptor_Curve(edge)
    p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(edge, props)
    faces = [_face(table, f, named, feature) for f in shapes_of(ancestors.FindFromKey(edge))][:2]
    while len(faces) < 2:
        faces.append((False, "(untagged)", None))
    faces.sort(key=lambda f: (not f[0], f[1]))  # the face the feature named first
    return EdgeInfo((p.X(), p.Y(), p.Z()), props.Mass(), (faces[0][1], faces[1][1]), (faces[0][2], faces[1][2]))


def edge_report(target, edges: list, size: float, works: Callable[[list, float], bool],
                feature=None) -> EdgeReport:
    """Retry a failed fillet or chamfer `feature` of `size` on `edges` of `target` (a `TaggedShape`), each build
    one call of `works(edges, size) -> bool`; a face is named by the tag the feature picked its edges by when it
    carries one (`named_tags`). See the module docstring."""
    named = named_tags(feature)
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    infos = [edge_info(e, target.table, ancestors, named, feature) for e in edges]
    report = EdgeReport(total=len(edges))
    reserve = min(MAX_TRIES, MAX_OPS // 2)  # builds kept back for the size
    start = _clock()
    every = list(range(len(edges)))

    def trial(indices: list[int], s: float, phase: bool = False) -> bool | None:
        """One build, or None past the cap (`phase`: the edges' share of it)."""
        if report.ops >= MAX_OPS - (reserve if phase else 0):
            report.capped = True
            return None
        if _clock() - start >= MAX_SECONDS * (_EDGE_SHARE if phase else 1.0):
            report.capped = report.timed_out = True
            return None
        report.ops += 1
        return works([edges[i] for i in indices], s)

    if trial(every, size, True):
        report.builds = True
        return report
    bad: list[int] = []
    alone: list[int] = []  # each works alone
    together: list[list[int]] = []
    untried: list[int] = []

    def search(group: list[int], known_to_fail: bool) -> None:
        if not known_to_fail:
            ok = trial(group, size, True)
            if ok is None:
                untried.extend(group)
                return
            if ok:
                return
        if len(group) == 1:
            bad.append(group[0])
            return
        before = len(bad) + len(together) + len(untried)
        half = len(group) // 2
        search(group[:half], False)
        search(group[half:], False)
        if len(bad) + len(together) + len(untried) == before:  # each half works: they fail only together
            together.append(group)

    for i in every:
        ok = trial([i], size, True)
        if ok is None:
            untried.append(i)
        else:
            (alone if ok else bad).append(i)
    if not untried:
        if not bad:
            search(alone, True)  # every edge works alone, yet not all of them
        elif alone:
            search(alone, False)
    if not untried:
        _leave_out(report, infos, alone, together, feature, size, lambda kept: trial(kept, size, True))
    lo, hi = 0.0, size
    for _ in range(MAX_TRIES):
        mid = round(math.floor((lo + hi) / 2 / GRID + 1e-9) * GRID, 6)
        if mid <= lo + 1e-9:
            break
        ok = trial(every, mid)
        if ok is None:
            break
        if ok:
            lo, report.works = mid, mid
        else:
            hi = mid
    report.smallest_failed = hi if hi < size else None
    bad.sort()
    report.failing = [infos[i] for i in bad]
    report.together = [[infos[i] for i in group] for group in together]
    report.untried = len(untried)
    return report


def _leave_out(report: EdgeReport, infos: list, alone: list, together: list, feature, size: float, check) -> None:
    """The face pairs whose every edge works, as code (`EdgeReport.leave_out`), when the feature can be rewritten
    and the edges they hold build together at `size` (one more build, `check(kept)`, unless the search already
    built that very set)."""
    rewrite = _rewrite(feature, size)
    grouped = {i for group in together for i in group}
    working = [i for i in alone if i not in grouped]
    if rewrite is None or not working or len(working) == len(infos):
        return
    pairs: dict = {}
    for i, info in enumerate(infos):
        pairs.setdefault(info.codes, []).append(i)
    ok = set(working)
    offered = [(codes, members) for codes, members in pairs.items() if None not in codes and set(members) <= ok]
    kept = sorted(i for _, members in offered for i in members)
    if not kept:
        return
    if (together or kept != sorted(alone)) and not check(kept):
        return
    report.leave_out = [codes for codes, _ in offered]
    report.kept, report.working, report.rewrite = len(kept), len(working), rewrite
