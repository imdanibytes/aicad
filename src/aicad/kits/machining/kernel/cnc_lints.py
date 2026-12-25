"""The CNC lints (R2 spec §6), on each `cnc` part's body as modelled (`local_body`), its findings graded by
`aicad.kits.machining.cnc_rules` (warn below Hubs' recommended line, error below its feasible one; a shop of "self" errs at the
recommended line): `processes()["cnc"].lints` names them and `kernel.lint.body_lints()` runs each, reading the part's
findings made once (`findings`). `rail-datum` reads the whole tree (`TREE_LINTS`, run once by `kernel.lint.lint`).

**From features** (exact: aicad drilled every hole from its spec), per `Holes` feature, its worst hole named and the
count of its holes that fail:
- `cnc-hole-depth`: a drilled hole's depth below its seat over its nominal diameter (a tapped hole's thread's, not its
  tap drill's), read on the body: a blind hole's floor down its axis, a through hole's material beside its bore
  (`_drilled`; a through hole with none beside it is an info, "not read"). Within 4 x nothing; 4 to 10 x an info
  (Hubs' "typical", aicad's choice, labelled in the message: `cnc_rules.AICAD_HOLE_DEPTH`); past 10 x a warning; past
  40 x an error (`cnc_rules.hole_depth_level`);
- `cnc-small-hole`: a bore under 2.5mm (a tapped hole's tap drill), a warning (no feasible line published);
- `cnc-tap-depth`: a blind tapped hole whose drill runs less than 0.5·D past its thread (`hole.tapped(...,
  thread_length=)`; without it the thread runs the whole depth: "drilled to its thread's end"), a warning;
- `cnc-thread`: a tapped thread under M6, an info (Hubs recommends M6 or larger; M1 feasible);
- `cnc-hole-entry`: a drill that starts in a face leaning past 10deg, or with no room behind it for the shortest
  standard drill (`drill_entry`), an error.

Each finding points at the feature's line and flags its faces, so `allow(code, on=self.taps, reason=...)` scopes it;
an error finding fails the build until allowed (`aicad.diagnostics.allowable_errors()`, the CNC process's `errors`)."""
import math

import numpy as np

from aicad.kits.machining import cnc_rules as rules
from aicad.diagnostics import INFO, Diagnostic
from aicad.kernel.common import findings_lint
from aicad.kernel.faces import FaceKey, bounds
from aicad.kernel.lint_common import SKIPPED, walk, face_diag as _diag, feature_faces as _feature_faces
from aicad.core.vec import dot as _dot
from aicad.steps import steps_of
from aicad.traits import capable
from aicad.hole.kernel.drill_entry import entries
from aicad.hole.kernel.hole_edge import hole_count
from aicad.kernel.cnc_brep import first_sample as _at
from aicad.kernel.surfaces import acute_edges

FEATURE_CODES = ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-hole-entry")
# read from the B-rep (`kernel.cnc_brep`)
BREP_CODES = ("cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-tall-wall", "cnc-undercut",
              "cnc-setups", "cnc-size", "cnc-stock", "cnc-acute-edge")
CODES = (*FEATURE_CODES, *BREP_CODES)  # the process registry's interface (`aicad.process.Process.lints_module`)
SIDE = 0.25  # mm: the beside-the-bore ray runs this far out from the bore's wall, in the material
EXITED = 0.05  # mm: a hole whose axis meets nothing until this far past its depth has no floor: it came out (#42)


def findings(node, profile, only: frozenset | None = None) -> list[Diagnostic]:
    """Every CNC finding on `node`'s body as modelled (local coordinates) its process runs, or those of `only` the
    faces of one step (`step_findings`), made once per node, profile and step."""
    memo = node.__dict__.get("_cnc_findings")
    if memo is None or memo[0] is not profile:
        memo = node.__dict__["_cnc_findings"] = (profile, {})
    if only not in memo[1]:
        memo[1][only] = feature_findings(node, profile, only) + brep_findings(node, profile, only)
    return memo[1][only]


def step_findings(node, profile, made, step) -> list[Diagnostic]:
    """The findings on the faces and holes a machining step of a part takes to size (`aicad.process.Process.later`): the
    whole body stands in the cutter's way, but a corner, a wall or a pocket is read only where one of its faces is the
    step's, the mill travels over those faces alone (`cnc-size`), and its blank is the step before's (no `cnc-stock`)."""
    return findings(node, profile, frozenset(made.faces(step)))


