"""The flex kit's checks (`aicad.kits.flex`): the mechanism a part's `flex.make` built, solved at the drive's two
ends, along its travel and in each grip at the printed material's modulus (`aicad.kits.flex.flexure`), and read
against the flexure rules (`aicad.kits.flex.flex_rules`).

**States.** The drive's two ends (`lo`, `hi`: a travel's, a crank's turn or a load's force); the closing end is the
one whose jaws stand nearer. A grip of an object `w` wide: the pose where the jaws' gap first comes down to `w`
(bisected along the solve), each jaw then held where it stands along its closing direction (`flexure.HeldStop`), and the
drive run on to the closing end; each stop's force is that jaw's grip. A travel or crank with an available force or
torque stalls short of its end when it reaches it. The mechanism's hard stops (`m.stop`) and guides (`m.guide`) are
in every solve. Solves are kept per model and pose within a process (`_SOLVES`).

**Pieces** (print, clearance): each body's outline faces and each leaf's (`flex.pieces`), placed in the state, as
OCCT faces in the part's xy; two pieces not joined (a leaf and its own two bodies are) are measured apart with
`BRepExtrema_DistShapeShape`, pairs whose boxes stand over `NEAR` apart skipped. A hard stop's two pieces (its body
and the ground or its `against` body) touch by design while the stop is closed: the clearance check lets them, and
fails them if they stand apart then (the stop's gap is not its pieces')."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepExtrema import BRepExtrema_DistShapeShape

from aicad.kits.flex import flex_rules as rules
from aicad.analysis.kernel.backbone_reader import material_at
from aicad.checks import FAIL, PASS, CheckResult
from aicad.kernel.evaluate import Frame
from aicad.kernel.measure.distance import solution_pairs
from aicad.kernel.sketch import sketch_face
from aicad.kits import flex
from aicad.process import print_direction_of, printer_settings
from aicad.kits.flex import flexure as fx
from aicad.structure.data import Printed, allowable, cite

NEAR = 3.0  # mm: pieces whose boxes stand further apart than this are not measured
TOUCH = 1e-3  # mm: pieces this close touch
STOP_MEETS = 0.05  # mm: a closed stop's two pieces stand no further apart than this (its gap is theirs)
TIE = 1e-6  # two readings closer than this share are one: the first leaf, or state, of a symmetric mechanism is named
_SOLVES: dict = {}


def _more(value: float, than: float) -> bool:
    """Whether `value` is over `than` by more than a solve's last digits, which another machine turns round (`TIE`)."""
    return value > than * (1 + TIE)


def _solve(design, e: float, travel: float, stops: tuple = (), start=None):
    key = (design.model(e), round(travel, 9), stops)
    if key not in _SOLVES:
        if len(_SOLVES) > 256:
            _SOLVES.clear()
        _SOLVES[key] = fx.solve(design.model(e), travel, stops=stops, start=start)
    return _SOLVES[key]


