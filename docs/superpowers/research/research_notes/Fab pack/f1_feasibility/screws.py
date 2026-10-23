"""F1 §1.3 prototype: every graph screw's length by the spec's rule, against the screw_fits declarations.

    uv run python "docs/superpowers/research/research_notes/Fab pack/f1_feasibility/screws.py"

For the router's root (its direct children's graph, and its flat view: every screw in the machine) and Y's Stage:
`kernel.connections.Graph(node).all_screws`. Each screw's grip is read from the build: its clearance hole's mouth on
`a` (`hole_axes`, as `kernel.states._screw_heads` finds it) to where it enters `b`'s hole (`Screw.point`) along its
axis, which spans the clamped plies and any air between, less `hole.checks.bearing_depth` for its head; then
`fitting_length(screw, grip, min_engagement, floor)`:
- tapped, insert, pilot: at least `min_engagement(into.spec)`, at most a blind hole's depth (its `thread_length` where
  set); a tap through its part engages at most the part's thickness (`through_depth_of`), so a part thinner than the
  least engagement is a gap;
- a nut trap: `nut_geometry`: the nut's far face, one pitch past it, short of a blind trap's end;
- clearance (a nut beyond): through b's thickness, the nut's height and one pitch past it.
The declarations: `kernel.measure._declare` on every node (no check runs), the `ScrewFits` whose through= is the
screw's through hole and whose into= holds its into hole.
"""
import time
from collections import defaultdict

import common
from aicad.checks import ScrewFits
from aicad.hole.checks import bearing_depth, fitting_length, min_engagement, nut_geometry, size_name
from aicad.kernel.connections import Graph
from aicad.kernel.hole_checks import _group, _off_axis, _world, hole_axes, through_depth_of
from aicad.kernel.measure import _declare
from aicad.kernel.units import _below, view


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def mouth_of(unit, s):
    for a in hole_axes(unit, s.through):
        mouth, into, _ = _world(unit, a)
        if dot(into, s.axis) > 0.999 and _off_axis(s.point, s.axis, mouth) < 0.2:
            return mouth
    return None


ALU2D = False  # the rule variant: into a tapped aluminium part, at least 2·d (W2's ENGAGE_ALU, R2 §6's warning)
RULE_C = False  # variant C: 2·d into aluminium where a stock length reaches it within the floor and, through a tap,
# within the part (no tip out of its far face); else the longest stock length within those that engages min_engagement


def derive(node, s, profile):
    """(length or None, grip, rule words). The holes' own parts, below `node` (a direct child may be an assembly)."""
    a, b = _below(node, s.through.owner), _below(node, s.into.owner)
    mouth = mouth_of(a, s)
    if mouth is None:
        return None, None, "its clearance hole's axis not found"
    along = dot(tuple(p - m for p, m in zip(s.point, mouth)), s.axis)
    bear = bearing_depth(s.through.spec, s.screw)
    into = s.into
    kind = into.spec.purpose if into.spec is not None else "plain"
    if kind in ("tapped", "insert", "pilot"):
        lo = min_engagement(into.spec)[0].value
        if ALU2D and kind == "tapped":
            from aicad.parts.clip_rules import ENGAGE_ALU
            from aicad.process import material_of
            if str(material_of(b.part, profile).value).startswith("aluminium"):
                lo = max(lo, ENGAGE_ALU.value * s.screw.d.value)
        tl = getattr(into.spec, "thread_length", None)
        hi = tl.value if tl is not None else into.depth
        grip = along - bear
        if RULE_C:
            from aicad.hole.checks import STOCK_MM
            least = min_engagement(into.spec)[0].value
            cap = hi
            if cap is None and kind == "tapped":
                cap = through_depth_of(b, into, profile)
            n = fitting_length(s.screw, grip, lo, cap)
            if n is not None:
                return n, grip, f"C: grip {grip:.2f} + {lo:g}..{'thru' if cap is None else f'{cap:.3g}'}"
            fits = [float(L) for L in STOCK_MM if L - grip >= least - 1e-9 and (cap is None or L - grip <= cap + 1e-9)]
            if fits:
                return fits[-1], grip, (f"C: no length engages {lo:g} within {cap:.3g}: the longest within it, "
                                        f"engaging {fits[-1] - grip:.2f} (>= {least:g})")
            return None, grip, f"gap: no stock length engages {least:g}mm within {cap} past {grip:.2f}mm"
        if hi is None and kind == "tapped":
            wall = through_depth_of(b, into, profile)
            if wall is not None and wall < lo - 1e-6:
                return None, grip, f"gap: {b.part.path} is {wall:.2f}mm thick along the tap, under {lo:g}mm"
        n = fitting_length(s.screw, grip, lo, hi)
        why = f"grip {grip:.2f} + {lo:g}..{'thru' if hi is None else f'{hi:g}'}"
        if n is None:
            return None, grip, f"gap: no stock length engages {lo:g}mm{'' if hi is None else f' within {hi:g}mm'} past {grip:.2f}mm"
        return n, grip, why
    if kind == "nut_trap":
        inset, depth, nut_h, pitch = nut_geometry(into.spec)
        n0 = along + inset
        grip = n0 + nut_h - bear
        room = (along + into.depth - n0 - nut_h) if into.depth is not None else None
        n = fitting_length(s.screw, grip, pitch, room)
        return n, grip, f"nut trap: grip to the nut's far face {grip:.2f} + pitch {pitch:g}"
    if kind == "clearance":  # a nut beyond b
        t = through_depth_of(b, into, profile)
        nut_h = getattr(s.screw, "nut_h", None)
        pitch = s.screw.pitch.value if getattr(s.screw, "pitch", None) is not None else 0.0
        if t is None or nut_h is None:
            return None, None, "gap: a nut beyond, b's thickness or the nut unread"
        grip = along + t - bear
        n = fitting_length(s.screw, grip, nut_h.value + pitch, None)
        return n, grip, f"nut beyond: grip {grip:.2f} + nut {nut_h.value:g} + pitch {pitch:g}"
    return None, None, f"gap: into a {kind} hole"