def _drilled(rays, a, r: float, seat: float, depth: float | None = None) -> tuple[float, bool, float] | None:
    """`(depth below the seat, blind, depth from the mouth)` of one hole (`a`, a `HoleAxis`, local): down its axis the
    first face a ray meets is a blind hole's floor when it lies within the material beside the bore (a ray `SIDE` out
    from the wall, from just under the seat); else the hole goes through that material, as deep as the side ray's
    run. With no side ray in the material (a hole at an edge, or in a thin web), a blind hole is read by its floor down
    its axis; None for a through one there (no material to measure it by: `feature_findings` says so).

    A hole drilled `depth` deep (from the mouth) whose axis meets nothing until past that depth has no floor: it came
    out into air within its depth (#42: a tap through a crank's 14mm flange, the next cheek 28mm on across air), so it
    is through, as deep as the material beside it and never deeper than it was drilled."""
    axis = rays.params(a.at(1e-3), a.direction)
    floor = axis[0] + 1e-3 if axis else None
    out = depth is not None and floor is not None and floor > depth + EXITED  # nothing met within its depth
    run = None
    for k in range(4):
        angle = k * math.pi / 2
        start = a.at(seat + 1e-3, r + SIDE, angle)
        run = rays.run(start, a.direction)
        if run is not None:
            break
    if out:
        deep = depth if run is None else min(depth, seat + 1e-3 + run)
        return deep - seat, False, deep
    if run is None:  # T10 m3: no material beside the bore: a blind hole's floor down its axis still reads it
        return (floor - seat, True, floor) if floor is not None and floor > seat + 1e-3 else None
    if floor is not None and floor <= seat + 1e-3 + run + 0.01:
        return floor - seat, True, floor
    return run + 1e-3, False, seat + 1e-3 + run


