"""A structure's readings: the load cases, supports and each joint's and member's reading along a load path (stress,
sag, lifting, tabs), rated against the metal's allowable. Split out of `structure_measured`, which re-exports these
names and gives the verdict."""
import math
from dataclasses import dataclass, field

import numpy as np

from aicad.kernel.loads import (
    balanced, belt_forces, belt_name, carry, default_supports, drive_forces, holder_at, neighbour_supports, units_of,
    user_force, weight_forces,
)
from aicad.materials.core import METALS
from aicad.structure import data as d
from aicad.structure.frame import Unsolved, _axes, solve
from aicad.traits import has
from aicad.core.units import mm_record as _mm
from aicad.core.part import Port
from aicad.kernel.loads import GroundHold, entry, held_at, stands
from aicad.process import print_direction_of
from aicad.structure.holds import Load, LoadError, WEIGHT


@dataclass(eq=False)
class Case:
    """A load case: its `name`, `kind` (sustained or short), the loads `carried` to the path, whether they
    `balance` (held against rigid motion only), the loads `left` off the path (`(Force, why)`), the belt it is (or
    None) and its tension."""

    name: str
    kind: str
    carried: list
    balance: bool
    left: list = field(default_factory=list)
    belt: object = None
    tension: float = 0.0
    user: bool = False  # the agent's own Loads (a vacuous pass: loads that net to zero with no supports=)


@dataclass(eq=False)
class Station:
    """A member's reading at one station: the part, its position, the stress (MPa, Kt applied), the allowable, the
    utilisation, the forces there, and why it is not a beam stress (a joint's zone) when skipped."""

    part: str
    s: float
    sigma: float
    allow: object
    use: float
    forces: tuple
    kt: float = 1.0
    zone: str = ""
    depth: float = 0.0  # the section's depth in its bending plane (L/d's d)
    section: object = None  # the Section it was read on


@dataclass(eq=False)
class _Reading:
    """One case in one bound: the solution (or the free motion), the worst stations by part, the largest rotation,
    each member's sag and L/d, the loads' deflection, a belt's slack and its wraps' closing."""

    case: Case
    bound: str
    sol: object = None
    free: str = ""
    worst: dict = field(default_factory=dict)
    rotation: float = 0.0
    sag: dict = field(default_factory=dict)
    deflection: float = 0.0
    slack: float = 0.0
    closing: float = 0.0
    turned: list = field(default_factory=list)
    held_by: list = field(default_factory=list)
    found: str = ""  # a mechanism: what the model found (its members, joints, bonds, supports) and the fix
    joints: list = field(default_factory=list)  # JointReading per joint
    bonds: list = field(default_factory=list)  # (kind, what, its force) per contact, touch, bare joint()
    depth: dict = field(default_factory=dict)  # by part: the bending depth at its most stressed station (zones too)
    compression: dict = field(default_factory=dict)  # by part: its axial compression averaged over its length (N)
    springs: list = field(default_factory=list)  # R2: (Placed, its force and moment in its rows) per guide and drive
    unheld: str = ""  # R2: load-not-carried: why the case's load has nowhere to go

    @property
    def closes(self) -> bool:
        """Whether its give is a belt's wraps closing on each other: a belt whose pulls balance on the path."""
        return self.case.belt is not None and self.case.balance

    @property
    def give(self) -> float:
        """What a `deflection=` limits and the check measures (mm): how far a balanced belt's wraps close, else how far
        its loads move (a belt with a wrap off the path is a load like any other)."""
        return abs(self.closing) if self.closes else self.deflection


@dataclass(eq=False)
class JointReading:
    """A joint's reading in one case and bound: its `force` and `moment` in its rows (n, u, v), its worst screw's
    `rating`, its `tab` (σ, allowable) or None, and for a lap its `couple` (N, the in-plane force across the plies)."""

    joint: object
    force: np.ndarray
    moment: np.ndarray
    rating: object
    tab: tuple | None = None
    couple: float = 0.0
    carried: float = 0.0  # a lap: the moment its seam carries about its plies' bending axis (N·mm)

    @property
    def use(self) -> float:
        return max(self.rating.use, self.tab_use)

    @property
    def tab_use(self) -> float:
        """Its tab's bending as a share of the tab's allowable (0 without a tab)."""
        return self.tab[1].use(self.tab[0]) if self.tab else 0.0


