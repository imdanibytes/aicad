"""`holds` measured (E1 spec §3, Task 7): the path's loads in cases (each belt alone; the weight; each drive's peak;
the agent's loads by kind), each solved on the path's frame with its joints rigid and pinned (the two bounds); the
deflections and the belts' slack; each member's stress at its stations against its print direction's allowable,
outside its joints' Saint-Venant zones, a hole's Kt applied; each member's validity (L/d, steps, large deflection);
the verdict and its record. Working units N, mm, MPa."""
import math
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.core.units import Quantity, mm, record_text
from aicad.errors import AicadError
from aicad.kernel.connections import graph
from aicad.kernel.frame_model import BOUNDS, build_model
from aicad.kernel.loads import (balanced, belt_forces, belt_name, carry, default_supports, drive_forces,
                                holder_at, neighbour_supports, units_of, user_force, weight_forces)
from aicad.structure import data as d
from aicad.structure.frame import IllConditioned, Undecided, Unsolved, _axes, solve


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


# a worst member under this share of its allowable carries nothing: a vacuous pass (probe FINDINGS quick fix 11: the
# CoreXY's "worst member x1e-17", a lone belt's loads balanced away)
VACUOUS = 1e-6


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
class Reading:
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
        tab = self.tab[0] / self.tab[1].value.value if self.tab else 0.0
        return max(self.rating.use, tab)


def _x(use: float) -> str:
    """A utilisation as a message prints it: three figures, so one just over 1 reads over it (x1.05, not x1)."""
    return f"{use:.3g}"


def _mm(x: float) -> str:
    return record_text(Quantity(x, "length"))


def _n(x: float) -> str:
    return record_text(Quantity(x, "force"))


_TEMP_WHY = {"declared": "declared", "stepper": "touches a stepper (40-60°C, assumed 50)", "room": "room"}


def _service_temp(part, g, name: str, profile) -> tuple[float, str]:
    """A path part's service temperature (`kernel.connections.service_temp`, the rule W2's clip hosts share): its own
    `service_temp`, else 50°C when it touches a stepper (assumed: the middle of 40–60°C), else 25°C."""
    from aicad.kernel.connections import service_temp

    temp, why = service_temp(g, name, part, profile)
    return temp, _TEMP_WHY[why]


