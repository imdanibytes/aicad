"""The sheet-metal lints, on each `sheet` part's body (spec 2026-10-27 §4): read off its flat pattern
(`aicad.kernel.unfold`, made once per part and profile, `flat_of`) and its `Flange` and `Louvres` features, against
the typical rules of `aicad.sheet_rules`.

- `sheet-unfold` (warning): the part does not unfold (`not-a-sheet`'s reason), or its flat overlaps itself (two
  flanges laid onto one another: it cannot be cut from one sheet).
- `sheet-size` (warning): the flat is larger than `[sheet] sheet_size` either way round, or a bend is longer than
  `[sheet] brake_length`.
- `sheet-bend-radius` (warning): a bend's inside radius under the material's least (`sheet_rules.MIN_RADIUS`).
- `sheet-flange-length` (warning): a flange (bent up to 90deg) shorter, from the outside of the sheet it bends from,
  than `FLANGE_MIN` thicknesses: the brake's die cannot hold it.
- `sheet-hole-bend` (warning): a hole or cut nearer a bend's zone than `HOLE_BEND`·t + r: it stretches as the sheet
  bends.
- `sheet-hole-edge` (warning): a hole nearer the blank's edge than `HOLE_EDGE`·t, or narrower than `HOLE_MIN`·t.
- `sheet-bend-relief` (warning): a flange inset from an end of its edge (`ends=`) with no `relief=` there.
- `sheet-louvre` (warning): a louvre taller than `LOUVRE_HEIGHT`·t, nearer the blank's edge than `LOUVRE_EDGE`·t, or
  nearer a bend's zone than `LOUVRE_BEND`·t + r.
- `sheet-clinch` (warning, hardware spec §5): a PEM clinch nut's or standoff's hole (`hole.clinch`) in a sheet thinner
  than the fastener's least, its centreline nearer the blank's edge or a bend's zone than the fastener's least edge
  distance, or in a sheet too hard for it (stainless): `aicad.parts.clinch_data.sheet_findings`.
- `sheet-blank` (info): the blank: its size and area, the parts a stock sheet holds, its bends, its forms, a
  perforation's open area, the bend order found, and its mass against the part's.

Round two (spec 2026-10-28):

- `sheet-corner` (warning): a `Corner`'s gap under 0.1mm or over the thickness (`sheet_rules.CORNER`).
- `sheet-hem` (warning): a `Hem`'s leg under `HEM_LEG`·t, or an open hem's gap under `HEM_GAP`·t.
- `sheet-form` (warning): an emboss over `EMBOSS_HEIGHT`·t high, or nearer the blank's edge than `EMBOSS_EDGE`·t or a
  bend than `EMBOSS_BEND`·t + r; an extruded hole whose pre-pierced hole is under `FLANGING_MIN` of its collar's mean
  diameter (its rim splits).
- `sheet-bend-order` (warning): no order makes every bend with `[sheet] tooling`'s punches (`aicad.kernel.bend_order`),
  naming the bend no state makes and what it meets.
- `sheet-brake-force` (warning): a bend whose air-bending force is over `[sheet] brake_force`.

Each finding points at the feature behind it (the `Flange`, the `Holes` or cut, the `Louvres`) and flags it, so
`allow(code, on=self.<feature>, reason=...)` scopes it."""
import math

from aicad import sheet_rules as rules
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.refs.tags import Tag

CODES = ("sheet-unfold", "sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
         "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre", "sheet-blank", "sheet-clinch", "sheet-corner",
         "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force")


def flat_of(node, profile):
    """`node`'s flat pattern (`unfold.unfold`), or the `NotASheet` it raised: made once per node and profile."""
    from aicad.kernel.unfold import NotASheet, unfold

    memo = node.__dict__.get("_sheet_flat")
    if memo is not None and memo[0] is profile:
        return memo[1]
    try:
        flat = unfold(node, profile)
    except NotASheet as err:
        flat = err
    node.__dict__["_sheet_flat"] = (profile, flat)
    return flat


