"""`holds` measured (E1 spec §3): the path's loads in cases (each belt alone; the weight; each drive's peak;
the agent's loads by kind), each solved on the path's frame with its joints rigid and pinned (the two bounds); the
deflections and the belts' slack; each member's stress at its stations against its print direction's allowable,
outside its joints' Saint-Venant zones, a hole's Kt applied; each member's validity (L/d, steps, large deflection);
the verdict and its record. Working units N, mm, MPa."""
import math
from itertools import combinations

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.core.units import Quantity, mm, record_text
from aicad.errors import AicadError
from aicad.analysis.kernel.backbone_reader import material_at
from aicad.kernel.connections import graph
from aicad.kernel.frame_model import BOUNDS, build_model
from aicad.kernel.loads import (belt_name, units_of)
from aicad.structure import data as d
from aicad.structure.frame import IllConditioned
from aicad.traits import capable, has
from aicad.core.units import newtons_record as _n
from .structure_readings import Path, _along_layers, _cases, _mm, _more, _readings, _supports


# a worst member under this share of its allowable carries nothing: a vacuous pass (probe FINDINGS quick fix 11: the
# CoreXY's "worst member x1e-17", a lone belt's loads balanced away)
VACUOUS = 1e-6


def _x(use: float) -> str:
    """A utilisation as a message prints it: three figures, so one just over 1 reads over it (x1.05, not x1)."""
    return f"{use:.3g}"


_TEMP_WHY = {"declared": "declared", "stepper": "touches a stepper (40-60°C, assumed 50)", "room": "room"}


def _service_temp(part, g, name: str, profile) -> tuple[float, str]:
    """A path part's service temperature (`kernel.connections.service_temp`, the rule W2's clip hosts share): its own
    `service_temp`, else 50°C when it touches a stepper (assumed: the middle of 40–60°C), else 25°C."""
    from aicad.kernel.connections import service_temp

    temp, why = service_temp(g, name, part, profile)
    return temp, _TEMP_WHY[why]


def _material(b, g, name: str, profile) -> tuple:
    """`(material name, data, temp, why)`: a part's data at its temperature (`backbone_reader.material_at`), its
    strength at a stepper's where it touches one; the data None where aicad has none."""

    mat, data = material_at(b.part, profile)
    temp, why = _service_temp(b.part, g, name, profile)
    if data is not None and why == _TEMP_WHY["stepper"]:
        data = data.warmed(data.at(temp).k_temp)
    return mat, data, temp, why


def _path_info(node, path: list, g, profile) -> tuple[dict, str]:
    """The path parts' data at their temperatures, by name `(data, None, temp, why)` (`along` set once their members
    are built), and "" ; or
    `({}, why)` naming the first part with no stiffness or strength data."""
    info = {}
    for name in path:
        b = node.children[name]
        mat, data, temp, why = _material(b, g, name, profile)
        if data is None:
            known = ", ".join([*d.printed(), *d.metals()])
            return {}, (f"{name} is {mat}, which has no stiffness or strength data in aicad ({known}): leave it off "
                        f"the path, or make it of one of these")
        info[name] = (data, None, temp, why)
    return info, ""


def _path_model(node, g, path: list, links: dict, info: dict, carried: list, held: list, profile,
                spare=()) -> tuple:
    """`(model, Path)`: the path's frame built, each member's along-the-layers and joints' zones read into `info`.
    `measure_holds` and belt_ok's frame rule share it."""
    from aicad.process import printer_settings

    model = build_model(node, g, path, profile, links, carried, held, spare)
    for name, m in model.members.items():
        data, _, temp, why = info[name]
        info[name] = (data, _along_layers(node.children[name], m.axis, profile), temp, why)
        m.zones = _zones(model, name, m)
    others = {h.by: _material(node.children[h.by], g, h.by, profile)[:2] for h in held if h.rated}
    fdm = printer_settings(profile)
    return model, Path(path, info, fdm.walls * fdm.nozzle.value, fdm.infill, others)


def _units_on(node, parts) -> list:
    """A holds path's parts as `node`'s children (A1: its flat view's units, a direct-child sub-assembly standing for
    its units), each once, in order."""
    return list(dict.fromkeys(k for p in parts for k in units_of(node, p)))


def measure_holds(node, decl, profile, declared=(), reader=None):
    """`decl` (a `Holds`) on `node`'s placed children."""
    from aicad.kernel.measure import _result
    from aicad.kernel.units import resolve
    from aicad.structure.holds import Load, LoadError

    for x in decl.loads or ():  # A1: a load's port and a belt named by the user, each exported up to a direct child
        if (isinstance(x, Load) or has(x, "belt")):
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
    if unread:  # members joined only by T-slot hardware off the path, touching or apart, say it alike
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
    if not cases:  # it passed "nothing to hold" (a tip load on a beam that never carried it)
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
    except IllConditioned as err:  # (the after-probe's stuck point #8): a drive beside the path, off it
        off = _drives_off(node, g, path)
        if not off:
            raise
        raise _said(err, off) from None
    return verdict(node, decl, model, p, readings, profile)


