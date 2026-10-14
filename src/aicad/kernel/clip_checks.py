"""`cables_ok`'s clip rules measured (W2 spec §7): each catalogue clip's `fits` (the bundle through it against its
window), `tie` (the tie within its G and holding the bundle), `mount` (the clip on its host by family: a push mount's
web and hole, a screw's engagement, an adhesive footprint on a planar face, an edge in its window, a T-slot clip's
series, a printed tie slot's legs), `adhesive` (an adhesive mount's temperature, surface, load and hang: warnings) and
`hold` (the steady load against the tie: info). Geometry with maker thresholds; strength as advice. Each line names
its source and the fix.

All lengths mm."""
import math

from aicad.checks import FAIL, PASS, Input
from aicad.core.part import port_origin
from aicad.core.units import Quantity
from aicad.kernel.evaluate import Built
from aicad.kernel.units import _below, rel
from aicad.parts import clip_rules as clr
from aicad.parts.clip_data import AICAD_TIE_SLOT, CLIPS, TIES


def _mm(x: float) -> str:
    return f"{round(x, 2) + 0.0:g}mm"


def _holder(node: Built, clip) -> Built:
    """The clip's assembly as evaluated in `node`'s tree (the seat and the mount are read in it)."""
    return node if clip.owner is node.part else _below(node, clip.owner)


def _window(clip) -> tuple | None:
    """`(min or None, max, where)`: the bundle a clip holds: its row's window, else its tie's (a tie-based row), else
    None (unpublished)."""
    s = clip.spec
    if s.bundle is not None:
        lo, hi = s.bundle
        return (None if lo is None else lo.value), hi.value, f"{s.name}'s ({hi.source.title})"
    t = clip.tie
    if t is not None and t.bundle is not None:
        lo, hi = t.bundle
        return (None if lo is None else lo.value), hi.value, f"its tie {t.name}'s ({hi.source.title})"
    return None


def _case(holder, clip, **more):
    """What `clip` meets where it sits (`kernel.clips.case_of`), an edge clip's edge thickness with it."""
    from aicad.kernel.clips import case_of, seat_of

    if clip.spec.family == "edge" and "edge" not in more:
        more["edge"] = _face_extent(seat_of(holder, clip))[0]
    return case_of(holder, clip, **more)


def _next_fit(holder, clip, D: float) -> str:
    """The row to use for a `D` bundle (W2 spec §7: the next row that fits), chosen by `clip_rules.rows_for` for this
    clip's case with that bundle (its mount on this host passing, never this row): one of the same family first, then
    the smallest whose own window holds it, then a tie base with the tie that closes round it."""
    rows = clr.rows_for(_case(holder, clip, bundle=D), not_=(clip.spec.name,), prefer=clip.spec.family)
    if not rows:
        return clr.NONE_FITS
    row = rows[0]
    if row.bundle is not None:
        return f"{row.name} ({_mm(row.bundle[1].value)})"
    tie = clr.default_tie(row)
    return f"{row.name} with {tie.name} ({_mm(tie.bundle[1].value)})" if tie is not None and tie.bundle is not None \
        else row.name