def plan_of(node, profile):
    """`node`'s bend order (`bend_order.plan`), or None when it does not unfold: made once per node and profile."""
    memo = node.__dict__.get("_sheet_plan")
    if memo is not None and memo[0] is profile:
        return memo[1]
    from aicad.kernel.bend_order import plan
    from aicad.kernel.unfold import NotASheet
    from aicad.process import material_of

    flat = flat_of(node, profile)
    got = None if isinstance(flat, NotASheet) else plan(flat, profile.sheet_tooling,
                                                        material_of(node.part, profile).value)
    node.__dict__["_sheet_plan"] = (profile, got)
    return got


def findings(node, profile) -> list[Diagnostic]:
    """Every sheet-metal finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_sheet_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_sheet_findings"] = (profile, found)
    return found


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run


def _mm(x: float) -> str:
    return f"{x:.3g}mm" if x < 100 else f"{x:.0f}mm"


def _made(node, profile) -> list[Diagnostic]:
    from aicad.core.sheet import Corner, ExtrudedHoles, Flange, Hem, Jog
    from aicad.kernel.unfold import NotASheet
    from aicad.process import material_of

    part = node.part
    out: list[Diagnostic] = []

    def diag(level, code, message, feature=None, role=None, location=None, **kw):
        flags = frozenset({Tag(feature, role)}) if feature is not None and role is not None else frozenset()
        out.append(Diagnostic(level, code, part.path, message, source=getattr(feature, "_source", None) or part._source,
                              location=location, flags=flags, **kw))

    flanges = [f for f in part.features if isinstance(f, Flange)]

    for f in flanges:
        for i, key in enumerate(("-u", "+u")):
            if f.ends[i] > 1e-9 and f.relief is None:
                diag(WARNING, "sheet-bend-relief",
                     f"{f} is inset {_mm(f.ends[i])} from its edge's {key} end with no bend relief: the sheet beside "
                     f"the bend tears or bulges there; give it relief= (at least the thickness wide, cut r + t deep; "
                     f"{rules.BEND_RELIEF.title})", f, "side")
    corners = [f for f in part.features if isinstance(f, Corner)]
    flat = flat_of(node, profile)
    t_part = flat.thickness if not isinstance(flat, NotASheet) else None
    for c in corners:
        lo, hi = rules.CORNER_GAP
        top = hi * t_part if t_part is not None else None
        if c.gap < lo - 1e-9 or (top is not None and c.gap > top + 1e-9):
            diag(WARNING, "sheet-corner", f"{c} leaves a {_mm(c.gap)} gap between its legs: "
                                          f"{'under ' + _mm(lo) + ', the second leg binds on the first as it is bent' if c.gap < lo else 'over the thickness, ' + _mm(top) + ': the corner is open'} "
                                          f"({rules.CORNER.title})", c, "faces")
    if isinstance(flat, NotASheet):
        diag(WARNING, "sheet-unfold", f"the part does not unfold into a flat pattern: {flat.message}",
             location=flat.face_at if flat.face_at is None else tuple(float(c) for c in flat.face_at))
        return out
    t = flat.thickness
    if flat.overlap:
        diag(WARNING, "sheet-unfold", f"the flat pattern overlaps itself by {flat.overlap:.3g}mm² (near "
                                      f"({flat.overlap_at[0]:.1f}, {flat.overlap_at[1]:.1f}) on the flat): two "
                                      f"flanges lie on one another before they are bent, so it cannot be cut from one "
                                      f"sheet; inset one of them (ends=) or make it a separate part")
    material = material_of(part, profile).value
    least = rules.min_radius(material) * t
    by_flange = {}
    for bend in flat.bends:
        if bend.flange is not None:
            by_flange[id(bend.flange)] = bend
        if bend.radius < least - 1e-6 and not isinstance(bend.flange, Hem):
            diag(WARNING, "sheet-bend-radius",
                 f"a bend of inside radius {_mm(bend.radius)} in {_mm(t)} {material or 'sheet'}: under its least, "
                 f"{rules.min_radius(material):g}t = {_mm(least)} ({rules.BEND_RADIUS.title}); it cracks on the "
                 f"outside", bend.flange, "bend", bend.where)
    from aicad.kernel.sheet import leg_of, radius_of

    for f in flanges:
        if isinstance(f, Hem):
            if f.length < rules.HEM_LEG * t - 1e-6:
                diag(WARNING, "sheet-hem", f"{f}'s leg is {_mm(f.length)}: under {rules.HEM_LEG:g}t = "
                                           f"{_mm(rules.HEM_LEG * t)}, too short to fold flat ({rules.HEM.title})",
                     f, "outer", by_flange.get(id(f)).where if id(f) in by_flange else None)
            if not f.closed and f.gap < rules.HEM_GAP * t - 1e-6:
                diag(WARNING, "sheet-hem", f"{f}'s open gap is {_mm(f.gap)}: under {rules.HEM_GAP:g}t = "
                                           f"{_mm(rules.HEM_GAP * t)} ({rules.HEM.title}); close it (gap=0) or open "
                                           f"it to the thickness", f, "outer")
            continue
        if isinstance(f, Jog) and f.offset < rules.FLANGE_MIN * t - 1e-6:
            diag(WARNING, "sheet-flange-length", f"{f} steps {_mm(f.offset)}: under {rules.FLANGE_MIN:g}t = "
                                                 f"{_mm(rules.FLANGE_MIN * t)}, two hits on the brake cannot make it; "
                                                 f"it takes an offset (jog) tool ({rules.FLANGE_LENGTH.title})",
                 f, "rise", measured=f.offset, expected=rules.FLANGE_MIN * t)
        if f.angle > 90 + 1e-9:
            continue  # a closed bend: its own rules, not the brake's least flange
        r = radius_of(f, t)
        leg = leg_of(f, t, r)
        a = math.radians(f.angle)
        height = t + r * (1 - math.cos(a)) + leg * math.sin(a)
        need = rules.FLANGE_MIN * t
        if height < need - 1e-6:
            bend = by_flange.get(id(f))
            diag(WARNING, "sheet-flange-length",
                 f"{f} stands {_mm(height)} from the outside of the sheet it bends from: under {rules.FLANGE_MIN:g}t "
                 f"= {_mm(need)}, the shortest a press brake's die holds ({rules.FLANGE_LENGTH.title})", f, "outer",
                 None if bend is None else bend.where, measured=height, expected=need)
    zones = [(_zone(b), b) for b in flat.bends]
    outline = flat.polygon.exterior if hasattr(flat.polygon, "exterior") else None
    for ring, features, where in flat.holes:
        feature = features[-1] if features else None
        what = ", ".join(map(str, features)) or "a hole"
        width = _width(ring)
        pierced = any(isinstance(x, ExtrudedHoles) for x in features)  # its size is sheet-form's
        if width < rules.HOLE_MIN * t - 1e-6 and not pierced:
            diag(WARNING, "sheet-hole-edge", f"{what} is {_mm(width)} across: under the thickness ({_mm(t)}), the "
                                             f"least a punch makes ({rules.HOLE_TO_EDGE.title})",
                 feature, _role(feature), where)
        if outline is not None:
            gap = ring.distance(outline)
            need = rules.HOLE_EDGE * t
            if gap < need - 1e-6:
                diag(WARNING, "sheet-hole-edge", f"{what} is {_mm(gap)} from the blank's edge: under "
                                                 f"{rules.HOLE_EDGE:g}t = {_mm(need)} ({rules.HOLE_TO_EDGE.title})",
                     feature, _role(feature), where)
        clinched = next((f.spec.item for f in features if getattr(getattr(f, "spec", None), "purpose", None) ==
                         "clinch"), None)
        if clinched is not None:  # hardware spec §5: the PEM fastener's own sheet, edge and bend rules
            from aicad.parts.clinch_data import sheet_findings

            centre = ring.centroid
            # an edge is the blank's outline or any other cutout's (a vent, a window): the clinch bulges either
            edges = ([outline] if outline is not None else []) + [r for r, _, _ in flat.holes if r is not ring]
            edge = min((centre.distance(e) for e in edges), default=None)
            bend_gap = min((centre.distance(zone) for zone, _ in zones), default=None)
            for found in sheet_findings(clinched, t, edge, bend_gap, material):
                diag(WARNING, "sheet-clinch", f"{what}: {found.message}", feature, _role(feature), where,
                     **({} if found.measured is None else {"measured": found.measured, "expected": found.least}))
        for zone, bend in zones:
            gap = ring.distance(zone)
            need = rules.HOLE_BEND * t + bend.radius
            if gap < need - 1e-6:
                where_bend = f"{bend.flange}'s bend" if bend.flange is not None else "a bend"
                diag(WARNING, "sheet-hole-bend", f"{what} is {_mm(gap)} from {where_bend}: under "
                                                 f"{rules.HOLE_BEND:g}t + r = {_mm(need)}, it stretches as the sheet "
                                                 f"bends ({rules.HOLE_TO_BEND.title})", feature, _role(feature), where)
    from shapely.geometry import Polygon

    _forms(flat, zones, outline, t, diag)
    for form in flat.forms:
        f = form.feature
        if form.kind != "louvre":
            continue
        if form.height > rules.LOUVRE_HEIGHT * t + 1e-6:
            diag(WARNING, "sheet-louvre", f"{f} rises {_mm(form.height)}: over {rules.LOUVRE_HEIGHT:g}t = "
                                          f"{_mm(rules.LOUVRE_HEIGHT * t)}, the sheet tears as the tool draws it "
                                          f"({rules.LOUVRE.title})", f, "hood", form.where)
        poly = Polygon(form.outline[:-1])
        if outline is not None:
            gap = poly.distance(outline)
            need = rules.LOUVRE_EDGE * t
            if gap < need - 1e-6:
                diag(WARNING, "sheet-louvre", f"a louvre of {f} is {_mm(gap)} from the blank's edge: under "
                                              f"{rules.LOUVRE_EDGE:g}t = {_mm(need)} ({rules.LOUVRE.title})",
                     f, "hood", form.where)
        for zone, bend in zones:
            gap = poly.distance(zone)
            need = rules.LOUVRE_BEND * t + bend.radius
            if gap < need - 1e-6:
                diag(WARNING, "sheet-louvre", f"a louvre of {f} is {_mm(gap)} from a bend: under "
                                              f"{rules.LOUVRE_BEND:g}t + r = {_mm(need)} ({rules.LOUVRE.title})",
                     f, "hood", form.where)
    # the blank, the stock sheet and the brake
    w, h = flat.size
    sw, sh = (float(q.value) for q in profile.sheet_size)
    fits = (w <= sw and h <= sh) or (w <= sh and h <= sw)
    if not fits:
        diag(WARNING, "sheet-size", f"the flat pattern is {_mm(w)} x {_mm(h)}: larger than the stock sheet, "
                                    f"{_mm(sw)} x {_mm(sh)} ([sheet] sheet_size; {rules.STOCK.title})")
    brake = float(profile.sheet_brake.value)
    for bend in flat.bends:
        if bend.length > brake + 1e-6:
            diag(WARNING, "sheet-size", f"a bend {_mm(bend.length)} long: longer than the press brake "
                                        f"({_mm(brake)}, [sheet] brake_length)", bend.flange, "bend", bend.where)
    per = max(_per_sheet(w, h, sw, sh), _per_sheet(h, w, sw, sh))
    from aicad.kernel.faces import volume

    resolved = material_of(part, profile).density
    density = None if resolved is None else float(resolved.value)
    mass = ""
    if density:
        blank = flat.area * t * density / 1000
        made = volume(node.local_body.shape) * density / 1000
        mass = f"; the blank {blank:.0f}g (the part as modelled {made:.0f}g)"
    ups = sum(1 for b in flat.bends if b.up)
    bends = (f"{len(flat.bends)} bend{'s' if len(flat.bends) != 1 else ''} ({ups} up, {len(flat.bends) - ups} down)"
             if flat.bends else "no bends")
    order = _order(node, profile, diag)
    kinds = {}
    for form in flat.forms:
        kinds[form.kind] = kinds.get(form.kind, 0) + 1
    names = {"louvre": "louvres", "emboss": "embosses", "collar": "extruded holes"}
    formed = ", ".join(f"{n} {names[k]}" for k, n in kinds.items())
    diag(INFO, "sheet-blank", f"flat pattern {_mm(w)} x {_mm(h)} in {_mm(t)} {material or 'sheet'}, "
                              f"{flat.area / 100:.0f}cm² cut; {per} to a {_mm(sw)} x {_mm(sh)} sheet; {bends}"
                              f"{', ' + formed + ' formed' if formed else ''}{_open_area(part)}{order}{mass}")
    return out


def _forms(flat, zones, outline, t: float, diag) -> None:
    """`sheet-form`: each emboss's height and places, each extruded hole's flanging ratio."""
    from shapely.geometry import Polygon

    from aicad.kernel.sheet import collar_sizes

    seen = set()
    for form in flat.forms:
        f = form.feature
        if form.kind == "collar":
            if id(f) in seen:
                continue
            seen.add(id(f))
            big_d, _, d0 = collar_sizes(f, t)
            if d0 < rules.FLANGING_MIN * big_d - 1e-6:
                diag(WARNING, "sheet-form", f"{f}'s collars ({_mm(f.d)} inside, {_mm(f.height)} high) draw from a "
                                            f"{_mm(max(d0, 0.0))} pre-pierced hole, {max(d0, 0.0) / big_d:.2f} of their "
                                            f"{_mm(big_d)} mean diameter: under {rules.FLANGING_MIN:g}, the rim splits "
                                            f"({rules.FLANGING.title}); lower them or widen the hole", f, "collar",
                     form.where)
            continue
        if form.kind != "emboss":
            continue
        if abs(form.height) > rules.EMBOSS_HEIGHT * t + 1e-6:
            diag(WARNING, "sheet-form", f"{f} stands {_mm(abs(form.height))}: over {rules.EMBOSS_HEIGHT:g}t = "
                                        f"{_mm(rules.EMBOSS_HEIGHT * t)}, the sheet tears as the die draws it "
                                        f"({rules.EMBOSS.title})", f, "top", form.where)
        poly = Polygon(form.outline[:-1])
        if outline is not None:
            gap = poly.distance(outline)
            need = rules.EMBOSS_EDGE * t
            if gap < need - 1e-6:
                diag(WARNING, "sheet-form", f"an emboss of {f} is {_mm(gap)} from the blank's edge: under "
                                            f"{rules.EMBOSS_EDGE:g}t = {_mm(need)} ({rules.EMBOSS.title})", f, "wall",
                     form.where)
        for zone, bend in zones:
            gap = poly.distance(zone)
            need = rules.EMBOSS_BEND * t + bend.radius
            if gap < need - 1e-6:
                diag(WARNING, "sheet-form", f"an emboss of {f} is {_mm(gap)} from a bend: under "
                                            f"{rules.EMBOSS_BEND:g}t + r = {_mm(need)} ({rules.EMBOSS.title})", f,
                     "wall", form.where)


def _order(node, profile, diag) -> str:
    """`sheet-bend-order` and `sheet-brake-force`, and the bend order's words for `sheet-blank`."""
    got = plan_of(node, profile)
    if got is None or not got.readable:
        return "" if got is None else f"; {got.reason}"
    if got.steps is None:
        bend = got.blocked
        diag(WARNING, "sheet-bend-order", f"{got.reason} ({rules.PUNCHES_SRC.title}); bend it another way, shorten "
                                          f"or move the leg in the way, add a punch to [sheet] tooling, or make it "
                                          f"two parts", None if bend is None else bend.flange,
             None if bend is None else "bend", None if bend is None else bend.where)
        return ""
    brake = float(profile.sheet_brake_force.value)
    for step in got.steps:
        if step.force > brake + 1e-6:
            b = step.bend
            diag(WARNING, "sheet-brake-force", f"a bend {_mm(b.length)} long needs {step.force / 1000:.0f}kN to air "
                                               f"bend ({rules.BEND_FORCE.title}): over the brake's "
                                               f"{brake / 1000:.0f}kN ([sheet] brake_force)", b.flange, "bend", b.where)
    if not got.steps:
        return ""
    needs = sorted({s.punch for s in got.steps})
    top = max(s.force for s in got.steps)
    return (f"; bent in {len(got.steps)} hits ({', '.join(needs)}; the bend table's order), at most "
            f"{top / 1000:.1f}kN")