class _Run:
    """One check's reading of the part's mechanism: its material, its states."""

    def __init__(self, node, decl, call):
        self.node, self.decl, self.profile = node, decl, call.profile
        self.part = node.part
        self.design = flex.design_of(self.part)
        name, data = material_at(self.part, call.profile)
        self.material, self.data = name, data
        self.e = data.e.value if data is not None else None
        self.model = self.design.model(self.e or flex.NOMINAL_E)
        d = self.design.drive
        self.ends = [t for t in (d.lo, d.hi) if t != 0]

    def state(self, travel: float):
        return None if travel == 0 else _solve(self.design, self.e, travel)

    def closing_end(self) -> float:
        d = self.design.drive
        if len(self.design.jaws) != 2:
            return d.lo if abs(d.lo) >= abs(d.hi) else d.hi
        gaps = {t: self.design.jaw_gap(self.state(t), self.model) for t in (d.lo, d.hi) if t != 0}
        return min(gaps, key=gaps.get)

    def grip(self, width: float):
        """`(state, contact travel, [grip force per jaw])` holding an object `width` wide, or `(None, why, None)`."""
        d, jaws = self.design.drive, self.design.jaws
        end = self.closing_end()
        g0 = self.design.jaw_gap(None, self.model)
        g_end = self.design.jaw_gap(self.state(end), self.model)
        other = d.hi if end == d.lo else d.lo
        g_open = self.design.jaw_gap(self.state(other), self.model) if other != 0 else g0
        if width >= max(g0, g_open):
            return None, f"a {width:g}mm object does not fit between the jaws, open {max(g0, g_open):.3g}mm", None
        if width <= g_end:
            return None, (f"the jaws close only to {g_end:.3g}mm at the drive's end ({d.text(end, 'g')}): a "
                          f"{width:g}mm object is not gripped"), None
        if width > g0:  # it is gripped from the open side: the jaws first close to it past the rest pose
            lo, hi = other, 0.0
        else:
            lo, hi = 0.0, end
        glo = g0 if lo == 0 else self.design.jaw_gap(self.state(lo), self.model)
        for _ in range(40):
            mid = (lo + hi) / 2
            g = self.design.jaw_gap(self.state(mid), self.model)
            if (g - width) * (glo - width) > 0:
                lo, glo = mid, g
            else:
                hi = mid
            if abs(hi - lo) < 1e-4:
                break
        contact = (lo + hi) / 2
        at = self.state(contact)
        stops = []
        for j in jaws:
            b = self.model.body(j.body)
            p = at.point(b, j.at) if at is not None else j.at
            moved = (p[0] - j.at[0]) * j.closing[0] + (p[1] - j.at[1]) * j.closing[1]
            stops.append(fx.HeldStop(j.body, j.at, j.closing, moved))
        stops = tuple(stops)
        state = _solve(self.design, self.e, end, stops, start=at)
        # the effort toward the closing end (an object met on the open side is first held open, the effort then the
        # other way: its magnitude is not monotonic, this is)
        toward = 1.0 if end > 0 else -1.0
        if d.force is not None and toward * state.force > d.force:
            # the actuator stalls short of its end: the pose where it gives its force. Once the jaws are held the
            # effort climbs steeply (the links push on held jaws), and far along it a leaf may buckle onto another
            # branch, so the stall is bracketed from the contact (false position, Illinois), each solve started from
            # the bracket's near end so it stays on the branch the jaws closed on
            target = 0.995 * d.force
            lo = (contact, toward * at.force if at is not None else 0.0, at)
            hi = (end, toward * state.force, state)
            side = 0
            for _ in range(30):
                (t0, f0, s0), (t1, f1, _) = lo, hi
                t = t0 + (target - f0) * (t1 - t0) / (f1 - f0) if f1 != f0 else (t0 + t1) / 2
                if not min(t0, t1) < t < max(t0, t1):
                    t = (t0 + t1) / 2
                state = _solve(self.design, self.e, t, stops, start=s0)
                f = toward * state.force
                if abs(f - d.force) < 0.005 * d.force or abs(t1 - t0) < 1e-9:
                    break
                if f < target:
                    lo = (t, f, state)
                    if side == -1:  # Illinois: the far end kept twice, its effort halved toward the target
                        hi = (hi[0], target + (hi[1] - target) / 2, hi[2])
                    side = -1
                else:
                    hi = (t, f, state)
                    if side == 1:
                        lo = (lo[0], target + (lo[1] - target) / 2, lo[2])
                    side = 1
        return state, contact, [-f for f in state.stop_forces]

    def states(self) -> list:
        """`[(label, state)]`: the travel's ends and each grip that holds."""
        out = [(f"at {self.design.drive.text(t)}", self.state(t)) for t in self.ends]
        for w in self.decl.grip:
            state, contact, _ = self.grip(w)
            if state is not None:
                out.append((f"gripping {w:g}mm", state))
        return out

    def along(self, leaf) -> str:
        """`"along"` the layers, `"across"` them (its length along the print direction), or `"flat"` (its thickness
        along it: lying on the bed)."""
        pd = print_direction_of(self.part, self.profile).value
        n = math.sqrt(sum(c * c for c in pd))
        pd = tuple(c / n for c in pd)
        ux, uy = leaf.u
        if abs(pd[2]) >= rules.ALONG_COS:
            return "along"
        if abs(pd[0] * ux + pd[1] * uy) >= rules.ALONG_COS:
            return "across"
        return "flat"

    def result(self, status, message, measured=None, expected=None, warns=None) -> CheckResult:
        from aicad.kernel.measure import check_result

        return check_result(self.node, self.decl, status, f"{self.decl.label}: {message}", measured, expected, warns=warns)