def declarations(root):
    out = []

    def walk(b):
        if b.children:
            found, err = _declare(b, lambda e: (str(e), None))
            out.extend((b, d) for d in found if isinstance(d, ScrewFits))
            for c in b.children.values():
                walk(c)

    walk(root)
    return out


def declared_for(decls, s):
    for node, d in decls:
        if d.through is s.through and any(h is s.into for h in _group(d.into)):
            return d
    return None


def report(label, node, flat, decls, profile):
    n = view(node) if flat else node
    t = time.perf_counter()
    g = Graph(n)
    screws = g.all_screws
    t_graph = time.perf_counter() - t
    rows = defaultdict(list)
    t = time.perf_counter()
    for s in screws:
        length, grip, why = derive(node, s, profile)
        d = declared_for(decls, s)
        rows[(s.through.path, s.into.path, size_name(s.screw), s.kind)].append((length, grip, why, d))
    t_derive = time.perf_counter() - t
    print(f"\n== {label}: {len(screws)} graph screws in {len(rows)} joints (graph {t_graph:.1f}s, derive "
          f"{t_derive:.1f}s; {common.load()})")
    agree = disagree = undeclared = nolength = 0
    for (thr, into, size, kind), items in sorted(rows.items()):
        lengths = sorted({x[0] for x in items}, key=lambda v: (v is None, v))
        grips = [x[1] for x in items if x[1] is not None]
        d = items[0][3]
        dl = d.length.value if d is not None else None
        same = d is not None and lengths == [dl]
        if d is None:
            undeclared += len(items)
            tag = "UNDECLARED"
        elif same:
            agree += len(items)
            tag = "agree"
        else:
            disagree += len(items)
            tag = "DISAGREE"
        if any(x[0] is None for x in items):
            nolength += sum(1 for x in items if x[0] is None)
        g_txt = f"grip {min(grips):.2f}..{max(grips):.2f}" if grips else "grip ?"
        print(f"  {len(items):3d} x {size} {kind:9s} {thr} -> {into}: derived "
              f"{', '.join('none' if v is None else f'{v:g}' for v in lengths)} ({g_txt}; {items[0][2]}); declared "
              f"{'-' if dl is None else f'{dl:g}'}: {tag}")
    print(f"  screws: {len(screws)}; agree {agree}, disagree {disagree}, undeclared {undeclared}; no derived length "
          f"{nolength}")


def main():
    global ALU2D
    import sys
    ALU2D = "--alu2d" in sys.argv or "--rule-c" in sys.argv
    globals()["RULE_C"] = "--rule-c" in sys.argv
    print(f"rule: min_engagement{' and 2·d into tapped aluminium' if ALU2D else ' (the spec, 1·d into a tap)'}"
          f"{', variant C (capped by the floor and a through tap\'s part, else the longest within)' if RULE_C else ''}")
    res = common.router()
    t = time.perf_counter()
    decls = declarations(res.built)
    print(f"[declarations: {len(decls)} screw_fits in {time.perf_counter() - t:.2f}s; {common.load()}]")
    report("router (direct children)", res.built, False, decls, res.profile)
    report("router.y (direct children)", res.built.children["y"], False, decls, res.profile)
    report("router flat (every unit)", res.built, True, decls, res.profile)
    # the declared screws no graph screw matches
    g = Graph(view(res.built))
    seen = {(id(s.through), id(s.into)) for s in g.all_screws}
    print("\nscrew_fits declarations no flat-graph screw matches:")
    for node, d in decls:
        if not any((id(d.through), id(h)) in seen for h in _group(d.into)):
            print(f"  {node.part.path}: {d.label} through {d.through.path} into {', '.join(h.path for h in _group(d.into))}")


if __name__ == "__main__":
    main()