def _fits(node, holder, decl):
    clip, cables = decl.clip, decl.cables
    if not cables:
        return PASS, f"no cable passes {clip.name} (info): list it in a cable's via=[...]", None, ()
    D = _bundle(clip)
    names = " + ".join(f"{c.spec.od.value:g}" for c in cables)
    what = (f"the {len(cables)} cables' {_mm(D)} bundle ({names}mm, {clr.GLENAIR.title})" if len(cables) > 1 else
            f"{cables[0].name}'s {_mm(D)}")
    window = _window(clip)
    inputs = (Input("bundle", Quantity(D, "length"), "derived", clr.GLENAIR.title if len(cables) > 1 else "its od"),)
    if window is None:
        return PASS, (f"{what} in {clip.spec.name}: not checked, its bundle window is unpublished (give bundle= on a "
                      f"ClipSpec of your own, or a TieSpec with bundle=)"), None, inputs
    lo, hi, where = window
    verdict = clr.fit_verdict(D, lo, hi, clip.spec.opening.value if clip.spec.family == "p_clip" else None)
    if verdict in ("over", "under"):
        side = f"overflows {where} {_mm(hi)}" if verdict == "over" else f"is under {where} {_mm(lo)} minimum"
        return FAIL, f"{what} {side}: {_next_fit(holder, clip, D)}", None, inputs
    message = f"{what} within {where} {'' if lo is None else _mm(lo) + ' to '}{_mm(hi)}"
    if verdict == "near":
        bigger = _next_fit(holder, clip, D * 1.06)
        return PASS, (message + f", over {100 * clr.FIT_NEAR.value:g}% of it ({clr.AICAD_NEAR.title}: Glenair advises "
                                f"the next size when a bundle almost exceeds the limit): {bigger}, "
                                f"or allow('clip-fit', reason=...)"), "clip-fit", inputs
    if verdict == "loose":
        return PASS, (message + f", under {100 * clr.SNUG.value:g}% of its {_mm(clip.spec.opening.value)} opening "
                                f"({clr.AICAD_SNUG.title}): wrap tape to make it snug ({clr.FAA_CLAMP.title}), a "
                                f"smaller P-clip, or allow('clip-fit', reason=...)"), "clip-fit", inputs
    return PASS, message, None, inputs


def _bundle(clip) -> float:
    from aicad.parts.clips import clip_bundle

    return clip_bundle(clip)


def _tie(node, holder, decl):
    clip, t = decl.clip, decl.clip.tie
    if t is None:
        own = clip.spec.loop is not None
        return PASS, (f"{clip.spec.name} comes with its own {_mm(clip.spec.tie_max.value)} tie, its bundle window its "
                      f"own" if own else f"{clip.spec.name} holds its cable in its opening: no tie"), None, ()
    g = clip.spec.tie_max
    width = (f"{t.name} {_mm(t.width.value)} within {clip.spec.name}'s G {_mm(g.value)} ({g.source.title})"
             if g is not None else f"{t.name}: {clip.spec.name}'s G is unpublished ({clip.spec.name}'s TDS): not "
                                   f"checked")
    if not decl.cables:
        return PASS, width, None, ()
    D = _bundle(clip)
    if t.bundle is None:
        return PASS, width + f"; its bundle range is unpublished ({t.width.source.title}): {_mm(D)} not checked", \
            None, ()
    lo, hi = (None if t.bundle[0] is None else t.bundle[0].value), t.bundle[1].value
    if D > hi + 1e-9 or (lo is not None and D < lo - 1e-9):
        ties = clr.ties_holding(D, None if g is None else g.value, not_=(t.name,))
        fix = f'tie="{ties[0].name}"' if ties else f"a clip that holds it ({_next_fit(holder, clip, D)})"
        return FAIL, (f"{width}; a {_mm(D)} bundle is beyond {t.name}'s {_mm(lo or 0)} to {_mm(hi)} "
                      f"({t.bundle[1].source.title}): {fix}"), None, ()
    return PASS, f"{width}; the {_mm(D)} bundle within its {_mm(lo or 0)} to {_mm(hi)}", None, ()


