"""`cables_ok`'s clip rules measured (W2 spec §7): each catalogue clip's `fits` (the bundle through it against its
window), `tie` (the tie within its G and holding the bundle), `mount` (the clip on its host by family: a push mount's
web and hole, a screw's engagement, an adhesive footprint on a planar face, an edge in its window, a T-slot clip's
series, a printed tie slot's legs), `adhesive` (an adhesive mount's temperature, surface, load and hang: warnings),
`hold` (the steady load against the tie: info), and `clear` (its body clear of every part but its host, every other
clip and every cable it doesn't hold: W2 fix E2). Geometry with maker thresholds; strength as advice. Each line names
its source and the fix.

All lengths mm."""
import math

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.core.units import Quantity
from aicad.kernel.evaluate import Built
from aicad.kernel.units import node_below, rel
from aicad.kits.wiring import clip_rules as clr
from aicad.kits.wiring.clip_catalogue import AICAD_TIE_SLOT, CLIPS
from aicad.kits.wiring.kernel.sheath_measured import split_text
from aicad.kits.wiring.clips import clip_bundle
from aicad.core.wording import and_list as _and

from aicad.hole.checks import ENGAGE_ALU, NORD_LOCK
from aicad.profile import gravity_here

def _mm(x: float) -> str:
    return f"{round(x, 2) + 0.0:g}mm"


def _holder(node: Built, clip) -> Built:
    """The clip's assembly as evaluated in `node`'s tree (the seat and the mount are read in it)."""
    return node if clip.owner is node.part else node_below(node, clip.owner)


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
    """What `clip` meets where it sits (`kernel.clips.case_of`: its host, the face's extent and where a footprint
    leaves it), `more` added."""
    from aicad.kits.wiring.kernel.clip_bodies import case_of

    return case_of(holder, clip, **more)


def _offer_case(node, holder, decl, **more):
    """`_case` with what an offer must also pass: the host's service temperature and material, the steady
    load, and whether a vertical span hangs from it, so a row offered for one failure clears the rest of its rules
    there (an adhesive base offered for a short screw never warns clip-adhesive on a 70°C host)."""
    from aicad.process import material_of
    from aicad.profile import active_profile

    clip = decl.clip
    temp, _ = _host_temp(holder, clip, active_profile())
    material = material_of(clip.host, active_profile(), strict=False).value
    return _case(holder, clip, temp=temp, load=clip_load(node, decl), hangs=_hangs(node, decl) is not None,
                 material=material if material is not None else "unknown", **more)


def _next_fit(case, clip) -> str:
    """The row to use for the bundle in `case` (W2 spec §7: the next row that fits), chosen by `clip_rules.rows_for`
    for this clip's case (its mount on this host passing, no rule of its own failing there, never this row): one its
    rules warn nothing for preferred (`clip_rules.warnings_of`, as a span's proposal prefers one: the final review's
    Minor 4), then one of the same family, then the smallest whose own window holds it, then a tie base with the tie
    that closes round it; a row that warns is offered only where every row that passes warns."""
    rows = clr.rows_for(case, not_=(clip.spec.name,), prefer=clip.spec.family, holding=True)
    if not rows:
        return clr.NONE_FITS
    row = min(rows, key=lambda r: bool(clr.warnings_of(r, None, case)))  # the first that warns nothing, else the first
    if row.bundle is not None:
        return f"{row.name} ({_mm(row.bundle[1].value)})"
    tie = clr.default_tie(row)
    return f"{row.name} with {tie.name} ({_mm(tie.bundle[1].value)})" if tie is not None and tie.bundle is not None \
        else row.name