def _open_area(part) -> str:
    """A perforation's share of `sheet-blank`: its holes and the open share of its field."""
    import math

    from aicad.core.sheet import Perforation

    out = []
    for f in part.features:
        if isinstance(f, Perforation):
            n = len(f.centres())
            share = n * math.pi * f.d ** 2 / 4 / (f.size[0] * f.size[1])
            out.append(f"{f}: {n} holes, {share:.0%} open")
    return "; " + "; ".join(out) if out else ""


def _zone(bend):
    """A bend's zone on the flat, as a shapely polygon (its two tangent lines' rectangle)."""
    from shapely.geometry import LineString, Polygon

    (a0, a1), (b0, b1) = bend.zone
    poly = Polygon([a0, a1, b1, b0])
    return poly if poly.area > 1e-9 else LineString([a0, a1])


def _width(ring) -> float:
    """A hole's width: the short side of its least rotated rectangle (a circle's diameter, a slot's width)."""
    box = ring.minimum_rotated_rectangle
    xs = list(box.exterior.coords)
    sides = [math.dist(xs[i], xs[i + 1]) for i in range(len(xs) - 1)]
    return min(sides) if sides else 0.0


def _role(feature) -> str | None:
    """The role a hole's or cut's feature flags by (`allow(..., on=)` matches the feature by any of its tags)."""
    if feature is None:
        return None
    roles = getattr(type(feature), "ROLES", ())
    for role in ("wall", "side", "slot", "cut_by"):
        if role in roles:
            return role
    return roles[0] if roles else None


