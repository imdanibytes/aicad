"""`threads_mate` measured (G2a spec §2.3): on the placed assembly, the screw's `Thread` and the nut's tapped
hole are of one thread and coaxial (analytic: the thread's recorded frame, the hole's drilled one), engaged at least
0.8·d along the axis (the thread's span against the nut's material, read along a ray beside the hole), and clear
of each other over a window of a turn: the screw rotated rigidly about its thread's axis at 36 phases
(`TopoDS_Shape.Moved`, G1's `RigidSweep` way: never rebuilt, never a boolean), the distance read between only the
faces each thread made (a head pressed on the nut does not count), `BRepExtrema_DistShapeShape` threaded (7.3s
against 53s single-threaded for an M10 pair, G2a planning; only `Value()` is read, so the threads' order of
solutions does not matter). A failure names where the nut is met at its worst phase in the checking part's frame,
on the face holding it (`measure.face_at`, L1)."""
import math
from dataclasses import dataclass

from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.checks import FAIL, PASS
from aicad.core.graph import EncapsulationError
from aicad.core.units import Bound, deg, mm
from aicad.kernel.faces import FaceKey
from aicad.kernel.hole_checks import Rays, _move, _off_axis, _shown, _world, hole_axes
from aicad.kernel.measure import _compound, _local_text, face_at
from aicad.kernel.threads import form_for
from aicad.process import process_of
from aicad.profile import active_profile
from aicad.refs.tags import face_label
from aicad.thread.spec import thread_of

PHASES = 36
STEP = 360.0 / PHASES  # deg
WINDOW = 20.0  # deg: the least zero-overlap window (spec §2.3)
COAXIAL = 0.05  # mm (spec §2.3)
ENGAGEMENT = 0.8  # of d: aicad's judgement for printed nuts, typical (spec §2.3)
CLEAR = 1e-6  # mm: closer is touching, a clash (as RigidSweep's `clear`)
PARALLEL = 1 - 1e-9


@dataclass(frozen=True)
class Outcome:
    """What `threads_mate` measured, for `kernel.measure._result`."""

    status: str
    message: str
    measured: object = None
    expected: object = None
    location: tuple | None = None
    code: str | None = None


def _child(node, feature, what: str, decl):
    """The direct child of `node` whose own feature `feature` is (a child part's, or a placed pattern instance's)."""
    part = feature.owner
    child = node.children.get(part.name) if part is not None and part.owner is node.part else None
    if child is None:
        raise EncapsulationError(f"threads_mate {what}: {feature.path} is not a feature of a direct child of "
                                 f"{node.part.path}: pass a child's feature, as self.screw.thread or "
                                 f"self.nut.tapped, in the checks() of the assembly holding both parts",
                                 path=node.part.path, source=decl.source)
    return child


def _faces_of(built, feature) -> list:
    """The faces of `built`'s placed body that `feature` made (its tags), each once."""
    return [key.face for key, tags in built.body.table.faces.items() if any(t.feature is feature for t in tags)]


def _direction(built, d) -> tuple:
    """A direction in `built`'s own frame, as placed."""
    if built.placement is None:
        return tuple(d)
    v = gp_Vec(*d).Transformed(built.placement)
    return (v.X(), v.Y(), v.Z())