def _cases(node, decl, declared, g, path: list, reader, profile, lost: list | None = None) -> list[Case]:
    """The load cases `decl` checks: each belt alone (its tension), the weight, each drive's peak, the agent's loads
    by kind; `loads=` narrows them. A case none of whose loads reaches the path is left out, its loads `(Force, why)`
    kept in `lost` (R1: `measure_holds` fails on them when no case is left)."""
    from aicad.kits.mech.sizing import Drives

    on = set(path)
    chosen = decl.loads
    belts = [c.part for c in node.children.values() if has(c.part, "belt")]
    drives = [x for x in declared if isinstance(x, Drives) and not x.rule]  # R1: a screw drive's torque, once
    loads = [x for x in (chosen or ()) if isinstance(x, Load)]
    if chosen is None:
        want_belts, want_weight, want_drives = belts, True, drives
    else:
        want_belts = [x for x in chosen if has(x, "belt")]
        want_weight = any(x == WEIGHT for x in chosen)
        want_drives = [x for x in chosen if isinstance(x, Drives)]
    cases = []

    def case(name, kind, forces, belt=None, tension=0.0, user=False):
        carried, left = [], []
        for f in forces:
            got = carry(g, f, on)
            if got:
                carried += got
            else:
                left.append((f, "it stands on feet off the path" if stands(g, f.part, on) else
                             "off the path, joined to nothing on it"))
        if carried:
            cases.append(Case(name, kind, carried, balanced(carried), left, belt, tension, user))
        elif lost is not None:
            lost.extend(left)

    for belt in want_belts:  # A1: named by its path below the checking node (two placed copies are two)
        tension = (belt.tension if getattr(belt, "tension", None) is not None else belt.spec.t_general).value
        name = belt_name(node, belt)
        case(f"{name}'s tension", "sustained", belt_forces(node, belt, tension, name), belt, tension)
    if want_weight:
        names = [n for n, c in g.kids.items() if not has(c.part, "belt")]
        case("the weight", "sustained", weight_forces(node, reader, names))
    for x in want_drives:
        case(f"{x.label}'s peak", "short", drive_forces(node, x, reader, x.label))
    for kind in d.KINDS:
        mine = [ld for ld in loads if ld.kind == kind]
        if mine:
            case(f"the {kind} loads", kind, [user_force(node, ld, "loads") for ld in mine], user=True)
    return cases


def _supports(node, decl, g, path: list) -> list:
    """The supports a case that does not balance is held by: `decl.supports`, else the feet under the path and the
    parts off it standing on feet, else every part off it that joins it."""
    from aicad.kernel.evaluate import port_frame

    on = set(path)
    if not decl.supports:
        return default_supports(g, on) or neighbour_supports(g, on)
    out = []
    for s in decl.supports:
        if isinstance(s.target, Port):
            origin = port_frame(node.whole or node, s.target).origin
            holder = holder_at(node, s.target, origin)  # A1: a sub-assembly's port, on its unit there
            if holder not in on:
                raise LoadError(f"Support({s.target}): its part {holder} is not on the path: support a part on it, or "
                                f"put {holder} on the path", source=s.source)
            dofs = (0, 1, 2, 3, 4, 5) if s.kind == "fixed" else (0, 1, 2)
            out.append(GroundHold(holder, np.asarray(origin, float), dofs, dofs, f"Support({s.target}, {s.kind!r})"))
            continue
        names = units_of(node, s.target)  # a pattern's instances; a sub-assembly's units (A1)
        if getattr(s.target, "kind", None) == "assembly" and len(names) > 1:
            # A1: a sub-assembly the flat view replaced by its units holds the path where they do: with "feet" its
            # units on the path that feet touch, else its units off the path that join it
            if s.kind == "feet":
                names = [n for n in names if n in on and any(has(g.kids[nb].part, "foot")
                                                             for nb in g.neighbours(n))] or names
            else:
                names = [n for n in names if n not in on and any(g.link(p, n) for p in path)] or names
        for name in names:
            if s.kind == "feet":
                feet = [nb for nb in g.neighbours(name) if has(g.kids[nb].part, "foot")]
                if name not in on or not feet:
                    raise LoadError(f"Support({name}, 'feet'): {'no Foot touches it' if name in on else 'it is not on the path'}"
                                    f": give the feet under a part on the path", source=s.source)
                out += [GroundHold(name, entry(g.link(name, f)), (0, 1, 2), (0, 1, 2), f"the foot {f}", foot=True)
                        for f in feet]
                continue
            if name in on:
                raise LoadError(f"Support({name}, {s.kind!r}): {name} is on the path; hold it at a port "
                                f"(Support(self.{name}.<port>, ...)) or name the part off the path that holds it",
                                source=s.source)
            joins = [p for p in path if g.link(p, name)]
            if not joins:
                raise LoadError(f"Support({name}): {name} joins nothing on the path: a support on nothing",
                                source=s.source)
            # held where it joins each path part, per screw group (its screw pattern, as a part off the path holds a
            # part by default: `held_at`): "fixed" rigid with the joints rigid and as a joint's pinned freedom with
            # them pinned (a row free to turn about its line, one screw every way, a spread pattern rigid);
            # "pinned" that pinned freedom in both bounds. Its screws are rated from the group's reaction (E1 final
            # fixes, R-I2: it was one ball point, and its screws unrated)
            for p in joins:
                for h in held_at(g, p, name, f"Support({name}, {s.kind!r})"):
                    if s.kind == "pinned":
                        h.dofs = h.pinned_dofs
                    h.rated = bool(h.screws)
                    out.append(h)
    return out


def _forces_at(fe: np.ndarray, t: float) -> tuple:
    """Internal forces at `t` (0..1) along a beam from its end forces: N, Vy, Vz, T, My, Mz (N, N·mm)."""
    return (-fe[0], -fe[1], -fe[2], -fe[3], -fe[4] * (1 - t) + fe[10] * t, -fe[5] * (1 - t) + fe[11] * t)


NOISE = 1e-9  # a moment under this share of a station's other actions (N·mm) is a solve's rounding (tolerance)
STRESS_NOISE = 1e-6  # MPa: a bending stress under this across a section is a solve's rounding (tolerance)