def _cases(node, decl, declared, g, path: list, reader, profile, lost: list | None = None) -> list[Case]:
    """The load cases `decl` checks: each belt alone (its tension), the weight, each drive's peak, the agent's loads
    by kind; `loads=` narrows them. A case none of whose loads reaches the path is left out, its loads `(Force, why)`
    kept in `lost` (R1 batch 9: `measure_holds` fails on them when no case is left)."""
    from aicad.kits.mech.belt import Belt
    from aicad.kits.mech.sizing import Drives
    from aicad.structure.holds import WEIGHT, Load

    on = set(path)
    chosen = decl.loads
    belts = [c.part for c in node.children.values() if isinstance(c.part, Belt)]
    drives = [x for x in declared if isinstance(x, Drives) and not x.rule]  # R1: a screw drive's torque, once
    loads = [x for x in (chosen or ()) if isinstance(x, Load)]
    if chosen is None:
        want_belts, want_weight, want_drives = belts, True, drives
    else:
        want_belts = [x for x in chosen if isinstance(x, Belt)]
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
                from aicad.kernel.loads import stands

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
        names = [n for n, c in g.kids.items() if not isinstance(c.part, Belt)]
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
    from aicad.core.part import Port
    from aicad.kernel.loads import Held, entry, held_at
    from aicad.kernel.evaluate import port_frame
    from aicad.parts import Foot
    from aicad.structure.holds import LoadError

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
            out.append(Held(holder, np.asarray(origin, float), dofs, dofs, f"Support({s.target}, {s.kind!r})"))
            continue
        names = units_of(node, s.target)  # a pattern's instances; a sub-assembly's units (A1)
        if getattr(s.target, "kind", None) == "assembly" and len(names) > 1:
            # A1: a sub-assembly the flat view replaced by its units holds the path where they do: with "feet" its
            # units on the path that feet touch, else its units off the path that join it
            if s.kind == "feet":
                names = [n for n in names if n in on and any(isinstance(g.kids[nb].part, Foot)
                                                             for nb in g.neighbours(n))] or names
            else:
                names = [n for n in names if n not in on and any(g.link(p, n) for p in path)] or names
        for name in names:
            if s.kind == "feet":
                feet = [nb for nb in g.neighbours(name) if isinstance(g.kids[nb].part, Foot)]
                if name not in on or not feet:
                    raise LoadError(f"Support({name}, 'feet'): {'no Foot touches it' if name in on else 'it is not on the path'}"
                                    f": give the feet under a part on the path", source=s.source)
                out += [Held(name, entry(g.link(name, f)), (0, 1, 2), (0, 1, 2), f"the foot {f}", foot=True)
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
    # (a station at a moment's zero, or none), its depth for any bending: a noise gradient's direction set L/d (B9)
    bends = float(np.linalg.norm(moment)) > NOISE * (abs(T) + (abs(N) + math.hypot(Vy, Vz)) * sec.depth)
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


def _readings(model, case: Case, bound: str, path: Path, profile, decl) -> Reading:
    """Solve `case` in `bound` and read it."""
    r = Reading(case, bound)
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
        except Undecided as err:  # R2 fix A4 (fix-A3-rereview I2): in the user's terms, never a frame node
            raise err.reworded(_undecided_text(model, case, bound, err)) from None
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
                st = Station(name, at, sigma, allow, sigma / allow.value.value, forces, kt, zone, depth, g.section)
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
        # unloads its root: the research's plain cantilever on the uplift (E1 final fixes, R-I1: on the net pull alone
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
            if worst is None or sigma / allow.value.value > worst[0] / worst[1].value.value:
                worst = (sigma, allow, name, e, width, t)
        if worst is not None:
            return worst
    return None


def _metal_allowable(data, kind: str, profile):
    """A metal's allowable: its typical yield / the safety factor."""
    sf = d.safety(kind, profile)
    return d.Allowable(data.yield_ / sf.value, data.yield_, d.Factor(1.0, d.METALS), d.Factor(1.0, d.METALS),
                       d.Factor(1.0, d.METALS), sf, True, data.name)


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


def _undecided_text(model, case: Case, bound: str, err) -> str:
    """R2 fix A4 (fix-A3-rereview I2): a load aicad can't tell drives a free motion (`structure.frame.Undecided`), in
    `holds`' terms: the case and its `Load`s, the parts that move (the carriages sliding on their rails, else the part
    that moves most and how), why (`err.reason`: the work, the reach, the members it bends) and the fixes."""
    loads = list(dict.fromkeys(c.of.what for c in case.carried))
    which = (", ".join(loads[:3]) + (f" and {len(loads) - 3} more" if len(loads) > 3 else "")) or "its load"
    verb = "drive" if len(loads) > 1 else "drives"
    mode = err.motion
    slides = _guided(model, mode) if mode is not None else ""
    if slides:
        what = slides
        fix = ("hold it along its rails (a ball-screw pair's nut and its fixed support on the path, each a path "
               "part or screwed to one, or supports=)")
    elif mode is not None:
        what = _moves(model, mode)
        fix = "hold it that way (a joint, a drive or a support on the path)"
    else:
        what, fix = "a free motion of the path", "hold it (a joint, a drive or a support on the path)"
    named = ", ".join(err.members[:3])
    pinned = " with its joints pinned (the outer bound)" if bound == "pinned" else ""
    return (f"under {case.name}{pinned} can't tell whether {which} {verb} a free motion (ill-conditioned): {what}; "
            f"{err.reason}: {fix} if it is meant to be still"
            + ("" if err.capped else ", or square the load to it if it is meant to run free")
            + (f"; or give the slenderest of {named} a stiffer section or a shorter span" if named else ""))


def _moves(model, mode) -> str:
    """The part that moves most in a free motion and how, in words ("x.plate moves along x", "turns about z")."""
    part = _free_part(model, mode)
    m = model.members[part]
    keys = list(m.nodes.values())
    v = max((mode[k][:3] for k in keys), key=np.linalg.norm)
    w = np.mean([mode[k][3:] for k in keys], axis=0)
    if float(np.linalg.norm(w)) * m.length > 0.5 * float(np.linalg.norm(v)):
        return f"{part} turns about {'xyz'[int(np.argmax(np.abs(w)))]}"
    return f"{part} moves along {'xyz'[int(np.argmax(np.abs(v)))]}"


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
    if rides:  # A1: free along its sliding joints, the axis' own motion (the Task 8 review's minor 2: not a screw)
        axis, slid = rides
        fix = (f"{part} slides along {axis} on its sliding joints ({', '.join(slid)}): that is its axis' motion, "
               f"which its drive holds, not the frame: size a push along it with mech.drives and load {part} across "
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


def _path_info(node, path: list, g, profile) -> tuple[dict, str]:
    """The path parts' data, by name `(data, None, temp, why)` (`along` set once their members are built), and "" ; or
    `({}, why)` naming the first part with no stiffness or strength data."""
    from aicad.process import mechanical_of

    info = {}
    for name in path:
        b = node.children[name]
        mat, data = mechanical_of(b.part, profile)
        if data is None:
            known = ", ".join([*d.PRINTED, *d.METAL])
            return {}, (f"{name} is {mat}, which has no stiffness or strength data in aicad ({known}): leave it off "
                        f"the path, or make it of one of these")
        temp, why = _service_temp(b.part, g, name, profile)
        info[name] = (data, None, temp, why)
    return info, ""


def _path_model(node, g, path: list, links: dict, info: dict, carried: list, held: list, profile,
                spare=()) -> tuple:
    """`(model, Path)`: the path's frame built, each member's along-the-layers and joints' zones read into `info`.
    `measure_holds` and belt_ok's frame rule share it."""
    from aicad.process import mechanical_of

    model = build_model(node, g, path, profile, links, carried, held, spare)
    for name, m in model.members.items():
        data, _, temp, why = info[name]
        info[name] = (data, _along_layers(node.children[name], m.axis, profile), temp, why)
        m.zones = _zones(model, name, m)
    others = {h.by: mechanical_of(node.children[h.by].part, profile) for h in held if h.rated}
    return model, Path(path, info, profile.walls * profile.nozzle.value, profile.infill, others)


def _units_on(node, parts) -> list:
    """A holds path's parts as `node`'s children (A1: its flat view's units, a direct-child sub-assembly standing for
    its units), each once, in order."""
    return list(dict.fromkeys(k for p in parts for k in units_of(node, p)))


def measure_holds(node, decl, profile, declared=(), reader=None):
    """`decl` (a `Holds`) on `node`'s placed children."""
    from aicad.kernel.measure import _result
    from aicad.kernel.units import resolve
    from aicad.kits.mech.belt import Belt
    from aicad.structure.holds import Load, LoadError

    for x in decl.loads or ():  # A1: a load's port and a belt named by the user, each exported up to a direct child
        if isinstance(x, (Load, Belt)):
            resolve(node.whole or node, x.port.owner if isinstance(x, Load) else x, decl)
    path = _units_on(node, decl.path)  # A1: `node` is the checking node's flat view
    g = graph(node)
    info, why = _path_info(node, path, g, profile)
    if why:
        return _result(node, decl, FAIL, why)
    links = _path_links(g, path)
    lonely = _disconnected(path, links)
    between = _between(g, path, lonely) if lonely else []
    unread = _t_slot(g, path + between, links)
    if unread:  # R1 batch 9: members joined only by T-slot hardware off the path, touching or apart, say it alike
        return _result(node, decl, FAIL, _t_slot_text(g, path, lonely, between, unread), code="bad-load")
    if lonely:
        named = (f" (off it: {', '.join(between)}): {_holds_call(path + between)}" if between else "")
        return _result(node, decl, FAIL, f"the path is not connected: {', '.join(lonely)} joins none of "
                       f"{', '.join(p for p in path if p not in lonely)} (no screw, contact, press fit, sliding fit "
                       f"or joint() between them): list the parts between{named}, or join them",
                       code="bad-load")
    lost: list = []
    try:
        cases = _cases(node, decl, declared, g, path, reader, profile, lost)
    except LoadError as err:
        return _result(node, decl, FAIL, err.message, code="bad-load")
    if not cases:  # R1 batch 9: it passed "nothing to hold" (probe a's tip load on a beam that never carried it)
        return _result(node, decl, FAIL, _unreached_text(g, path, lost), code="bad-load")
    try:
        held = _supports(node, decl, g, path) if decl.supports or any(not c.balance for c in cases) else []
    except LoadError as err:
        return _result(node, decl, FAIL, err.message, code="bad-load")
    if any(not c.balance for c in cases) and not held:
        return _result(node, decl, FAIL, f"nothing holds this path against {next(c.name for c in cases if not c.balance)}"
                       f": no Foot under it and no part off it that joins it; give supports=[Support(...)]",
                       code="bad-load")
    from aicad.kernel.loads import _structural, held_at, is_joint

    spare = [] if decl.supports else [h for p in path for nb in g.neighbours(p) if nb not in path
                                      and _structural(g, nb) and not is_joint(g, nb, path)
                                      for h in held_at(g, p, nb, f"{nb} (off the path)")
                                      if all(h.point.tolist() != x.point.tolist() for x in held)]
    model, p = _path_model(node, g, path, links, info, [c for case in cases for c in case.carried], held, profile,
                           spare)
    try:
        readings = [_readings(model, case, bound, p, profile, decl) for case in cases for bound in BOUNDS]
    except IllConditioned as err:  # R2 fix H1 (the after-probe's stuck point #8): a drive beside the path, off it
        off = _drives_off(node, g, path)
        if not off:
            raise
        raise _said(err, off) from None
    return verdict(node, decl, model, p, readings, profile)


def _drives_off(node, g, path: list) -> str:
    """"; <the drive> beside the path has parts off it: add <them> to the path" for each ball-screw pair whose nut or
    fixed support stands on the path or is joined to a part of it, naming its nut, screw and fixed support not on the
    path; "" for none (R2 fix H1, the after-probe's stuck point #8: its Y path, plate, carriages, rails, bed and base,
    was `ill-conditioned`, its softest motions bending the rails and the base, though the drive's spring stood
    between the bed and the plate; with the nut, the screw and the BK10 on the path it held, and the agent found them
    by trial)."""
    from aicad.kernel.springs import pairs_under
    from aicad.parts import EndSupport

    on = set(path)
    out = []
    for pair in pairs_under(node.part):
        if pair._nut_part is None or pair._screw_part is None:
            continue
        nut, screw = units_of(node, pair._nut_part), units_of(node, pair._screw_part)
        fixed = [u for sup in pair.supports if isinstance(sup, EndSupport) and sup.spec.style == "fixed"
                 for u in units_of(node, sup)]
        if len(nut) != 1 or len(screw) != 1 or not fixed:
            continue
        if not any(u in on or any(nb in on for nb in g.neighbours(u)) for u in (*nut, *fixed)):
            continue  # a drive elsewhere in the model
        missing = [u for u in dict.fromkeys((*nut, *screw, *fixed)) if u not in on]
        if not missing:
            continue
        listed = missing[0] if len(missing) == 1 else f"{', '.join(missing[:-1])} and {missing[-1]}"
        out.append(f"{screw[0]}'s drive beside the path ({pair.screw.name}: {nut[0]} to {fixed[0]}) has parts off it: "
                   f"add {listed} to the path (holds(..., {', '.join(missing)})), so the drive is read through them")
    return "".join(f"; {o}" for o in out)


def _said(err, more: str):
    """`err` (an `IllConditioned`, an `Undecided` among them) with `more` after its message, its numbers kept."""
    new = type(err).__new__(type(err))
    new.__dict__.update(err.__dict__)
    AicadError.__init__(new, err.message + more, source=err.source)
    return new


def _along_layers(b, direction, profile) -> bool:
    """Whether a stress along `direction` in placed child `b` runs along its layers: within 45° of square to its
    print direction."""
    from aicad.process import print_direction_of

    pd = _placed(b, print_direction_of(b.part, profile).value)
    return abs(float(pd @ np.asarray(direction, float))) < math.cos(math.radians(45))


def _placed(b, v) -> np.ndarray:
    from aicad.kernel.evaluate import placed_direction

    out = np.asarray(placed_direction(b, v), float)
    return out / np.linalg.norm(out)


READ = ("a load", "a support")  # the zones whose stresses holds reads (fuzz B2); a joint's or a contact's it skips


def _zones(model, name: str, m) -> list:
    """The positions along member `name` within which stresses are a joint's, a load's or a support's (Saint-Venant):
    `(height, why)`."""
    out = []
    for j in model.joints:
        if name in (j.a, j.b):
            out.append((float(np.asarray(j.point) @ m.axis), f"the joint {j.name}"))
    for kind, a, b, tie, what, _ in model.bonds:
        if name in (a, b):
            out.append((float(np.asarray(model.frame.nodes[tie.i]) @ m.axis), f"its {kind} with {b if a == name else a}"))
    for k, cs in model.load_nodes.items():
        if any(c.holder == name for c in cs):
            out.append((float(np.asarray(model.frame.nodes[k]) @ m.axis), "a load"))
    for held, k, _ in (*model.supports, *model.spares):
        if held.holder == name:
            out.append((float(np.asarray(model.frame.nodes[k]) @ m.axis), "a support"))
    return out


def _through_bearings(g, path: list, links: dict) -> dict:
    """A1 (spec §5): a linear bearing off the path (it has no stiffness data), pressed in one path part and riding a
    rod on it, joins the two by a sliding joint at the bearing's middle, along the rod: one per bearing, so two on a
    rod hold its moment as a couple. `(a, b)` in path order -> the `Link` of their sliding joints."""
    from dataclasses import replace

    from aicad.kernel.connections import Link
    from aicad.parts import LinearBearing

    out: dict = {}
    for name, kid in g.kids.items():
        if name in path or not isinstance(kid.part, LinearBearing):
            continue
        # its rods: the path parts it rides (an LM8UU on its rod); its holders: those it is pressed in, or sits in a
        # pocket of with a sliding fit (a snug pocket, +0.25mm: held in it as pressed, the Task 8 review's minor 5)
        rides = [p for p in path if any(s.bearing for s in g.link(name, p).slides)]
        holders = [p for p in path if p not in rides and (g.link(name, p).touch is not None or g.link(name, p).slides)]
        for r in rides:
            for h in holders:
                key = (h, r) if path.index(h) < path.index(r) else (r, h)
                if key not in out:  # a pair already joined some other way keeps its bearings' joints too (minor 6)
                    had = links.get(key)
                    out[key] = Link([], [], None, None) if had is None else replace(had, slides=list(had.slides))
                out[key].slides += [replace(s, a=key[0], b=key[1]) for s in g.link(name, r).slides if s.bearing]
    return out


def _path_links(g, path: list) -> dict:
    """What joins the path's parts pairwise, `(a, b)` in path order -> `Link`: the graph's links and the sliding
    joints of the linear bearings between them (`_through_bearings`). `measure_holds` and belt_ok's frame rule share
    it (the Task 8 review's minor 4: the rule did not join a carriage through its bearings)."""
    links = {(a, b): g.link(a, b) for a, b in combinations(path, 2) if g.link(a, b)}
    links.update(_through_bearings(g, path, links))
    return links


# a sliding joint's moment across it as an edge load: a linear pressure along its length L (a beam's M·c/I on its
# projected length: 6M/L at its ends over the mean), so |F| + 6|M|/L is the peak pressure's equivalent force (design
# choice: THK rates a linear bushing for a load through its middle, "not for an eccentric load"; the Task 8 review's
# minor 1: the moment was carried, never rated)
EDGE = ("|F| + 6|M|/L: the moment across it as a linear pressure along its length (design choice: a beam's M·c/I "
        "on its projected length; THK rates a bushing for a load through its middle)")


def _slide_rating(s, tf, r, path, profile, over: dict, warns: list, inputs: list, unknown: set) -> None:
    """A sliding joint's reading (A1 spec §5) from its tie's forces `tf` (in its rows: along, across; moments about
    them, N·mm): the force across it and its moment as an edge load (`EDGE`), against a linear bearing's catalogue
    rating (an LM8UU's dynamic C, THK; another bearing's is `capacity-unknown`), or, a rod in a printed bore, against
    the bore's bearing, its weaker printed side's σ_c over the rod's projected area d x length, / SF (as a contact
    bears). Over it, `over` keeps the joint's worst reading (one line a joint, the Task 8 review's minor 10)."""
    from aicad.parts.drive_data import LM8UU_DYNAMIC
    from aicad.structure.joints import _sc

    across = float(np.linalg.norm(tf[:3]))
    moment = float(np.linalg.norm(tf[3:6]))
    force = across + 6 * moment / max(s.length, 1e-9)
    at = f"({r.case.name}, {r.bound})"
    carried = f"{_n(across)} and {record_text(Quantity(moment / 1000, 'torque'))} across it, as {EDGE}"
    if s.bearing:
        if s.spec != "LM8UU":
            if force > 1e-6 and id(s) not in unknown:
                unknown.add(id(s))
                warns.append(("capacity-unknown", f"{s.a}–{s.b} carries {_n(force)} by {s.bearing}, a {s.spec} "
                                                  f"({r.case.name}): capacity unknown (no rating in aicad.parts)"))
            return
        cap = LM8UU_DYNAMIC.value  # N
        inputs.append(Input(f"{s.a}–{s.b} sliding on {s.bearing} {at}", Quantity(force, "force"), "derived",
                            f"{carried}; against an LM8UU's dynamic load rating {_n(cap)} "
                            f"({d.cite(LM8UU_DYNAMIC.source)})"))
        if force > cap and (id(s) not in over or force > over[id(s)][0]):
            over[id(s)] = (force, f"the sliding joint {s.a}–{s.b} on {s.bearing} carries {_n(force)} {at}, over an "
                                  f"LM8UU's dynamic load rating {_n(cap)} (THK)",
                           "a larger bearing, or two farther apart")
        return
    printed = [x for x in (path.info[s.a][0], path.info[s.b][0]) if isinstance(x, d.Printed)]
    if not printed:
        return
    data = min(printed, key=lambda x: x.compressive.value)
    sf = d.safety(r.case.kind, profile)
    area = s.d * s.length
    allow = data.compressive.value * area / sf.value
    inputs.append(Input(f"{s.a}–{s.b} sliding {at}", Quantity(force, "force"), "derived",
                        f"{carried}; against its bore's bearing {_n(allow)}: {data.name}'s "
                        f"{data.compressive.value:g}MPa ({_sc(data)}) on {s.d:g} x {s.length:.3g}mm, / SF "
                        f"{sf.value:g} ({d.cite(sf.source)})"))
    if force > allow and (id(s) not in over or force > over[id(s)][0]):
        over[id(s)] = (force, f"the sliding joint {s.a}–{s.b} bears {_n(force)} on its {s.d:g} x {s.length:.3g}mm "
                              f"bore {at}, over {_n(allow)} ({data.name}'s {data.compressive.value:g}MPa, {_sc(data)}, "
                              f"/ SF {sf.value:g})", "a longer bore, or a linear bearing")


def _holds_call(names) -> str:
    """A holds call on `names` (the checking node's children) as the agent writes it, loads and supports elided."""
    return f"holds({', '.join('self.' + n for n in names)})"


def _route(g, start: str, path) -> tuple:
    """The parts off `path` on a shortest route from child `start` to a part on it, `start` first (structural parts
    only: not a belt, not a foot); () when none reaches it."""
    from collections import deque

    from aicad.kernel.loads import _structural
    from aicad.parts import Foot

    seen, queue = {start: (start,)}, deque([start])
    while queue:
        cur = queue.popleft()
        for nb in g.neighbours(cur):
            if nb in seen or not _structural(g, nb) or isinstance(g.kids[nb].part, Foot):
                continue
            if nb in path:
                return seen[cur]
            seen[nb] = seen[cur] + (nb,)
            queue.append(nb)
    return ()


def _between(g, path: list, lonely: list) -> list:
    """The parts off the path on a shortest route joining each part of `lonely` to the rest (R1 batch 9: "list the
    parts between" names them), in route order, each once."""
    out: list = []
    for p in lonely:
        rest = [x for x in path if x not in lonely]
        route = _route(g, p, rest)
        out += [x for x in route[1:] if x not in path and x not in out]
    return out


def _t_slot(g, members: list, links: dict) -> list:
    """R1 batch 9: the pairs of `members` that share no joint holds reads (no screw, press fit, sliding fit or
    joint() between them: a contact at most) while T-slot hardware off them joins them (`TNut`s in their slots,
    `Bracket`s, screwed to each other): `[(a, b, touching, hardware)]` in members' order. Batch 8 reads such a joint
    only with its hardware on the path; off it, b's and c's frames passed "4 parts, 0 joints" on their contacts."""
    from aicad.parts import Bracket, TNut

    on = set(members)
    hardware = [n for n, k in g.kids.items() if n not in on and isinstance(k.part, (TNut, Bracket))]
    out, seen = [], set()
    for start in hardware:
        if start in seen:
            continue
        group, todo = {start}, [start]  # one connected group of hardware (in the tree's order), the members it joins
        while todo:
            for nb in g.neighbours(todo.pop()):
                if nb in hardware and nb not in group:
                    group.add(nb)
                    todo.append(nb)
        seen |= group
        held = [m for m in members if any(g.link(h, m) for h in group)]
        for a, b in combinations(held, 2):
            link = links.get((a, b)) or links.get((b, a)) or g.link(a, b)
            if link.screws or link.touch is not None or link.jointed is not None or link.slides:
                continue
            for row in out:
                if row[:2] == (a, b):
                    row[3].extend(h for h in hardware if h in group and h not in row[3])
                    break
            else:
                out.append((a, b, bool(link.contacts), [h for h in hardware if h in group]))
    return out


def _t_slot_text(g, path: list, lonely: list, between: list, unread: list) -> str:
    """The T-slot refusal (R1 batch 9), alike for members that touch and members apart: which pairs, what joins
    them off the path, and the call with the parts between and the hardware on it."""
    touching = [(a, b, hw) for a, b, touch, hw in unread if touch]
    apart = [(a, b, hw) for a, b, touch, hw in unread if not touch]
    said = []
    if lonely and between:
        rest = [p for p in path if p not in lonely]
        said.append(f"{', '.join(lonely)} joins {', '.join(rest)} only through {', '.join(between)}, off the path")
    for rows, how in ((touching, "only touch"), (apart, "do not touch")):
        if rows:
            pairs = " and ".join(f"{a}–{b}" for a, b, _ in rows)
            hw = [h for h in g.kids if any(h in hs for *_, hs in rows)]
            said.append(f"{pairs} share no joint on the path: they {how}, joined by T-slot hardware off it "
                        f"({', '.join(hw)})")
    hardware = [h for h in g.kids if any(h in hs for *_, hs in unread)]  # in the tree's order
    call = _holds_call(list(dict.fromkeys(path + between + hardware)))
    return (f"{'; '.join(said)}. T-slot joints (a T-nut in its slot, a bracket) are read only on the path, their "
            f"capacity unknown (a bracket's stiffness is tip_ok's): put them on it, {call} with the same loads and "
            f"supports")


def _unreached_text(g, path: list, lost: list) -> str:
    """No load reaches the path (R1 batch 9: it passed "nothing to hold"): each load, the part it is on, why it
    stays off, and the call with the parts it goes through on the path."""
    said, add = [], []
    for f, why in lost:
        said.append(f"{_n(float(np.linalg.norm(f.force)))} ({f.what}, on {f.part}: {why})")
        add += [x for x in _route(g, f.part, path) if x not in path and x not in add]
    loads = "; ".join(said) or "no load given acts on any part"
    if not add:  # joined to nothing on it: listing it would leave the path unconnected
        loaded = list(dict.fromkeys(f.part for f, _ in lost))
        return (f"no load reaches the path: {loads}. Nothing on the path carries it: join "
                f"{', '.join(loaded) or 'the loaded part'} to a part on the path, or load a port of a part on it")
    return (f"no load reaches the path: {loads}. Nothing on the path carries it: put {', '.join(add)} on the path, "
            f"{_holds_call(path + add)}, or load a port of a part on it")


def _disconnected(path: list, links: dict) -> list:
    """The path parts not connected to the first through the links."""
    seen, todo = {path[0]}, [path[0]]
    while todo:
        cur = todo.pop()
        for a, b in links:
            nxt = b if a == cur else a if b == cur else None
            if nxt is not None and nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return [p for p in path if p not in seen]


def verdict(node, decl, model, path: Path, readings: list, profile):
    """The check's result from its readings (spec §3): fail on a member, joint or contact over its allowable, a large
    deflection (it folds), a mechanism with the joints rigid, a deflection over `deflection=` with them rigid, each
    naming the bound it fails in; warn when only the pinned bound is a mechanism or passes `deflection=`
    (`fixity-decides`: the joints' fixity decides it), a member is not a beam (`needs-fea`), a printed part runs near
    its HDT (`printed-near-heat`); info the margins, and contacts that did not settle."""
    from aicad.kernel.measure import _result

    fails, warns, notes, inputs = [], [], [], []
    for r in readings:
        if r.unheld:  # R2: its load reaches no ground on the path: said, never a 0mm pass
            if r.bound == "rigid":
                warns.append(("load-not-carried", r.unheld))
            continue
        if r.free:
            found = f". It found {r.found}" if r.found else ""
            if r.bound == "rigid":
                return _result(node, decl, FAIL, f"under {r.case.name} the frame is a mechanism, not a structure: "
                               f"{r.free}; join it more stiffly, or hold it (supports=){found}",
                               code="structure-unsolved")
            warns.append(("fixity-decides", f"with its joints pinned the frame folds under {r.case.name}: "
                                            f"{r.free}; their fixity decides it{found}"))
    solved = [r for r in readings if r.sol is not None]
    for r in solved:
        big = r.rotation > d.LARGE_ROTATION.value
        bent = [(name, s) for name, s in r.sag.items() if s > d.LARGE_DEFLECTION.value * model.members[name].length]
        if big or bent:
            parts = [w for _, w in r.turned if not w.startswith("the joint")][:3]
            joint = next((w for _, w in r.turned if w.startswith("the joint")), "")
            where = ", ".join(parts) + (f", and at {joint}" if joint else "")
            closes = (f" and closes {belt_name(node, r.case.belt)}'s wraps {_mm(r.closing)}"
                      if r.case.belt is not None else "")
            most = parts[0] if parts else joint or "it"
            fails.append((0, f"folds under {r.case.name} ({r.bound} joints): linear theory turns it "
                             f"{r.rotation:.2g} rad{closes}, outside small-deflection theory (over "
                             f"{d.LARGE_ROTATION.value:g} rad, or a member bent past 10% of its length): most across "
                             f"{where}", f"brace or stiffen the frame where it turns most ({most}), or hold it nearer "
                                         f"its loads (supports=)"))
            break
    over = {}
    for r in solved:
        for name, st in r.worst.items():
            if st.use > 1 and (name not in over or _more(st.use, over[name][0].use)):
                over[name] = (st, r)
    for name, (st, r) in over.items():
        fails.append((1, f"{name} at {_mm(st.s - model.members[name].start)} along it: {st.sigma:.3g}MPa"
                         f"{' (Kt 3 at a hole, ' + d.cite(d.KT_HOLE.source) + ')' if st.kt > 1 else ''} over its "
                         f"{st.allow.brief()} ({r.case.name}, {r.bound} joints): x{_x(st.use)}",
                      f"a deeper or wider section for {name}, a stronger material, or a support nearer the load"))
    # each joint's worst screw rating and its worst tab, each in the reading it is worst in: one does not hide the
    # other (E1 Fix C1)
    seen_joints, seen_tabs = {}, {}
    for r in solved:
        for jr in r.joints:
            key = id(jr.joint)
            if key not in seen_joints or _more(jr.rating.use, seen_joints[key][0].rating.use):
                seen_joints[key] = (jr, r)
            tab = jr.tab[0] / jr.tab[1].value.value if jr.tab else 0.0
            if jr.tab and (key not in seen_tabs or _more(tab, seen_tabs[key][2])):
                seen_tabs[key] = (jr, r, tab)
    for key, (jr, r) in seen_joints.items():
        j = jr.joint
        what = f"its support {j.name}" if j.support else f"the joint {j.name}"
        if j.lap:
            what += f", a lap: {_seam(jr)}"
        if jr.rating.unknown:
            warns.append(("capacity-unknown", f"{what}: {jr.rating.unknown}"))
        if jr.rating.use > 1:
            from aicad.kernel.hole_checks import GOVERNS_FIX

            fix = GOVERNS_FIX.get(jr.rating.governs, "more screws or a larger size")
            fails.append((1, f"{what} ({r.case.name}, {r.bound} joints): {jr.rating.governs} x{_x(jr.rating.use)} of "
                             f"its capacity", f"{fix} at {j.name}"))
        tabbed = seen_tabs.get(key)
        if tabbed is not None and tabbed[2] > 1:
            sigma, allow, name, e, width, t = tabbed[0].tab
            where = "along" if allow.along else "across"
            fails.append((1, f"{what} ({tabbed[1].case.name}, {tabbed[1].bound} joints): its tab on "
                             f"{name} ({_mm(width)} wide, {_mm(t)} thick, the screw {_mm(e)} out) bends {where} its "
                             f"layers at {sigma:.3g}MPa over {allow.value.value:.3g}MPa, on its screws' pull (their "
                             f"share of the net pull, and of the moment where it lifts the tab)",
                          f"a thicker tab on {name} (its stress falls with the thickness squared), or its screw nearer "
                          f"the tab's root"))
        for line in jr.rating.lines:
            inputs.append(Input(f"{j.name}{' support' if j.support else ''} ({r.case.name}, {r.bound})", line,
                                "derived", d.SEAM.note if j.lap else ""))
    for r in solved:  # every lap's seam in every reading: the moment it carries and the couple across its plies
        for jr in r.joints:
            if jr.joint.lap:
                at = f"({r.case.name}, {r.bound})"
                name = jr.joint.name
                inputs += [Input(f"{name} seam moment {at}", Quantity(jr.carried / 1000, "torque"), "derived",
                                 "all the frame's ties across the seam, about its plies' bending axis"),
                           Input(f"{name} seam couple {at}", Quantity(jr.couple, "force"), "derived",
                                 "the in-plane force its screws pass between its plies; " + d.SEAM.note),
                           Input(f"{name} seam screw {at}", Quantity(jr.couple / len(jr.joint.screws), "force"),
                                 "derived", "the couple shared evenly")]
            elif jr.tab is not None:  # a foot's tab in every reading: its bending on its screws' pull
                sigma, allow, part, e, width, t = jr.tab
                support = " support" if jr.joint.support else ""
                inputs.append(Input(f"{jr.joint.name}{support} tab ({r.case.name}, {r.bound})",
                                    Quantity(sigma, "stress"), "derived",
                                    f"6·T·e/(w·t²) on {part}'s tab, {_mm(width)} wide, {_mm(t)} thick, the screw "
                                    f"{_mm(e)} out, T its screws' pull from there out (of what crosses the joint, its "
                                    f"patch's bearing in it: the net pull shared, plus the moment about the tab's "
                                    f"root where it lifts the tab, an elastic bolt group about the patch's far edge; "
                                    f"the research's plain cantilever, no prying amplification); against "
                                    f"{allow.text()}"))
    _rate_springs(solved, fails, warns, inputs)
    unknown: set = set()
    slid_over: dict = {}
    for r in solved:
        for kind, what, tf in r.bonds:
            if kind == "contact" and tf[0] > 0:
                # its weaker printed side's compressive strength (the final review's m2: it read a's alone, and a
                # metal a skipped the check)
                printed = [x for x in (path.info[what.a][0], path.info[what.b][0]) if isinstance(x, d.Printed)]
                if printed:
                    data = min(printed, key=lambda x: x.compressive.value)
                    allow = data.compressive.value * what.area / d.safety(r.case.kind, profile).value
                    if tf[0] > allow:
                        from aicad.structure.joints import _sc

                        sf = d.safety(r.case.kind, profile)
                        fails.append((1, f"the contact {what.a}–{what.b} bears {_n(tf[0])} on {what.area:.3g}mm², over "
                                         f"{_n(allow)} ({r.case.name}: {data.name}'s {data.compressive.value:g}MPa, "
                                         f"{_sc(data)}, / SF {sf.value:g}, {d.cite(sf.source)})",
                                      f"a larger contact between {what.a} and {what.b}, or a stronger material"))
            elif kind == "slide":  # A1: a sliding joint, by its bearing's rating or its bore's bearing pressure
                _slide_rating(what, tf, r, path, profile, slid_over, warns, inputs, unknown)
            elif kind in ("touch", "jointed") and np.linalg.norm(tf[:3]) > 1e-6 and id(what) not in unknown:
                unknown.add(id(what))  # once a bond, at the first reading it carries in
                how, why = (("a press fit", "no data for a press fit or glue") if kind == "touch" else
                            (what.how, what.unknown))  # R1 batch 8: a T-nut in its slot says so
                warns.append(("capacity-unknown", f"{what.a}–{what.b} carries {_n(float(np.linalg.norm(tf[:3])))} by "
                                                  f"{how} ({r.case.name}): capacity unknown ({why})"))
    fails += [(1, text, fix) for _, text, fix in slid_over.values()]
    if decl.deflection is not None:
        limit = decl.deflection.value
        for r in solved:
            value = abs(r.closing) if r.case.belt is not None else r.deflection
            if value > limit:
                text = f"deflects {_mm(value)} under {r.case.name}, over {decl.deflection}"
                if r.bound == "rigid":
                    fails.append((2, text + " even with its joints rigid", "stiffer members or joints, or hold it "
                                                                          "nearer its loads (supports=)"))
                else:
                    warns.append(("fixity-decides", text + " with its joints pinned (rigid, it holds): their fixity "
                                                           "decides it"))
    for name, m in model.members.items():
        L = m.length
        governing = max((r.depth[name] for r in solved if name in r.depth), default=0.0)
        ratio = L / governing if governing else math.inf
        if ratio < d.STUBBY.value:
            warns.append(("needs-fea", f"{name} is not a beam (L/d {ratio:.2g}, under 2): outside the beam model, "
                                       f"needs FEA"))
        elif ratio < d.SLENDER.value:
            notes.append(f"{name} L/d {ratio:.2g}: approximate (Timoshenko)")
        step = _step(m)
        if step:
            warns.append(("needs-fea", f"{name} {step}: a step whose peak stress the beam model does not know, "
                                       f"needs FEA (or a fillet or taper there)"))
        # struts and plates in the readings linear theory still describes (a folded frame already fails)
        valid = [r for r in solved if r.rotation <= d.LARGE_ROTATION.value]
        fails += _strut(model, name, m, valid, path, profile)
        fails += _plate(name, m, valid)
    for name, (data, along, temp, why) in path.info.items():
        if isinstance(data, d.Printed) and temp >= data.hdt.value - d.NEAR_HEAT:
            warns.append(("printed-near-heat", f"{name} is {data.name} at {temp:g}°C ({why}), within "
                                               f"{d.NEAR_HEAT:g}°C of its {data.hdt.value:g}°C HDT: its allowable "
                                               f"falls to x{d.temperature_factor(data, temp).value:.2g} (PLA next to "
                                               f"a motor is a known failure): ABS or ASA, or keep it off the motor"))
    for r in readings:
        if r.sol is None:
            continue
        for name, st in r.worst.items():
            inputs.append(Input(f"{name} ({r.case.name}, {r.bound})", Quantity(st.sigma, "stress"), "derived",
                                f"{st.allow.text()}; {_section_text(st)}"))
        if r.case.belt is not None:
            inputs.append(Input(f"{belt_name(node, r.case.belt)} slack ({r.bound})", r.slack * mm, "derived",
                                "Σ F·δ / T: the belt length the frame's give takes up"))
    worst = max((st.use for r in solved for st in r.worst.values()), default=0.0)
    if not fails and solved:  # probe FINDINGS quick fix 11: a pass that carries nothing says so, first
        netted = [c for c in dict.fromkeys(r.case for r in readings) if c.user and c.balance and not decl.supports]
        if worst < VACUOUS:
            warns.insert(0, ("holds-vacuous", f"passes vacuously: the worst member is at x{_x(worst)} of its "
                                              f"allowable: the path carries none of its loads; hold it where it is "
                                              f"really held (supports=), and load it where the force enters (a load "
                                              f"at a support goes straight into it)"))
        elif netted:
            warns.insert(0, ("holds-vacuous", f"passes vacuously: {netted[0].name} net to zero, so nothing holds "
                                              f"against them and the path only carries them between each other: hold "
                                              f"it where it is held (supports=), or give each force's reaction where "
                                              f"it enters"))
    moves = []
    for case in dict.fromkeys(r.case for r in readings):
        pair = {r.bound: r for r in readings if r.case is case and r.sol is not None}
        if len(pair) == 2:
            if case.belt is not None and case.balance:
                moves.append(f"{case.name} closes its wraps {_mm(pair['rigid'].closing)} (joints rigid) to "
                             f"{_mm(pair['pinned'].closing)} (pinned)")
            else:
                moves.append(f"{case.name}: the path's own give {_mm(pair['rigid'].deflection)} to "
                             f"{_mm(pair['pinned'].deflection)}")
    groups = (f", {len(model.held_joints)} support screw groups" if model.held_joints else "")
    spread = [j for j in model.joints if j.pattern == "spread"]
    if spread:  # R2 (spec §2): a spread pattern is rigid for strength; its stiffness is the tip check's
        groups += (f", {len(spread)} spread screw pattern{'s' if len(spread) > 1 else ''} rigid in both bounds for "
                   f"strength (their stiffness is in tip_ok)")
    slid = sum(1 for kind, *_, only in model.bonds if kind == "slide" and only == "rigid")
    groups += f", {slid} sliding joints" if slid else ""
    for kind in ("guide", "drive"):  # R2
        count = sum(1 for p in model.springs if p.kind == kind)
        groups += f", {count} {kind}s" if count else ""
    head = "; ".join(x for x in (f"{len(model.members)} parts, {len(model.joints)} joints{groups}, "
                                 f"{len(readings) // 2} cases, both bounds", f"the worst member at x{_x(worst)} of its "
                                 f"allowable", *moves) if x)
    # the loads a case leaves off the path (a part standing on feet off it: to the floor), said, not dropped silently
    left = [f"{_n(float(np.linalg.norm(f.force)))} ({f.what}, {why})" for case in dict.fromkeys(r.case for r in readings)
            for f, why in case.left]
    if left:
        head += f"; left off the path: {'; '.join(left)}"
    unsettled = [f"its contacts did not settle under {r.case.name} ({r.bound} joints): the state reached is read"
                 for r in solved if not r.sol.converged]
    if unsettled:
        head += "; " + "; ".join(unsettled)
    measured = None
    for r in solved:
        value = abs(r.closing) if (r.case.belt is not None and r.case.balance) else r.deflection
        if r.bound == "rigid" and (measured is None or value > measured):
            measured = value
    measured = None if measured is None else measured * mm
    if fails:
        fails.sort(key=lambda t: t[0])
        # probe FINDINGS quick fix 4: the first failure's fix first (agents cut at 200 characters), then each failure,
        # the others' fixes after them
        message = f"fix: {fails[0][2]}; " + "; ".join(text + (f": {fix}" if i and fix else "")
                                                     for i, (_, text, fix) in enumerate(fails))
        tail = "; ".join(t for _, t in warns)
        return _result(node, decl, FAIL, message + (f"; also {tail}" if tail else "") + f" ({head})", measured,
                       decl.deflection, inputs=inputs)
    if warns:
        code = warns[0][0]
        return _result(node, decl, PASS, "; ".join(t for _, t in warns) + f" ({head})", measured, decl.deflection,
                       warns=code, inputs=inputs)
    return _result(node, decl, PASS, head + (f"; {'; '.join(notes)}" if notes else ""), measured, decl.deflection,
                   inputs=inputs)


def _rate_springs(solved: list, fails: list, warns: list, inputs: list) -> None:
    """R2 (spec §5): each guide's block rated against its C0 (Hiwin's static safety, the equivalent-load method) and
    `preload-exceeded` past THK's 2.8·P0 where a preload is stated; each drive against its fixed support's
    permissible axial load (THK). One line a spring, at its worst reading."""
    from aicad.kernel.springs import drive_rating, guide_rating
    from aicad.structure.springs import preload_exceeded, preload_words

    worst: dict = {}
    for r in solved:
        for p, f in r.springs:
            use, words = (guide_rating if p.kind == "guide" else drive_rating)(p, f)
            inputs.append(Input(f"{p.what} ({r.case.name}, {r.bound})", f"x{_x(use)}: {words}", "derived", ""))
            if id(p) not in worst or _more(use, worst[id(p)][0]):
                worst[id(p)] = (use, words, r, p, f)
    for use, words, r, p, f in worst.values():
        if use > 1:
            fix = ("a larger block or a second one, or the load nearer its rails" if p.kind == "guide" else
                   f"a larger support than its {p.fixed.name}, or a lighter load along the screw")
            fails.append((1, f"{words} ({r.case.name}, {r.bound} joints): x{_x(use)}", fix))
        if p.kind == "guide":
            across = float(abs(f[1]) + abs(f[2]))
            if preload_exceeded(p.spec, p.preload, across):
                warns.append(("preload-exceeded", f"{p.what}: {across:.3g}N across its rail ({r.case.name}), "
                                                  f"{preload_words(p.spec, p.preload)}"))


def _more(a: float, b: float) -> bool:
    """`a` over `b` by more than float noise (1e-6 of it): a tie keeps the first reading (rigid before pinned), so a
    turned twin of a frame reads as the frame does (the A1 Task 7 review's minor 4)."""
    return a > b * (1 + 1e-6) + 1e-12


def _section_text(st) -> str:
    """A station's section and the formula its stress came from, as its record gives them (spec §3)."""
    sec = st.section
    if sec is None:
        return ""
    kt = (f", x Kt {d.KT_HOLE.value:g} at a hole's edge ({d.cite(d.KT_HOLE.source)})" if st.kt > 1 else
          f"; Kt {d.KT_HOLE.value:g} at a hole's edge ({d.cite(d.KT_HOLE.source)}) where it has one")
    if sec.kind == "catalog" and sec.cite:
        # R1: a bought extrusion's section is its catalogue's and its J its own source's (Misumi's a labelled typical),
        # each named; its torsion stress reads the outline as the wall, conservative for an open profile (T5 review)
        how, j_how = sec.cite
        return (f"section: A {record_text(Quantity(sec.area_eff, 'area'))}, I1 {sec.i1_eff:.3g}mm⁴, I2 "
                f"{sec.i2_eff:.3g}mm⁴ ({how}), J {sec.j:.3g}mm⁴ ({j_how}); von Mises of N/A + M·c/I and 1.5V/A + "
                f"T·t/J with t the outline's smaller side (conservative: an open profile's walls are thinner) at the "
                f"section's edge{kt}")
    # R1 batch 9 (probe c): only a section with an infill core is an effective one; a metal's, or a print's at full
    # infill, is its solid section (it read "walls round an infill core" on 6061)
    how = "effective: walls round an infill core" if sec.core else "the solid section"
    return (f"section: A {record_text(Quantity(sec.area_eff, 'area'))}, I1 {sec.i1_eff:.3g}mm⁴, I2 {sec.i2_eff:.3g}mm⁴ "
            f"({how}), J {sec.j:.3g}mm⁴ ({sec.kind}); von Mises of N/A + M·c/I and "
            f"1.5V/A + T·t/J at the section's edge{kt}")


def _seam(jr) -> str:
    """A lap's seam in words: the couple across its plies, the moment the seam carries (all its ties between the two
    parts, about the plies' bending axis) over the lever that moment and couple make (the moment ÷ the couple: with
    its joints pinned, from the shoulder's bearing at its outer edge to the screws' plane, the longest lever there is,
    so the couple a lower bound: an elastic shoulder bears up to a third of its depth inside its edge, up to 1.5x the
    couple), the share a screw."""
    j = jr.joint
    moment = record_text(Quantity(jr.carried / 1000, "torque"))
    lever = f" over a lever of {_mm(jr.carried / jr.couple)}" if jr.couple > 1e-9 else ""
    return (f"the couple across this seam {_n(jr.couple)}, the seam carrying {moment}{lever} (its shoulder bearing at "
            f"its edge, the longest: the couple a lower bound), {_n(jr.couple / len(j.screws))} a screw")


def _step(m) -> str:
    """Where a member's section changes by more than `STEP_RATIO` between neighbouring stations of one chain outside
    every zone (an unrecognised notch), as text; "" when nowhere."""
    zones = getattr(m, "zones", [])
    for keys, _, _ in m.chains:
        groups = [m.groups[i][j] for i, j in keys]
        for a, b in zip(groups, groups[1:]):
            if any(abs(h - x.s) < max(x.section.depth, 1e-6) for h, _ in zones for x in (a, b)):
                continue
            ratio = max(a.section.i1_eff, b.section.i1_eff) / max(min(a.section.i1_eff, b.section.i1_eff), 1e-12)
            if ratio > d.STEP_RATIO:
                return f"steps x{ratio:.2g} in its section at {_mm((a.s + b.s) / 2 - m.start)} along it"
    return ""


def _strut(model, name: str, m, solved: list, path: Path, profile) -> list:
    """A member in compression checked as a strut (MechaniCalc): Euler's or Johnson's load over the safety factor, K
    1.0 when it is held near both ends (a joint, contact, load or support within a tenth of its length), else 2.1."""
    worst = max(((r.compression.get(name, 0.0), r) for r in solved), key=lambda t: t[0], default=(0.0, None))
    if worst[0] <= 0 or worst[1] is None or not m.groups:
        return []
    data = path.info[name][0]
    s_y = (data.s_xy if isinstance(data, d.Printed) else data.yield_).value
    # its weaker bending stiffness and its area integrated over its length, as its beams' compliance is (the largest
    # region at each station: a strut is its main section, not a sliver a pocket leaves)
    mains = [(st[0].w, max((g.section for g in st), key=lambda sc: sc.area)) for st in m.groups]
    total = sum(w for w, _ in mains)
    i_min = total / sum(w / max(min(sc.i1_eff, sc.i2_eff), 1e-12) for w, sc in mains)
    area = total / sum(w / max(sc.area_eff, 1e-12) for w, sc in mains)
    lo = m.groups[0][0].s - m.groups[0][0].w / 2
    hi = m.groups[-1][0].s + m.groups[-1][0].w / 2
    near = 0.1 * m.length
    held = [any(abs(h - end) <= near for h, why in getattr(m, "zones", []) if why != "a load") for end in (lo, hi)]
    k = d.K_PINNED if all(held) else d.K_FIXED_FREE
    p_cr = d.strut_load(m.e, i_min, area, m.length, k.value, s_y)
    allow = p_cr / d.safety(worst[1].case.kind, profile).value
    if worst[0] <= allow:
        return []
    return [(1, f"{name} buckles: {_n(worst[0])} in compression ({worst[1].case.name}, {worst[1].bound} joints) over "
                f"{_n(allow)}, a strut's {_n(p_cr)} (K {k.value:g}, {k.source.title}) / the safety factor",
             f"a stiffer section for {name}, or hold it nearer its middle")]


def _plate(name: str, m, solved: list) -> list:
    """A plate (a section `PLATE_RATIO` times wider than deep) bent past half its thickness: outside small-deflection
    theory (Roark's plates), so it folds."""
    if not m.groups:
        return []
    mid = m.groups[len(m.groups) // 2]
    sec = max((g.section for g in mid), key=lambda sc: sc.area)
    e1, e2 = np.asarray(sec.e1), np.asarray(sec.e2)
    thin, wide = sorted((sec.extent(e1), sec.extent(e2)))
    if thin <= 0 or wide < d.PLATE_RATIO * thin:
        return []
    for r in solved:
        if r.sag.get(name, 0.0) > d.PLATE_DEFLECTION.value * thin:
            return [(0, f"folds: {name}, a {_mm(thin)} plate, bends {_mm(r.sag[name])} under {r.case.name} "
                        f"({r.bound} joints), past half its thickness: outside small-deflection theory "
                        f"({d.PLATES.title})", f"a thicker {name}, ribs across its span, or a support nearer the load")]
    return []


def frame_path(node, belt, profile, declared=()) -> tuple[list, str, object]:
    """The parts that close `belt`'s loop (E1 spec §3, belt_ok's frame rule): a `holds` in the same checks() whose
    loads take the belt (or all), else the shortest chain of parts joining the parts that hold its wraps (through the
    connection graph, not its slides' moving parts, feet or belts), less the parts with no stiffness data (bought-in
    parts carry their load rigidly to the frame) and the wraps' own parts. `(path, "", the holds or None)`, or `([], why, None)` when it cannot
    be modelled."""
    from aicad.kernel.loads import _structural, child_of
    from aicad.parts import Foot
    from aicad.process import mechanical_of
    from aicad.structure.holds import Holds

    for x in declared:
        if isinstance(x, Holds) and (x.loads is None or any(i is belt for i in x.loads)):
            return _units_on(node, x.path), "", x
    import heapq

    g = graph(node)
    ends = [child_of(node, w.part) for w in belt.wraps]
    start, goal = ends[0], ends[-1] if belt.tensioner is None else child_of(node, belt.tensioner.part)

    def cost(link) -> float:  # screws and joint()s join firmly, contacts bear one way, a press fit least
        return 1.0 if (link.screws or link.jointed) else 2.0 if link.contacts else 3.0

    def reach(source) -> dict:
        best, heap = {source: 0.0}, [(0.0, source)]
        while heap:
            c, cur = heapq.heappop(heap)
            if c > best.get(cur, math.inf):
                continue
            for nb in g.neighbours(cur):
                if not _structural(g, nb) or isinstance(g.kids[nb].part, Foot):
                    continue
                nc = c + cost(g.link(cur, nb))
                if nc < best.get(nb, math.inf):
                    best[nb] = nc
                    heapq.heappush(heap, (nc, nb))
        return best

    from_start, from_goal = reach(start), reach(goal)
    if goal not in from_start:
        return [], f"nothing joins {start} to {goal}", None
    shortest = from_start[goal]
    # every part on a route between the wraps' parts within one screwed hop of the cheapest (a dead end off the route
    # costs two: left out): the base under two towers and the rods bearing on both are both in the loop
    chain = sorted((p for p in from_start if p in from_goal and from_start[p] + from_goal[p] < shortest + 2.0 - 1e-9),
                   key=lambda p: from_start[p])
    # the wraps' own parts (a pulley, an idler) stay off it even with data: a metal pulley joins the frame through
    # its bought-in motor, which is not on it, so on the path it would join nothing
    path = [p for p in chain if mechanical_of(node.children[p].part, profile)[1] is not None and p not in ends]
    if not path:
        return [], "no part between its wraps has stiffness data", None
    return path, "", None


def belt_frame(node, belt, profile, declared, reader) -> tuple[list, list, str]:
    """`(path, readings, why)`: `belt`'s tension alone on the frame that closes its loop, both bounds (set up as
    `measure_holds` sets up its path; a belt's tension balances, so no spare supports)."""
    from aicad.structure.holds import Holds, LoadError

    path, why, given = frame_path(node, belt, profile, declared)
    if not path:
        return [], [], why
    # a holds of this loop gives its supports too (a tower screwed to a board that holds it down)
    decl = Holds(path=tuple(node.children[p].part for p in path), loads=(belt,),
                 supports=given.supports if given is not None else ())
    g = graph(node)
    info, why = _path_info(node, path, g, profile)
    if why:
        return path, [], why
    links = _path_links(g, path)
    if _disconnected(path, links):
        return path, [], f"{', '.join(_disconnected(path, links))} joins none of the rest"
    cases = _cases(node, decl, declared, g, path, reader, profile)
    if not cases or not cases[0].balance:
        return path, [], "the belt's pulls do not both reach the frame"
    try:
        held = _supports(node, decl, g, path) if decl.supports else []
    except LoadError as err:
        return path, [], err.message
    model, p = _path_model(node, g, path, links, info, cases[0].carried, held, profile)
    return path, [_readings(model, cases[0], bound, p, profile, decl) for bound in BOUNDS], ""
