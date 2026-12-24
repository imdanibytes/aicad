"""`threads_mate` measured (G2a spec §2.3) on the placed assembly, in this order:

1. **One thread, a modelled nut, coaxial** (analytic: the thread's recorded frame, the hole's drilled one).
2. **Radial engagement**: the screw's crest at least a quarter of the basic thread depth over the nut's bore (aicad's
   judgement, typical; below it a turn finds them clear, the threads holding nothing).
3. **Axial engagement**, at least 0.8·d: the thread's span along the axis against the tapped hole's, read from the
   hole's own faces along the axis (the hole as cut, its countersinks included; never a ray beside it, which a slim
   nut's walls or a pocket would miss).
4. **A zero-overlap window**: the screw rotated rigidly about its thread's axis at 36 phases (`TopoDS_Shape.Moved`,
   G1's `RigidSweep` way: never rebuilt, never a boolean). The search reads the distance between every face of the
   screw part reaching into the hole's span and every face of the nut part reaching into the span of the thread or
   the hole, so a plain shank in the nut is measured too. A face that only lies on the span's end plane (a head
   seated on the nut) is not. `BRepExtrema_DistShapeShape` is threaded: 7.3s against 53s for an M10 pair (G2a
   planning). Only `Value()` is read, so the threads' order of solutions does not matter.

A machined pair (neither part printed) is two basic profiles with no axial play: it is checked by tolerance class
instead (6g/6H metric, 7e/7H Tr), on its designation, its axis and its axial engagement, the nut cosmetic or
modelled, and the least clearance its class leaves is reported (`class_clearance`). A
full turn found clear passes only because radial engagement was proved first: threads that do not engage are clear
at every phase.

Pre-search failures carry `threads-misfit`, the search's `threads-interfere`. A failure names the **worst phase**,
the middle of the longest overlapping run, not the worst overlap: a distance cannot rank overlaps, and spec §2.3's
"worst overlap" is read so (a recorded deviation, Task 5 fix round 1). It also says where the screw meets the nut
there, in the checking part's frame and on the face holding it (`measure.face_at`, L1). The fix is given per
part's process. On FDM it is `[fits] thread`, a side when both parts are printed and all on the printed one when
only one is. A machined pair's modelled basic profiles always touch: they are toleranced by class, never by
`[fits] thread`."""
import math

from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.Bnd import Bnd_Box
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Ax1, gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.checks import FAIL, PASS
from aicad.core.graph import EncapsulationError
from aicad.core.relations import below
from aicad.core.units import Bound, deg, mm
from aicad.kernel.faces import FaceKey, faces_of
from aicad.hole.kernel.hole_checks import HoleOutcome, _move, _off_axis, _shown, hole_as_placed, hole_axes
from aicad.kernel.common import compound
from aicad.kernel.measure import local_text, face_at
from aicad.kernel.measure.distance import solution_pairs
from aicad.thread.kernel.threads import form_for
from aicad.kernel.units import resolve
from aicad.process import process_of, processes
from aicad.profile import active_profile
from aicad.refs.tags import face_label
from aicad.thread.spec import GAUGED, INCH, NH, TAPER_NOTE, UNF, mate_fault, thread_of, unified_allowance

PHASES = 36
STEP = 360.0 / PHASES  # deg
WINDOW = 20.0  # deg: the least zero-overlap window (spec §2.3)
COAXIAL = 0.05  # mm (spec §2.3)
ENGAGEMENT = 0.8  # of d: aicad's judgement for printed nuts, typical (spec §2.3)
RADIAL = 0.25  # of the basic thread depth: the least radial overlap of crest over bore, aicad's judgement, typical
CLEAR = 1e-6  # mm: closer is touching, a clash (as RigidSweep's `clear`)
INSIDE = 1e-3  # mm: a face reaches into a span when it passes the span's end planes by more than this
PARALLEL = 1 - 1e-9
NUT_HEX = " (thread.nut_hex(t) is ISO 4032's)"
MISFIT = "threads-misfit"
INTERFERE = "threads-interfere"