def _stress(sec, axes, forces, kt: float = 1.0) -> tuple[float, float, float]:
    """`(σ_eq, gradient depth, the Kt it took)`: the largest von Mises stress over the section's boundary (normal from
    N and the two moments on the effective section, `kt` times it on a hole's edge; shear 1.5V/A + T·t/J), and the
    section's extent along the bending gradient."""
    N, Vy, Vz, T, My, Mz = forces
    x, y, z = (np.asarray(a, float) for a in axes)
    e1, e2 = np.asarray(sec.e1), np.asarray(sec.e2)
    # the moment read in the section's own axes (its beam's y need not be its e1: a step turns them)
    f = np.cross(x, e1)
    f /= np.linalg.norm(f)
    moment = My * y + Mz * z
    M1, M2 = float(moment @ e1), float(moment @ f)

    def sigma(p, q):
        r = p * e1 + q * e2
        return abs(N / sec.area_eff + M1 * float(r @ f) / sec.i1_eff - M2 * float(r @ e1) / sec.i2_eff)

    best = max((sigma(p, q) for p, q in sec.edge), default=0.0)
    at_hole = kt * max((sigma(p, q) for p, q in sec.hole_edge), default=0.0)
    took = kt if at_hole > best else 1.0
    best = max(best, at_hole)
    thin = sec.thinnest  # the outline's least width, any way (fuzz B7: not along the principal axes, a square's any)
    tau = 1.5 * math.hypot(Vy, Vz) / sec.area_eff + abs(T) * thin / sec.j
    grad = M1 * f / sec.i1_eff - M2 * e1 / sec.i2_eff
    # the depth along the bending gradient where it bends; where its moment is rounding next to what else it carries
    # (a station at a moment's zero, or none), or where the bending stress itself is under `STRESS_NOISE` (a member
    # that carries nothing: its gradient's direction is the solve's rounding, which differs between machines, and with
    # it which stations a zone takes), its depth for any bending: a noise gradient's direction set L/d (B9)
    bends = (float(np.linalg.norm(moment)) > NOISE * (abs(T) + (abs(N) + math.hypot(Vy, Vz)) * sec.depth)
             and float(np.linalg.norm(grad)) * sec.deepest > STRESS_NOISE)
    depth = sec.extent(grad / np.linalg.norm(grad)) if bends and np.linalg.norm(grad) > 1e-12 else sec.deepest
    return math.sqrt(best * best + 3 * tau * tau), depth, took


@dataclass
class Path:
    """The path's parts, their data and allowables' inputs: by name, (data, along, temp, why); the profile's walls'
    thickness and infill (a boss's share of pull-out)."""

    names: list
    info: dict
    walls_t: float = 0.0
    infill: float = 1.0
    held: dict = field(default_factory=dict)  # a rated support's part off the path: name -> (material, data or None)


