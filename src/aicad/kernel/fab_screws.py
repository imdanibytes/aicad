"""The fab pack's fasteners (F1 spec §1.1, §1.3; the feasibility study §4, its `screws.py` ported): every screw in the
model with a length, a count and a source, read from the connection graph and never from a message.

- `screw_rows`: the graph's screws (`kernel.connections.Graph` over the flat view), less those whose holes a
  `reach(empty=)` names (a clamp grid), each one's grip read from the build (its clearance hole's mouth to where it
  enters the hole it is driven into, less its head's `bearing_depth`) and its length by rule C
  (`hole.checks.derived_length`), a `screw_fits` that covers it winning; one `ScrewRow` per joint and size.
- `clip_screws`: each screwed clip's screw from its mount's plan (`clip_rules.bought`), beside its `MountHole`. Clip
  screws stay out of the graph (the plan's Decision 6).
- `supplied_rows`: what a bought part comes with (`_BoughtIn.supplied()`: a coupler's clamp screws, a foot's stud).
- `fasteners`: the rows merged by (standard, size, length, head), with the nuts and inserts they go into and a zero
  washers row."""
from dataclasses import dataclass, field

from aicad.checks import _CHECKING, Reach
from aicad.fab.gaps import FabGap
from aicad.hole.screw_fits import ScrewFits
from aicad.core.vec import dot as _dot
from aicad.core.graph import walk as _walk
from aicad.core.part_fields import optional
from aicad.traits import has
from aicad.kernel.common import short_path as _short

RULE_C = "rule C"  # the words a derived length's source names (spec §1.3)
STANDARDS = {"socket": "ISO 4762", "flat": "ISO 10642"}  # a screw of your own's standard by its head
NUT = "ISO 4032"
WASHERS = "washers"


@dataclass(frozen=True)
class ScrewRow:
    """The screws of one joint and size: `screw` (a catalogue `Bolt`), `length` (mm, None: no stock length fits, a
    gap; or a clip's "length to suit"), `head` ("socket", "flat"), `path_a` the part its head bears on and `path_b` the
    one it is driven into, `count`, `grip` and `engaged` (mm, the first screw's), `source` ("derived", "screw_fits",
    "clip"), `note` (a short screw's, a declared length that differs, a clip's words), `goes_into` the nuts and inserts
    it takes ((kind, designation, per screw), ...), `hole` a clip screw's `MountHole`, `holes` the hole instances its
    screws use, `(part path, Holes path, pattern index, number)` for each clearance hole and each hole it is driven
    into (the hole tables' `for` column reads them: `kernel.fab_holes.screw_hole_ids`)."""

    screw: object
    length: float | None
    head: str
    path_a: str
    path_b: str
    count: int
    grip: float | None
    engaged: float | None
    source: str
    note: str = ""
    goes_into: tuple = ()
    hole: object = field(default=None, compare=False)
    holes: tuple = field(default=(), compare=False)


@dataclass
class Fastener:
    """One BOM fastener row (spec §1.1): `designation` ("ISO 4762 M5x16"), `standard`, `size` ("M5"), `length` (mm or
    None), `head`, `qty`, `joints` (["x.left–x.bed x 4", ...]), `source` (`derived: grip 6 + engagement 10 (rule C)`,
    `screw_fits`, `comes with <path>`), `note`, `comes_with` the part's path it comes with (None: bought)."""

    designation: str
    standard: str
    size: str
    length: float | None
    head: str | None
    qty: int
    joints: list = field(default_factory=list)
    source: str = ""
    note: str = ""
    comes_with: str | None = None


def _mm(x: float) -> str:
    return f"{round(x, 2) + 0.0:g}"


def _quiet(err):
    return str(err), None


BLIND_TOL = 0.05  # mm: a clearance hole this much shorter than its part is through it (a depth= drawn to the face)