def _child(node, feature, what: str, decl):
    """The node of the part whose own feature `feature` is: a direct child (or a placed pattern instance), or a part
    exported up to one (A1, refused naming the port to add when it is not); a part outside `node`, or its own, is
    refused with this check's own advice."""
    part = feature.owner
    child = None
    if part is not None and part.owner is node.part:
        child = node.children.get(part.name)
    elif part is not None and part is not node.part and below(node.part, part):
        child = resolve(node, part, decl)
    if child is None:
        raise EncapsulationError(f"threads_mate {what}: {feature.path} is not a feature of a direct child of "
                                 f"{node.part.path}: pass a child's feature, as self.screw.thread or "
                                 f"self.nut.tapped, in the checks() of the assembly holding both parts",
                                 path=node.part.path, source=decl.source)
    return child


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


def _placed(built, frame: gp_Trsf) -> list:
    """`(face, lo, hi, r, far)` for each face of `built`'s placed body: its extent along the screw's axis, and its
    least and most distance from it (of its box in the axis frame `frame`: tight for planes, cylinders and cones;
    `far` the box's farthest corner, never under the face's)."""
    loc = TopLoc_Location(frame)
    out = []
    for face in faces_of(built.body.shape):
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(face.Moved(loc), box, False, False)
        if box.IsVoid():
            continue
        lo, hi = box.CornerMin(), box.CornerMax()
        x0, y0, z0, x1, y1, z1 = lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z()
        dx, dy = (0.0 if lo <= 0 <= hi else min(abs(lo), abs(hi)) for lo, hi in ((x0, x1), (y0, y1)))
        out.append((face, z0, z1, math.hypot(dx, dy), math.hypot(max(abs(x0), abs(x1)), max(abs(y0), abs(y1)))))
    return out


def _within(lo: float, hi: float, span: tuple) -> bool:
    return hi > span[0] + INSIDE and lo < span[1] - INSIDE


def _distance(screw, nut, axis, angle: float):
    """The screw's faces turned by `angle` (deg) about `axis` against the nut's: `(distance, point on the screw
    turned back to as placed, point on the nut)`; `(None, None, None)` when OCCT did not finish."""
    trsf = gp_Trsf()
    trsf.SetRotation(axis, math.radians(angle))
    dist = BRepExtrema_DistShapeShape()
    dist.SetMultiThread(True)
    dist.LoadS1(screw.Moved(TopLoc_Location(trsf)))
    dist.LoadS2(nut)
    dist.Perform()
    if not dist.IsDone():
        return None, None, None
    found = solution_pairs(dist, trsf.Inverted()) if dist.NbSolution() >= 1 else []
    if not found:  # the same tied pair on every machine, whatever order OCCT's threads listed them in
        return dist.Value(), None, None
    return dist.Value(), *found[0]


def _turn(angle: float) -> float:
    """A thread's turn (deg) in (-180, 180], to 0.01deg: what `Thread(...).on(face, turn=)` takes. The screw turned
    by a phase about its thread's axis (the thread frame's n) is its thread built that much further round."""
    out = round(math.remainder(angle, 360.0), 2) + 0.0
    return 180.0 if out == -180.0 else out


def _label_of(built, fallback: str):
    table = built.body.table.faces
    return lambda f: face_label(table.get(FaceKey(f), ())) or fallback


def _printed(s_process: str, n_process: str) -> tuple[str | None, str]:
    """Which side `[fits] thread` acts on: `"both"` (a side each), `"screw"` or `"nut"` (only the printed one: its
    process's threads `printed`, `aicad.process.ThreadRules`), or None (neither printed); and, for one side, what the
    clause says of the other."""
    every = processes()
    s_fdm, n_fdm = every[s_process].threads.printed, every[n_process].threads.printed
    if s_fdm and n_fdm:
        return "both", ""
    if s_fdm:
        return "screw", f": it thins only the printed screw; the {n_process} nut takes the basic profile"
    if n_fdm:
        return "nut", f": it widens only the printed nut; the {s_process} screw takes the basic profile"
    return None, ""