def _fits(node, holder, decl):
    clip, cables = decl.clip, decl.cables
    if not cables:
        return PASS, f"no cable passes {clip.name} (info): list it in a cable's via=[...]", None, ()
    D = clip_bundle(clip)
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
        opening = clip.spec.opening.value if clip.spec.family == "p_clip" else None
        split = split_text(node, decl, lambda d: clr.fit_verdict(d, lo, hi, opening) not in ("over", "under")) \
            if verdict == "over" else ""  # sheaths spec §4: a bundle grown past its clip, split in two
        return FAIL, f"{what} {side}: {_next_fit(_offer_case(node, holder, decl), clip)}{split}", None, inputs
    message = f"{what} within {where} {'' if lo is None else _mm(lo) + ' to '}{_mm(hi)}"
    if verdict == "near":
        bigger = _next_fit(_offer_case(node, holder, decl), clip)
        return PASS, (message + f", over {100 * clr.FIT_NEAR.value:g}% of it ({clr.AICAD_NEAR.title}: Glenair advises "
                                f"the next size when a bundle almost exceeds the limit): {bigger}, "
                                f"or allow('clip-fit', reason=...)"), "clip-fit", inputs
    if verdict == "loose":
        return PASS, (message + f", under {100 * clr.SNUG.value:g}% of its {_mm(clip.spec.opening.value)} opening "
                                f"({clr.AICAD_SNUG.title}): wrap tape to make it snug ({clr.FAA_CLAMP.title}), a "
                                f"smaller P-clip, or allow('clip-fit', reason=...)"), "clip-fit", inputs
    return PASS, message, None, inputs


def _tie(node, holder, decl):
    clip, t = decl.clip, decl.clip.tie
    if t is None:
        own = clip.spec.loop is not None
        return PASS, (f"{clip.spec.name} comes with its own {_mm(clip.spec.tie_max.value)} tie, its bundle window its "
                      f"own" if own else f"{clip.spec.name} holds its cable in its opening: no tie"), None, ()
    g = clip.spec.tie_max
    # its width within G is `Clip`'s to refuse at its line (`parts.clips._tie`): a tie wider never gets here
    width = (f"{t.name} {_mm(t.width.value)} within {clip.spec.name}'s G {_mm(g.value)} ({g.source.title})"
             if g is not None else f"{t.name}: {clip.spec.name}'s G is unpublished ({clip.spec.name}'s TDS): not "
                                   f"checked")
    if not decl.cables:
        return PASS, width, None, ()
    D = clip_bundle(clip)
    if t.bundle is None:
        return PASS, width + f"; its bundle range is unpublished ({t.width.source.title}): {_mm(D)} not checked", \
            None, ()
    lo, hi = (None if t.bundle[0] is None else t.bundle[0].value), t.bundle[1].value
    if D > hi + 1e-9 or (lo is not None and D < lo - 1e-9):
        case = _offer_case(node, holder, decl)
        # only a tie the row still mounts with there (a printed tie slot's slots are its tie's size: a
        # wider tie's can run off the face), by the mount rule's own verdict
        ties = [x for x in clr.ties_holding(D, None if g is None else g.value, not_=(t.name,))
                if clr.mount_fault(clip.spec, clip.fix, clr.mount_plan(
                    clip.spec, clip.fix, x, case.process, case.wall, slot=case.slot, allowance=case.allowance,
                    across_layers=case.across_layers, bundle=case.bundle, suggest=False, case=case), case) is None]
        fix = f'tie="{ties[0].name}"' if ties else f"a clip that holds it ({_next_fit(case, clip)})"
        split = split_text(node, decl, lambda d: (lo is None or d >= lo - 1e-9) and d <= hi + 1e-9) \
            if D > hi + 1e-9 else ""  # sheaths spec §4
        return FAIL, (f"{width}; a {_mm(D)} bundle is beyond {t.name}'s {_mm(lo or 0)} to {_mm(hi)} "
                      f"({t.bundle[1].source.title}): {fix}{split}"), None, ()
    return PASS, f"{width}; the {_mm(D)} bundle within its {_mm(lo or 0)} to {_mm(hi)}", None, ()


def _warned(lines: list, warns: list) -> tuple:
    """`(code, text)`: a check's lines with its warnings' (`(code, line)`, in order) among them, warning with the
    first one's code. A check warns with one code (`CheckResult.warns`); a second cause's line is marked
    "(also <code>)" so it is never dropped unsaid (T6 m2: one allow() then covers both, and the line says so)."""
    first = warns[0][0] if warns else None
    for code, line in warns:
        lines.append(line if code == first else f"{line} (also {code}: allow('{first}', ...) covers it with this "
                                                f"check)")
    return first, "; ".join(lines)