def _drives_off(node, g, path: list) -> str:
    """"; <the drive> beside the path has parts off it: add <them> to the path" for each ball-screw pair whose nut or
    fixed support stands on the path or is joined to a part of it, naming its nut, screw and fixed support not on the
    path; "" for none (the after-probe's stuck point #8: its Y path, plate, carriages, rails, bed and base,
    was `ill-conditioned`, its softest motions bending the rails and the base, though the drive's spring stood
    between the bed and the plate; with the nut, the screw and the BK10 on the path it held, and the agent found them
    by trial)."""
    from aicad.kits.mech.kernel.spring_measured import pairs_under

    on = set(path)
    out = []
    for pair in pairs_under(node.part):
        if pair._nut_part is None or pair._screw_part is None:
            continue
        nut, screw = units_of(node, pair._nut_part), units_of(node, pair._screw_part)
        fixed = [u for sup in pair.supports if capable(sup, "thrust-support") and sup.spec.style == "fixed"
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
                   f"add {listed} to the path (holds_ok(..., {', '.join(missing)})), so the drive is read through them")
    return "".join(f"; {o}" for o in out)


def _said(err, more: str):
    """`err` (an `IllConditioned`, either form) with `more` after its message, its numbers kept."""
    new = type(err).__new__(type(err))
    new.__dict__.update(err.__dict__)
    AicadError.__init__(new, err.message + more, source=err.source)
    return new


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

    out: dict = {}
    for name, kid in g.kids.items():
        if name in path or not capable(kid.part, "rod-runner"):
            continue
        # its rods: the path parts it rides (an LM8UU on its rod); its holders: those it is pressed in, or sits in a
        # pocket of with a sliding fit (a snug pocket, +0.25mm: held in it as pressed)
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
    it (the rule did not join a carriage through its bearings)."""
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
    bears). Over it, `over` keeps the joint's worst reading (one line a joint)."""
    from aicad.kits.mech.catalogue.drive_data import LM8UU_DYNAMIC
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
                                                  f"({r.case.name}): capacity unknown (no rating in the catalogue)"))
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
    return f"holds_ok({', '.join('self.' + n for n in names)})"


def _route(g, start: str, path) -> tuple:
    """The parts off `path` on a shortest route from child `start` to a part on it, `start` first (structural parts
    only: not a belt, not a foot); () when none reaches it."""
    from collections import deque

    from aicad.kernel.loads import _structural

    seen, queue = {start: (start,)}, deque([start])
    while queue:
        cur = queue.popleft()
        for nb in g.neighbours(cur):
            if nb in seen or not _structural(g, nb) or has(g.kids[nb].part, "foot"):
                continue
            if nb in path:
                return seen[cur]
            seen[nb] = seen[cur] + (nb,)
            queue.append(nb)
    return ()


def _between(g, path: list, lonely: list) -> list:
    """The parts off the path on a shortest route joining each part of `lonely` to the rest (R1: "list the
    parts between" names them), in route order, each once."""
    out: list = []
    for p in lonely:
        rest = [x for x in path if x not in lonely]
        route = _route(g, p, rest)
        out += [x for x in route[1:] if x not in path and x not in out]
    return out