def _need(t, engagement) -> tuple[float, str]:
    """The least axial engagement (mm) and why: `threads_mate(engagement=)` where a strength check sets it, else
    0.8·d (typical)."""
    if engagement is not None:
        return engagement.value, "threads_mate(engagement=), the joint's own strength check"
    if t.tapered:  # a sealing taper engages at least to its gauge plane (R) or hand-tight (NPT)
        return t.gauge_length.value, TAPER_NOTE[t.family]
    return ENGAGEMENT * t.major_d.value, "0.8·d, typical"


def _engaged(screw, nut, s_built, n_built, sp, sd, hp, machined=False, engagement=None):
    """Step 3, axial engagement: `(s_faces, n_faces, span, engaged, failure)`, the two parts' faces in the screw's
    axis frame, the tapped hole's span along it (read from the hole's own faces: the countersinks, the tap drill of a
    cosmetic thread or a modelled thread's flanks), the length engaged, and the failing `Outcome` under 0.8·d."""
    t = screw.spec
    axis_frame = gp_Trsf()
    axis_frame.SetTransformation(gp_Ax3(gp_Pnt(*sp), gp_Dir(*sd)))  # world -> the screw's axis frame
    s_faces, n_faces = _placed(s_built, axis_frame), _placed(n_built, axis_frame)
    near = t.major_d.value / 2 + t.pitch.value + 0.5  # the countersinks' mouth: the hole's own faces lie inside it
    hole = [(lo, hi) for f, lo, hi, r, _ in n_faces
            if r <= near and any(tag.feature is nut for tag in n_built.body.table.faces.get(FaceKey(f), ()))]
    span = (min(lo for lo, _ in hole), max(hi for _, hi in hole)) if hole else (0.0, 0.0)
    engaged = max(0.0, min(screw.length, span[1]) - max(0.0, span[0]))
    need, why = _need(t, engagement)
    if engaged < need - 1e-6:
        return s_faces, n_faces, span, engaged, HoleOutcome(
            FAIL, f"{t.label} engages {engaged:.1f}mm of the nut, under {need:g}mm ({why}"
                  f"{'' if machined or engagement is not None or t.tapered else ' for a printed nut'}): a longer "
                  f"thread, or a {'deeper socket' if t.tapered else 'thicker nut'}"
                  f"{NUT_HEX if t.family == 'metric' else ''}",
            round(engaged, 6) * mm, Bound(">=", need * mm), hp, MISFIT)
    return s_faces, n_faces, span, engaged, None


def class_clearance(spec) -> tuple[str, str, float]:
    """`(screw class, nut class, least clearance on the pitch diameter, mm)` of a machined pair: 6g/6H metric (ISO
    965-1: es = -(15 + 11P)µm for g, EI = 0 for H), 7e/7H trapezoidal (es = -(50 + 11P)µm for e, ISO 965-1's
    formula, which ISO 2903's Tr table follows within a micron; typical); A for G (ISO 228-1, no deviation); 2A/2B for
    NH (ASME B1.20.7: 2A's allowance); none for a sealing taper (ISO 7-1, NPT: `("", "", 0.0)`, gauged instead)."""
    p = spec.pitch.value
    if spec.family == "metric":
        return "6g", "6H", (15 + 11 * p) / 1000
    if spec.family == "pipe":  # ISO 228-1: neither class A nor the internal thread has a fundamental deviation
        return "A", "ISO 228-1", 0.0
    if spec.family == "nh":  # ASME B1.20.7: class 2A's allowance (0.010in at 3/4-11.5 NH), 2B's none
        return "2A", "2B", NH[spec.size][2] * INCH
    if spec.family == "unified":  # ASME B1.1: class 2A's allowance on the pitch diameter, 2B's none
        row = UNF.get(spec.size) if spec.designation.endswith("UNF") else None
        return "2A", "2B", (row[1] if row else unified_allowance(spec.major_d.value / INCH, p / INCH)) * INCH
    if spec.family in GAUGED:  # ISO 7-1, ASME B1.20.1: no class; a taper's flanks meet, gauged at the gauge plane
        return "", "", 0.0
    return "7e", "7H", (50 + 11 * p) / 1000