def _peak(leaf, ls, kt) -> tuple:
    """`(stress MPa, where 0..1)`: a leaf state's peak surface stress, each node's bending times its Kt (`kt` one per
    node, or a number for the end nodes')."""
    return rules.peak_stress(ls.fibres, kt)


def _fibres(ls, kt) -> list:
    """Each node's two surface stresses, its bending times its Kt (`kt` one per node, or a number for the ends')."""
    out = []
    kts = rules.node_kts(kt, len(ls.fibres))
    for k, (left, right) in enumerate(ls.fibres):
        axial, bend = (left + right) / 2, (right - left) / 2
        f = kts[k]
        out.append((axial - bend * f, axial + bend * f))
    return out


def _where(at: float) -> str:
    return "at its root" if at in (0.0, 1.0) else f"{at:.0%} along it"



def _stress(run: _Run) -> CheckResult:
    lines, worst, problems, sharp = [], (0.0, None, ""), [], []
    for x in run.design.leaves:
        kt = x.kts()
        if x.root <= 0 and x.notch is None:
            sharp.append(x.name)
        where = run.along(x)
        if isinstance(run.data, Printed):
            a = allowable(run.data, where != "across", "short", profile=run.profile)
            limit = a.value.value * (a.sf.value / run.decl.safety if run.decl.safety else 1.0)
            how = a.brief() if not run.decl.safety else f"{limit:.3g}MPa (SF {run.decl.safety:g}, given)"
        else:
            sf = run.decl.safety or 2.5
            limit = run.data.strength.value / sf
            how = f"{limit:.3g}MPa ({run.material}'s yield {run.data.yield_.value:g}MPa{run.data.warm} / SF {sf:g})"
        peak = (0.0, "", 0.0)
        for label, state in run.states():
            if state is None:
                continue
            s, at = _peak(x, state.leaves[x.name], kt)
            if _more(s, peak[0]):
                peak = (s, label, at)
        lines.append(f"{x.name} {peak[0]:.3g}MPa {peak[1]} {_where(peak[2])} (Kt {x.kt:.2f}"
                     f"{(', an ' if x.notch[0] == 'elliptical' else ', a ') + x.notch[0] + ' notch' if x.notch else ''})")
        if _more(peak[0] / limit, worst[0]):
            worst = (peak[0] / limit, x.name, how)
        if peak[0] > limit:
            problems.append(f"{x.name} {peak[0]:.3g}MPa {peak[1]} (allowable {limit:.3g}MPa {where})")
    text = "; ".join(lines)
    expected = f"<= the allowable ({cite(rules.PILKEY_SHOULDER)} for the roots" + (
        f"; {cite(rules.NOTCH_KT)} for the notches" if any(x.notch for x in run.design.leaves) else "") + ")"
    shown = f"{worst[0]:.0%} of the allowable ({worst[1]})"
    if problems:
        return run.result(FAIL, f"over the allowable: {'; '.join(problems)}; lengthen the leaf, thin it or shorten "
                                f"the travel (the allowable {worst[2]})", shown, expected)
    if sharp:
        return run.result(PASS, f"{text}; the allowable {worst[2]}; {', '.join(sharp)} meet their bodies sharp (read at Kt "
                                f"{rules.kt_root(1, 0):.2f}"
                                f", h/r 20): give them root= fillets, or allow('flex-root', reason=...)", shown,
                          expected, warns="flex-root")
    return run.result(PASS, f"{text}; the allowable {worst[2]}", shown, expected)