def _side(unit, s, profile=None):
    """`head_side`'s finding, or a string: why there is none where the hole on its axis is drilled from the far face
    but stops short of the screw's side (a blind clearance hole: the screw meets the part's material first)."""
    from aicad.hole.kernel.hole_checks import _world, hole_axes, screw_mouth, through_depth_at

    why = None
    for a in hole_axes(unit, s.through):
        _, into, _ = _world(unit, a)
        along = _dot(into, s.axis)
        if abs(along) < 0.999:
            continue
        mouth = screw_mouth(unit, a, s.through, s.point)
        if mouth is None:
            continue
        if along > 0:
            return mouth, False
        depth = through_depth_at(unit, s.through, a, profile)
        if depth is None:
            continue
        drilled = s.through.depth
        if drilled is not None and drilled < depth - BLIND_TOL:
            why = (f"its clearance hole is blind, {_mm(drilled)}mm into the {_mm(depth)}mm part from its far face: "
                   f"a screw from this side meets {_mm(depth - drilled)}mm of material first")
            continue
        return tuple(m + depth * d for m, d in zip(mouth, into)), True
    return why


def head_side(unit, s, profile=None):
    """`(where screw s's head bears, whether it runs against its clearance hole)` on `unit` (world), the hole on its
    axis; None when none is. A hole drilled the screw's way: its mouth (W3: along a slot, where the screw
    sits in it). Hardware spec §3: a hole drilled from the other face (a screw driven up through a base into a part
    above, the hole drilled down from the base's top) bears the head on its far end, the part's thickness along the
    hole past its mouth (`hole_checks.through_depth_at`); None when that hole is blind, short of the far end (the
    screw cannot pass the material left: `_side` says so)."""
    got = _side(unit, s, profile)
    return None if isinstance(got, str) else got


def head_at(unit, s, profile=None):
    """`(its head's top, its axis outward)` (world) of screw `s` on `unit`, for reach and the build order's steps:
    `head_side`'s bearing point, the head standing out of it (`access.head_top` for a hole drilled the screw's way;
    driven against its hole, the head bears on the plain far end, its top a head's height out); None as `head_side`."""
    from aicad.access import head_top

    got = head_side(unit, s, profile)
    if got is None:
        return None
    point, against = got
    spec = s.through.spec
    top = 0.0 if spec is None or spec.purpose != "clearance" else (
        s.screw.head_h.value if against else head_top(spec, s.screw))
    out = tuple(-c for c in s.axis)
    return tuple(m + top * o for m, o in zip(point, out)), out


def mouth_of(unit, s, profile=None):
    """Where screw `s`'s head bears on `unit` (world): `head_side`'s point, or None."""
    got = head_side(unit, s, profile)
    return None if got is None else got[0]


def _bearing(spec, screw, reversed_: bool) -> float:
    """`hole.checks.bearing_depth`, or for a screw driven against its hole (`head_side`) the plain far end's: its seat
    (a counterbore, a countersink) is on the other face, so a socket head bears on the surface and a flat head stands
    a head's height above it."""
    from aicad.hole.checks import bearing_depth

    if not reversed_:
        return bearing_depth(spec, screw)
    return -screw.head_h.value if getattr(screw, "head", None) in ("flat", "oval", "countersunk") else 0.0


def hole_keys(root, s) -> tuple:
    """The hole instances screw `s` uses, as the hole tables key them: `(part path, Holes path, pattern index,
    number)` for its clearance hole and the hole it is driven into, each the instance whose axis the screw lies on."""
    from aicad.hole.kernel.hole_checks import _group, _world, hole_axes, screw_mouth
    from aicad.kernel.units import _below

    keys = []
    for holes in (s.through, *_group(s.into)):
        unit = _below(root, holes.owner)
        if unit is None:
            continue
        for a in hole_axes(unit, holes):
            _, into, _ = _world(unit, a)
            if abs(_dot(into, s.axis)) > 0.999 and screw_mouth(unit, a, holes, s.point) is not None:
                keys.append((holes.owner.path, holes.path, a.index, a.number))
    return tuple(keys)


WOOD = "ASME B18.6.1"  # a wood screw's standard (hardware spec §3)


def standard_of(screw, head) -> str:
    """A screw's standard: a wood screw's ASME B18.6.1; its own (`aicad.fastener`'s); else by its head
    (`STANDARDS`)."""
    if getattr(screw, "kind", None) == "wood_screw":
        return WOOD
    return getattr(screw, "standard", None) or STANDARDS.get(head, head)


def _inch(mm: float) -> str:
    """A wood screw's length in inches as sold: `1-1/4in`."""
    from fractions import Fraction

    v = Fraction(mm / 25.4).limit_denominator(16)
    whole, part = divmod(v, 1)
    return (f"{whole}-{part}in" if whole and part else f"{whole}in" if whole else f"{part}in")