def _mount(node, holder, decl):
    from aicad.kits.wiring.kernel.clip_bodies import plan_of_mount, seat_of
    from aicad.process import is_printed, material_of, print_direction_of, process_of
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
    case = _case(holder, clip)
    fault = clr.mount_fault(s, clip.fix, plan, case)  # the verdict the rows it offers are read by too
    if fault is not None:
        return FAIL, _mount_failure(node, holder, decl, plan, fault, host, seat), None, tuple(inputs)
    warns, lines = [], [f"{s.name} on {host}'s face: {plan.words}"]
    if s.family == "push":
        lo, hi = s.panel
        h0, h1 = s.hole
        margins = (f"its {_mm(h0.value)} to {_mm(h1.value)} hole window ({h1.source.title})" if h0 is not None and
                   h0.value != h1.value else f"its {_mm(h1.value)} nominal hole ({h1.source.title})")
        if "blind" in plan.extra:  # a fir tree in a blind hole grips its wall: no web (T6 m4)
            lines.append(f"blind, no web (it grips the hole's wall: {clr.HT_BLIND.title}); {margins}")
        else:
            floor = f"unpublished lower limit ({h1.source.title})" if lo is None else _mm(lo.value)
            lines.append(f"the web {_mm(plan.web)} within its {floor} to {_mm(hi.value)} panel; {margins}")
        if is_printed(process) and abs(n_up) < clr.UPRIGHT.value:
            warns.append(("clip-printed", "its hole runs across the print (a teardrop or a squashed ellipse, where "
                                          "barbs seat worse: the research): turn the part so the face prints up or "
                                          "down, or allow('clip-printed', reason=...)"))
    elif plan.screw is not None and plan.engagement is not None:
        from aicad import catalog

        d = getattr(catalog, plan.screw).d.value
        alu = material_of(clip.host, profile, strict=False).value or ""
        if "insert" not in plan.extra and alu.startswith("aluminium") and \
                plan.engagement < ENGAGE_ALU.value * d - 1e-9:
            warns.append(("short-engagement", f"its {plan.screw} engages {_mm(plan.engagement)}, under 2·d "
                                              f"({_mm(2 * d)}) in aluminium ({NORD_LOCK.title}): a thicker wall, "
                                              f"or allow('short-engagement', reason=...)"))
    if s.family in clr.STUCK and clip.fix in ("adhesive", "both"):
        lines.append("its footprint on the planar face")
        if is_printed(process) and n_up > -clr.ON_BED.value:
            warns.append(("clip-face", f"its face is not printed on the bed (an adhesive wants a flat, smooth face: "
                                       f"{clr.THREE_M.title}): turn the part so it prints face down, or "
                                       f"allow('clip-face', reason=...)"))
    if s.family == "edge":
        lines.append(f"the edge {_mm(case.edge)} within {_mm(s.edge[0].value)} to {_mm(s.edge[1].value)}")
    if plan.warn is not None:
        warns.append((plan.warn[0], plan.warn[1] + f", or allow('{plan.warn[0]}', reason=...)"))
    if plan.leg is not None and plan.leg[1] is not None:
        layers = "across layers" if abs(n_up) > clr.UPRIGHT.value else "in plane"
        lines.append(f"its bridge's legs {plan.leg[0]:.3g}mm² each of the {plan.leg[1]:.3g}mm² 4 x its tie's loop "
                     f"needs ({clr.PRUSAMENT_PETG.title}, {layers})")
    code, text = _warned(lines, warns)
    return PASS, text, code, tuple(inputs)