def _fatigue(run: _Run) -> CheckResult:
    found = rules.fatigue_strength(run.material, run.decl.cycles)
    d = run.design.drive
    pairs = []
    if d.lo != 0 and d.hi != 0:
        pairs.append(("between the travel's ends", run.state(d.lo), run.state(d.hi)))
    else:
        pairs.append(("from rest to the travel's end", None, run.state(d.lo or d.hi)))
    if run.decl.grip:
        end = run.closing_end()
        other = d.hi if end == d.lo else d.lo
        for w in run.decl.grip:
            state, _, _ = run.grip(w)
            if state is not None:
                pairs.append((f"from open to gripping {w:g}mm", run.state(other), state))
    worst = (0.0, "", "")
    for x in run.design.leaves:
        kt = x.kts()
        su = rules.FATIGUE[run.material][1] if run.material in rules.FATIGUE else run.data.tensile.value
        for label, s1, s2 in pairs:
            zero = [(0.0, 0.0)] * (fx.ELEMENTS + 1)
            f1 = zero if s1 is None else _fibres(s1.leaves[x.name], kt)
            f2 = zero if s2 is None else _fibres(s2.leaves[x.name], kt)
            for (a1, b1), (a2, b2) in zip(f1, f2):
                for p, q in ((a1, a2), (b1, b2)):
                    amp = rules.reversed_amplitude(abs(p - q) / 2, (p + q) / 2, su)
                    if _more(amp, worst[0]):
                        worst = (amp, x.name, label)
    shown = f"{worst[0]:.3g}MPa ({worst[1]}, {worst[2]})"
    if found is None:
        return run.result(PASS, f"its largest fully reversed amplitude is {shown}; aicad has no fatigue data for "
                                f"{run.material} (only {', '.join(rules.FATIGUE)}): its life is not checked; "
                                f"test it, or allow('flex-fatigue', reason=...)", shown, None, warns="flex-fatigue")
    strength, extrapolated = found
    limit = strength / rules.FATIGUE_SAFETY
    src = rules.FATIGUE[run.material][3]
    basis = (f"{strength:.3g}MPa at {run.decl.cycles:.3g} cycles ({src.title.split(',')[0]}, "
             f"{'extrapolated past its longest life' if extrapolated else 'on its S-N points'}, by Goodman) / "
             f"{rules.FATIGUE_SAFETY:g} ({cite(rules.FATIGUE_SF)})")
    expected = f"<= {limit:.3g}MPa"
    if worst[0] > limit:
        return run.result(FAIL, f"{worst[1]}'s fully reversed amplitude {worst[0]:.3g}MPa {worst[2]} is over "
                                f"{basis}: lengthen or thin the leaf, or shorten the travel", shown, expected)
    if extrapolated:
        return run.result(PASS, f"{shown} under {basis}; the life is past the data's: test it, or "
                                f"allow('flex-fatigue', reason=...)", shown, expected, warns="flex-fatigue")
    return run.result(PASS, f"{shown} under {basis}", shown, expected)


def _buckling(run: _Run) -> CheckResult:
    lines, problems, worst = [], [], (0.0, None)
    for x in run.design.leaves:
        leaf = run.model.leaves[[m.name for m in run.model.leaves].index(x.name)]
        cap = rules.euler(run.e, leaf.inertia, leaf.length)
        most = (0.0, "")
        for label, state in run.states():
            if state is not None and _more(-state.leaves[x.name].n_min, most[0]):
                most = (-state.leaves[x.name].n_min, label)
        if most[0] <= 0:
            continue
        ratio = most[0] * rules.BUCKLE_SAFETY / cap
        if _more(ratio, worst[0]):
            worst = (ratio, x.name)
        lines.append(f"{x.name} {most[0]:.3g}N {most[1]} of its {cap:.3g}N"
                     f"{' (its thinnest section, ' + cite(rules.NOTCH_BUCKLING) + ')' if x.varying else ''}")
        if ratio > 1:
            problems.append(f"{x.name} is pressed {most[0]:.3g}N {most[1]}, over half its Euler load {cap:.3g}N")
    shown = f"{worst[0]:.0%} of half the Euler load ({worst[1]})" if worst[1] else "no leaf in compression"
    text = "; ".join(lines) or "no leaf is in compression"
    if problems:
        return run.result(FAIL, f"{'; '.join(problems)} ({cite(rules.EULER)}; {cite(rules.BUCKLE_SF)}): shorten or "
                                f"thicken it, or load it in tension", shown, "<= half the Euler load")
    return run.result(PASS, text, shown, "<= half the Euler load")