def _runs(flags: list[bool], value: bool) -> tuple[int, int]:
    """The longest cyclic run of `value` in `flags`: (its length, the index of its middle)."""
    n = len(flags)
    if all(f == value for f in flags):
        return n, 0
    best, best_mid = 0, 0
    start = next(i for i in range(n) if flags[i] != value)  # a run cannot wrap past this
    run = 0
    for k in range(1, n + 1):
        i = (start + k) % n
        run = run + 1 if flags[i] == value else 0
        if run > best:
            best, best_mid = run, (i - run // 2) % n
    return best, best_mid


def _distance(screw, nut, axis, angle: float, *, solutions: bool = False):
    """The screw's faces turned by `angle` (deg) about `axis` against the nut's: the distance (None: OCCT did not
    finish), and with `solutions` the first closest point on the nut too."""
    trsf = gp_Trsf()
    trsf.SetRotation(axis, math.radians(angle))
    dist = BRepExtrema_DistShapeShape()
    dist.SetMultiThread(True)
    dist.LoadS1(screw.Moved(TopLoc_Location(trsf)))
    dist.LoadS2(nut)
    dist.Perform()
    if not dist.IsDone():
        return (None, None) if solutions else None
    if not solutions:
        return dist.Value()
    q = dist.PointOnShape2(1) if dist.NbSolution() >= 1 else None
    return dist.Value(), None if q is None else (q.X(), q.Y(), q.Z())


def measure_threads_mate(node, decl) -> Outcome:
    """`decl` (a `ThreadsMate`) on `node`'s placed children: one thread; coaxial; engaged; then the 36 phases of
    the screw searched for the longest run of clear phases, which must span at least `WINDOW`."""
    screw, nut = decl.screw, decl.nut
    s_built, n_built = _child(node, screw, "screw", decl), _child(node, nut, "nut", decl)
    t = screw.spec
    h = nut.spec.thread_spec if nut.spec.thread_spec is not None else thread_of(nut.spec.item)
    if (t.designation, t.hand) != (h.designation, h.hand):
        return Outcome(FAIL, f"the screw is {t.label} and the nut {h.label}: they mate only on one thread; give both "
                             f"{t.label}")
    profile = active_profile()
    n_process = process_of(nut.owner, profile).value
    n_form = nut.spec.resolve(n_process, profile).thread
    if n_form is None:
        return Outcome(FAIL, f"{nut.path} is a cosmetic tapped hole on a {n_process} part (the tap drill, its thread "
                             f"only metadata): there is no thread to mate; give hole.tapped(..., modelled=True)")
    s_form = form_for(screw, external=True)
    frame = s_built.drilled[(screw, None)]
    sp, sd = s_built.to_world(frame.origin), _direction(s_built, frame.n)
    hp, hd, ha = min((_world(n_built, a) for a in hole_axes(n_built, nut)), key=lambda w: _off_axis(sp, sd, w[0]))
    cos = sum(a * b for a, b in zip(sd, hd))
    if abs(cos) < PARALLEL:
        return Outcome(FAIL, f"{t.label}: the nut's hole {ha.name(nut)} is "
                             f"{math.degrees(math.acos(max(-1.0, min(1.0, abs(cos))))):.1f}deg off the screw's axis: "
                             f"turn the nut to line its hole up with the screw", None, None, hp)
    off = _off_axis(sp, sd, hp)
    if off > COAXIAL + 1e-9:
        move = _move(node, sp, sd, hp)
        return Outcome(FAIL, f"{t.label}: the nut's hole {ha.name(nut)} is {off:.2f}mm off the screw's axis (at most "
                             f"{COAXIAL:g}mm): move {n_built.part.path} by {_shown(tuple(-c for c in move))} onto it",
                       round(off, 6) * mm, Bound("<=", COAXIAL * mm), hp)
    # the nut's material along the hole: a ray parallel to the axis, just outside the countersinks' mouth
    reach = n_form.crest_r + t.pitch.value + 0.1
    start = tuple(p - d + reach * u for p, d, u in zip(hp, hd, _direction(n_built, ha.u)))
    crossings = Rays(n_built.body.shape).params(start, hd)
    span = (crossings[0] - 1.0, crossings[1] - 1.0) if len(crossings) >= 2 else (0.0, 0.0)
    a = sum((s - p) * d for s, p, d in zip(sp, hp, hd))
    b = a + screw.length * cos
    engaged = max(0.0, min(max(a, b), span[1]) - max(min(a, b), span[0]))
    need = ENGAGEMENT * t.major_d.value
    if engaged < need - 1e-6:
        return Outcome(FAIL, f"{t.label} engages {engaged:.1f}mm of the nut, under {need:g}mm (0.8·d, typical for a "
                             f"printed nut): a longer thread, or a thicker nut (thread.nut_hex(t) is ISO 4032's)",
                       round(engaged, 6) * mm, Bound(">=", need * mm), hp)
    s_faces, n_list = _compound(_faces_of(s_built, screw)), _faces_of(n_built, nut)
    n_faces = _compound(n_list)
    axis = gp_Ax1(gp_Pnt(*sp), gp_Dir(*sd))
    clear = []
    for k in range(PHASES):
        value = _distance(s_faces, n_faces, axis, k * STEP)
        clear.append(value is not None and value > CLEAR)
    run, _ = _runs(clear, True)
    window = 360.0 if run == PHASES else max(run - 1, 0) * STEP
    n_clear = sum(clear)
    expected = Bound(">=", WINDOW * deg)
    if window >= WINDOW - 1e-9:
        return Outcome(PASS, f"{t.label}: coaxial within {off:.2f}mm, engaged {engaged:.1f}mm (>= {need:g}mm, 0.8·d, "
                             f"typical), clear over {window:g}deg of a turn ({n_clear} of {PHASES} phases)",
                       window * deg, expected, hp)
    # the worst phase: the middle of the longest overlapping run (a distance cannot rank overlaps), and where the
    # screw meets the nut there, in the checking part's frame, on the face holding it (L1)
    _, worst = _runs(clear, False)
    _, met = _distance(s_faces, n_faces, axis, worst * STEP, solutions=True)
    table = n_built.body.table.faces
    at = (f"overlapping at every phase, at {worst * STEP:g}deg" if n_clear == 0 else
          f"overlapping at {PHASES - n_clear}, worst at {worst * STEP:g}deg")
    where = at if met is None else (
        f"{at} meeting the nut at {_local_text(node, met)} on "
        f"{face_at(met, n_list, lambda f: face_label(table.get(FaceKey(f), ())), nut.path)}")
    delta = s_form.clearance + n_form.clearance
    flank = math.radians(t.flank_angle.value)
    add = max(0.0, (t.pitch.value * (WINDOW + STEP) / 360 / (2 * math.tan(flank)) - delta) / 2)
    add = math.ceil(add * 100 - 1e-9) / 100
    return Outcome(FAIL, f"{t.label}: no zero-overlap window of {WINDOW:g}deg in a turn of the screw: clear over "
                         f"{window:g}deg ({n_clear} of {PHASES} phases), {where}; add about {add:.2f}mm a side of "
                         f"clearance ([fits] thread, {delta / 2:g}mm a side now; 0.2mm suits FDM)", window * deg,
                   expected, met if met is not None else hp, code="threads-interfere")