def designation_of(r) -> str:
    """The BOM designation of `r`'s fastener row (a `ScrewRow`): "ISO 4762 M5x16", a wood screw's "ASME B18.6.1 #8
    pan head wood screw x 1-1/4in (31.75mm)", or its gap's words."""
    from aicad.hole.checks import size_name

    size = size_name(r.screw)
    if hasattr(r.screw, "designation_for"):  # hardware spec §5: a thread-forming screw names its own
        own = r.screw.designation_for(r.length)
        return own if r.length is not None else f"{own}, no stock length (GAP)"
    standard = standard_of(r.screw, r.head)
    if standard == WOOD:
        head = f"{r.head} head wood screw"
        return (f"{standard} {size} {head} x {_inch(r.length)} ({r.length:g}mm)" if r.length is not None else
                f"{standard} {size} {head}, no stock length (GAP)")
    return (f"{standard} {size}x{r.length:g}" if r.length is not None else
            f"{standard} {size}, length to suit" if r.source == "clip" else
            f"{standard} {size}, no stock length (GAP)")


def _target(b, s, profile) -> tuple:
    """`(target, least, cap, kind)` for screw `s` driven into a tapped, insert or pilot hole of `b` (rule C, spec
    §1.3): `least` its `min_engagement`; `target` 2·d into a tap in aluminium (`ENGAGE_ALU`), else `least`; `cap` the
    hole's thread length or depth, else for a tap through its part the part's thickness along it (None: no limit)."""
    from aicad.hole.checks import min_engagement
    from aicad.hole.kernel.hole_checks import through_depth_of
    from aicad.cables.clip_rules import ENGAGE_ALU
    from aicad.process import material_of

    into = s.into
    kind = into.spec.purpose
    least = min_engagement(into.spec)[0].value
    target = least
    if kind == "tapped" and str(material_of(b.part, profile).value or "").startswith("aluminium"):
        target = max(least, ENGAGE_ALU.value * s.screw.d.value)
    if kind == "clinch_thread":  # hardware spec §5: a PEM nut's whole thread, a standoff's 1·d to its thread's end
        most = into.spec.engage_most
        return least, least, None if most is None else most.value, kind
    tl = getattr(into.spec, "thread_length", None)
    cap = tl.value if tl is not None else into.depth
    if cap is None and kind == "tapped":
        cap = through_depth_of(b, into, profile)
    return target, least, cap, kind


@dataclass(frozen=True)
class _Derived:
    length: float | None
    grip: float | None
    engaged: float | None
    note: str = ""
    gap: str = ""  # what is missing, where no length is found
    goes_into: tuple = ()
    fill: str = ""  # its fix, where the usual one (a deeper tap, a thinner part) is not it