def _frame(s) -> Frame:
    p = s.placement
    ox, oy, lift, turn = (0.0, 0.0, 0.0, 0.0) if p is None else (p.offset[0], p.offset[1], p.lift, p.turn)
    c, sn = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    return Frame((ox, oy, 0.0), (c, sn, 0.0), (-sn, c, 0.0), (0.0, 0.0, 1.0))


def _faces(run: _Run, state) -> dict:
    out = {}
    for name, (kind, sketches, joined) in flex.pieces(run.design, state, run.model).items():
        faces = []
        for s in sketches:
            f = sketch_face(s.kind, s.dims, _frame(s), owner=f"{run.part.path}.{name}").face
            box = Bnd_Box()
            BRepBndLib.Add_s(f, box)
            faces.append((f, box))
        out[name] = (kind, faces, joined)
    return out


def _gaps(run: _Run, state) -> list:
    """`[(gap mm, a, b, point)]` of every two pieces not joined whose boxes stand within `NEAR`, smallest first,
    equal ones (`_more`) in declared order."""
    faces = _faces(run, state)
    names = list(faces)
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if b in faces[a][2]:
                continue
            best = None
            for fa, ba in faces[a][1]:
                for fb, bb in faces[b][1]:
                    if ba.Distance(bb) > NEAR:
                        continue
                    dist = BRepExtrema_DistShapeShape(fa, fb)
                    if not dist.IsDone():
                        continue
                    g = dist.Value()
                    if best is None or g < best[0]:
                        found = solution_pairs(dist)  # the same tied pair on every machine
                        p = found[0][0] if found else dist.PointOnShape1(1).Coord()
                        best = (g, (p[0], p[1], run.design.depth / 2))
            if best is not None:
                out.append((best[0], a, b, best[1]))
    ranks: dict = {}  # id(gap) -> the least gap it equals
    least = None
    for r in sorted(out, key=lambda r: r[0]):
        if least is None or _more(r[0], least):
            least = r[0]
        ranks[id(r)] = least
    return sorted(out, key=lambda r: ranks[id(r)])


def _print(run: _Run) -> CheckResult:
    fdm = printer_settings(run.profile)
    nozzle, layer = fdm.nozzle.value, fdm.layer_height.value
    problems, notes = [], []
    for x in run.design.leaves:
        where = run.along(x)
        if where == "across":
            problems.append(f"{x.name} runs along the print direction: it bends across its layers, which peel "
                            f"({cite(rules.LAYERS)}); lay the mechanism in the print's layers")
        elif where == "flat":
            notes.append(f"{x.name} lies flat, a stack of {x.t / layer:.3g} layers: print "
                         f"its depth along the print direction")
        n = rules.lines(x.thinnest, nozzle)
        thin = " at its thinnest" if x.varying else ""
        if n < rules.MIN_PERIMETERS * (1 - rules.WIDTH_TOL):
            problems.append(f"{x.name} is {x.thinnest:g}mm thick{thin}, {n:.2g} extrusion lines at a {nozzle:g}mm "
                            f"nozzle: under "
                            f"{rules.MIN_PERIMETERS} whole perimeters ({cite(rules.PERIMETERS)})")
        elif abs(n - round(n)) > rules.WIDTH_TOL and where == "along":
            notes.append(f"{x.name} is {x.thinnest:g}mm{thin}, {n:.2f} lines at a {nozzle:g}mm nozzle: make it "
                         f"{round(n) * rules.LINE_WIDTH * nozzle:.3g}mm ({round(n)} lines) so it prints as whole "
                         f"perimeters")
    need = max(rules.MIN_GAP, nozzle)
    gaps = _gaps(run, None)
    close = [g for g in gaps if g[0] < need]
    for g, a, b, _ in close:
        problems.append(f"{a} and {b} stand {g:.3g}mm apart at rest, under {need:g}mm: they fuse on the bed "
                        f"({cite(rules.BED_GAP)})")
    smallest = f"{gaps[0][0]:.3g}mm ({gaps[0][1]}, {gaps[0][2]})" if gaps else f"over {NEAR:g}mm"
    shown = f"the smallest gap at rest {smallest}"
    expected = f">= {need:g}mm apart; leaves in the layers, {rules.MIN_PERIMETERS}+ whole lines"
    text = f"{len(run.design.leaves)} leaves in the layers at a {nozzle:g}mm nozzle; {shown}"
    if problems:
        return run.result(FAIL, "; ".join(problems), shown, expected)
    if notes:
        return run.result(PASS, f"{text}; {'; '.join(notes)}, or allow('flex-layers', reason=...)", shown, expected,
                          warns="flex-layers")
    return run.result(PASS, text, shown, expected)