def _t_slot(g, members: list, links: dict) -> list:
    """The pairs of `members` that share no joint holds reads (no screw, press fit, sliding fit or
    joint() between them: a contact at most) while T-slot hardware off them joins them (`TNut`s in their slots,
    `Bracket`s, screwed to each other): `[(a, b, touching, hardware)]` in members' order. Batch 8 reads such a joint
    only with its hardware on the path; off it, b's and c's frames passed "4 parts, 0 joints" on their contacts."""
    on = set(members)
    hardware = [n for n, k in g.kids.items() if n not in on and capable(k.part, "slot-clamp", "slot-bracket")]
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
    """The T-slot refusal, alike for members that touch and members apart: which pairs, what joins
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
    """No load reaches the path (R1: it passed "nothing to hold"): each load, the part it is on, why it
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
                      if r.closes else "")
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
                      _cooler(name) if st.allow.melted else
                      f"a deeper or wider section for {name}, a stronger material, or a support nearer the load"))
    # each joint's worst screw rating and its worst tab, each in the reading it is worst in: one does not hide the
    # other (E1 Fix C1)
    seen_joints, seen_tabs = {}, {}
    for r in solved:
        for jr in r.joints:
            key = id(jr.joint)
            if key not in seen_joints or _more(jr.rating.use, seen_joints[key][0].rating.use):
                seen_joints[key] = (jr, r)
            if jr.tab and (key not in seen_tabs or _more(jr.tab_use, seen_tabs[key][0].tab_use)):
                seen_tabs[key] = (jr, r)
    for key, (jr, r) in seen_joints.items():
        j = jr.joint
        what = f"its support {j.name}" if j.support else f"the joint {j.name}"
        if j.lap:
            what += f", a lap: {_seam(jr)}"
        if jr.rating.unknown:
            warns.append(("capacity-unknown", f"{what}: {jr.rating.unknown}"))
        if jr.rating.use > 1:
            from aicad.hole.kernel.hole_checks import GOVERNS_FIX

            fix = GOVERNS_FIX.get(jr.rating.governs, "more screws or a larger size")
            fails.append((1, f"{what} ({r.case.name}, {r.bound} joints): {jr.rating.governs} x{_x(jr.rating.use)} of "
                             f"its capacity", f"{fix} at {j.name}"))
        tabbed = seen_tabs.get(key)
        if tabbed is not None and tabbed[0].tab_use > 1:
            sigma, allow, name, e, width, t = tabbed[0].tab
            where = "along" if allow.along else "across"
            fails.append((1, f"{what} ({tabbed[1].case.name}, {tabbed[1].bound} joints): its tab on "
                             f"{name} ({_mm(width)} wide, {_mm(t)} thick, the screw {_mm(e)} out) bends {where} its "
                             f"layers at {sigma:.3g}MPa over {allow.value.value:.3g}MPa, on its screws' pull (their "
                             f"share of the net pull, and of the moment where it lifts the tab)",
                          _cooler(name) if allow.melted else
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
                # its weaker printed side's compressive strength (it read a's alone, and a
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
                            (what.how, what.unknown))  # a T-nut in its slot says so
                warns.append(("capacity-unknown", f"{what.a}–{what.b} carries {_n(float(np.linalg.norm(tf[:3])))} by "
                                                  f"{how} ({r.case.name}): capacity unknown ({why})"))
    fails += [(1, text, fix) for _, text, fix in slid_over.values()]
    if decl.deflection is not None:
        limit = decl.deflection.value
        for r in solved:
            if r.give > limit:
                text = f"deflects {_mm(r.give)} under {r.case.name}, over {decl.deflection}"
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
                                               f"falls to x{data.k_temp.value:.2g} (PLA next to "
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
            if pair["rigid"].closes:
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
    measured = max((r.give for r in solved if r.bound == "rigid"), default=None)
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
    from aicad.kits.mech.kernel.spring_measured import drive_rating, guide_rating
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


def _section_text(st) -> str:
    """A station's section and the formula its stress came from, as its record gives them (spec §3)."""
    sec = st.section
    if sec is None:
        return ""
    kt = (f", x Kt {d.KT_HOLE.value:g} at a hole's edge ({d.cite(d.KT_HOLE.source)})" if st.kt > 1 else
          f"; Kt {d.KT_HOLE.value:g} at a hole's edge ({d.cite(d.KT_HOLE.source)}) where it has one")
    if sec.kind == "catalog" and sec.cite:
        # R1: a bought extrusion's section is its catalogue's and its J its own source's (Misumi's a labelled typical),
        # each named; its torsion stress reads the outline as the wall, conservative for an open profile
        how, j_how = sec.cite
        return (f"section: A {record_text(Quantity(sec.area_eff, 'area'))}, I1 {sec.i1_eff:.3g}mm⁴, I2 "
                f"{sec.i2_eff:.3g}mm⁴ ({how}), J {sec.j:.3g}mm⁴ ({j_how}); von Mises of N/A + M·c/I and 1.5V/A + "
                f"T·t/J with t the outline's smaller side (conservative: an open profile's walls are thinner) at the "
                f"section's edge{kt}")
    # only a section with an infill core is an effective one; a metal's, or a print's at full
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


def _cooler(name: str) -> str:
    """The fix for a printed part too hot to hold any load."""
    return (f"a material for {name} with a higher HDT (ABS or ASA), or keep it off the heat: no section of it holds at "
            f"that temperature")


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
    s_y = data.strength.value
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
                if not _structural(g, nb) or has(g.kids[nb].part, "foot"):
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
    `measure_holds` sets up its path; a belt's tension balances, so no spare supports). What its tensioner's motion
    moves is held to the rest in both bounds (`FrameModel.keep`): its spring or its lock holds it, not its screws."""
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
    if belt.tensioner is not None:
        model.keep(set(_units_on(node, belt.tensioner.moving)))
    return path, [_readings(model, cases[0], bound, p, profile, decl) for bound in BOUNDS], ""


def run_holds(node, decl, call):
    """`holds`' measurer (`aicad.checks.Measured`): each named part a direct child or exported (A1; the supports'
    parts too), then the path solved on the checking node's flat view."""
    from aicad.core.part import Port
    from aicad.kernel.mass import run_reader
    from aicad.kernel.measure import _child
    from aicad.kernel.units import view

    for p in decl.path:
        _child(node, p, decl)
    for s in decl.supports:
        _child(node, s.target.owner if isinstance(s.target, Port) else s.target, decl)
    return measure_holds(view(node), decl, call.profile, call.declared, run_reader(node, call.profile))