def _derive(root, s, profile) -> _Derived:
    """Screw `s`'s length by rule C (tapped, insert, pilot), or by its nut (a nut trap: one pitch past the nut's far
    face, short of a blind trap's end; a clearance with a nut beyond: through b, the nut and one pitch), as the study's
    prototype measured them."""
    from aicad.hole.checks import derived_length, fitting_length, nut_geometry, size_name
    from aicad.hole.kernel.hole_checks import through_depth_of
    from aicad.kernel.units import _below

    a, b = _below(root, s.through.owner), _below(root, s.into.owner)
    side = _side(a, s, profile) if a is not None else None
    size = size_name(s.screw)
    if isinstance(side, str):
        return _Derived(None, None, None, gap=f"{size}: {side}",
                        fill="drill the clearance hole through its part (no depth=), or from the face the screw "
                             "comes from")
    if side is None or b is None:
        return _Derived(None, None, None, gap=f"{size}: its clearance hole's axis is not found on its part")
    mouth, against = side
    along = _dot(tuple(p - m for p, m in zip(s.point, mouth)), s.axis)
    bear = _bearing(s.through.spec, s.screw, against)
    into = s.into
    kind = into.spec.purpose if into.spec is not None else "plain"
    nut = ((("nut", f"{NUT} {size} nut", 1),) if kind in ("nut_trap", "clearance") else
           (("insert", f"{into.spec.item.name} heat-set insert", 1),) if kind == "insert" else ())
    if kind in ("tapped", "insert", "pilot", "clinch_thread"):
        target, least, cap, kind = _target(b, s, profile)
        grip = along - bear
        n, short = derived_length(s.screw, grip, target, least, cap)
        if n is None:
            hole = {"tapped": "tap", "insert": "insert", "pilot": "pilot hole",
                    "clinch_thread": f"{into.spec.item.name}'s thread"}[kind]
            where = (f"a {_mm(cap)}mm blind {hole}" if cap is not None and into.depth is not None else
                     f"a {hole} through its {_mm(cap)}mm part" if cap is not None else f"a {hole}")
            shortest = fitting_length(s.screw, grip, least, None)
            tail = "" if shortest is None or cap is None else \
                f": shortest {shortest:g} (bottoms by {_mm(shortest - grip - cap)})"
            return _Derived(None, grip, None, gap=f"no stock length fits {size} into {where} past a {_mm(grip)}mm "
                                                  f"grip{tail}", goes_into=nut)
        note = (f"short: engages {_mm(n - grip)}mm of the {_mm(target)}mm target, the longest within "
                f"{'its part' if cap is None else f'{_mm(cap)}mm'} ({RULE_C})" if short else "")
        return _Derived(n, grip, n - grip, note, goes_into=nut)
    if kind == "nut_trap":
        inset, depth, nut_h, pitch = nut_geometry(into.spec)
        n0 = along + inset
        grip = n0 + nut_h - bear
        room = (along + into.depth - n0 - nut_h) if into.depth is not None else None
        n = fitting_length(s.screw, grip, pitch, room)
        if n is None:
            return _Derived(None, grip, None, gap=f"no stock length reaches a pitch past {size}'s nut in its trap past "
                                                  f"a {_mm(grip)}mm grip", goes_into=nut)
        return _Derived(n, grip, n - grip, goes_into=nut)
    if kind == "clearance":  # a nut beyond b
        t = through_depth_of(b, into, profile)
        nut_h = getattr(s.screw, "nut_h", None)
        pitch = s.screw.pitch.value if getattr(s.screw, "pitch", None) is not None else 0.0
        if t is None or nut_h is None:
            return _Derived(None, None, None, gap=f"{size} with a nut beyond: its part's thickness or its nut is "
                                                  f"unread", goes_into=nut)
        grip = along + t - bear
        n = fitting_length(s.screw, grip, nut_h.value + pitch, None)
        if n is None:
            return _Derived(None, grip, None, gap=f"no stock length takes {size}'s nut past a {_mm(grip)}mm grip",
                            goes_into=nut)
        return _Derived(n, grip, n - grip, goes_into=nut)
    return _Derived(None, None, None, gap=f"{size} into a {kind} hole: no rule gives its length")


def declarations(root) -> tuple[list, list]:
    """`(screw_fits, empties)`: every node's `ScrewFits` and its `Reach` declarations with `empty=` (no check runs:
    `kernel.measure._declare`, under `_CHECKING` as a build declares them), each with its node."""
    from aicad.kernel.measure import _declare

    fits, empties = [], []
    for node in _walk(root):
        if not node.children:
            continue
        token = _CHECKING.set(node.part)  # as the checks run: buy, step_note and build_order refuse outside it
        try:
            found, _ = _declare(node, _quiet)
        finally:
            _CHECKING.reset(token)
        fits.extend((node, d) for d in found if isinstance(d, ScrewFits))
        empties.extend(d for d in found if isinstance(d, Reach) and d.empty)
    from dataclasses import replace

    from aicad.kernel.states import never_screwed

    # a hole a screw_fits names takes its screws, though a reach left it empty at its own step
    empties = [replace(d, empty=never_screwed(d.empty, fits)) for d in empties]
    return fits, [d for d in empties if d.empty]


def declared_for(decls, s):
    """The `screw_fits` that covers screw `s` (its through= is s's clearance hole, its into= holds s's), or None."""
    from aicad.hole.kernel.hole_checks import _group

    for _, d in decls:
        if d.through is s.through and any(h is s.into for h in _group(d.into)):
            return d
    return None