def feature_findings(node, profile, only=None) -> list[Diagnostic]:
    """The four feature lints over `node`'s `Holes` (see the module's docstring), or those with a face in `only`."""
    from aicad.core.features import Holes
    from aicad.hole.checks import size_name
    from aicad.hole.kernel.hole_checks import Rays, hole_axes
    from aicad.kernel.lint_common import face_sources
    from aicad.process import shop_of

    part = node.part
    holes = [h for h in part.features if isinstance(h, Holes) and (h.spec is None or h.spec.purpose not in SKIPPED)]
    if not holes or node.local_body is None:
        return []
    shop = shop_of(part, profile).value
    selfish = f" (shop \"self\": the recommended line is the error line, {rules.SELF_SHOP.title})" \
        if shop == "self" else ""
    table, source = node.local_body.table.faces, face_sources(node)
    rays = Rays(node.local_body.shape)
    axes = {h: hole_axes(node, h) for h in holes}
    mouths = [(h.r if h.spec is None else h.spec.bore_d.value / 2, a) for h in holes for a in axes[h]]
    out = []
    for h in holes:
        spec = h.spec
        d = 2 * h.r if spec is None else spec.bore_d.value
        seat = 0.0 if spec is None else spec.seat_length.value
        faces = _feature_faces(table, h)
        if only is not None and not any(FaceKey(f) in only for f in faces):
            continue
        read, unread = [], 0
        for a in axes[h]:
            got = _drilled(rays, a, d / 2, seat, h.depth)
            if got is not None:
                read.append((a, *got))
            else:
                unread += 1
        name = f"self.{h.name}"
        n = len(read)
        # cnc-hole-depth: the worst ratio, over the nominal diameter (Hubs; a tapped hole's thread's, T10 m4)
        nominal, at = d, f"Ø{d:g}mm"
        if spec is not None and spec.purpose == "tapped":
            nominal = spec.item.d.value if hasattr(spec.item, "d") else spec.item.major_d.value
            at = f"{size_name(spec.item)} (its nominal {nominal:g}mm; a Ø{d:g}mm tap drill)"
        if read:
            a, depth, blind, _ = max(read, key=lambda r: r[1])
            ratio = depth / nominal
            level = rules.hole_depth_level(ratio, shop)
            if level is not None:
                worse = sum(1 for r in read if rules.hole_depth_level(r[1] / nominal, shop) is not None)
                how = "blind" if blind else "through"
                choice = (f"; an info from {rules.HOLE_DEPTH.value:g} to {rules.HOLE_DEPTH_TYPICAL.value:g} x is "
                          f"aicad's choice (a jobber drill goes {rules.HOLE_DEPTH_TYPICAL.value:g} x D routinely; "
                          f"{rules.HOLE_DEPTH.value:g} x is the end mill's figure), where the research warns past "
                          f"{rules.HOLE_DEPTH.value:g} x" if level == "info" else "")
                out.append(_diag(level, "cnc-hole-depth", part,
                                 f"{h.path}: {hole_count(worse, n)} drilled {depth:.1f}mm deep ({how}) at {at}, "
                                 f"{ratio:.1f} x its diameter ({rules.HUBS.title}: {rules.HOLE_DEPTH.value:g} x "
                                 f"recommended, {rules.HOLE_DEPTH_TYPICAL.value:g} x typical, "
                                 f"{rules.HOLE_DEPTH_MAX.value:g} x feasible){selfish}; fix: a shallower hole, a "
                                 f"larger diameter, or drill it from both faces; or allow('cnc-hole-depth', "
                                 f"on={name}, reason=...){choice}", source, faces,
                                 measured=f"{ratio:.1f} x D", expected=f"<= {rules.HOLE_DEPTH.value:g} x D",
                                 location=a.point))
        if unread:  # T10 m3: said, never skipped silently
            out.append(_diag("info", "cnc-hole-depth", part,
                             f"{h.path}: {unread} of its {n + unread} holes not read: a through hole with no material "
                             f"beside its bore ({SIDE:g}mm out from its wall: at an edge, or in a thin web), so its "
                             f"depth over its diameter is unmeasured; check it by hand against {rules.HUBS.title}'s "
                             f"{rules.HOLE_DEPTH.value:g} x recommended, or allow('cnc-hole-depth', on={name}, "
                             f"reason=...)", source, faces, measured="not read",
                             expected=f"<= {rules.HOLE_DEPTH.value:g} x D"))
        out += _entries(rays, part, h, name, d, [(a, blind, total) for a, _, blind, total in read], mouths, source, faces)
        # cnc-small-hole
        if d < rules.SMALL_HOLE.value - 1e-9:
            level = rules.graded(True, False, shop)
            out.append(_diag(level, "cnc-small-hole", part,
                             f"{h.path}: Ø{d:g}mm, under {rules.HUBS.title}'s recommended {rules.SMALL_HOLE} (no "
                             f"feasible line published){selfish}; fix: a larger hole, or allow('cnc-small-hole', "
                             f"on={name}, reason=...)", source, faces, measured=f"{d:g}mm",
                             expected=f">= {rules.SMALL_HOLE}", location=read[0][0].point if read else None))
        if spec is None or spec.purpose != "tapped":
            continue
        major = spec.item.d.value if hasattr(spec.item, "d") else spec.item.major_d.value
        thread_name = spec.thread or size_name(spec.item)
        # cnc-tap-depth: each blind tap's unthreaded length below its thread
        need = rules.tap_relief_needed(major)
        short = []
        for a, _, blind, total in read:
            if not blind:
                continue
            thread = spec.thread_length.value if spec.thread_length is not None else total
            relief = total - thread
            if relief < need - 1e-6:
                short.append((relief, a, total, thread))
        if short:
            relief, a, total, thread = min(short, key=lambda s: s[0])
            level = rules.graded(True, False, shop)
            ends = "drilled to its thread's end" if relief <= 1e-6 else f"{relief:.2f}mm unthreaded below its thread"
            deeper = thread + need
            out.append(_diag(level, "cnc-tap-depth", part,
                             f"{h.path}: {hole_count(len(short), n)} blind {thread_name}, {ends} ({total:.1f}mm drilled, "
                             f"{thread:.1f}mm of thread): {rules.HUBS_COST.title} asks {need:g}mm (0.5·D) below the "
                             f"thread{selfish}; fix: drill {deeper:g}mm deep for the {thread:g}mm thread, "
                             f"Holes(hole.tapped({size_name(spec.item)}, thread_length={thread:g}*mm), "
                             f"{deeper:g}*mm, ...), or a shorter thread (thread_length={total - need:g}*mm); or "
                             f"allow('cnc-tap-depth', on={name}, reason=...)", source, faces,
                             measured=f"{relief:.2f}mm", expected=f">= {need:g}mm", location=a.point))
        # cnc-thread: an info under M6
        if major < rules.THREAD_MIN.value - 1e-9:
            out.append(_diag("info", "cnc-thread", part,
                             f"{h.path}: {thread_name} tapped ({n} holes); {rules.HUBS.title} recommends "
                             f"M{rules.THREAD_MIN.value:g} or larger (M1 feasible): a small tap breaks more easily; "
                             f"an M{rules.THREAD_MIN.value:g} where the part allows it, or a thread insert",
                             source, faces, measured=thread_name, expected=f">= M{rules.THREAD_MIN.value:g}",
                             location=read[0][0].point if read else None))
    return out