def _mount(node, holder, decl):
    from aicad.kernel.clips import plan_of_mount, seat_of
    from aicad.process import material_of, print_direction_of, process_of
    from aicad.profile import active_profile

    clip, s = decl.clip, decl.clip.spec
    seat = seat_of(holder, clip)
    plan = plan_of_mount(holder, clip)
    host = rel(node, clip.host)
    profile = active_profile()
    process = process_of(clip.host, profile).value
    up = print_direction_of(clip.host, profile).value
    n_up = sum(a * b for a, b in zip(seat.n, up)) / (math.sqrt(sum(c * c for c in up)) or 1.0)
    # the cut list's to-buy block reads this record (W2 spec §9): the clip, its tie, its mount's screws (each with its
    # length), nuts, T-nuts and inserts, each input named "buy <kind>: <item>" (the kind its unit: never a name's guess)
    inputs = [Input("clip", clip.path, "declared", s.name), Input("row", s.name, *_row_source(s)),
              Input("tie", "" if clip.tie is None else clip.tie.name, "declared" if clip.tie is None else "datasheet",
                    "" if clip.tie is None else clip.tie.width.source.title),
              Input("mount", plan.words, "derived", f"{s.family} on {process} ({clr.AICAD_MIDDLE.title})")]
    inputs += [Input(f"buy {kind}: {item}", n, "derived", why) for kind, item, n, why in clr.bought(s, plan)]
    warn, lines = None, [f"{s.name} on {host}'s face: {plan.words}"]
    if s.family == "push":
        lo, hi = s.panel
        h0, h1 = s.hole
        margins = (f"its {_mm(h0.value)} to {_mm(h1.value)} hole window ({h1.source.title})" if h0 is not None and
                   h0.value != h1.value else f"its {_mm(h1.value)} nominal hole ({h1.source.title})")
        floor = f"unpublished lower limit ({h1.source.title})" if lo is None else _mm(lo.value)
        lines.append(f"the web {_mm(plan.web)} within its {floor} to {_mm(hi.value)} panel; {margins}")
        if process in ("fdm", "sls") and abs(n_up) < clr.UPRIGHT.value:
            warn = "clip-printed"
            lines.append("its hole runs across the print (a teardrop or a squashed ellipse, where barbs seat worse: "
                         "the research): turn the part so the face prints up or down, or allow('clip-printed', "
                         "reason=...)")
    elif plan.screw is not None:
        from aicad import catalog

        d = getattr(catalog, plan.screw).d.value
        if plan.engagement is not None:
            need = clr.ENGAGE_MIN.value * d
            if plan.engagement < need - 1e-9:
                return FAIL, (f"{s.name}'s {plan.screw} engages {_mm(plan.engagement)} of {host}, under 1·d "
                              f"({_mm(need)}, {clr.SCREW_FITS.title}): " + _or_adhesive(holder, clip, "a thicker wall "
                                                                                          "there")), None, tuple(inputs)
            alu = material_of(clip.host, profile, strict=False).value or ""
            insert = plan.extra.get("insert")
            if insert is None and alu.startswith("aluminium") and plan.engagement < clr.ENGAGE_ALU.value * d - 1e-9:
                warn = "short-engagement"
                lines.append(f"its {plan.screw} engages {_mm(plan.engagement)}, under 2·d ({_mm(2 * d)}) in "
                             f"aluminium ({clr.NORD_LOCK.title}): a thicker wall, or allow('short-engagement', "
                             f"reason=...)")
            if insert is not None and plan.extra["insert_depth"] > seat.wall + 1e-9:
                return FAIL, (f"{s.name}'s {insert.name} needs {_mm(plan.extra['insert_depth'])} of {host}, a "
                              f"{_mm(seat.wall)} wall there: " + _or_adhesive(holder, clip, "a boss")), None, \
                    tuple(inputs)
    if s.family in ("adhesive_base", "adhesive_clip") and clip.fix in ("adhesive", "both"):
        bad = _footprint_off(seat, s.footprint)
        if bad:
            area = s.footprint[0].value * s.footprint[1].value
            smaller = clr.offer(_case(holder, clip), ("a smaller base that fits the face", {
                "families": (s.family,), "fix": clip.fix, "where": lambda c: c.footprint[0].value
                * c.footprint[1].value < area - 1e-9 and _footprint_off(seat, c.footprint) is None}),
                before=("move it onto the face",), not_=(s.name,))
            return FAIL, (f"{s.name}'s {_mm(s.footprint[0].value)} x {_mm(s.footprint[1].value)} footprint runs off "
                          f"{host}'s face ({bad}): the tape 'will not flow to fill gaps' ({clr.THREE_M.title}): "
                          f"{smaller}"), None, tuple(inputs)
        lines.append("its footprint on the planar face")
        if process in ("fdm", "sls") and n_up > -clr.ON_BED.value:
            warn = warn or "clip-face"
            lines.append(f"its face is not printed on the bed (an adhesive wants a flat, smooth face: "
                         f"{clr.THREE_M.title}): turn the part so it prints face down, or allow('clip-face', "
                         f"reason=...)")
    if s.family == "edge":
        thick, along = _face_extent(seat)
        lo, hi = s.edge
        if not (lo.value - 1e-9 <= thick <= hi.value + 1e-9):
            rows = clr.rows_for(_case(holder, clip, edge=thick), families=("edge",), not_=(s.name,))
            other = (f"another edge clip ({rows[0].name}: {_mm(rows[0].edge[0].value)} to "
                     f"{_mm(rows[0].edge[1].value)})" if rows else
                     f"no catalogue edge clip takes {clr.article(_mm(thick))} {_mm(thick)} edge, so a "
                     f"ClipSpec(family=\"edge\", ...) of your own")
            return FAIL, (f"{host}'s edge is {_mm(thick)}, outside {s.name}'s {_mm(lo.value)} to {_mm(hi.value)} "
                          f"({hi.source.title}): {other}"), None, tuple(inputs)
        if seat.wall < s.edge_height.value - 1e-9 or along < s.width.value - 1e-9:
            other = clr.offer(_case(holder, clip), ("an adhesive clip on its face", {"families": ("adhesive_clip",)}),
                              before=("a longer edge",))
            return FAIL, (f"{host}'s edge stands {_mm(seat.wall)} and runs {_mm(along)} straight, under {s.name}'s "
                          f"{_mm(s.edge_height.value)} height or its {_mm(s.width.value)} width "
                          f"({s.edge_height.source.title}): {other}"), None, tuple(inputs)
        lines.append(f"the edge {_mm(thick)} within {_mm(lo.value)} to {_mm(hi.value)}")
    if s.family == "t_slot":
        from aicad.parts.frame import Extrusion

        got = clip.host.spec.slot.value if isinstance(clip.host, Extrusion) else None
        if got is None or abs(got - s.slot.value) > 1e-9:
            other = clr.offer(_case(holder, clip), (
                "a T-slot clip for its slot", {"families": ("t_slot",), "where": lambda c: c.seat == s.seat}),
                ("an adhesive base", {"families": ("adhesive_base",)}), not_=(s.name,))
            return FAIL, (f"{s.name} fits a {_mm(s.slot.value)} slot ({s.slot.source.title}); {host}'s is "
                          f"{_mm(got) if got else 'none'}: {other}"), None, tuple(inputs)
    if plan.warn is not None:
        warn = warn or plan.warn[0]
        lines.append(plan.warn[1] + f", or allow('{plan.warn[0]}', reason=...)")
    if plan.leg is not None and plan.leg[1] is not None:
        layers = "across layers" if abs(n_up) > clr.UPRIGHT.value else "in plane"
        lines.append(f"its bridge's legs {plan.leg[0]:.3g}mm² each of the {plan.leg[1]:.3g}mm² 4 x its tie's loop "
                     f"needs ({clr.PRUSAMENT_PETG.title}, {layers})")
    return PASS, "; ".join(lines), warn, tuple(inputs)