def _screw_of(s):
    """Screw `s`'s catalogue `Bolt` as its head's hole names it (a countersunk `hole.clearance(M5_FLAT, ...)`: the
    flat head, ISO 10642), else the graph's (the hole it is driven into names its thread only)."""
    if hasattr(s.screw, "designation_for"):  # hardware spec §5: a pilot naming a thread-forming screw names the screw
        return s.screw
    item = getattr(getattr(s.through, "spec", None), "item", None)
    if getattr(item, "kind", None) == "bolt" and abs(item.d.value - s.screw.d.value) < 1e-9:
        return item
    return s.screw


def _length_diag(level: str, s, where: str, message: str, source=None):
    """A `fab-screw-length` diagnostic at the part screw `s` is driven into (an allow there or on an assembly above it
    covers it), once per joint, size and message."""
    from aicad.diagnostics import Diagnostic

    owner = s.into.owner
    return Diagnostic(level, "fab-screw-length", owner.path, f"{where}: {message}",
                      source=source or getattr(owner, "_source", None))


def screw_rows(root, profile, diags: list | None = None,
               placed_on: dict | None = None) -> tuple[list[ScrewRow], list[FabGap]]:
    """Every graph screw below `root` (a `Built`) with its length (spec §1.3), one `ScrewRow` per joint and size in
    graph order, and a `FabGap` for each joint whose screws no stock length fits. With `diags` (the fab pack's, Decisions
    4 and 5) each finding is a `fab-screw-length` diagnostic appended there instead: a warning where no stock length
    fits (no `FabGap`: the pack lists it in GAPS through the model's allows), an info where the derived length is short
    or a declared one differs from it. A screw on a placed bolt's axis (`grip.placed_axes`) is that bolt, its own BOM
    row: no `ScrewRow`; with `placed_on` its joint (`"<through>|<into>|<screw>"`) maps there to the bolts' paths."""
    from aicad.diagnostics import INFO, WARNING
    from aicad.kernel.connections import Graph
    from aicad.kernel.states import _empty
    from aicad.kernel.units import view

    fits, empties = declarations(root)
    rows: dict = {}
    gaps: dict = {}
    said: dict = {}  # the pack's diagnostics, once per (code's level, part, message)

    def say(level, s, where, message, source=None):
        d = _length_diag(level, s, where, message, source)
        said.setdefault((d.level, d.path, d.message), d)

    from aicad.kernel.grip import on_placed, placed_axes

    placed = placed_axes(root)  # hardware spec §2: a placed bolt (a Pivot's) is its own BOM row, not a graph screw
    for s in Graph(view(root)).all_screws:
        if any(_empty(s, d) for d in empties):
            continue
        bolt_part = on_placed(s.point, s.axis, placed) if placed else None
        if bolt_part is not None:
            if placed_on is not None:  # the build order's step names the placed bolt's row, not a fastener row
                at = placed_on.setdefault(f"{s.through.owner.path}|{s.into.owner.path}|{_screw_of(s).name}", [])
                if bolt_part not in at:
                    at.append(bolt_part)
            continue
        got = _derive(root, s, profile)
        d = declared_for(fits, s)
        length, source, note = got.length, "derived", got.note
        a, b = s.through.owner.path, s.into.owner.path
        bolt = _screw_of(s)
        where = f"{_short(root, a)}–{_short(root, b)}"
        if d is not None:
            declared = d.length.value
            if got.length is not None and abs(declared - got.length) > 1e-9:
                note = f"declared {declared:g}, derived {got.length:g}"
                say(INFO, s, where, f"screw_fits declares {bolt.name}x{declared:g}, rule C derives "
                                    f"{bolt.name}x{got.length:g} (grip {_mm(got.grip)}mm); fix: screw_fits"
                                    f"({bolt.name}, {got.length:g}*mm, ...) for the derived length, or "
                                    f"allow('fab-screw-length', reason=...) if {declared:g} is meant", d.source)
            elif got.length is None:
                note = f"declared {declared:g}, derived none"
                say(INFO, s, where, f"screw_fits declares {bolt.name}x{declared:g}, and rule C finds no stock length "
                                    f"({got.gap}); fix: check the declared length by hand, or "
                                    f"allow('fab-screw-length', reason=...) if {declared:g} is meant", d.source)
            else:
                note = ""
            length, source = declared, "screw_fits"
        elif got.length is not None and got.note.startswith("short"):
            say(INFO, s, where, f"{bolt.name}x{got.length:g} is {got.note}; fix: a deeper tap or hole for a full "
                                f"engagement, screw_fits({bolt.name}, <length>, through=..., into=...) for a length "
                                f"you choose, or allow('fab-screw-length', reason=...) if it holds")
        key = (a, b, bolt.name, length, bolt.head)
        row = rows.get(key)
        keys = hole_keys(root, s)
        if row is None:
            rows[key] = ScrewRow(bolt, length, bolt.head, a, b, 1, got.grip, None if length is None or
                                 got.grip is None else length - got.grip, source, note, got.goes_into, holes=keys)
        else:
            rows[key] = ScrewRow(row.screw, row.length, row.head, a, b, row.count + 1, row.grip, row.engaged,
                                 row.source, row.note, row.goes_into, holes=(*row.holes, *keys))
        if length is None:
            fill = got.fill or (f"a deeper tap, a thinner clamped part, or screw_fits({bolt.name}, <length>, "
                                f"through=..., into=...) for a length you choose")
            if diags is None:
                gaps.setdefault((where, got.gap), FabGap(where, got.gap, fill))
            else:
                say(WARNING, s, where, f"{got.gap}; fix: {fill}, or allow('fab-screw-length', reason=...) if it is "
                                       f"right")
    if diags is not None:
        diags.extend(said.values())
    return list(rows.values()), list(gaps.values())