def _mount_failure(node, holder, decl, plan, fault, host: str, seat) -> str:
    """The mount rule's failure for `fault` (`clip_rules.mount_fault`'s `(cause, facts)`), naming its fix: rows that
    pass this clip's case, read by the same verdict (`_offer_case`: the host's temperature, load and face with it)."""
    clip, s = decl.clip, decl.clip.spec
    cause, f = fault
    case = _offer_case(node, holder, decl)
    if cause == "slot":
        got = f["got"]
        other = clr.offer(case, ("a T-slot clip for its slot", {"families": ("t_slot",), "where": lambda c: c.seat ==
                                                                 s.seat}),
                          ("an adhesive base", {"families": ("adhesive_base",)}),
                          ("a screwed base", {"families": ("screw_base", "adhesive_base"), "fix": "screw"}),
                          not_=(s.name,))
        return (f"{s.name} fits a {_mm(s.slot.value)} slot ({s.slot.source.title}); {host}'s is "
                f"{_mm(got) if got else 'none'}: {other}")
    if cause == "refused":  # the build refused its cut already where it has one; this says it with this case's rows
        return clr.mount_plan(s, clip.fix, clip.tie, case.process, case.wall, slot=case.slot,
                              allowance=case.allowance, across_layers=case.across_layers, bundle=case.bundle,
                              case=case).refused
    if cause == "feature":
        other = clr.offer(case, ("a clip whose mount fits the face", {"prefer": s.family}),
                          before=("move it onto the face",), not_=(s.name,))
        return (f"{s.name}'s mount ({plan.words}) runs off {host}'s face ({f['where']}): its cut would break "
                f"through the host's side: {other}")
    if cause == "engagement":
        return (f"{s.name}'s {plan.screw} engages {_mm(f['got'])} of {host}, under 1·d ({_mm(f['need'])}, "
                f"{clr.SCREW_FITS.title}): " + _or_adhesive(case, clip, "a thicker wall there"))
    if cause == "insert":
        return (f"{s.name}'s {f['insert'].name} needs {_mm(f['need'])} of {host}, a {_mm(seat.wall)} wall there: "
                + _or_adhesive(case, clip, "a boss"))
    if cause == "footprint":
        area = s.footprint[0].value * s.footprint[1].value
        smaller = clr.offer(case, ("a smaller base that fits the face", {
            "families": (s.family,), "fix": clip.fix,
            "where": lambda c: c.footprint[0].value * c.footprint[1].value < area - 1e-9}),
            before=("move it onto the face",), not_=(s.name,))
        return (f"{s.name}'s {_mm(s.footprint[0].value)} x {_mm(s.footprint[1].value)} footprint runs off {host}'s "
                f"face ({f['where']}): the tape 'will not flow to fill gaps' ({clr.THREE_M.title}): {smaller}")
    if cause == "edge":
        thick = f["got"]
        lo, hi = s.edge
        rows = clr.rows_for(case, families=("edge",), not_=(s.name,))
        other = (f"another edge clip ({rows[0].name}: {_mm(rows[0].edge[0].value)} to {_mm(rows[0].edge[1].value)})"
                 if rows else f"no catalogue edge clip takes {clr.article(_mm(thick))} {_mm(thick)} edge, so a "
                              f"ClipSpec(family=\"edge\", ...) of your own")
        return (f"{host}'s edge is {_mm(thick)}, outside {s.name}'s {_mm(lo.value)} to {_mm(hi.value)} "
                f"({hi.source.title}): {other}")
    # "edge-short"
    other = clr.offer(case, ("an adhesive clip on its face", {"families": ("adhesive_clip",)}),
                      before=("a longer edge",))
    return (f"{host}'s edge stands {_mm(seat.wall)} and runs {_mm(case.edge_along)} straight, under {s.name}'s "
            f"{_mm(s.edge_height.value)} height or its {_mm(s.width.value)} width ({s.edge_height.source.title}): "
            f"{other}")


def _row_source(spec) -> tuple:
    """`(provenance, source)` of a clip's row: a catalogue row's maker, aicad's own printed tie slot derived (Nelco's
    margin and `[fits] hole`), or your own's text, labelled given."""
    if CLIPS.get(spec.name) is not spec:
        return "typical", spec.source or "your own clip (no source given)"
    if spec.family == "tie_slot":
        return "derived", AICAD_TIE_SLOT.title
    value = spec.hole[1] if spec.hole else spec.footprint[0] if spec.footprint else spec.width
    return "datasheet", value.source.title


def _or_adhesive(case, clip, first: str) -> str:
    """`first`, or the adhesive fix that passes this case: its own `fix="adhesive"` where it has an adhesive that
    passes there, else an adhesive base that does (a screw base has none: `Clip` refuses fix="adhesive" on it)."""
    if clip.spec.adhesive is not None and clr.passes(clip.spec, case, "adhesive", bundle="same"):
        return f'{first}, or fix="adhesive"'
    return clr.offer(case, ("an adhesive base", {"families": ("adhesive_base",)}), before=(first,),
                     not_=(clip.spec.name,))