def _entries(rays, part, h, name, d, read, mouths, source, faces) -> list[Diagnostic]:
    """`cnc-hole-entry` over `h`'s holes (`read`: each one's axis, whether it is blind and its depth): the worst one
    whose drill meets a leaning face, and the worst one with no room for a drill behind it. One that starts at the mouth
    of a wider hole on its own axis (`mouths`: every hole's radius and axis; a drilling whose mouth is tapped for a
    plug) starts on the wider one's face, read there: what is left of its own is that one's bottom."""
    flat = h.spec is not None and any(s.role == "seat" and s.shape == "circle" for s in h.spec.segments)
    need = rules.drill_length(d)
    leaning, blocked = [], []
    for a, blind, total in read:
        ways = entries(rays, a, d / 2, total if blind else None)
        if not ways:
            continue
        open_ways = [w for w in ways if need is None or w.room >= need] or [max(ways, key=lambda w: w.room)]
        best = min(open_ways, key=lambda w: w.tilt)
        if need is not None and best.room < need - 1e-6:
            blocked.append(best)
        elif not flat and best.tilt > rules.ENTRY_TILT + 1e-6 and not any(
                r > d / 2 + 1e-6 and math.dist(a.point, b.point) < 1e-3 and _dot(a.direction, b.direction) > 1 - 1e-9
                for r, b in mouths):
            leaning.append(best)
    out = []
    if leaning:
        w = max(leaning, key=lambda w: w.tilt)
        out.append(_diag("error", "cnc-hole-entry", part,
                         f"{h.path}: {hole_count(len(leaning), len(read))} starts in a face leaning {w.tilt:.1f}deg from "
                         f"square to it: past {rules.ENTRY_TILT:g}deg the drill skates off and bends "
                         f"({rules.ZONDA_ENTRY.title}); fix: cut a flat for it to start on first (a pocket square to "
                         f"the hole, wider than Ø{d:g}mm), or drill it square to the face; or allow('cnc-hole-entry', "
                         f"on={name}, reason=...) naming what guides the drill", source, faces,
                         measured=f"{w.tilt:.1f}deg", expected=f"<= {rules.ENTRY_TILT:g}deg", location=w.point))
    if blocked:
        w = min(blocked, key=lambda w: w.room)
        behind = f"has {w.room:.1f}mm free behind its mouth" if w.room > 0 else "never opens to the outside"
        out.append(_diag("error", "cnc-hole-entry", part,
                         f"{h.path}: {hole_count(len(blocked), len(read))} {behind}, and the shortest standard Ø{d:g}mm "
                         f"drill is {need:g}mm long before its chuck ({rules.STUB_DRILLS.title}); fix: make room for "
                         f"it, drill through from the other side, or open the wall in its way; or "
                         f"allow('cnc-hole-entry', on={name}, reason=\"a right-angle head\")", source, faces,
                         measured=f"{w.room:.1f}mm", expected=f">= {need:g}mm", location=w.point))
    return out


def _group(found: list) -> list:
    """Findings of one code made by the same features merged (`(code, key, reading)`, the key the lines of the
    features behind their faces): each group a list, its readings in order."""
    groups: dict = {}
    for f in found:
        groups.setdefault((f[0], f[1]), []).append(f)
    return list(groups.values())


