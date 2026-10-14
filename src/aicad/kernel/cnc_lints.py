"""The CNC lints (R2 spec §6), on each `cnc` part's body as modelled (`local_body`), its findings graded by
`aicad.cnc_rules` (warn below Hubs' recommended line, error below its feasible one; a shop of "self" errs at the
recommended line): `PROCESSES["cnc"].lints` names them and `kernel.lint.BODY_LINTS` runs each, reading the part's
findings made once (`findings`).

**From features** (exact: aicad drilled every hole from its spec), per `Holes` feature, its worst hole named and the
count of its holes that fail:
- `cnc-hole-depth`: a drilled hole's depth below its seat over its bore's diameter, read on the body: a blind hole's
  floor down its axis, a through hole's material beside its bore (`_drilled`). Within 4 x nothing; 4 to 10 x an info
  (Hubs' "typical"); past 10 x a warning; past 40 x an error (`cnc_rules.hole_depth_level`);
- `cnc-small-hole`: a bore under 2.5mm (a tapped hole's tap drill), a warning (no feasible line published);
- `cnc-tap-depth`: a blind tapped hole whose drill runs less than 0.5·D past its thread (`hole.tapped(...,
  thread_length=)`; without it the thread runs the whole depth: "drilled to its thread's end"), a warning;
- `cnc-thread`: a tapped thread under M6, an info (Hubs recommends M6 or larger; M1 feasible).

Each finding points at the feature's line and flags its faces, so `allow(code, on=self.taps, reason=...)` scopes it;
an error finding fails the build until allowed (`aicad.diagnostics.ALLOWABLE_ERRORS`)."""
import math

from aicad import cnc_rules as rules
from aicad.diagnostics import ERROR, INFO, WARNING, Diagnostic

FEATURE_CODES = ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread")
SIDE = 0.25  # mm: the beside-the-bore ray runs this far out from the bore's wall, in the material
SKIPPED = ("belt_clamp", "nut_trap", "panel")  # not round bores a drill makes: their pockets are milled
LEVELS = {"error": ERROR, "warning": WARNING, "info": INFO}


def findings(node, profile) -> list[Diagnostic]:
    """Every CNC finding on `node`'s body as modelled (local coordinates), made once per node and profile."""
    memo = node.__dict__.get("_cnc_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = feature_findings(node, profile)
    node.__dict__["_cnc_findings"] = (profile, found)
    return found


def _diag(level: str, code: str, part, message: str, source, faces, **kw) -> Diagnostic:
    return Diagnostic(LEVELS[level], code, part.path, message, source=source(*faces) if faces else part._source,
                      flags=source.flags(*faces) if faces and hasattr(source, "flags") else frozenset(), **kw)


def _feature_faces(table, feature) -> list:
    return [key.face for key, tags in table.items() if any(t.feature is feature for t in tags)]


def _drilled(rays, a, r: float, seat: float) -> tuple[float, bool, float] | None:
    """`(depth below the seat, blind, depth from the mouth)` of one hole (`a`, a `HoleAxis`, local): down its axis the
    first face a ray meets is a blind hole's floor when it lies within the material beside the bore (a ray `SIDE` out
    from the wall, from just under the seat); else the hole goes through that material, as deep as the side ray's
    run. None when no side ray starts in the material (a hole at an edge, or in a slot)."""
    run = None
    for k in range(4):
        angle = k * math.pi / 2
        start = a.at(seat + 1e-3, r + SIDE, angle)
        run = rays.run(start, a.direction)
        if run is not None:
            break
    if run is None:
        return None
    axis = rays.params(a.at(1e-3), a.direction)
    floor = axis[0] + 1e-3 if axis else None
    if floor is not None and floor <= seat + 1e-3 + run + 0.01:
        return floor - seat, True, floor
    return run + 1e-3, False, seat + 1e-3 + run


def feature_findings(node, profile) -> list[Diagnostic]:
    """The four feature lints over `node`'s `Holes` (see the module's docstring)."""
    from aicad.core.features import Holes
    from aicad.hole.checks import size_name
    from aicad.kernel.hole_checks import Rays, hole_axes
    from aicad.kernel.lint import _face_sources
    from aicad.process import shop_of

    part = node.part
    holes = [h for h in part.features if isinstance(h, Holes) and (h.spec is None or h.spec.purpose not in SKIPPED)]
    if not holes or node.local_body is None:
        return []
    shop = shop_of(part, profile).value
    selfish = f" (shop \"self\": the recommended line is the error line, {rules.SELF_SHOP.title})" \
        if shop == "self" else ""
    table, source = node.local_body.table.faces, _face_sources(node)
    rays = Rays(node.local_body.shape)
    out = []
    for h in holes:
        spec = h.spec
        d = 2 * h.r if spec is None else spec.bore_d.value
        seat = 0.0 if spec is None else spec.seat_length.value
        faces = _feature_faces(table, h)
        read = []
        for a in hole_axes(node, h):
            got = _drilled(rays, a, d / 2, seat)
            if got is not None:
                read.append((a, *got))
        name = f"self.{h.name}"
        n = len(read)
        # cnc-hole-depth: the worst ratio
        if read:
            a, depth, blind, _ = max(read, key=lambda r: r[1])
            ratio = depth / d
            level = rules.hole_depth_level(ratio, shop)
            if level is not None:
                worse = sum(1 for r in read if rules.hole_depth_level(r[1] / d, shop) is not None)
                how = "blind" if blind else "through"
                out.append(_diag(level, "cnc-hole-depth", part,
                                 f"{h.path}: {_count(worse, n)} drilled {depth:.1f}mm deep ({how}) at Ø{d:g}mm, "
                                 f"{ratio:.1f} x its diameter ({rules.HUBS.title}: {rules.HOLE_DEPTH.value:g} x "
                                 f"recommended, {rules.HOLE_DEPTH_TYPICAL.value:g} x typical, "
                                 f"{rules.HOLE_DEPTH_MAX.value:g} x feasible){selfish}; fix: a shallower hole, a "
                                 f"larger diameter, or drill it from both faces; or allow('cnc-hole-depth', "
                                 f"on={name}, reason=...)", source, faces,
                                 measured=f"{ratio:.1f} x D", expected=f"<= {rules.HOLE_DEPTH.value:g} x D",
                                 location=a.point))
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
                             f"{h.path}: {_count(len(short), n)} blind {thread_name}, {ends} ({total:.1f}mm drilled, "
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


def _count(k: int, n: int) -> str:
    return "its hole" if n == 1 else f"{k} of its {n} holes" if k != n else f"its {n} holes"


def feature_lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run