def _readings(model, case: Case, bound: str, path: Path, profile, decl) -> _Reading:
    """Solve `case` in `bound` and read it."""
    r = _Reading(case, bound)
    loads = {}
    for k, cs in model.load_nodes.items():
        mine = [c for c in cs if c in case.carried]
        if mine:
            loads[k] = np.r_[sum(c.force for c in mine), sum(c.moment for c in mine)]
    grounds = {ground: range(6) for _, _, ground in (*model.supports, *model.spares)}
    # R2: each drive's nut read at the case's force along its screw
    axial = {id(p): abs(sum(float(c.force @ np.asarray(p.rows[0])) for c in case.carried))
             for p in model.springs if p.kind == "drive"}
    if case.balance and not decl.supports:
        # held against rigid motion only (a machine on feet does not pull its feet down); the grounds tie nothing.
        # Supports the agent gives hold every case: a tower standing on a board it is screwed to
        fixed = {model.anchor: range(6), **grounds}
        frame = model.tied(bound, supports=False, axial=axial)
    else:
        fixed = grounds
        frame = model.tied(bound, axial=axial)
    extra: list = []
    while True:
        try:
            sol = solve(frame, fixed, loads)
            break
        except Unsolved as un:
            part = _free_part(model, un.mode)
            more = [sp for sp in model.spares if sp[0].holder == part and sp not in extra] if not case.balance else []
            if not more:
                r.free = _free_motion(model, frame, un.mode, bound)
                slides = _guided(model, un.mode)
                if slides:  # R2: it slides on its guides, its drive off the path: the load reaches no ground
                    r.unheld = (f"under {case.name} {slides}, and no drive on the path holds them along it (a ball-"
                                f"screw pair's nut and its fixed support, each a path part or screwed to one): put the "
                                f"parts they are screwed to on the path, or hold it along its rails (supports=)")
                    return r
                if not r.free.startswith("it turns about the joint"):
                    held = (None if case.balance and not decl.supports else
                            [*model.supports, *(sp for sp in model.spares if sp in extra)])
                    r.found = _found(model, bound, held, part, un.mode)
                return r
            extra += more  # a part free under these loads: held where the parts off the path hold it
            frame = model.tied(bound, extra=tuple(extra), axial=axial)
    # R2 (spec §5 "Grounding"): spares that ground every node the case's load enters the path at lock it to the
    # ground, and the path carries none of it (the feasibility study's 0mm along X: the cut grounded at x.rails,
    # x.bk and x.bf, where it entered x.bed): said, never a 0mm pass
    grounded = {sp[1] for sp in extra}
    if extra and loads and all(k in grounded for k in loads):
        r.unheld = (f"under {case.name} the path carries none of its load: it is held only where the load comes in "
                    f"(at {', '.join(dict.fromkeys(sp[0].by for sp in extra))}, off the path): put the parts that "
                    f"carry it on to the ground on the path, or hold it where it is held (supports=)")
        return r
    r.held_by = [sp[0].what for sp in extra]
    r.sol = sol
    r.springs = [(p, sol.spring_forces[k]) for k, p in enumerate(model.springs)]
    # the largest rotation's size, not its largest world component: a frame turned 45deg read a fold 1/sqrt2 small
    # (fuzz B6)
    r.rotation = float(np.linalg.norm(sol.u[:, 3:], axis=1).max())
    r.deflection = max((float(np.linalg.norm(sol.u[k][:3])) for k in loads), default=0.0)
    if case.belt is not None:
        r.slack = sum(float(c.force @ sol.u[k][:3]) for k, cs in model.load_nodes.items() for c in cs
                      if c in case.carried) / case.tension
        wraps = [(k, c) for k, cs in model.load_nodes.items() for c in cs if c in case.carried]
        if len(wraps) >= 2:
            (ka, ca), (kb, cb) = max(((a, b) for a in wraps for b in wraps),
                                     key=lambda ab: float(np.linalg.norm(ab[0][1].point - ab[1][1].point)))
            e = (cb.point - ca.point) / max(np.linalg.norm(cb.point - ca.point), 1e-12)
            r.closing = float((sol.u[ka][:3] - sol.u[kb][:3]) @ e)
    index = {id(b): i for i, b in enumerate(frame.beams)}
    for name, m in model.members.items():
        data, along, temp, _ = path.info[name]
        allow = (d.allowable(data, along, case.kind, temp=temp, profile=profile) if isinstance(data, d.Printed) else
                 _metal_allowable(data, case.kind, profile))
        zones = getattr(m, "zones", [])
        worst, peak = None, None
        squeezed: dict = {}  # station -> (its length, the largest compression there)
        for mb in m.beams:
            fe = sol.beam_ends[index[id(mb.beam)]]
            axes = _axes(frame.nodes[mb.beam.i], frame.nodes[mb.beam.j], mb.beam.y)[1]
            s0, s1 = mb.h0, mb.h1
            # its stations, then its ends (fuzz B2: a point load's moment peaks at a beam's end, a support's face or
            # a load's node, which a station touches or not as the overlap rounds), each on the section there
            reads = [(g.s, min(1.0, max(0.0, (g.s - s0) / (s1 - s0))), g, True) for g in mb.groups]
            reads += [(h, t, g, False) for h, t, at in ((s0, 0.0, mb.ends[0]), (s1, 1.0, mb.ends[1])) for g in at]
            for at, t, g, own in reads:
                forces = _forces_at(fe, t)
                sigma, depth, kt = _stress(g.section, axes, forces, d.KT_HOLE.value)
                if own:
                    squeezed[g.s] = (g.w, max(squeezed.get(g.s, (0.0, 0.0))[1], -forces[0]))
                # a joint's or a contact's Saint-Venant zone is the joint check's; a load's or a support's is read,
                # M·c/I on the gross section at its node or face (fuzz B2: skipped, nothing rated a cantilever's root
                # or a short stub)
                zone = next((why for h, why in zones if why not in READ and abs(h - at) < max(depth, 1e-6)), "")
                st = Station(name, at, sigma, allow, allow.use(sigma), forces, kt, zone, depth, g.section)
                if not zone and (worst is None or _more(st.use, worst.use)):
                    worst = st
                if peak is None or _more(st.use, peak.use):
                    peak = st
        if squeezed:  # a strut is compressed along its length: a ply's local compression in a lap is not one
            total = sum(w for w, _ in squeezed.values())
            r.compression[name] = sum(w * max(c, 0.0) for w, c in squeezed.values()) / total if total > 0 else 0.0
        if worst is not None:
            r.worst[name] = worst
        if peak is not None:
            r.depth[name] = peak.depth
        r.sag[name] = _sag(model, m, sol)
    r.turned = _turned(model, frame, sol)
    patches: dict = {}  # a contact's corners' forces summed: what its patch bears
    bearing: dict = {}  # a contact's ties: force, moment about the origin, on its b from its a
    through: dict = {}  # a joint's ties (its screws, and a rigid lap's grip on its patch): force, moment about the origin
    across: dict = {}  # all that passes from part a to part b (joints, grips, contacts): force, moment about the origin
    held: dict = {}  # a rated support's screw group: its reaction, on the group's b from its a, about the origin
    for i, tie in enumerate(frame.ties):
        if not tie.tag or tie.tag[0] not in ("joint", "grip", "contact", "touch", "jointed", "support", "slide"):
            continue
        tf = sol.tie_forces[i]
        if tie.tag[0] in ("touch", "jointed", "slide"):
            r.bonds.append((tie.tag[0], tie.tag[1], tf))
            continue
        rows = np.asarray(tie.frame, float)
        p = np.asarray(frame.nodes[tie.i], float)
        f, m = rows.T @ tf[:3], rows.T @ tf[3:]
        m = m + np.cross(p, f)
        what = tie.tag[1]
        if tie.tag[0] == "support":  # on the path part from the ground (the part off the path that holds it)
            sj = model.held_joints.get(id(what))
            if sj is not None:
                way = 1.0 if what.holder == sj.b else -1.0
                f0, m0 = held.get(id(sj), (sj, np.zeros(3), np.zeros(3)))[1:]
                held[id(sj)] = (sj, f0 + way * f, m0 + way * m)
            continue
        if tie.tag[0] == "contact":
            key = id(what)
            patches[key] = (what, patches[key][1] + tf if key in patches else np.array(tf, float))
            f0, m0 = bearing.get(key, (np.zeros(3), np.zeros(3)))
            bearing[key] = (f0 + f, m0 + m)
        else:
            f0, m0 = through.get(id(what), (np.zeros(3), np.zeros(3)))
            through[id(what)] = (f0 + f, m0 + m)
            if tie.tag[0] == "grip" and tf[0] > 0:  # a rigid lap's patch bears where its grip presses
                c = what.contact
                bear = np.zeros(6)
                bear[0] = tf[0]
                patches[id(c)] = (c, patches[id(c)][1] + bear if id(c) in patches else bear)
        sign = 1.0 if (what.a, what.b) == tuple(sorted((what.a, what.b))) else -1.0
        key = tuple(sorted((what.a, what.b)))
        f0, m0 = across.get(key, (np.zeros(3), np.zeros(3)))
        across[key] = (f0 + sign * f, m0 + sign * m)
    for j in model.joints:
        if id(j) in through:
            total = through[id(j)]
            if not j.lap and j.contact is not None and id(j.contact) in bearing:
                # what crosses the whole joint: its screws and its own patch's bearing. The bolt group's shares model
                # the patch's bearing themselves (prying about its edge); the screws' tie alone is one side of the
                # solver's split between two redundant ties, its pull the patch's bearing over again (E1 final fixes,
                # R-I1: the help's tower read 157N a screw at 60N, M·c/Σc² 92N)
                c = j.contact
                way = 1.0 if (c.a, c.b) == (j.a, j.b) else -1.0
                total = (total[0] + way * bearing[id(c)][0], total[1] + way * bearing[id(c)][1])
            r.joints.append(_rate_joint(model, j, total, across, case, bound, path, profile))
    for sj, f, m in held.values():
        r.joints.append(_rate_joint(model, sj, (f, m), across, case, bound, path, profile))
    r.bonds += [("contact", c, tf) for c, tf in patches.values()]
    return r