def brep_findings(node, profile, only=None) -> list[Diagnostic]:
    """The B-rep lints over `node`'s body (see `kernel.cnc_brep`): corners, pockets, walls, undercuts, setups, stock and
    knife edges, each graded by `aicad.kits.machining.cnc_rules`, grouped by the faces' features (one diagnostic each, its worst
    reading and the count): those the part's own process runs (a turned part has its thin walls read, not its corners
    or its setups), or, with `only`, those with a face in it (a later step's, `step_findings`)."""
    from aicad.kernel import cnc_brep as brep
    from aicad.kernel.lint_common import face_names, face_sources
    from aicad.process import material_of, process_of, processes, shop_of

    part = node.part
    shop = shop_of(part, profile).value
    selfish = " (shop \"self\": the recommended line is the error line)" if shop == "self" else ""
    material = material_of(part, profile)
    column, assumed = rules.material_column(material.value, tuple(profile.materials.values()))
    names, source = face_names(node), face_sources(node)
    body = brep.read(node, rules.REACH)
    own = profile.settings("cnc").cutter
    cutter = own.value if own is not None else None
    out = []

    codes = CODES if only is not None else processes()[process_of(part, profile).value].lints

    def of(code: str, read) -> list:
        """What `read()` finds on the body, where `code` is run."""
        return read() if code in codes else []

    def mine(*faces) -> bool:
        return only is None or any(FaceKey(f) in only for f in faces)

    def flags_of(faces):  # what groups readings: the lines of the features behind each face
        return frozenset(source(f) for f in faces)

    def faces_text(faces) -> str:
        return " and ".join(dict.fromkeys(names(f) for f in faces))

    # cnc-undercut, then cnc-setups (the faces some axis reaches); a hole's faces come from its spec (a modelled
    # thread's flanks face every way: drilled and tapped along its axis, never an undercut)
    unreached = of("cnc-undercut", lambda: [f for f in body.faces
                                            if mine(f.face) and not f.hole and not brep.shares(body, f)])
    why = unreached and ("rays from it along each of the part's six axes it does not face away from meet the part" if brep.holds(body)
           else "no one axis reaches it all, and the part has no flat or round face to be held by for a second setup")
    for group in _group([("cnc-undercut", flags_of([f.face]), f) for f in unreached]):
        f = group[0][2]
        faces = [g[2].face for g in group]
        out.append(_diag("error", "cnc-undercut", part,
                         f"{faces_text(faces)}: no setup reaches "
                         f"{'it' if len(group) == 1 else f'these {len(group)} faces'}"
                         f" ({why}: {rules.REGLI.title}; {rules.DFMXPRESS.title}); fix: open it to an axis, or allow("
                         f"'cnc-undercut', on=..., reason=\"a T-slot cutter\" or the special cutter that reaches it)",
                         source, faces, measured="no axis", expected="an axis reaches it",
                         location=_at(brep, f)))
    cover = of("cnc-setups", lambda: brep.setups(body, mine))
    if len(cover) > rules.SETUPS.value:
        axes = ", ".join(brep.AXIS_NAMES[i] for i in cover)
        needs = brep.forced(body, cover, mine)
        # after-probe stuck point 5: what needs each setup, the faces only it reaches (their features' names)
        said = "; ".join(f"{brep.AXIS_NAMES[i]} {_listed(needs[i], names, part.path)}" for i in cover
                         if needs.get(i))
        why = f"; what needs each, reached by it alone of them: {said}" if said else ""
        out.append(_diag("info", "cnc-setups", part,
                         f"{part.path}: machined in {len(cover)} setups ({axes}), the fewest whose axes reach every "
                         f"face ({rules.REGLI.title}){why}; more than {rules.SETUPS.value:g} "
                         f"({rules.AICAD_SETUPS.title}): each setup is a fixturing and a datum to hold; a face moved or "
                         f"opened to an axis already used saves one", source, [], measured=f"{len(cover)} setups",
                         expected=f"<= {rules.SETUPS.value:g}"))
    # cnc-inside-corner
    found = []
    for r, h, k, faces, point, via in of("cnc-inside-corner", lambda: brep.corners(body)):
        if not mine(*faces):
            continue
        need = rules.corner_need(h, cutter)
        if r <= 1e-9:
            level = "error"
        elif r < need - 1e-6:
            level = rules.graded(True, False, shop)
        else:
            continue
        found.append(("cnc-inside-corner", flags_of(faces), (r, h, k, faces, point, need, level, via)))
    for group in _group(found):
        r, h, k, faces, point, need, level, via = min((g[2] for g in group), key=lambda x: x[0])
        if any(g[2][6] == "error" for g in group):
            level = "error"
        via = via or next((g[2][7] for g in group if g[2][7]), None)
        axis = brep.AXIS_NAMES[k]
        tool = f", 1.25 x the [cnc] cutter's {cutter / 2:g}mm radius ({rules.HUBS_COST.title})" if cutter else ""
        many = f" ({len(group)} corners)" if len(group) > 1 else ""
        side = (f" (cut along {brep.AXIS_NAMES[via[0]]} as a floor's edge instead, along {brep.AXIS_NAMES[via[0]]} it "
                f"needs {via[1]:.1f}mm of reach in a {via[2]:.2f}mm opening: {via[1] / via[2]:.1f} x, over "
                f"{rules.HUBS.title}'s {rules.POCKET_DEPTH.value:g} x)") if via else ""
        what = (f"a sharp inside corner along {axis}, {h:.1f}mm deep{many}: no cutter leaves r = 0 (with no dog-bone "
                f"or T-bone relief, {rules.HUBS_CORNERS.title}){side}" if r <= 1e-9 else
                f"an inside corner r{r:g} along {axis}, {h:.1f}mm deep{many}: under {need:.2f}mm (a third of its "
                f"depth, {rules.HUBS.title}{tool}){selfish}")
        out.append(_diag(level, "cnc-inside-corner", part,
                         f"{faces_text(faces)}: {what}; fix: round it to r ≥ {need:.2f}mm (a fillet, or a rounded "
                         f"sketch corner), or, where the cavity is narrower than {2 * need:.2f}mm, round its end fully "
                         f"(a slot's end, r half its width: Sketch.slot; the pocket-depth rule then grades it), or "
                         f"relieve it with a dog-bone (a cutter-sized hole centred R/√2 along the corner's bisector); "
                         f"or allow('cnc-inside-corner', on=..., reason=...)", source, faces,
                         measured=f"r {r:g}mm", expected=f"r >= {need:.2f}mm", location=tuple(point)))
    # cnc-pocket-depth
    seen, found = set(), []
    for f, k, depth, width, how, cavity in of("cnc-pocket-depth", lambda: brep.pockets(body)):
        if cavity in seen or not mine(f.face):
            continue
        seen.add(cavity)
        found.append(("cnc-pocket-depth", flags_of([f.face]), (depth, width, how, k, f)))
    for group in _group(found):
        # F2 m1: the worst reading along each axis, the least of them first (the setup a machinist would use), the
        # others named after it
        worst = {}
        for g in group:
            r = g[2]
            if r[3] not in worst or r[0] / r[1] > worst[r[3]][0] / worst[r[3]][1]:
                worst[r[3]] = r
        depth, width, how, k, f = min(worst.values(), key=lambda x: x[0] / x[1])
        others = "".join(f"; along {brep.AXIS_NAMES[o[3]]} it is {o[0]:.1f}mm deep and {o[1]:.2f}mm wide: "
                         f"{o[0] / o[1]:.1f} x" for o in sorted(worst.values(), key=lambda x: x[0] / x[1])[1:])
        level = rules.graded(True, False, shop)
        out.append(_diag(level, "cnc-pocket-depth", part,
                         f"{names(f.face)}: a pocket {depth:.1f}mm deep along {brep.AXIS_NAMES[k]} and {width:.2f}mm "
                         f"wide ({how}): {depth / width:.1f} x its width{others}, over {rules.HUBS.title}'s "
                         f"{rules.POCKET_DEPTH.value:g} x{selfish}; fix: a shallower pocket, or wider where it is "
                         f"narrowest; or allow('cnc-pocket-depth', on=..., reason=...)", source, [f.face],
                         measured=f"{depth / width:.1f} x width", expected=f"<= {rules.POCKET_DEPTH.value:g} x width",
                         location=_at(brep, f)))
    # cnc-thin-wall
    recommended, feasible = rules.WALLS[column]
    column_text = (f"{column}" + (f", {rules.PLASTIC_FOR_WOOD.note.removeprefix('assumed: ')}, assumed" if assumed
                                  else ""))
    found = []
    for t, fa, fb, mid, grown in of("cnc-thin-wall", lambda: brep.thin_walls(body, recommended.value)):
        if not mine(fa.face, fb.face):
            continue
        level = rules.graded(True, t < feasible.value - 1e-9, shop)
        found.append(("cnc-thin-wall", flags_of([fa.face, fb.face]), (t, fa, fb, mid, level, grown)))
    for group in _group(found):
        t, fa, fb, mid, level, grown = min((g[2] for g in group), key=lambda x: x[0])
        if any(g[2][4] == "error" for g in group):
            level = "error"
        tapped = f" (a tapped hole at its thread's major diameter: {grown:.2f}mm off the drill's)" if grown > 0 else ""
        out.append(_diag(level, "cnc-thin-wall", part,
                         f"{faces_text([fa.face, fb.face])}: a {t:.3f}mm wall{tapped}, under {rules.HUBS.title}'s "
                         f"{recommended} recommended ({feasible} feasible) in {column_text}{selfish}; fix: move them "
                         f"apart, or thicken what is between; or allow('cnc-thin-wall', on=..., reason=...)", source,
                         [fa.face, fb.face], measured=f"{t:.3f}mm", expected=f">= {recommended}",
                         location=tuple(mid)))
    # cnc-tall-wall
    advised, most = (f.value for f in rules.WALL_REACH)
    found = [("cnc-tall-wall", flags_of([fa.face, fb.face]), (tall, t, fa, fb, p))
             for tall, t, fa, fb, p in of("cnc-tall-wall", lambda: brep.tall_walls(body, advised)) if mine(fa.face, fb.face)]
    for group in _group(found):
        tall, t, fa, fb, p = max((g[2] for g in group), key=lambda x: x[0] / x[1])
        out.append(_diag(rules.graded(True, tall / t > most + 1e-9, shop), "cnc-tall-wall", part,
                         f"{faces_text([fa.face, fb.face])}: a wall {t:.2f}mm thick standing {tall:.1f}mm out from "
                         f"what holds it, {tall / t:.1f} x its thickness: {rules.WALL_REACH[0].source.title} asks "
                         f"{advised:g} x at most, {rules.WALL_REACH[1].source.title} {most:g} x: it bends and chatters "
                         f"under the cutter{selfish}; fix: a shorter or thicker wall, or a rib; or "
                         f"allow('cnc-tall-wall', on=..., reason=...) naming what holds it while it is cut", source,
                         [fa.face, fb.face], measured=f"{tall / t:.1f} x", expected=f"<= {advised:g} x",
                         location=tuple(p)))
    # cnc-acute-edge
    acute = [e for e in of("cnc-acute-edge", lambda: acute_edges(body.shape, rules.ACUTE)) if mine(*e[1:3])]
    for group in _group([("cnc-acute-edge", flags_of([fa, fb]), (a, (fa, fb), mid)) for a, fa, fb, mid in acute]):
        a, faces, mid = min((g[2] for g in group), key=lambda x: x[0])
        many = f" ({len(group)} edges)" if len(group) > 1 else ""
        out.append(_diag("info", "cnc-acute-edge", part,
                         f"{faces_text(faces)}: a knife edge, {a:.1f}deg of material{many}, under {rules.ACUTE:g}deg "
                         f"({rules.AICAD_ACUTE.title}): it burrs and bends under a cutter; move the features apart, or "
                         f"break the edge", source, list(faces), measured=f"{a:.1f}deg",
                         expected=f">= {rules.ACUTE:g}deg", location=tuple(mid)))
    # cnc-size
    if only is None:
        size = body.hi - body.lo
    else:  # a step's: what the cutter travels over, however far the part hangs past it
        boxes = np.array([bounds(f.face) for f in body.faces if mine(f.face)]).reshape(-1, 6)
        size = boxes[:, 3:].max(axis=0) - boxes[:, :3].min(axis=0) if len(boxes) else np.zeros(3)
    travel = profile.settings("cnc").travel
    largest = rules.largest_milled(material.value, tuple(profile.materials.values())) if travel is None else (
        tuple(float(q.value) for q in travel),)
    if not any(rules.fits_in(size, box) for box in largest):
        across = " x ".join(f"{s:.4g}" for s in sorted(map(float, size)))
        most = " or ".join(" x ".join(f"{s:g}" for s in sorted(box)) for box in largest) + "mm"
        of = "[cnc] travel" if travel is not None else (
            f"{rules.HUBS_MILLING.title}, for {material.value or 'a material not named'}; [cnc] travel names the shop's own")
        what = part.path if only is None else f"{part.path}: the faces milled on it"
        out.append(_diag("warning", "cnc-size", part,
                         f"{what}: {across}mm, larger than the mill takes, {most} ({of}); fix: split it into parts that "
                         f"join, or allow('cnc-size', reason=...) naming the machine", source, [],
                         measured=f"{across}mm", expected=f"within {most}"))
    # cnc-stock
    if only is not None or "cnc-stock" not in codes:
        return out  # its blank is the step before's, or its own process's
    if column == "metal" and not str(material.value).startswith("aluminium"):
        # the vise's finding: a steel part read as cast aluminium plate. aicad knows no steel plate or flat bar grid,
        # so it says the blank and not where it comes from
        size = sorted(float(x) for x in body.hi - body.lo)
        blank = tuple(round(s + rules.STOCK_ALLOWANCE.value, 2) for s in size)
        out.append(_diag("info", "cnc-stock", part,
                         f"{part.path}: {size[0]:g} x {size[1]:g} x {size[2]:g}mm of {material.value}, a "
                         f"{blank[0]:g} x {blank[1]:g} x {blank[2]:g}mm blank ({rules.STOCK_ALLOWANCE} over the part, "
                         f"{rules.HUBS_COST.title}): aicad's stock grid is aluminium plate's ({rules.GLEICH_C250.title}"
                         f"), so the plate or flat bar is the shop's; a round part is better turned (process = "
                         f"\"turn\": its round bar)", source, [], measured=f"{size[0]:g}mm",
                         expected=f"a {blank[0]:g}mm plate or flat bar"))
    elif column == "metal":
        size = sorted(float(x) for x in body.hi - body.lo)
        how, plate = rules.stock_for(size[0])
        blank = (plate, size[1] + rules.STOCK_ALLOWANCE.value, size[2] + rules.STOCK_ALLOWANCE.value)
        density = material.density.value if material.density is not None else None
        from aicad.kernel.faces import volume

        mass = volume(node.local_body.shape) * density / 1000 if density else None
        stock_mass = blank[0] * blank[1] * blank[2] * density / 1000 if density else None
        share = f"; the part {mass:.0f}g of its blank's {stock_mass:.0f}g ({100 * mass / stock_mass:.0f}%)" \
            if mass and stock_mass else ""
        source_title = rules.GLEICH_C250.title
        out.append(_diag("info", "cnc-stock", part,
                         f"{part.path}: {size[0]:g} x {size[1]:g} x {size[2]:g}mm, {how} {plate:g}mm ({source_title}),"
                         f" a {blank[0]:g} x {blank[1]:g} x {blank[2]:g}mm blank ({rules.STOCK_ALLOWANCE} over the "
                         f"part, {rules.HUBS_COST.title}){share}", source, [], measured=f"{size[0]:g}mm",
                         expected=f"{how} {plate:g}mm"))
    return out