def _row_source(spec) -> tuple:
    """`(provenance, source)` of a clip's row: a catalogue row's maker, aicad's own printed tie slot derived (Nelco's
    margin and `[fits] hole`), or your own's text, labelled given."""
    if CLIPS.get(spec.name) is not spec:
        return "typical", spec.source or "your own clip (no source given)"
    if spec.family == "tie_slot":
        return "derived", AICAD_TIE_SLOT.title
    value = spec.hole[1] if spec.hole else spec.footprint[0] if spec.footprint else spec.width
    return "datasheet", value.source.title


def _face_extent(seat) -> tuple:
    """`(across, along)`: the seat's face's extent along v and u through the seat's origin (an edge's thickness and its
    straight length)."""
    from OCP.BRepBndLib import BRepBndLib
    from OCP.Bnd import Bnd_Box

    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(seat.face, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    size = (hi.X() - lo.X(), hi.Y() - lo.Y(), hi.Z() - lo.Z())
    return (sum(abs(a) * b for a, b in zip(seat.v, size)), sum(abs(a) * b for a, b in zip(seat.u, size)))


def _or_adhesive(holder, clip, first: str) -> str:
    """`first`, or the adhesive fix that works for this row: its own `fix="adhesive"` where it has an adhesive, else an
    adhesive base that passes its case (a screw base has none: `Clip` refuses fix="adhesive" on it)."""
    if clip.spec.adhesive is not None:
        return f'{first}, or fix="adhesive"'
    return clr.offer(_case(holder, clip), ("an adhesive base", {"families": ("adhesive_base",)}), before=(first,),
                     not_=(clip.spec.name,))


def _footprint_off(seat, footprint) -> str | None:
    """Where a `footprint` (along, across) at the seat leaves its planar face (in the host's own axes), or None:
    inside."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_OUT
    from OCP.gp import gp_Pnt

    a, b = footprint[0].value / 2, footprint[1].value / 2
    for su, sv in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        p = tuple(o + su * a * u + sv * b * v for o, u, v in zip(seat.origin, seat.u, seat.v))
        if BRepClass_FaceClassifier(seat.face, gp_Pnt(*p), 1e-6).State() == TopAbs_OUT:
            return "a corner at (" + ", ".join(f"{round(c, 1) + 0.0:g}" for c in p) + ")"
    return None


def clip_load(node, decl) -> float:
    """g: the steady load on a clip: each cable's g/m over its width and half of each free span either side of it
    (W2 spec §7); a cable with no published weight none."""
    from aicad.kernel.cable_checks import facts

    port = decl.clip.ports["cable"]
    grams = 0.0
    for cable in decl.cables:
        if cable.spec.g_per_m is None:
            continue
        f = facts(node, cable, decl.motions)
        run = decl.clip.width + sum(fr.length / 2 for fr in f.solved.free
                                    for st in (fr.stop_a, fr.stop_b) if st[0] == "port" and st[1] is port)
        grams += cable.spec.g_per_m.value * run / 1000
    return grams


def _adhesive(node, holder, decl):
    from aicad.process import material_of
    from aicad.profile import active_profile

    clip, s = decl.clip, decl.clip.spec
    if s.adhesive is None or clip.fix not in ("adhesive", "both"):
        return PASS, f"{s.name} is not stuck on ({clip.fix or s.family}): no adhesive to check", None, ()
    profile = active_profile()
    lines, warns = [], []
    temp, why = _host_temp(node, holder, clip, profile)
    lo, hi = s.adhesive_temp if s.adhesive_temp is not None else (None, None)
    if lo is None:
        lines.append(f"its adhesive's window is unpublished: {temp:g}°C not checked")
    elif not lo.value <= temp <= hi.value:
        other = clr.offer(_case(holder, clip, temp=temp), (
            f"{clr.article(s.family)} {s.family.replace('_', ' ')} whose adhesive takes {temp:g}°C",
            {"families": (s.family,), "fix": "adhesive"}), *(() if s.fixing is not None else (
                ("a screw base", {"families": ("screw_base",)}),)),
            before=('fix="screw"',) if s.fixing is not None else (), not_=(s.name,))
        warns.append(f"{rel(node, clip.host)} at {temp:g}°C ({why}) is outside its adhesive's {lo.value:g} to "
                     f"{hi.value:g}°C ({lo.source.title}): {other}")
    else:
        lines.append(f"{temp:g}°C ({why}) within its adhesive's {lo.value:g} to {hi.value:g}°C ({lo.source.title})")
    material = material_of(clip.host, profile, strict=False).value
    surface = clr.surface_class(material)
    if surface == "untested":
        warns.append(f"no source tests its adhesive on {material} ({clr.THREE_M_PET.title}): a screwed base, or test it")
    else:
        lines.append(f"on {material}: {'fine' if surface == 'fine' else 'inferred (' + clr.THREE_M_PET.title + ')'}")
    grams = clip_load(node, decl)
    area = s.footprint[0].value * s.footprint[1].value
    cap = clr.adhesive_capacity(area)
    if grams > cap + 1e-9:
        larger = clr.offer(_case(holder, clip, load=grams), (
            "a larger base", {"families": (s.family,), "fix": "adhesive"}), not_=(s.name,))
        warns.append(f"its steady {grams:.3g}g is over the {cap:.3g}g its {area:g}mm² holds by 3M's rule "
                     f"({clr.AREA_PER_KG.value:g}cm² per kg, {clr.THREE_M.title}: a proxy): {larger}, or "
                     f"fix=\"both\"")
    else:
        lines.append(f"its steady {grams:.3g}g within the {cap:.3g}g its {area:g}mm² holds ({clr.THREE_M.title}, a "
                     f"proxy)")
    hang = _hangs(node, decl)
    if hang:
        warns.append(f"{hang} hangs from it: adhesive tapes 'are not acceptable as a clamping means' "
                     f"({clr.FAA_HANG.title}): fix=\"both\", or a screwed base")
    lines.append(f"full strength after 72h, load after 24h ({clr.THREE_M_CURE.title})")
    if warns:
        return PASS, "; ".join(warns) + " (or allow('clip-adhesive', reason=...)); " + "; ".join(lines), \
            "clip-adhesive", ()
    return PASS, "; ".join(lines), None, ()


def _host_temp(node, holder, clip, profile) -> tuple:
    """`(°C, why)`: the host's service temperature (E1's: declared, 50°C touching a stepper, else 25°C room)."""
    from aicad.kernel.connections import Graph
    from aicad.parts.motors import Nema
    from aicad.process import service_temp_of
    from aicad.structure import data as d

    got = service_temp_of(clip.host, profile)
    if got.origin != "project":
        return got.value, "its service_temp"
    g = Graph(holder)
    if clip.host.name in g.kids and any(isinstance(g.kids[nb].part, Nema) for nb in g.neighbours(clip.host.name)):
        return d.STEPPER_TEMP, "it touches a stepper (E1: 40-60°C, assumed 50)"
    return got.value, "room (E1's 25°C)"


def _hangs(node, decl) -> str | None:
    """A vertical free span (steeper than 45° to the checking assembly's down) whose top is this clip: its words."""
    from aicad.kernel.cable_checks import _span_text, facts

    port = decl.clip.ports["cable"]
    down = decl.down
    for cable in decl.cables:
        for fr in facts(node, cable, decl.motions).solved.free:
            for here, there, way in ((fr.stop_a, fr.way_b, fr.way_a), (fr.stop_b, fr.way_a, fr.way_b)):
                if here[0] != "port" or here[1] is not port:
                    continue
                chord = [b - a for a, b in zip(way.point, there.point)]
                length = math.sqrt(sum(c * c for c in chord)) or 1.0
                fall = sum(c * g for c, g in zip(chord, down)) / length
                if fall > math.sin(math.radians(45)):
                    return f"{cable.name}'s {_span_text(fr)}, falling {math.degrees(math.asin(min(fall, 1))):.0f}deg,"
    return None


def _hold(node, holder, decl):
    clip, t = decl.clip, decl.clip.tie
    if not decl.cables:
        return PASS, "no cable passes it: no load", None, ()
    grams = clip_load(node, decl)
    newtons = grams / 1000 * clr.GRAVITY
    loop = t.loop if t is not None and t.loop is not None else clip.spec.loop
    held = (f"{loop.value:g}N loop strength of {t.name if t is not None else clip.spec.name} ({loop.source.title})"
            if loop is not None else "a loop strength unpublished")
    return PASS, (f"{newtons:.2g}N steady on it ({grams:.3g}g: each cable's g/m over half of each span either side) "
                  f"against the {held}; the anchor's grip on {rel(node, clip.host)}: not published, assumed no "
                  f"stronger than the tie (strength is advice: makers rate the tie, not the anchor)"), None, \
        (Input("load", Quantity(newtons, "force"), "derived", "g/m x half of each span either side"),)


CLIP_RULES = {"fits": _fits, "tie": _tie, "mount": _mount, "adhesive": _adhesive, "hold": _hold}


def measure_clip_rule(node: Built, decl):
    """`decl` (a `ClipRule`) on its clip, in the clip's assembly as evaluated under `node`."""
    from aicad.kernel.measure import _result

    holder = _holder(node, decl.clip)
    status, message, warns, inputs = CLIP_RULES[decl.rule](node, holder, decl)
    return _result(node, decl, status, message, warns=warns, inputs=inputs)