def _data(path: "Path", name: str):
    """A joint's part's data: a path part's, else a support's (off the path: None when it has none)."""
    return path.info[name][0] if name in path.info else path.held.get(name, ("", None))[1]


def _rate_joint(model, j, total, across, case: Case, bound: str, path: "Path", profile) -> JointReading:
    """A joint's screws rated (spec §4) under `total`, what crosses it (force and moment about the origin, on b from
    a: its screws' ties, a rigid lap's grip on its patch, and but for a lap its own patch's bearing; a support's screw
    group its reaction), in its rows; its tab checked when one part runs along the screws and they stand outside its
    section, each screw's share of the net pull plus the prying of the moment about the tab's root; a lap's couple and
    the moment its seam carries (`across`: all that passes between its two parts)."""
    from aicad.structure import joints as jt

    rows = np.asarray(j.frame, float)
    n, u, v = rows
    f, m = total
    force, moment = rows @ f, rows @ (m - np.cross(j.point, f))
    points = [(float((np.asarray(s.point) - j.point) @ u), float((np.asarray(s.point) - j.point) @ v))
              for s in j.screws]
    seam = None
    if j.lap:  # all that passes between its two parts, about its screws' centroid, in its rows
        key = tuple(sorted((j.a, j.b)))
        fa, ma = across[key]
        sign = 1.0 if (j.a, j.b) == key else -1.0
        seam = rows @ (sign * (ma - np.cross(j.point, fa)))
        # a lap's twist about its screws is the seam's as a whole (design choice: the rigid tie of a line model also
        # takes the couple its shoulders' offset from the screws makes, which the plies' own in-plane bending carries).
        # It holds while the shoulders' bearing faces span the screws' line across the seam, so their bearing can
        # shift onto it (the probe's: the face y -63..-5, the screws' centroid at y -44; its 2.4kN of bearing can
        # carry 70 N·m about its own centre): screws standing outside the faces' extent would take the tie's own
        # twist, which this does not check (E1 Fix C1, for the spec's Outcome)
        moment = np.array([seam[0], moment[1], moment[2]])
    # a lap's moment about its row is a couple across its plies only where the frame frees it (the pinned bound, a
    # row of screws): there the tie carries none; where the tie carries it, it pries (E1 Fix B)
    shares = jt.shares(points, force, moment, j.edge, j.lap and 4 not in j.held(bound))
    data_a, data_b = _data(path, j.a), _data(path, j.b)
    screw = j.screws[0]
    boss = jt.boss_share(path.walls_t, path.infill, screw.screw.d.value)
    worst = max((jt.rate(sh, kind=screw.kind, screw=screw.screw, into=data_b, through=data_a, case_kind=case.kind,
                         profile=profile, t_through=j.plies[0], t_into=j.plies[1], slot=screw.slot, boss=boss)
                 for sh in shares), key=lambda r: r.use)
    if j.support:  # a support off the path with no data: what of the screw it does not rate, said
        for name, what in ((j.b, "pull-out"), (j.a, "head bearing")):
            if name not in path.info and _data(path, name) is None:
                worst.lines.append(f"{name} is {path.held.get(name, ('', None))[0]}, which has no strength data: its "
                                   f"{what} not rated")
    out = JointReading(j, force, moment, worst)
    if j.lap:
        out.couple = float(np.hypot(force[1], force[2]))
        bend = rows @ np.cross(n, model.members[j.a].axis)  # the plies' bending: about the patch's line square to a's axis
        out.carried = abs(float(seam @ bend)) / max(float(np.linalg.norm(bend)), 1e-12)
    else:
        # the tab bends on its screws' pull: each screw's share of the net pull plus, where the moment about an axis
        # along the tab's root lifts the tab's side, the prying of it about the patch's far edge (a tab running along
        # u turns about v; along v, about u). The moment about the tab's own direction never passes its root (FixAB:
        # the rigid bridge's 6.07 N·m), and a moment that presses the tab's side down bears on its own tip, which
        # unloads its root: the research's plain cantilever on the uplift (R-I1: on the net pull alone
        # a tower's tab under a sideways push read 0MPa)
        out.tab = _tab(model, j, points, (float(force[0]), float(moment[1]), float(moment[2])), path, case, profile)
    return out