def _clips(root):
    """`(clip, its assembly's Built)` for every clip in the tree, in tree order."""

    for node in _walk(root):
        for child in node.children.values():
            if has(child.part, "clip"):
                yield child.part, node


def _graph_name(kind: str, item: str, plan) -> str:
    """A clip's nut or insert under the name `_derive` gives the same item in the graph, so one item is one BOM row
    (`M3 nut` is `ISO 4032 M3 nut`, `M3_HEATSET` is `M3_HEATSET heat-set insert`); a T-nut keeps its catalogue name."""
    from aicad import catalog
    from aicad.hole.checks import size_name

    if kind == "nut":
        return f"{NUT} {size_name(getattr(catalog, plan.screw))} nut"
    if kind == "insert":
        return f"{item} heat-set insert"
    return item


def clip_screws(root) -> list[ScrewRow]:
    """Each screwed clip's screw (`clip_rules.bought` on its mount's plan, `kernel.clips.plan_of_mount`), beside its
    `MountHole`, with the nut, insert or T-nut it goes into: "length to suit" (length None) where the clip's base is
    unpublished (`ClipSpec(base=)` fills it by rule C)."""
    from aicad import catalog
    from aicad.cables.kernel.clip_bodies import mount_hole, plan_of_mount
    from aicad.cables.clip_rules import bought
    out = []
    for clip, node in _clips(root):
        plan = plan_of_mount(node, clip)
        if plan.refused:
            continue
        items = bought(clip.spec, plan)
        others = tuple((kind, _graph_name(kind, item, plan), n) for kind, item, n, _ in items if kind != "screw")
        hole = mount_hole(node, clip)
        for kind, item, n, why in items:
            if kind != "screw":
                continue
            name, _, rest = item.partition("x")
            bolt = getattr(catalog, plan.screw)
            length = float(rest) if rest and rest.replace(".", "", 1).isdigit() else None
            base = clip.spec.base.value if clip.spec.base is not None else None
            out.append(ScrewRow(bolt, length, bolt.head, clip.path, clip.host.path, n, base,
                                None if length is None or base is None else length - base,
                                "derived" if length is not None and base is not None else "clip", why, others, hole))
    return out


def supplied_rows(root) -> list:
    """`(path, Supplied)` for what each bought part below `root` comes with (`_BoughtIn.supplied()`), in tree order."""
    out = []
    for node in _walk(root):
        spec = optional(node.part, "spec")
        supplied = getattr(spec, "supplied", None)
        if node.children or not callable(supplied):
            continue
        out.extend((node.part.path, s) for s in supplied())
    return out


def _size_key(size: str) -> tuple:
    try:
        return (0, float(size.lstrip("M").replace("_", ".")))
    except ValueError:
        return (1, size)