def clip_load(node, decl) -> float:
    """g: the steady load on a clip: each cable's g/m over its width and half of each free span either side of it
    (W2 spec §7); a cable with no published weight none."""
    from aicad.kits.wiring.kernel.measured import facts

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
    from aicad.profile import active_profile

    clip, s = decl.clip, decl.clip.spec
    if s.adhesive is None or clip.fix not in ("adhesive", "both"):
        return PASS, f"{s.name} is not stuck on ({clip.fix or s.family}): no adhesive to check", None, ()
    _, why = _host_temp(holder, clip, active_profile())
    case = _offer_case(node, holder, decl)
    faults = dict(clr.adhesive_faults(s, clip.fix, case))  # the verdict the rows it offers are read by
    both = clip.fix != "both" and clr.passes(s, case, "both", bundle="same")
    screwed = clr.offer(case, ("a screw base", {"families": ("screw_base",)}), none="")
    lines, warns = [], []
    temp = case.temp
    if s.adhesive_temp is None:
        lines.append(f"its adhesive's window is unpublished: {temp:g}°C not checked")
    else:
        lo, hi = s.adhesive_temp
        if "temp" in faults:
            screw = clr.passes(s, case, "screw", bundle="same")
            other = clr.offer(case, (
                f"{clr.article(s.family)} {s.family.replace('_', ' ')} whose adhesive takes {temp:g}°C",
                {"families": (s.family,), "fix": "adhesive"}), *(() if screw else (
                    ("a screw base", {"families": ("screw_base",)}),)),
                before=('fix="screw"',) if screw else (), not_=(s.name,))
            warns.append(f"{rel(node, clip.host)} at {temp:g}°C ({why}) is outside its adhesive's {lo.value:g} to "
                         f"{hi.value:g}°C ({lo.source.title}): {other}")
        else:
            lines.append(f"{temp:g}°C ({why}) within its adhesive's {lo.value:g} to {hi.value:g}°C "
                         f"({lo.source.title})")
    if "surface" in faults:
        warns.append(f"no source tests its adhesive on {case.material} ({clr.THREE_M_PET.title}): "
                     + (f"{screwed}, or test it" if screwed else "test it (no catalogue screw base mounts there)"))
    else:
        surface = clr.surface_class(case.material)
        said = "fine" if surface == "fine" else f"inferred ({clr.THREE_M_PET.title})"
        lines.append(f"on {case.material}: {said}")
    grams = case.load
    area = s.footprint[0].value * s.footprint[1].value
    cap = clr.adhesive_capacity(area)
    held = (f"its steady {grams:.3g}g is over the {cap:.3g}g its {area:g}mm² holds by 3M's rule "
            f"({clr.AREA_PER_KG.value:g}cm² per kg, {clr.THREE_M.title}: a proxy)")
    if "load" in faults:
        larger = clr.offer(case, ("a larger base", {"families": (s.family,), "fix": "adhesive"}),
                           ("a screw base", {"families": ("screw_base",)}), after=('fix="both"',) if both else (),
                           not_=(s.name,))
        warns.append(f"{held}: {larger}")
    elif grams > cap + 1e-9:  # fix="both": its screw carries it
        lines.append(f"{held}: its screw carries it where the mount rule passes (fixed both ways, as "
                     f"{clr.HT_SCREWS_TOO.title} advises)")
    else:
        lines.append(f"its steady {grams:.3g}g within the {cap:.3g}g its {area:g}mm² holds ({clr.THREE_M.title}, a "
                     f"proxy)")
    hang = _hangs(node, decl)
    if "hang" in faults:
        fixes = ", or ".join([*(['fix="both"'] if both else []), *([screwed] if screwed else [])]) or clr.NONE_FITS
        warns.append(f"{hang} hangs from it: adhesive tapes 'are not acceptable as a clamping means' "
                     f"({clr.FAA_HANG.title}): {fixes}")
    elif hang:  # fix="both": its screw holds it
        lines.append(f"{hang} hangs from it: its screw holds it where the mount rule passes (fixed both ways; tape "
                     f"alone is no clamping means: {clr.FAA_HANG.title})")
    lines.append(f"full strength after 72h, load after 24h ({clr.THREE_M_CURE.title})")
    if warns:
        return PASS, "; ".join(warns) + " (or allow('clip-adhesive', reason=...)); " + "; ".join(lines), \
            "clip-adhesive", ()
    return PASS, "; ".join(lines), None, ()


def _host_temp(holder, clip, profile) -> tuple:
    """`(°C, why)`: the host's service temperature (E1's rule, shared: `kernel.connections.service_temp`), worded for
    a clip's adhesive."""
    from aicad.kernel.connections import Graph, service_temp

    temp, why = service_temp(Graph(holder), clip.host.name, clip.host, profile)
    return temp, {"declared": "its service_temp", "stepper": "it touches a stepper (E1: 40-60°C, assumed 50)",
                  "room": "room (E1's 25°C)"}[why]