def _by_class(node, screw, nut, s_built, n_built, sp, sd, hp, off, engagement=None) -> HoleOutcome:
    """A machined pair (neither part printed): checked by tolerance class, not by a turn of the modelled profiles.
    Their basic profiles touch (no axial play), and on the drawing a class parts them: the screw's fundamental
    deviation below the nut's, never below zero. So the check is the designation, the axis (done) and the
    engagement along it; the nut may be cosmetic (a tap drill), as a machined nut is drawn."""
    t = screw.spec
    *_, engaged, short = _engaged(screw, nut, s_built, n_built, sp, sd, hp, machined=True, engagement=engagement)
    if short is not None:
        return short
    need, why = _need(t, engagement)
    if t.family in GAUGED:  # a sealing pair (R into Rc or Rp, NPT into NPT): by its standard, no class deviation
        h = nut.spec.thread_spec
        pair = f"{t.label} into {h.label}" if h is not None and h.label != t.label else t.label
        return HoleOutcome(PASS, f"{pair}: machined, a sealing pipe thread mating by its standard (no class: "
                             f"{GAUGED[t.family]}; seal it with PTFE tape or a thread sealant): coaxial within "
                             f"{off:.2f}mm, engaged {engaged:.1f}mm (>= {need:g}mm, {why})",
                       round(engaged, 6) * mm, Bound(">=", need * mm), hp)
    s_class, n_class, least = class_clearance(t)
    return HoleOutcome(PASS, f"{t.label}: machined, mating by class {s_class}/{n_class} (put it on the drawing): coaxial "
                         f"within {off:.2f}mm, engaged {engaged:.1f}mm (>= {need:g}mm, {why}), the least "
                         f"clearance {least * 1000:.0f}µm on the pitch diameter ({s_class}'s fundamental deviation; "
                         f"{n_class}'s is 0)", round(engaged, 6) * mm, Bound(">=", need * mm), hp)