def _lifting(points, load, side: str, sign: float, edge) -> list:
    """Each screw's pull on a tab on the `side` ("u" or "v") of `sign` (+1, -1) of the section: the joint's net pull
    shared evenly, plus the moment about the axis along the tab's root (`load` = (Fn, Mu, Mv), the constraint on b,
    a's force on it) where it lifts that side, an elastic bolt group turning about the patch's opposite edge (`edge`
    from the screws' centroid; None: about the centroid): lift·c/Σc², c each screw's distance from that edge on the
    tab's side (0 behind it). A net push takes its share off (a foot pressed down off its middle lifts no screw while
    the push stays inside its patch), and no screw pulls less than nothing."""
    fn, mu, mv = load
    net = -fn / len(points)
    axis = 0 if side == "u" else 1
    lift = sign * mv if side == "u" else -sign * mu  # Mv = -Σ u·f, Mu = Σ v·f: a pull on the +u side is +Mv
    if lift <= 0:
        return [max(net, 0.0)] * len(points)
    pivot = (edge[2 * axis] if sign > 0 else edge[2 * axis + 1]) if edge else 0.0
    c = [max(sign * (p[axis] - pivot), 0.0) for p in points]
    total = sum(x * x for x in c)
    return [max(net + (lift * x / total if total > 1e-9 else 0.0), 0.0) for x in c]


def _tab(model, j, points, load, path, case, profile):
    """A screw standing outside the section of the part that runs along the screws (a foot's tab under a leg): the
    tab bends, 6·T·e/(w·t²), along e, T its screws' pull (`_lifting` from `load`, (Fn, Mu, Mv) in the joint's rows);
    else None."""
    from aicad.structure import joints as jt

    n = np.asarray(j.frame[0], float)
    for name, way, t in ((j.a, -1, j.plies[0]), (j.b, +1, j.plies[1])):
        if name not in model.members:  # a support's part, off the path
            continue
        m = model.members[name]
        if abs(float(m.axis @ n)) < 0.5 or t <= 0:
            continue
        h = float((j.point + way * n * (t + 0.5)) @ m.axis)
        station = min(m.groups, key=lambda st: 0.0 if abs(st[0].s - h) <= st[0].w / 2 else abs(st[0].s - h))
        sec = min((g.section for g in station), key=lambda sc: float(np.linalg.norm(np.subtract(sc.centre, j.point)
                                                                                   - n * float(np.subtract(sc.centre, j.point) @ n))))
        u, v = np.asarray(j.frame[1]), np.asarray(j.frame[2])
        c = np.asarray(sec.centre) - j.point
        pts = [c + p * np.asarray(sec.e1) + q * np.asarray(sec.e2) for p, q in sec.edge]
        box = (min(float(x @ u) for x in pts), max(float(x @ u) for x in pts),
               min(float(x @ v) for x in pts), max(float(x @ v) for x in pts))
        worst = None
        sides: dict = {}
        for k, (pu, pv) in enumerate(points):
            eu = max(box[0] - pu, pu - box[1], 0.0)
            ev = max(box[2] - pv, pv - box[3], 0.0)
            if max(eu, ev) <= 0:
                continue
            key = ("u", pu > box[1]) if eu >= ev else ("v", pv > box[3])
            each = _lifting(points, load, key[0], 1.0 if key[1] else -1.0, j.edge)[k]
            if each < jt.NOISE:  # none, or the solver's float noise
                continue
            e, width, along_dir = (eu, box[3] - box[2], u) if eu >= ev else (ev, box[1] - box[0], v)
            pull, near, *_ = sides.get(key, (0.0, math.inf, width, along_dir))
            sides[key] = (pull + each, min(near, e), width, along_dir)
        for pull, e, width, along_dir in sides.values():
            # the tab carries its screws' pull from the nearest screw out (the research's reading: the near screw
            # holds the tab down; one farther out adds its pull there)
            sigma = jt.tab_stress(pull, e, width, t)
            data, _, temp, _ = path.info[name]
            along = _along_layers(model.members[name].built, along_dir, profile)
            allow = d.allowable(data, along, case.kind, temp=temp, profile=profile) if isinstance(data, d.Printed) \
                else _metal_allowable(data, case.kind, profile)
            if worst is None or allow.use(sigma) > worst[1].use(worst[0]):
                worst = (sigma, allow, name, e, width, t)
        if worst is not None:
            return worst
    return None