def _per_sheet(w: float, h: float, sw: float, sh: float) -> int:
    """How many `w` x `h` blanks a `sw` x `sh` sheet holds in a plain grid (no nesting, no kerf)."""
    if w <= 0 or h <= 0:
        return 0
    return int(sw // w) * int(sh // h)


def blank(node, frame, text: str, material: str, profile) -> str:
    """A sheet part's BOM blank (`aicad.process.Process.blank`): its flat, `W x H mm flat from T mm sheet, n bends`,
    else `text` (a part that does not unfold)."""
    from aicad.kernel.unfold import NotASheet

    if profile is None:
        return text
    corners = [f for f in part.features if isinstance(f, Corner)]
    flat = flat_of(node, profile)
    t_part = flat.thickness if not isinstance(flat, NotASheet) else None
    for c in corners:
        lo, hi = rules.CORNER_GAP
        top = hi * t_part if t_part is not None else None
        if c.gap < lo - 1e-9 or (top is not None and c.gap > top + 1e-9):
            diag(WARNING, "sheet-corner", f"{c} leaves a {_mm(c.gap)} gap between its legs: "
                                          f"{'under ' + _mm(lo) + ', the second leg binds on the first as it is bent' if c.gap < lo else 'over the thickness, ' + _mm(top) + ': the corner is open'} "
                                          f"({rules.CORNER.title})", c, "faces")
    if isinstance(flat, NotASheet):
        return text
    w, h = (round(v, 1) + 0.0 for v in flat.size)
    return f"{w:g} x {h:g} mm flat from {flat.thickness:g}mm sheet, {len(flat.bends)} bends (sheet.md)"