def fasteners(rows, clips, supplied) -> list[Fastener]:
    """The BOM's fastener rows (spec §1.1): `rows` (`screw_rows`) and `clips` (`clip_screws`) merged by (standard,
    size, length, head), each with its joints and source; the nuts, inserts and T-nuts they go into; the `supplied`
    rows (`supplied_rows`) as "comes with" rows apart; and a zero washers row (none in the model). Sorted by kind,
    standard, size, length and head."""
    from aicad.hole.checks import size_name

    paths = [p for r in [*rows, *clips] for p in (r.path_a, r.path_b)] + [p for p, _ in supplied]
    roots = {p.split(".")[0] for p in paths}
    root_path = roots.pop() if len(roots) == 1 else ""

    def short(path):  # a joint is named from the root: "x.left–x.bed"
        return path[len(root_path) + 1:] if root_path and path.startswith(root_path + ".") else path

    merged: dict = {}
    sources: dict = {}
    joints: dict = {}
    for r in [*rows, *clips]:
        size = size_name(r.screw)
        standard = standard_of(r.screw, r.head)
        suit = r.length is None and r.source == "clip"  # a clip's "length to suit" is not a graph screw's gap
        key = ("screw", standard, size, r.length, r.head, suit)
        if key not in merged:
            merged[key] = Fastener(designation_of(r), standard, size, r.length, r.head, 0,
                                   note="GAP: " + r.note if r.length is None and r.note else "")
        merged[key].qty += r.count
        j = joints.setdefault(key, {})
        name = f"{short(r.path_a)}–{short(r.path_b)}"
        j[name] = j.get(name, 0) + r.count
        sources.setdefault(key, []).append(r)
        for kind, item, n in r.goes_into:
            k = (kind, "", item, None, None)
            if k not in merged:
                merged[k] = Fastener(item, NUT if kind == "nut" else "", size, None, None, 0)
            merged[k].qty += n * r.count
            jj = joints.setdefault(k, {})
            jj[name] = jj.get(name, 0) + n * r.count
            sources.setdefault(k, [])
    for key, f in merged.items():
        f.joints = [f"{n} x {c}" for n, c in joints.get(key, {}).items()]
        f.source = _source_of(sources.get(key, []), key[0])
        notes = sorted({r.note for r in sources.get(key, []) if r.note and r.source != "clip"})
        if notes and not f.note:
            f.note = "; ".join(notes)
    order = {"screw": 0, "nut": 1, "insert": 2, "t-nut": 3}
    out = [f for _, f in sorted(merged.items(), key=lambda kv: (
        order.get(kv[0][0], 9), kv[1].standard, _size_key(kv[1].size), kv[1].length is None, kv[1].length or 0.0,
        kv[1].head or "", kv[1].designation))]
    for path, s in supplied:
        out.append(Fastener(s.designation, s.designation.split(" M")[0] if s.designation.startswith("ISO") else "",
                            "", None, None, s.qty, [short(path)], f"comes with {short(path)}", s.why, path))
    out.append(Fastener(WASHERS, "", "", None, None, 0, [], "model", "none in the model"))
    return out


def _source_of(rows, kind: str) -> str:
    """A fastener row's source (spec §1.1): `screw_fits`, `derived: grip G + engagement E (rule C)` (a range where its
    joints' differ), a clip's mount; a nut's or an insert's: the screws it takes."""
    if kind != "screw":
        return "the holes that take it"
    parts = []
    declared = [r for r in rows if r.source == "screw_fits"]
    derived = [r for r in rows if r.source == "derived" and r.grip is not None and r.engaged is not None]
    clipped = [r for r in rows if r.source == "clip"]
    if declared:
        parts.append("screw_fits")
    if derived:
        def span(values):
            lo, hi = min(values), max(values)
            return _mm(lo) if hi - lo < 1e-6 else f"{_mm(lo)} to {_mm(hi)}"
        parts.append(f"derived: grip {span([r.grip for r in derived])} + engagement "
                     f"{span([r.engaged for r in derived])} ({RULE_C})")
    if any(r.length is None for r in clipped):
        parts.append("the clip's mount (length to suit: its base is unpublished)")
    if any(r.length is not None for r in clipped):  # the base unpublished, taken at the clip's height: a stock length
        parts.append("the clip's mount (its base taken at the clip's full height: the shortest stock length past it)")
    return "; ".join(parts) or "derived"