def _metal_allowable(data, kind: str, profile):
    """A metal's allowable: its typical yield / the safety factor."""
    sf = d.safety(kind, profile)
    return d.Allowable(data.yield_ / sf.value, data.yield_, d.Factor(1.0, METALS), d.Factor(1.0, METALS),
                       d.Factor(1.0, METALS), sf, True, data.name)


def _sag(model, m, sol) -> float:
    """A member's deflection across its axis from the chord of its two end nodes, as displaced (mm)."""
    nodes = list(m.nodes.values())
    if len(nodes) < 3:
        return 0.0
    pts = np.array([model.frame.nodes[k] for k in nodes])
    h = pts @ m.axis
    a, b = nodes[int(np.argmin(h))], nodes[int(np.argmax(h))]
    out = 0.0
    for k, hk in zip(nodes, h):
        t = (hk - h.min()) / max(h.max() - h.min(), 1e-9)
        dv = sol.u[k][:3] - (sol.u[a][:3] * (1 - t) + sol.u[b][:3] * t)
        out = max(out, float(np.linalg.norm(dv - (dv @ m.axis) * m.axis)))
    return out


def _turned(model, frame, sol) -> list:
    """The members and joints the frame turns most across: `(radians, what)`, largest first."""
    out = []
    for name, m in model.members.items():
        rots = [sol.u[k][3:] for k in m.nodes.values()]
        if len(rots) > 1:
            out.append((max(float(np.linalg.norm(a - b)) for a in rots for b in rots), name))
    for j in model.joints:
        out.append((float(np.linalg.norm(sol.u[j.nodes[0]][3:] - sol.u[j.nodes[1]][3:])), f"the joint {j.name}"))
    return sorted(out, key=lambda t: -float(f"{t[0]:.4g}"))  # equal to 4 figures: in order (float noise ties)


def _guided(model, mode) -> str:
    """R2: the words for a free motion that slides carriages along their rails (each moving carriage's motion
    relative to its rail along the rail, within 1%), else ""."""
    guides = [p for p in model.springs if p.kind == "guide"]
    if not guides:
        return ""
    rel = {id(p): mode[p.nodes[1]][:3] - mode[p.nodes[0]][:3] for p in guides}
    peak = max(float(np.linalg.norm(v)) for v in rel.values())
    if peak < 1e-9:
        return ""
    moving = [p for p in guides if float(np.linalg.norm(rel[id(p)])) > 0.5 * peak]
    if not all(abs(float(rel[id(p)] @ np.asarray(p.rows[0]))) > 0.99 * float(np.linalg.norm(rel[id(p)]))
               for p in moving):
        return ""
    axis = "xyz"[int(np.argmax(np.abs(np.asarray(moving[0].rows[0]))))]
    return f"{', '.join(dict.fromkeys(p.b for p in moving))} slide along {axis} on their rails"


def _free_part(model, mode) -> str:
    """The path part that moves most in a free motion, its turning counted at half its length (R2: a screw spinning
    about its own axis moves none of its nodes, and the part named was rounding's: the feasibility study's "x.rails[0]
    is free to turn about z")."""
    best, found = -1.0, ""
    for name, m in model.members.items():
        amp = max(max(float(np.linalg.norm(mode[k][:3])), float(np.linalg.norm(mode[k][3:])) * m.length / 2)
                  for k in m.nodes.values())
        if amp > best:
            best, found = amp, name
    return found


def _free_motion(model, frame, mode, bound: str) -> str:
    """The free motion in words: in the pinned bound the joint that turns most in it (when it turns there), else the
    part that moves most and along which axis."""
    peak = float(np.abs(mode[:, 3:]).max()) or 1.0
    if bound == "pinned":
        best, what = 0.0, ""
        for j in model.joints:
            rel = float(np.linalg.norm(mode[j.nodes[0]][3:] - mode[j.nodes[1]][3:]))
            if rel > max(best, 0.2 * peak):
                best, what = rel, (f"it turns about the joint {j.name}'s "
                                   f"{'screws' if j.pattern != 'single' else 'screw'}")
        if what:
            return what
    part = _free_part(model, mode)
    m = model.members[part]
    keys = list(m.nodes.values())
    v = max((mode[k][:3] for k in keys), key=np.linalg.norm)
    w = np.mean([mode[k][3:] for k in keys], axis=0)
    if float(np.linalg.norm(w)) * m.length > 0.5 * float(np.linalg.norm(v)):  # it turns more than it moves
        k = max(keys, key=lambda k: float(np.linalg.norm(mode[k][:3])))
        on = np.asarray(frame.nodes[k], float) + np.cross(w, mode[k][:3]) / float(w @ w)  # a point on its axis
        axis = "xyz"[int(np.argmax(np.abs(w)))]
        at = ", ".join(_mm(float(x)) for x in on)
        return f"{part} is free to turn about {axis} (a line through ({at})): nothing on the path holds it that way"
    axis = "xyz"[int(np.argmax(np.abs(v)))]
    return f"{part} is free to move along {axis}: nothing on the path holds it that way"


def _along(axis) -> str:
    """A member's axis in words: the world axis it runs along, else its direction."""
    a = np.asarray(axis, float)
    k = int(np.argmax(np.abs(a)))
    return "xyz"[k] if abs(a[k]) > 0.999 else "(" + ", ".join(f"{x:.2g}" for x in a) + ")"