def _hangs(node, decl) -> str | None:
    """A vertical free span (steeper than 45° to the checking assembly's down) whose top is this clip: its words."""
    from aicad.kits.wiring.kernel.measured import _span_text, facts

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
    newtons = grams / 1000 * gravity_here()
    loop = t.loop if t is not None and t.loop is not None else clip.spec.loop
    held = (f"{loop.value:g}N loop strength of {t.name if t is not None else clip.spec.name} ({loop.source.title})"
            if loop is not None else "a loop strength unpublished")
    return PASS, (f"{newtons:.2g}N steady on it ({grams:.3g}g: each cable's g/m over half of each span either side) "
                  f"against the {held}; the anchor's grip on {rel(node, clip.host)}: not published, assumed no "
                  f"stronger than the tie (strength is advice: makers rate the tie, not the anchor)"), None, \
        (Input("load", Quantity(newtons, "force"), "derived", "g/m x half of each span either side"),)


def _clear(node, holder, decl):
    """The clip's body as built clear of every part but its host, every other clip and every cable it
    doesn't hold (`kernel.clip_clear`, the reading a proposal is offered by); a FAIL names each it runs into and the
    least move that clears them all, as the `at=` to paste: along the run first (its cable stays straight), then
    across its face, never one that leaves a span of its own cables unable to turn or over a limit it kept, and
    `clip_rules.MOVE_MARGIN` past the boundary where that still clears (E2's re-review minor 1)."""
    from aicad.kits.wiring.kernel import clip_clear as cc
    from aicad.kits.wiring.kernel.measured import facts
    from aicad.kits.wiring.kernel.shared import _motions
    from aicad.kits.wiring.kernel.clip_bodies import seat_of

    clip, s = decl.clip, decl.clip.spec
    host = rel(node, clip.host)
    if not clip.drawn:
        return PASS, f"{s.name} is its host's own slots: no body of its own to clear", None, ()
    shape = node_below(node, clip).shape
    near = cc.neighbours(node, _motions(node, clip), {id(clip), id(clip.host)}, {id(c) for c in decl.cables},
                         lambda c: facts(node, c, decl.motions))
    found = cc.hits(shape, near)
    if not found:
        return PASS, (f"{s.name}'s body clear of every part but its host {host}, every other clip and every cable it "
                      f"doesn't hold (as built)"), None, ()
    what = _and([f"{n.words} ({_volume_text(v)})" for n, v in found])
    seat = seat_of(holder, clip)
    host_built = holder.children[clip.host.name]
    ways, local = [], []
    for d in (seat.v, tuple(-c for c in seat.v), seat.u, tuple(-c for c in seat.u)):
        o = np.asarray(host_built.to_world(seat.origin))
        ways.append(tuple(np.asarray(host_built.to_world(tuple(a + b for a, b in zip(seat.origin, d)))) - o))
        local.append(d)
    on_face, keeps = _on_face(clip, seat, local), _keeps_spans(node, clip, decl, ways)
    moved = None
    for group in ((2, 3), (0, 1)):  # along the run (seat.u) first, then across (seat.v)
        found_move = cc.clear_move(shape, near, [ways[k] for k in group],
                                   fits=lambda j, mm_, g=group: on_face(g[j], mm_) and keeps(g[j], mm_))
        if found_move is not None:
            moved = (found_move[0], group[found_move[1]])
            break
    if moved is None:
        return FAIL, (f"{s.name}'s body runs into {what}: no place within {clr.MOVE_REACH.value:g}mm along or across "
                      f"{host}'s face clears it with its cables' spans still turning and within their limits "
                      f"({clr.AICAD_CLEAR.title}): move it elsewhere on {host} (further from its cable's terminal, so "
                      f"the cable can turn to it), or move {found[0][0].words.split(',')[0]}"), None, ()
    mm_, k = moved
    return FAIL, (f"{s.name}'s body runs into {what}: move it {_move_text(clip, local[k], mm_, host)} "
                  f"({clr.AICAD_CLEAR.title})"), None, ()


def _volume_text(v: float) -> str:
    return f"{round(v, 1) + 0.0:g}mm³" if v >= 0.05 else "within its contact"