def measure_threads_mate(node, decl) -> HoleOutcome:
    """`decl` (a `ThreadsMate`) on `node`'s placed children: one thread, a modelled nut, coaxial, engaged radially
    and along the axis; then the 36 phases of the screw searched for the longest run of clear phases, which must
    span at least `WINDOW`."""
    screw, nut = decl.screw, decl.nut
    s_built, n_built = _child(node, screw, "screw", decl), _child(node, nut, "nut", decl)
    t = screw.spec
    h = nut.spec.thread_spec if nut.spec.thread_spec is not None else thread_of(nut.spec.item)
    fault = mate_fault(t, h)
    if fault is not None:
        return HoleOutcome(FAIL, fault, None, None, None, MISFIT)
    profile = active_profile()
    s_process, n_process = process_of(screw.owner, profile).value, process_of(nut.owner, profile).value
    n_form = nut.spec.resolve(n_process, profile).thread
    machined = _printed(s_process, n_process)[0] is None
    if n_form is None and not machined:
        return HoleOutcome(FAIL, f"{nut.path} is a cosmetic tapped hole on a {n_process} part (the tap drill, its thread "
                             f"only metadata): there is no thread to mate; give hole.tapped(..., modelled=True)",
                       None, None, None, MISFIT)
    s_form = form_for(screw, external=True)
    frame = s_built.drilled[(screw, None)]
    sp, sd = s_built.to_world(frame.origin), _direction(s_built, frame.n)
    hp, hd, ha = min((hole_as_placed(n_built, a) for a in hole_axes(n_built, nut)), key=lambda w: _off_axis(sp, sd, w[0]))
    cos = sum(a * b for a, b in zip(sd, hd))
    if abs(cos) < PARALLEL:
        return HoleOutcome(FAIL, f"{t.label}: the nut's hole {ha.name(nut)} is "
                             f"{math.degrees(math.acos(max(-1.0, min(1.0, abs(cos))))):.1f}deg off the screw's axis: "
                             f"turn the nut to line its hole up with the screw", None, None, hp, MISFIT)
    off = _off_axis(sp, sd, hp)
    if off > COAXIAL + 1e-9:
        move = _move(node, sp, sd, hp)
        return HoleOutcome(FAIL, f"{t.label}: the nut's hole {ha.name(nut)} is {off:.2f}mm off the screw's axis (at most "
                             f"{COAXIAL:g}mm): move {n_built.part.path} by {_shown(tuple(-c for c in move))} onto it",
                       round(off, 6) * mm, Bound("<=", COAXIAL * mm), hp, MISFIT)
    if machined:
        return _by_class(node, screw, nut, s_built, n_built, sp, sd, hp, off, decl.engagement)
    # radial engagement: the screw's crest over the nut's bore, by at least RADIAL of the basic depth
    depth = t.depth.value
    radial, least = s_form.crest_r - n_form.root_r, RADIAL * depth
    if radial < least - 1e-9:
        printed, other = _printed(s_process, n_process)  # never None: basic profiles overlap by the whole depth
        now = s_form.clearance if printed != "nut" else n_form.clearance
        most = math.floor((depth - least) / (2 if printed == "both" else 1) * 100 + 1e-9) / 100
        fix = (f"reduce [fits] thread to at most {most:g}mm a side ({now:g}mm now)" if printed == "both" else
               f"reduce [fits] thread to at most {most:g}mm ({now:g}mm now){other}")
        said = (f"the threads don't engage: the screw's crest radius {s_form.crest_r:.3g}mm is inside the nut's bore "
                f"radius {n_form.root_r:.3g}mm" if radial <= 0 else
                f"the threads engage only {radial:.2f}mm radially (the screw's crest radius {s_form.crest_r:.3g}mm "
                f"over the nut's bore radius {n_form.root_r:.3g}mm), under {least:.2f}mm, a quarter of the thread's "
                f"depth (aicad's judgement, typical)")
        return HoleOutcome(FAIL, f"{t.label}: {said}: {fix}", round(radial, 6) * mm, Bound(">=", round(least, 6) * mm),
                       hp, MISFIT)
    # axial engagement: the thread's span [0, length] along the screw's axis against the tapped hole's faces'
    s_faces, n_faces, span, engaged, short = _engaged(screw, nut, s_built, n_built, sp, sd, hp,
                                                      engagement=decl.engagement)
    if short is not None:
        return short
    thread_span = (0.0, screw.length)
    need, _ = _need(t, decl.engagement)
    # the search: every face of the screw part in the hole's span, every face of the nut part in either span
    s_near = [(f, far) for f, lo, hi, _, far in s_faces if _within(lo, hi, span)]
    s_in = [f for f, _ in s_near]
    reach = max((far for _, far in s_near), default=0.0) + 0.01  # the screw turns within this of its axis
    both = (min(span[0], thread_span[0]), max(span[1], thread_span[1]))
    n_in = [f for f, lo, hi, r, _ in n_faces if _within(lo, hi, both) and r <= reach]
    s_compound, n_compound = compound(s_in), compound(n_in)
    axis = gp_Ax1(gp_Pnt(*sp), gp_Dir(*sd))
    clear = []
    for k in range(PHASES):
        value, _, _ = _distance(s_compound, n_compound, axis, k * STEP)
        clear.append(value is not None and value > CLEAR)
    run, middle = _runs(clear, True)
    window = 360.0 if run == PHASES else max(run - 1, 0) * STEP
    n_clear = sum(clear)
    expected = Bound(">=", WINDOW * deg)
    if window >= WINDOW - 1e-9:
        built_at = screw.placement.turn if screw.placement is not None else 0.0
        turn = _turn(built_at + (0.0 if run == PHASES else middle * STEP))
        build_at = ("" if run == PHASES else
                    f"; build the screw at its middle, Thread(...).on(face, turn={turn:g}deg) "
                    f"(now {_turn(built_at):g}deg)" + ("" if clear[0] else ": as built its thread overlaps the nut"))
        return HoleOutcome(PASS, f"{t.label}: coaxial within {off:.2f}mm, engaged {engaged:.1f}mm (>= {need:g}mm, 0.8·d, "
                             f"typical) and {radial:.2f}mm radially, clear over {window:g}deg of a turn ({n_clear} of "
                             f"{PHASES} phases){build_at}", window * deg, expected, hp,
                       turn=None if run == PHASES else turn)
    # the worst phase (the middle of the longest overlapping run), and what of the screw meets the nut there
    _, worst = _runs(clear, False)
    at = (f"overlapping at every phase, at {worst * STEP:g}deg" if n_clear == 0 else
          f"overlapping at {PHASES - n_clear}, worst at {worst * STEP:g}deg")
    stats = (f"no zero-overlap window of {WINDOW:g}deg in a turn of the screw: clear over {window:g}deg ({n_clear} of "
             f"{PHASES} phases), {at}")
    s_name, n_name = _label_of(s_built, s_built.part.path), _label_of(n_built, nut.path)
    plain = [f for f in s_in if not any(tag.feature is screw
                                        for tag in s_built.body.table.faces.get(FaceKey(f), ()))]
    if plain:
        value, p, q = _distance(compound(plain), n_compound, axis, worst * STEP)
        if value is not None and value <= CLEAR and p is not None:
            return HoleOutcome(FAIL, f"{t.label}: {stats}: {face_at(p, plain, s_name, s_built.part.path)} meets the nut "
                                 f"at {local_text(node, q)} on {face_at(q, n_in, n_name, nut.path)}, not its thread, "
                                 f"so no clearance clears it: the nut sits over {s_built.part.path}'s plain part; move "
                                 f"the nut onto the thread, or start the thread where the nut sits", window * deg,
                           expected, q, INTERFERE)
    _, _, q = _distance(s_compound, n_compound, axis, worst * STEP)
    where = "" if q is None else f" meeting the nut at {local_text(node, q)} on {face_at(q, n_in, n_name, nut.path)}"
    flank = math.radians(t.flank_angle.value)
    # the two clearances' sum whose axial play (2·c·tan θ) spans a window and a step of a pitch
    play = t.pitch.value * (WINDOW + STEP) / 360 / (2 * math.tan(flank))
    delta = s_form.clearance + n_form.clearance
    printed, other = _printed(s_process, n_process)  # one side printed at least: a machined pair returned above
    now = s_form.clearance if printed != "nut" else n_form.clearance
    add = max(play - delta, 0.0) / (2 if printed == "both" else 1)
    add = max(math.ceil(add * 100 - 1e-9) / 100, 0.01)
    advice = (f"add about {add:.2f}mm a side of clearance ([fits] thread, {now:g}mm a side now; 0.2mm suits FDM)"
              if printed == "both" else f"add about {add:.2f}mm to [fits] thread ({now:g}mm now){other}")
    return HoleOutcome(FAIL, f"{t.label}: {stats}{where}; {advice}", window * deg, expected, q if q is not None else hp,
                   INTERFERE)