def _closed_pairs(run: _Run, state) -> dict:
    """`{frozenset(pieces): stop name}` of the hard stops closed in `state`: their two pieces touch by design."""
    if state is None:
        return {}
    return {frozenset((s.body, s.against or run.design.ground)): s.name for s in run.design.stops
            if state.gaps.get(s.name, 1.0) <= 0.0}


def _clearance(run: _Run) -> CheckResult:
    d = run.design.drive
    travels = [d.lo + (d.hi - d.lo) * k / (flex.SAMPLES - 1) for k in range(flex.SAMPLES)]
    states = [(f"at {d.text(t, '+.3g')}", run.state(t) if abs(t) > 1e-9 else None) for t in travels]
    for w in run.decl.grip:
        state, _, _ = run.grip(w)
        if state is not None:
            states.append((f"gripping {w:g}mm", state))
    least, touching = None, []
    for label, state in states:
        if state is None:
            continue
        gaps = _gaps(run, state)
        closed = _closed_pairs(run, state)
        for g, a, b, _ in gaps:
            name = closed.get(frozenset((a, b)))
            if name is not None and g > STOP_MEETS:
                return run.result(FAIL, f"stop {name} closes {label} but {a} and {b} stand {g:.3g}mm apart: its gap= "
                                        f"is not its pieces' gap; make them meet where it closes",
                                  f"{a} {g:.3g}mm from {b} with stop {name} closed {label}",
                                  "no two pieces touch along the travel")
            if name is not None and f"{a} on {b} (stop {name})" not in touching:
                touching.append(f"{a} on {b} (stop {name})")
        free = [r for r in gaps if frozenset((r[1], r[2])) not in closed]
        if free and (least is None or _more(least[0], free[0][0])):
            least = (free[0][0], free[0][1], free[0][2], label)
        hit = [r for r in free if r[0] <= TOUCH]
        if hit:
            g, a, b, _ = hit[0]
            return run.result(FAIL, f"{a} runs into {b} {label}: open the gap between them, shorten the travel, or "
                                    f"declare a hard stop there (m.stop) if they are meant to meet",
                              f"{a} touches {b} {label}", "no two pieces touch along the travel")
    shown = (f"the smallest gap {least[0]:.3g}mm ({least[1]}, {least[2]}, {least[3]})" if least
             else f"no two pieces within {NEAR:g}mm")
    text = f"{len(states)} poses along the travel{', grips' if run.decl.grip else ''}: {shown}"
    if touching:
        text += f"; touching by design: {', '.join(touching)}"
    return run.result(PASS, text, shown, "no two pieces touch along the travel")