def _keeps_spans(node, clip, decl, ways):
    """`keeps(k, mm)` for `clip_clear.clear_move` (E2's re-review minor 1): whether the clip moved `mm` along
    `ways[k]` (the node's frame) leaves every free span of its own cables that turns as built still turning, and one
    within its limit (`span_checks._still`, as the span rule reads it) still within it, each solved again from the
    moved clip's ways (`cable_path.span`)."""
    from aicad.kits.wiring.kernel.measured import facts
    from aicad.kits.wiring.kernel.span_measured import _clip_of, _still
    from aicad.kits.wiring.path import Way, span

    own = []
    for cable in decl.cables:
        f = facts(node, cable, decl.motions)
        for fr, sampled in zip(f.solved.free, f.sampled):
            ends = (_clip_of(fr.stop_a) is clip, _clip_of(fr.stop_b) is clip)
            if not any(ends) or fr.span is None:
                continue
            limit = None
            if not fr.moving:
                length, *_, limit, _ = _still(cable, fr, sampled, decl.down)
                if limit is not None and length > limit + 1e-9:
                    limit = None  # over it already: the span rule's to say
            own.append((fr, ends, limit))

    def moved(way, v):
        return Way(tuple(float(p) + float(c) for p, c in zip(way.point, v)), way.direction)

    def keeps(k, mm_) -> bool:
        v = np.asarray(ways[k]) * mm_
        for fr, (at_a, at_b), limit in own:
            found = span(moved(fr.way_a, v) if at_a else fr.way_a, moved(fr.way_b, v) if at_b else fr.way_b,
                         fr.radius)
            if found is None or (limit is not None and found.length > limit + 1e-9):
                return False
        return True

    return keeps


def _on_face(clip, seat, local):
    """`fits(k, mm)` for `clip_clear.clear_move`: whether the clip moved `mm` along `local[k]` (the host's axes) still
    sits on its face, its footprint on it (an edge or a T-slot clip straddles its edge or slot: its seat alone)."""
    from dataclasses import replace

    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_OUT
    from OCP.gp import gp_Pnt

    from aicad.kits.wiring.kernel.clip_bodies import footprint_off

    s = clip.spec
    straddles = s.family in ("edge", "t_slot")
    size = s.footprint if s.footprint is not None else None

    def fits(k, mm_) -> bool:
        origin = tuple(o + mm_ * d for o, d in zip(seat.origin, local[k]))
        if BRepClass_FaceClassifier(seat.face, gp_Pnt(*origin), 1e-6).State() == TopAbs_OUT:
            return False
        if straddles or size is None:
            return True
        return footprint_off(replace(seat, origin=origin), size[0].value, size[1].value) is None

    return fits


def _move_text(clip, d, mm_: float, host: str) -> str:
    """"4mm along -y in base's axes (at=xyz(x=0*mm, y=-4*mm))": a move in the host's axes, with the `at=` it gives
    where the clip's at is a point and the move runs along an axis."""
    from aicad.core.xyz import PartPoint

    k = next((i for i in range(3) if abs(abs(d[i]) - 1) < 1e-9), None)
    way = (("+" if d[k] > 0 else "-") + "xyz"[k]) if k is not None else \
        "(" + ", ".join(f"{round(float(c), 6) + 0.0:g}" for c in d) + ")"
    text = f"{mm_:g}mm along {way} in {host}'s axes"
    at = clip.at
    if k is not None and isinstance(at, PartPoint):
        coords = [at.x, at.y, at.z]
        coords[k] = (coords[k] or 0.0) + mm_ * d[k]
        given = ", ".join(f"{a}={round(v, 1) + 0.0:g}*mm" for a, v in zip("xyz", coords) if v is not None)
        text += f" (at=xyz({given}))"
    return text


CLIP_RULES = {"fits": _fits, "tie": _tie, "mount": _mount, "adhesive": _adhesive, "hold": _hold, "clear": _clear}


def measure_clip_rule(node: Built, decl):
    """`decl` (a `ClipRule`) on its clip, in the clip's assembly as evaluated under `node`."""
    from aicad.kernel.measure import check_result

    holder = _holder(node, decl.clip)
    status, message, warns, inputs = CLIP_RULES[decl.rule](node, holder, decl)
    return check_result(node, decl, status, message, warns=warns, inputs=inputs)


def run_clip_rule(node, decl, call):
    """`cables_ok`'s clip rules' measurer (`aicad.checks.Measured`)."""
    return measure_clip_rule(node, decl)