def _listed(faces, names, path: str, most: int = 3) -> str:
    """The faces by feature (the part's own path off the front): a feature's one face by its name, several as
    `pocket (5 faces)`; the first `most` features and how many more."""
    groups: dict = {}
    for f in faces:
        name = names(f).removeprefix(path + ".")
        groups.setdefault(name.split(".", 1)[0], {})[name] = None
    found = [next(iter(v)) if len(v) == 1 else f"{k} ({len(v)} faces)" for k, v in groups.items()]
    more = f" and {len(found) - most} more" if len(found) > most else ""
    return ", ".join(found[:most]) + more


def lint(code: str):
    """`kernel.lint.body_lints()`' entry for `code`: the part's findings of that code (`findings`, once per node)."""
    return findings_lint(findings, code)


def blank(node, frame, text: str, material: str, profile) -> str:
    """A milled part's BOM blank (`aicad.process.Process.blank`): an aluminium part's plate (`cnc_rules.stock_for`)."""
    from aicad.kits.machining.cnc_rules import stock_for

    if frame is None or not material.startswith("aluminium"):
        return text
    how, plate = stock_for(round(frame.size[2], 2) + 0.0)
    return text + ", " + (how if how == "cast plate" else f"faced from {plate:g}mm" if how.startswith("faced") else
                          f"{how} {plate:g}mm")