def _drive(run: _Run) -> CheckResult:
    d = run.design.drive
    word = {"travel": "the drive", "turn": "the crank", "load": "the load"}[d.kind]
    need, guides, stops = (0.0, ""), {}, {}
    for t in [d.lo + (d.hi - d.lo) * k / (flex.SAMPLES - 1) for k in range(flex.SAMPLES)]:
        st = run.state(t) if abs(t) > 1e-9 else None
        if st is None:
            continue
        label = f"at {d.text(t, '+.3g')}"
        if d.kind != "load" and _more(abs(st.force), need[0]):
            need = (abs(st.force), label)
        for k, g in enumerate(st.guide_forces):
            if _more(g, guides.get(k, (0.0, ""))[0]):
                guides[k] = (g, label)
        for name, f in st.contacts.items():
            if _more(f, stops.get(name, (0.0, ""))[0]):
                stops[name] = (f, label)
    parts, problems = [], []
    if d.kind == "load":
        ends = {t: run.state(t) for t in (d.lo, d.hi) if t != 0}
        parts.append("its force moves the point " + ", ".join(f"{st.moved:+.3g}mm at {d.text(t)}"
                                                             for t, st in ends.items()))
    if len(run.design.jaws) == 2:
        g = {t: run.design.jaw_gap(run.state(t), run.model) for t in (d.lo, d.hi)}
        parts.append(f"the jaws {g[d.lo]:.3g}mm apart at {d.text(d.lo)}, {run.design.jaw_gap(None, run.model):.3g}mm "
                     f"at rest, {g[d.hi]:.3g}mm at {d.text(d.hi)}")
    for w in run.decl.grip:
        state, contact, forces = run.grip(w)
        if state is None:
            problems.append(contact)
            continue
        stalled = abs(state.travel - run.closing_end()) > 1e-6
        how = (f"{word} stalling at {d.text(state.travel, '+.3g')}" if stalled
               else f"{word} at its end giving {d.effort_text(abs(state.force))}")
        parts.append(f"a {w:g}mm object met at {d.text(contact, '+.3g')} and gripped {min(forces):.3g}N a jaw, {how}")
        if min(forces) <= 0:
            problems.append(f"the jaws do not press a {w:g}mm object (grip {min(forces):.3g}N)")
        for k, gf in enumerate(state.guide_forces):
            if gf > guides.get(k, (0.0, ""))[0]:
                guides[k] = (gf, f"gripping {w:g}mm")
        for name, f in state.contacts.items():
            if _more(f, stops.get(name, (0.0, ""))[0]):
                stops[name] = (f, f"gripping {w:g}mm")
    for k, gd in enumerate(run.design.guides):
        f, label = guides.get(k, (0.0, ""))
        parts.append(f"{gd.body}'s guide at ({gd.at[0]:g}, {gd.at[1]:g}) takes up to {f:.3g}N sideways"
                     f"{' ' + label if label else ''}")
    for s in run.design.stops:
        f, label = stops.get(s.name, (0.0, ""))
        if f > 0:
            parts.append(f"stop {s.name} closes, pressing up to {f:.3g}N {label}")
        else:
            left = min((st.gaps[s.name] for t in (d.lo, d.hi) if t != 0 and (st := run.state(t)) is not None),
                       default=s.gap)
            parts.append(f"stop {s.name} stays open ({left:.3g}mm of its {s.gap:g}mm left at the nearer end)")
    if d.kind == "load":
        text = "; ".join([f"the load gives {d.text(d.lo, 'g')} to {d.text(d.hi, 'g')}", *parts])
        return run.result(FAIL if problems else PASS, f"{'; '.join(problems)} ({text})" if problems else text,
                          f"{d.text(d.lo, 'g')} to {d.text(d.hi, 'g')}", None)
    shown = f"{d.effort_text(need[0])} {need[1]}"
    expected = f"<= {d.force_text}" if d.force is not None else None
    if d.force is not None and need[0] > d.force:
        problems.append(f"{word} must give {shown}, over its {d.force_text}")
    text = "; ".join([f"{word} gives up to {shown}", *parts])
    if problems:
        return run.result(FAIL, f"{'; '.join(problems)} ({text})", shown, expected)
    if d.force is None:
        text += ("; give m.crank(torque=) to check the actuator against it" if d.kind == "turn"
                 else "; give m.drive(force=) to check the actuator against it")
    return run.result(PASS, text, shown, expected)


RUNNERS = {"stress": _stress, "fatigue": _fatigue, "buckling": _buckling, "print": _print, "clearance": _clearance,
           "drive": _drive}
AT_REST = ("print",)  # the checks that read the mechanism as drawn; every other solves it, so needs its material's data


def run(node, decl, call) -> CheckResult:
    r = _Run(node, decl, call)
    if r.data is None and decl.kind not in AT_REST:
        return r.result(FAIL, f"aicad has no stiffness or strength for {r.material!r}: give the part a printed "
                              f"material it has (aicad help materials) to solve its leaves")
    try:
        return RUNNERS[decl.kind](r)
    except fx.SolveError as err:
        return r.result(FAIL, f"the mechanism cannot be solved: {err}")