def _found(model, bound: str, held, part: str, mode=None) -> str:
    """A mechanism's diagnosis (the after-probe's stuck point 3: a free motion named with nothing else): the members
    the path made (and the axis each was sliced along), the joints it recognised between them (their screws), the
    contacts, press fits and bare joint()s, the supports (`held`; None: the loads balance, so the frame is held against
    rigid motion only, at its first part), and the fix for the free `part` (in its free motion `mode`: sliding along
    its sliding joints, the axis' own motion, its drive's to hold)."""
    members = ", ".join(f"{n} (along {_along(m.axis)})" for n, m in model.members.items())
    joints = ", ".join(j.name for j in model.joints) or "none"
    kinds = {"contact": "contacts", "touch": "press fits", "jointed": "joint()s alone", "clamp": "plies clamped",
             "slide": "sliding joints"}
    bonds = {}
    for kind, a, b, _, _, only in model.bonds:
        if only is None or only == bound:
            bonds.setdefault(kinds.get(kind, kind), []).append(f"{a}–{b}")
    bonded = "; ".join(f"{k}: {', '.join(dict.fromkeys(v))}" for k, v in bonds.items()) or "no contacts"
    first = next(n for n, m in model.members.items() if model.anchor in m.nodes.values())
    if held is None:
        supports = f"none tied (its loads balance: held against rigid motion only, at {first})"
    else:
        named = []
        for h, _, _ in held:
            group = f" by {len(h.screws)} screws" if h.screws else ""
            named.append(f"{h.what} on {h.holder}{group}")
        supports = ", ".join(dict.fromkeys(named)) or "none"
    near = model.near.get(part, [])
    on = [nb for nb in near if nb in model.members and nb != part]
    on.sort(key=lambda nb: frozenset((part, nb)) not in model.read_jointed)  # its joint() read as a contact first
    off = [nb for nb in near if nb not in model.members]
    rides = _riding(model, bound, part, mode)
    if rides:  # A1: free along its sliding joints, the axis' own motion (not a screw)
        axis, slid = rides
        fix = (f"{part} slides along {axis} on its sliding joints ({', '.join(slid)}): that is its axis' motion, "
               f"which its drive holds, not the frame: size a push along it with mech.drives_ok and load {part} across "
               f"its rods here, or hold it where its drive does (supports=[Support(<a port of {part}>)])")
    elif on and frozenset((part, on[0])) in model.read_jointed:
        fix = (f"the joint() between {part} and {on[0]} is read as their contact (its faces touch), which only bears: "
               f"screw {part} to {on[0]} (holes that line up: screw_fits(..., load=) rates them), or hold it: "
               f"supports=[Support(<a port of {part}>)]")
    elif on:
        fix = (f"screw {part} to {on[0]} (holes that line up: screw_fits(..., load=) rates them), or a joint(), "
               f"or hold it: supports=[Support(<a port of {part}>)]")
    else:
        fix = f"hold it: supports=[Support(<a port of {part}>)]"
    if off and not rides:
        fix += f" or Support(self.{off[0]}) (it joins {part}, off the path)"
    return (f"the path's members: {members}; joints: {joints}; {bonded}; supports: {supports}. Fix: {fix}")


def _riding(model, bound: str, part: str, mode) -> tuple | None:
    """`(axis, joints)` when `part`'s free motion `mode` slides it along all its sliding joints (each joint's axis
    along its motion, which turns it less than it moves it): the world axis it slides along and the joints; else
    None."""
    if mode is None or part not in model.members:
        return None
    joints = [what for kind, a, b, _, what, only in model.bonds
              if kind == "slide" and part in (a, b) and only in (None, bound)]
    if not joints:
        return None
    m = model.members[part]
    keys = list(m.nodes.values())
    v = max((mode[k][:3] for k in keys), key=np.linalg.norm)
    w = np.mean([mode[k][3:] for k in keys], axis=0)
    size = float(np.linalg.norm(v))
    if size < 1e-12 or float(np.linalg.norm(w)) * m.length > 0.5 * size:
        return None
    along = v / size
    if not all(abs(float(np.asarray(t.axis, float) @ along)) > 0.99 for t in joints):
        return None
    return "xyz"[int(np.argmax(np.abs(along)))], list(dict.fromkeys(f"{t.a}–{t.b}" for t in joints))


def _along_layers(b, direction, profile) -> bool:
    """Whether a stress along `direction` in placed child `b` runs along its layers: within 45° of square to its
    print direction."""
    pd = _placed(b, print_direction_of(b.part, profile).value)
    return abs(float(pd @ np.asarray(direction, float))) < math.cos(math.radians(45))


def _placed(b, v) -> np.ndarray:
    from aicad.kernel.evaluate import placed_direction

    out = np.asarray(placed_direction(b, v), float)
    return out / np.linalg.norm(out)


READ = ("a load", "a support")  # the zones whose stresses holds reads (fuzz B2); a joint's or a contact's it skips


def _more(a: float, b: float) -> bool:
    """`a` over `b` by more than float noise (1e-6 of it): a tie keeps the first reading (rigid before pinned), so a
    turned twin of a frame reads as the frame does."""
    return a > b * (1 + 1e-6) + 1e-12