def rail_datums(built, profile) -> list[Diagnostic]:
    """R2 `rail-datum` (info): in each assembly, each cnc child's planes a rail child (`rail-track`) stands on, flush
    (`kernel.connections.contacts`): skim them flat to Hiwin's 0.05mm per 200mm, halved where two rails stand on one
    plane. At the part's line, its world point the contact's centre."""
    from aicad.kernel.connections import contacts

    out = []
    for node in walk(built):
        rails = [(k, c) for k, c in node.children.items() if capable(c.part, "rail-track") and c.solids()]
        if not rails:
            continue
        for kid in node.children.values():
            if kid.local_body is None or capable(kid.part, "rail-track") or kid.part.kind == "tool":
                continue
            if all(step.process != "cnc" for step in steps_of(kid.part, profile)):
                continue
            planes: dict = {}
            for name, rail in rails:
                for c in contacts(rail, kid):
                    key = (tuple(round(x, 6) + 0.0 for x in c.normal), round(_dot(c.normal, c.centre), 4))
                    planes.setdefault(key, []).append((name, c))
            for found in planes.values():
                names = sorted({name for name, _ in found})
                two = len(names) > 1
                flat = rules.RAIL_FLAT.value / (2 if two else 1)
                why = "two rails on one plane: halved" if two else "Z0/ZF preload; halve it for Z1"
                out.append(Diagnostic(
                    INFO, "rail-datum", kid.part.path,
                    f"{kid.part.path}: {' and '.join(names)} stand on one of its planes: skim it flat to {flat:g}mm "
                    f"per {rules.RAIL_SPAN.value:g}mm ({rules.HIWIN_MG.title}: {why}), a datum face on the drawing, "
                    f"skimmed after roughing",
                    source=kid.part._source, measured="rail face", expected=f"flat to {flat:g}mm per 200mm",
                    location=found[0][1].centre))
    return out


# the CNC lints over the whole tree, each run once (`aicad.kernel.lint.lint`): a rail's datum face
TREE_LINTS = {"rail-datum": rail_datums}
