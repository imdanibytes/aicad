"""The hole vocabulary's constructors (M6a spec §1): fastener and intent in, `HoleSpec` out, every number from a
table with its source. What has no table data is `unknown-hardware`, a misuse `bad-hole`, each at the caller's line
and naming the fix.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.catalog import (Bearing, Bolt, CatalogError, Insert, PanelPart, Shaft, WoodScrew, clearance_table,
                           counterbore, import_name)
from aicad.catalog.data import ITEMS
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad import fastener
from aicad.hole.spec import BORE_FITS, CheckSpec, HoleError, HoleSpec, Segment, mm_text

# ISO 273's fine, medium and coarse series and their aliases (BOSL2's), matched case-insensitively.
FIT_ALIASES = {"close": "close", "fine": "close", "h12": "close", "normal": "normal", "medium": "normal",
               "free": "normal", "h13": "normal", "loose": "loose", "coarse": "loose", "h14": "loose"}
_SERIES = {"close": "close (fine, H12)", "normal": "normal (medium, H13)", "loose": "loose (coarse, H14)"}
PILOT_KINDS = ("forming", "machine")
DEFAULT_RECESS = 0.2 * mm  # the shop's "just below flush" (0.13 to 0.25mm, Baetro CNC)

ISO_273 = ("ISO 273 clearance holes, close/normal/loose = fine/medium/coarse (H12/H13/H14), Optimas' table: "
           "https://optimas.com/technical-resources/tapping-sizes/")
M3_5_ROW = ("ISO 273's M3.5 row for #6-32, the nearest metric size (Engineering Hardware): "
            "https://engineeringhardware.com/fastener/clearance-hole-sizes/")
INCH = "ASME B18.2.8's inch clearances (AMESweb): https://amesweb.info/screws/Clearance-Hole-Chart.aspx"
RECESS = ("a countersink 0.13 to 0.25mm over the head so it sits just below flush (Baetro CNC): "
          "https://baetrocnc.com/resources/countersink-size-chart/")
FDM_HOLE = ("printed holes come out ~0.25mm small; add 0.2 to 0.3mm in CAD (CNC Kitchen): "
            "https://cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong")
TAP = ("tap drill d - P, ISO 2306's coarse series (Optimas' table): "
       "https://optimas.com/technical-resources/tapping-sizes/")
EJOT = ("EJOT DELTA PT: pilot 0.8·d, a boss about 2·d: https://www.ejot.de/medias/sys_master/Industry_Flyer/"
        "Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf")
BAMBU = ("a machine screw into a print: a hole a bit under the pitch diameter, PETG M3 2.60mm (Bambu forum): "
         "https://forum.bambulab.com/t/how-to-design-screw-holes-for-3d-printing/217352")
INSERT_DEPTH = ("a blind insert hole about 1mm deeper than the insert (CNC Kitchen): "
                "https://cnckitchen.com/blog/tips-and-tricks-for-heat-set-inserts")
QIDI = ("printed bores on a 6mm shaft: snug 0.1 to 0.15mm a side, press 0.05mm, with a grub screw 0.3 to 0.4mm "
        "(QIDI): https://qidi3d.com/blogs/print-lab/design-print-replacement-knobs")


def _name(item) -> str:
    """How the user imports `item` (`UNC6_32` for the bolt `6-32`), else its own name."""
    return import_name(item) or getattr(item, "name", str(item))


def _bolt(screw, what: str, source: str | None) -> Bolt:
    if not isinstance(screw, Bolt):
        raise CatalogError(f"{what}: expected a screw like M3 or M3_FLAT, got {value_text(screw)}", source=source)
    return screw


def _is_thread(screw) -> bool:
    from aicad.thread.spec import ThreadSpec

    return isinstance(screw, ThreadSpec)


def _thread_bolt(t, seat, source: str | None) -> Bolt:
    """#37: the screw `hole.clearance` sizes a `ThreadSpec`'s hole for: ISO 273 (ASME B18.2.8 for a unified thread)
    by its major diameter, the bore the same for every head, so the screw a nut of that thread is for
    (`fastener.thread_bolt`: ISO 4762's, else ISO 4017's hex). A seat needs the screw's head, so it takes the screw
    itself; a pipe, trapezoidal or hose thread has no clearance-hole standard."""
    if t.family not in ("metric", "unified"):
        raise CatalogError(f"hole.clearance: {t.label} is a {t.family} thread, which no clearance-hole standard "
                           f"covers (ISO 273 is for metric bolts, ASME B18.2.8 for unified): state the hole, "
                           f"Holes(d)", source=source)
    if seat is not None:
        raise HoleError(f"hole.clearance: a {seat} seats a screw's head, and {t.label} names only its thread: pass "
                        f'the screw, hole.clearance(fastener.screw("{t.spelled} socket"), seat={seat!r})',
                        source=source)
    size = t.size if t.family == "unified" else f"M{round(t.major_d.value, 6):g}"
    try:
        return fastener.thread_bolt(size, t.pitch.value)
    except fastener.FastenerError:
        table = "ASME B18.2.8" if t.family == "unified" else "ISO 273"
        raise CatalogError(f"hole.clearance: {table} lists no {size} bore ({t.label}): state the hole, Holes(d)",
                           source=source) from None


def _a(word: str) -> str:
    return f"an {word}" if word[:1] in "aeiou" else f"a {word}"


def _twin(bolt: Bolt, head: str) -> str:
    """The catalog bolt of `bolt`'s thread with `head`, by import name, or how to make one."""
    found = next((b for b in ITEMS if isinstance(b, Bolt) and b.head == head and b.d == bolt.d), None)
    if found is not None:
        return _name(found)
    return "a flat head of your own (Bolt(..., head='flat', head_angle=90*deg))" if head == "flat" else \
        "a socket head of your own"


def tap_drill(bolt: Bolt, what: str, source: str | None) -> Quantity:
    """`bolt`'s tap drill, d − P (ISO 2306's coarse series: M3 2.5mm); `unknown-hardware` without a pitch."""
    if bolt.pitch is None:
        raise CatalogError(f"{what}: {_name(bolt)} has no pitch: give it, Bolt(..., pitch=0.5*mm)", source=source)
    return bolt.d - bolt.pitch


def _is_multiple(x: float, step: float) -> bool:
    return abs(x / step - round(x / step)) < 1e-6


def designation(bolt: Bolt) -> str:
    """A thread's designation, judged from the bolt's data and never its name: `M3x0.5` for a metric size (d in
    whole tenths of a mm, a pitch in 0.05mm steps), a unified thread's (`6-32 UNC`) for a d and pitch ASME B1.1
    lists, else the neutral `d 3.17mm x P 0.93mm`."""
    d, pitch = bolt.d.value, bolt.pitch.value
    if _is_multiple(d, 0.1) and _is_multiple(pitch, 0.05):
        return f"M{d:g}x{pitch:g}"
    inch = fastener.thread_sizes.unified_of(d, pitch)
    if inch is not None:
        from aicad.thread.spec import unified

        return unified("{}-{}".format(*inch)).designation
    return f"d {mm_text(d)} x P {mm_text(pitch)}"


def _py(q: Quantity) -> str:
    """A length as the call spells it, valid Python: `6*mm` (internals are mm)."""
    return f"{q.value:g}*mm"


def screw_for_hole(d: Quantity) -> Bolt | None:
    """The metric screw a hole of diameter `d` is for (R1): the one whose ISO 273 clearances (close to loose) bracket
    it, else the largest thinner than it; None when `d` is under the smallest."""
    metric = [b for b in ITEMS if isinstance(b, Bolt) and b.head == "socket" and b.metric and b.clearances]
    for bolt in sorted(metric, key=lambda b: b.d.value):
        table = bolt.clearances
        if table["close"].value - 1e-9 <= d.value <= table["loose"].value + 1e-9:
            return bolt
    thinner = [b for b in metric if b.d.value < d.value]
    return max(thinner, key=lambda b: b.d.value) if thinner else None


MAKER_HOLE = ("the maker's own hole: its drawing's diameter (and counterbore), not an ISO 273 fit; "
              "screw_fits passes any screw thinner than it, its head wider than it")
# a maker's hole whose drawing names its screw and is no wider than it (Omron's D2F: 2mm (+0.12/0) for M2)
NAMED_HOLE = ("named=True: the maker's drawing names this screw for its hole, which is no wider than the screw's "
              "nominal diameter: the screw goes in at no clearance (an external thread's major diameter is at most its "
              "nominal, ISO 965-1: 6h's upper deviation is 0, 6g's below it); screw_fits passes it, says so, and "
              "passes no thicker screw")


def _stated(bolt: Bolt, fit, seat, recess, d, cbore, source, named: bool = False) -> HoleSpec:
    """`hole.clearance(screw, d=, cbore=)` (R1 spec §1): a maker's hole of a stated diameter `d` (default the
    screw's ISO 273 normal bore, when only `cbore` is stated) and, with `cbore=(diameter, depth)`, a counterbore of
    its own size for a socket head. Its `fit` is "stated". W3 fix 5: `named=True`, the maker's drawing names this
    screw for a hole no wider than its nominal diameter (`NAMED_HOLE`)."""
    who = _name(bolt)
    if not isinstance(named, bool):
        raise HoleError(f"hole.clearance named= is True (the maker's drawing names {who} for this hole) or left out, "
                        f"got {value_text(named)}", source=source)
    if named and d is None:
        raise HoleError(f"hole.clearance named=True is said of a maker's stated hole: give its diameter, "
                        f"hole.clearance({who}, d=..., named=True)", source=source)
    if fit != "normal":
        raise HoleError(f"hole.clearance d= is the maker's own diameter, so it takes no fit: drop fit= "
                        f"(hole.clearance({who}, d=...))", source=source)
    if recess is not None:
        why = "cbore= states the counterbore's own depth" if cbore is not None else "d= is the maker's own hole"
        raise HoleError(f"hole.clearance {why}, so it takes no recess=: drop recess=", source=source)
    if d is None:
        table = clearance_table(bolt)
        if table is None or "normal" not in table:
            raise CatalogError(f"hole.clearance: no ISO 273 data for {who}: state its hole, "
                               f"hole.clearance({who}, d=..., cbore=...)", source=source)
        d = table["normal"]
    d = require(d, "length", "hole.clearance d", source)
    if not (d.value > bolt.d.value or (named and d.value >= bolt.d.value - 1e-9)):
        named_hint = "" if named or abs(d.value - bolt.d.value) > 1e-9 else (
            f"; or, where the maker's drawing names {who} for it, hole.clearance({who}, d={_py(d)}, named=True)")
        raise HoleError(f"hole.clearance({who}, d={_py(d)}): a {mm_text(d.value)} hole does not pass {who} "
                        f"({mm_text(bolt.d.value)}): name the screw it takes, a thinner one{named_hint}", source=source)
    tight = named and d.value <= bolt.d.value + 1e-9
    bore = Segment("circle", d, None, label=f"bore ({who}, the maker's" + (", named for it: no clearance)" if tight
                                                                           else ")"),
                   note="the maker's drawing" + (f", which names {who}" if named else ""))
    sources, checks = [MAKER_HOLE, *((NAMED_HOLE,) if named else ())], ()
    if cbore is None:
        if seat is not None:
            raise HoleError(f"hole.clearance d= with seat={value_text(seat)}: a maker's counterbore is stated, "
                            f"cbore=(<its diameter>, <its depth>)", source=source)
        segments, depth = (bore,), None
    else:
        if seat not in (None, "counterbore"):
            raise HoleError(f"hole.clearance cbore= is a counterbore, for a socket head: seat={value_text(seat)} "
                            f"does not take one", source=source)
        if bolt.head != "socket":
            raise HoleError(f"{who} is a flat head: a counterbore (cbore=) seats a socket head, "
                            f"{_twin(bolt, 'socket')}", source=source)
        if not (isinstance(cbore, (tuple, list)) and len(cbore) == 2):
            raise HoleError(f"hole.clearance cbore= is (diameter, depth), two lengths, got {value_text(cbore)}",
                            source=source)
        cb_d = require(cbore[0], "length", "hole.clearance cbore diameter", source)
        depth = require(cbore[1], "length", "hole.clearance cbore depth", source)
        if not cb_d.value > max(d.value, bolt.head_d.value):
            raise HoleError(f"hole.clearance cbore=({_py(cb_d)}, ...): the counterbore must be wider than {who}'s "
                            f"head ({mm_text(bolt.head_d.value)}) and the bore", source=source)
        if not depth.value > 0:
            raise HoleError(f"hole.clearance cbore depth must be positive, got {depth}", source=source)
        segments = (Segment("circle", cb_d, depth, role="seat", label=f"counterbore ({who}, the maker's, "
                            f"{mm_text(depth.value)} deep)", note="the maker's drawing"), bore)
        checks = (CheckSpec("under seat", why="the profile's min_wall"),)
        seat = "counterbore"
    sources.append(FDM_HOLE)
    call = (f"hole.clearance({who}, d={_py(d)}" + (f", cbore=({_py(cbore[0])}, {_py(cbore[1])})" if cbore else "")
            + (", named=True" if named else "") + ")")
    recess = None if cbore is None else Quantity(depth.value - bolt.head_h.value, "length")
    return HoleSpec("clearance", bolt, "stated", segments, checks=checks, sources=tuple(sources), seat=seat,
                    recess=recess, call=call, named=named)


def clearance(screw: Bolt, fit: str = "normal", seat: str | None = None, recess: Quantity | None = None, *,
              d: Quantity | None = None, cbore: tuple | None = None, named: bool = False,
              slot: Quantity | None = None, along: str | None = None) -> HoleSpec:
    """A hole a screw passes through (M6a spec §1): ISO 273's bore for `fit` (close|fine|H12,
    normal|medium|free|H13, loose|coarse|H14) and, with `seat="counterbore"` (a socket head), DIN 974-1's
    counterbore `head_h + recess` deep, or with `seat="countersink"` (a flat head), a cone of the head's own angle
    whose mouth is the head widened by 2·recess·tan(angle/2), so the head sits `recess` below the surface. Checks:
    `under seat`, the material left under a seat. `recess` (default 0.2mm) needs a seat.

    R1: `d=` states a maker's diameter (a NEMA 23's Ø5.0, `hole.clearance(M4, d=5*mm)`), and `cbore=(diameter,
    depth)` its counterbore (a BK10's Ø6.6 under Ø10.8 x 5, `hole.clearance(M6, d=6.6*mm, cbore=(10.8*mm, 5*mm))`):
    the hole is still for that screw, so `screw_fits` (any screw thinner than `d`) and `reach` read it. W3 fix 5:
    `named=True` where the maker's drawing names the screw for a hole no wider than it (Omron's D2F: 2mm (+0.12/0)
    for M2, `hole.clearance(M2, d=2*mm, named=True)`): drawn at the maker's diameter, the screw passes at no
    clearance and `screw_fits` says so; a hole under the screw is still refused.

    `slot=` a slotted hole, its screw free to sit anywhere over that length `along` the drilled
    face's "u" or "v", or the part's "x", "y" or "z" as it lies in the face (`hole.clearance(M4, seat="counterbore",
    slot=4*mm, along="x")`: an adjustable bracket's). Each segment (a counterbore too) is cut as a slot of its own
    width; `screw_fits` passes a screw anywhere along it (coaxial across it), `reach` reaches its head at either end
    and the middle, the fab pack's hole tables give it as a slot, and `trips` reads it as the adjustment a switch set
    at assembly needs (`LimitSwitch(adjusted=True)`). A countersink is not slotted (its cone has no seat across a
    slot): a counterbore or no seat.

    #37: `screw` may be a thread, `hole.clearance(thread.metric("M14x1.5"))`: ISO 273's bore by its major diameter
    (ASME B18.2.8's for a unified thread), as for any screw of that thread; a seat needs the screw itself."""
    source = caller_source()
    if isinstance(screw, WoodScrew):  # hardware spec §3: a wood screw's shank hole (`hole.fixings`)
        from aicad.hole.fixings import wood_clearance

        return wood_clearance(screw, fit, seat, source)
    bolt = _thread_bolt(screw, seat, source) if _is_thread(screw) else _bolt(screw, "hole.clearance", source)
    if slot is not None or along is not None:
        spec = clearance(bolt, fit, seat, recess, d=d, cbore=cbore, named=named)
        return _slotted(spec, bolt, slot, along, source)
    if d is not None or cbore is not None or named is not False:
        return _stated(bolt, fit, seat, recess, d, cbore, source, named)
    key = fit.lower() if isinstance(fit, str) else None
    if key not in FIT_ALIASES:
        raise CatalogError(f"hole.clearance: unknown fit {value_text(fit)} (fits: close|fine|H12, "
                           "normal|medium|free|H13, loose|coarse|H14)", source=source)
    name = FIT_ALIASES[key]
    who = _name(bolt)
    table = clearance_table(bolt)
    if table is None:
        raise CatalogError(f"hole.clearance: no ISO 273 data for {who} (d {value_text(bolt.d)}): give its holes, "
                           "Bolt(..., clearances={\"normal\": ...})", source=source)
    if name not in table:
        raise CatalogError(f"hole.clearance: no {name} fit for {who} (fits: {', '.join(sorted(table))})",
                           source=source)
    given, recess = recess is not None, DEFAULT_RECESS if recess is None else \
        require(recess, "length", "hole.clearance recess", source)
    if recess.value < 0:
        raise HoleError(f"hole.clearance recess is how far the head sits below the surface, 0mm or more, got "
                        f"{recess}", source=source)
    if given and seat is None:
        raise HoleError("hole.clearance recess needs a seat: pass seat='counterbore' (a socket head) or "
                        "seat='countersink' (a flat head), or drop recess", source=source)
    if bolt.name == "6-32":
        bore_source, note = M3_5_ROW, f"{_SERIES[name]} clearance"
    elif bolt.form is not None:
        bore_source, note = (ISO_273, f"ISO 273 {_SERIES[name]}") if bolt.metric else \
            (INCH, f"{_SERIES[name]} clearance")
    elif bolt.clearances is not None:
        bore_source, note = f"{who}'s own clearances", f"{who}'s {name} clearance"
    else:  # a bolt of your own borrows ISO 273's row of its d, or a catalog bolt's of its d (the 6-32's M3.5 row)
        twin = next((b for b in ITEMS if isinstance(b, Bolt) and b.d == bolt.d and b.clearances is table), None)
        bore_source, note = (M3_5_ROW, f"ISO 273's M3.5 row, {_SERIES[name]} clearance") if twin is not None and \
            twin.name == "6-32" else (INCH, f"{_SERIES[name]} clearance") if twin is not None and not twin.metric \
            else (ISO_273, f"ISO 273 {_SERIES[name]}")
    bore = Segment("circle", table[name], None, label="bore", note=note)
    sources, checks = [bore_source], ()
    if seat is None:
        segments = (bore,)
    elif seat == "counterbore":
        if bolt.head != "socket":
            raise HoleError(f"{who} is {_a(bolt.head)} head: seat='countersink', or {_twin(bolt, 'socket')} for a "
                            f"counterbore", source=source)
        found = counterbore(bolt)
        if found is None:
            raise CatalogError(f"hole.clearance: no counterbore data for {who} (DIN 974-1 gives M3 to M6, "
                               f"Machinery's Handbook M2.5): cut your own, Holes(<its counterbore>, <its depth>) then "
                               f"Holes(hole.clearance({who})) at the same at=", source=source)
        cb_d, cb_source = found
        depth = bolt.head_h + recess
        segments = (Segment("circle", cb_d, depth, role="seat",
                            label=f"counterbore ({who}, head {bolt.head_h} + recess {recess} deep)"), bore)
        sources.append(cb_source)
        checks = (CheckSpec("under seat", why="the profile's min_wall"),)
    elif seat == "countersink":
        if bolt.head not in ("flat", "oval"):
            raise HoleError(f"{who} is {_a(bolt.head)} head: seat='counterbore', or {_twin(bolt, 'flat')} for a "
                            f"countersink", source=source)
        half = bolt.head_angle.value / 2
        t = math.tan(math.radians(half))
        mouth = bolt.head_d.value + 2 * recess.value * t
        length = (mouth - table[name].value) / (2 * t)
        standard = f"{bolt.standard}, " if bolt.standard else ""
        segments = (Segment("cone", mouth * mm, length * mm, role="seat", d_end=table[name], angle=bolt.head_angle,
                            label=f"countersink mouth ({who}, {standard}{bolt.head_angle.value:g}deg)",
                            note=f"head {bolt.head_d} + recess 2 x {recess} x tan({half:g}deg)"), bore)
        sources += [s for s in (bolt.source, RECESS) if s]
        checks = (CheckSpec("under seat", why="the profile's min_wall"),)
    else:
        raise HoleError(f"hole.clearance seat is None, 'counterbore' or 'countersink', got {value_text(seat)}",
                        source=source)
    sources.append(FDM_HOLE)
    call = f"hole.clearance({who}" + (f", {fit!r}" if fit != "normal" else "") + \
        (f", seat={seat!r}" if seat else "") + (f", recess={_py(recess)}" if seat and recess != DEFAULT_RECESS else "") + ")"
    return HoleSpec("clearance", bolt, name, segments, checks=checks, sources=tuple(sources), seat=seat,
                    recess=recess, call=call)


SLOT_ALONG = ("u", "v", "x", "y", "z")
SLOTTED = ("a slotted clearance hole (an adjustable bracket's): the model's own free length, each segment as wide as "
           "its diameter; the head bears across the slot's width")


def _slotted(spec: HoleSpec, bolt: Bolt, slot, along, source) -> HoleSpec:
    """`spec` (a clearance hole) slotted `slot` long `along` (W3: `clearance(..., slot=, along=)`)."""
    import dataclasses

    who = _name(bolt)
    if slot is None or along is None:
        raise HoleError(f"hole.clearance slot= and along= go together: the free length and the direction it runs, "
                        f"hole.clearance({who}, slot=4*mm, along=\"x\")", source=source)
    length = require(slot, "length", "hole.clearance slot", source)
    if not length.value > 0:
        raise HoleError(f"hole.clearance slot is the free length the screw may sit anywhere along, over 0mm, got "
                        f"{length}", source=source)
    key = along.lstrip("+") if isinstance(along, str) else None
    if key not in SLOT_ALONG:
        raise HoleError(f"hole.clearance along is the direction the slot runs: \"u\" or \"v\" of the drilled face, "
                        f"or the part's \"x\", \"y\" or \"z\" as it lies in the face, got {value_text(along)}",
                        source=source)
    if spec.seat == "countersink":
        raise HoleError(f"hole.clearance({who}, seat='countersink', slot=...): a countersink's cone is not slotted "
                        f"(a flat head seats on a cone, not across a slot): seat='counterbore' with "
                        f"{_twin(bolt, 'socket')}, or no seat", source=source)
    if spec.seat is None and not bolt.head_d.value > spec.bore_d.value + 1e-9:
        raise HoleError(f"hole.clearance({who}, slot=...): its head ({mm_text(bolt.head_d.value)}) is no wider than "
                        f"the slot ({mm_text(spec.bore_d.value)}), so it bears on nothing: a washer's screw, or a "
                        f"narrower slot", source=source)
    call = spec.call[:-1] + f", slot={_py(length)}, along={key!r})"
    return dataclasses.replace(spec, slot_length=length, slot_along="+" + key, call=call,
                               sources=(*spec.sources, SLOTTED))


def tapped(screw, modelled: bool | None = None, *, thread_length: Quantity | None = None) -> HoleSpec:
    """A threaded hole (M6a spec §1, G2a spec §2.2): `screw` a catalog `Bolt` or a `ThreadSpec`
    (`thread.metric("M10")`). On an FDM part its thread is modelled: the bore at the internal minor diameter plus
    `[fits] thread` a side, the groove cut along a true helix, 90deg countersinks at the open ends; below M5
    refused (`bad-thread`), M5 warned. On any other process it is cosmetic, the tap drill (d − P) with the thread
    as metadata, unless `modelled=True` (the basic profile, class 6H on the drawing). `modelled=False` on FDM is
    refused (`bad-hole`): a print cannot take a tap drill. R2: `thread_length` the thread's length from the mouth of a
    blind hole drilled deeper (`Holes(hole.tapped(M3, thread_length=8*mm), 9.5*mm)`: Hubs' 0.5·D unthreaded below the
    thread, which the `cnc-tap-depth` lint asks for); None: the thread runs the hole's whole depth. A screw engages
    the thread only (`screw_fits`). A pipe thread's drill is its standard's table's (G, Rc, Rp, NPT; NH its least
    minor diameter); a taper (Rc, NPT: the drill for tapping without a taper reamer) is cosmetic on every machined
    process (`modelled=True` refused, `bad-thread`), and refused on FDM with the sealing threads; an R (external) is
    refused: its sockets are Rc and Rp."""
    from aicad.thread.spec import UNF, ThreadSpec

    source = caller_source()
    if modelled is not None and not isinstance(modelled, bool):
        raise HoleError(f"hole.tapped modelled= is True, False or left out, got {value_text(modelled)}",
                        source=source)
    if isinstance(screw, ThreadSpec):
        from aicad.thread.spec import ThreadError

        item, spec, who = screw, screw, screw.call
        if screw.sides == "external":
            raise ThreadError(f"{screw.label} is ISO 7-1's external taper: its socket is an Rc (taper) or an Rp "
                              f'(parallel), hole.tapped(thread.pipe("Rc{screw.size}"))', source=source)
        if screw.tapered and modelled:
            raise ThreadError(f"{screw.label} is a taper: its tapped hole is cosmetic (the tap drill, the thread as "
                              f"metadata), never modelled; leave modelled out", source=source)
        drill, thread = screw.tap_drill, screw.label
        note = {"pipe": f"ISO 228-1's tap drill for {screw.designation}",
                "iso7": (f"ISO 7-1 {screw.designation}'s tap drill" + (", for tapping without a taper reamer"
                                                                         if screw.tapered else "")),
                "npt": f"{screw.designation}'s tap drill, for tapping without a taper reamer (ASME B1.20.1)",
                "nh": f"{screw.designation}'s least minor diameter, class 2B (ASME B1.20.7)",
                "unified": (f"{screw.designation}'s tap drill, {UNF[screw.size][3]}in (a 75% thread)"
                            if screw.designation.endswith("UNF") and screw.size in UNF
                            else f"{screw.designation}'s tap drill, d - P")}.get(
            screw.family, f"d {screw.major_d} - pitch {mm_text(screw.pitch.value)}")
    else:
        item = _bolt(screw, "hole.tapped", source)
        spec, who, drill, thread = None, _name(item), tap_drill(item, "hole.tapped", source), designation(item)
        note = f"d {item.d} - pitch {mm_text(item.pitch.value)}"
    segment = Segment("circle", drill, None, allowance="none", label="tap drill", note=note)
    if thread_length is not None:
        thread_length = require(thread_length, "length", "hole.tapped thread_length", source)
        if not thread_length.value > 0:
            raise HoleError(f"hole.tapped thread_length must be positive, got {thread_length}", source=source)
    call = (f"hole.tapped({who}" + (f", modelled={modelled}" if modelled is not None else "")
            + (f", thread_length={_py(thread_length)}" if thread_length is not None else "") + ")")
    return HoleSpec("tapped", item, None, (segment,), thread=thread, call=call, thread_spec=spec,
                    sources=(spec.source,) if spec is not None and spec.drill is not None else (TAP,),
                    modelled=modelled, thread_length=thread_length)


def pilot(screw: Bolt, kind: str, material: str | None = None, wall: Quantity | None = None) -> HoleSpec:
    """A hole a screw cuts or forms its own thread in, in a print or a moulding (M6a spec §1): `kind="forming"`, a
    thread-forming screw for plastic, 0.8·d (EJOT DELTA PT); `kind="machine"`, a machine screw, the tap drill + 0.1mm
    (the Bambu community's PETG figure). Both are as-printed values: FDM adds nothing. Checks: `pilot wall`, at least
    0.5·d of material round it (EJOT's boss is about 2·d). On a machined part it cuts the same sizes, a tap drill or a
    thread-forming screw's hole, and `explain()` says so (`hole.tapped` records a thread).

    Hardware spec §5: a forming pilot for a thread-forming screw (`PT_K30`, or any screw) in a named plastic
    (`material="abs"`, an aicad material or EJOT's table's name, `"PC"`; or a `PlasticScrew` with none: ABS's row) is
    sized by EJOT PT's design table (`aicad.parts.plastic_screw_data.boss`): its pilot that plastic's share of d, its
    `pilot wall` check the boss's wall, (outside - pilot) / 2, and the screw's least engagement that plastic's (2·d in
    ABS, 1.7·d in PA 6), which `screw_fits` and the fab pack's lengths read. `wall=` the nominal wall the boss stands
    on: the `mould-boss-sink` lint holds the boss's wall to about 60% of it."""
    source = caller_source()
    if isinstance(screw, WoodScrew):  # hardware spec §3: a wood screw's pilot, kind "hardwood" or "softwood"
        from aicad.hole.fixings import wood_pilot

        return wood_pilot(screw, kind, source)
    bolt = _bolt(screw, "hole.pilot", source)
    if kind not in PILOT_KINDS:
        raise HoleError(f"hole.pilot kind is 'forming' (a thread-forming screw for plastic) or 'machine' (a machine "
                        f"screw), got {value_text(kind)}", source=source)
    if wall is not None and kind != "forming":  # the boss-sink lint reads a forming boss's wall, never a tap drill's
        raise HoleError(f"hole.pilot wall= is the nominal wall a thread-forming screw's boss stands on "
                        f"(kind='forming'); a machine screw's pilot is its tap drill, got kind={kind!r}",
                        source=source)
    if wall is not None:
        wall = require(wall, "length", "hole.pilot wall", source)
        if not wall.value > 0:
            raise HoleError(f"hole.pilot wall is the nominal wall the boss stands on, more than 0mm, got {wall}",
                            source=source)
    from aicad.parts.data import PartError
    from aicad.parts.plastic_screw_data import EJOT_PT, IRWIN_PT, PlasticScrew, boss

    forming_table = kind == "forming" and (material is not None or isinstance(bolt, PlasticScrew))
    if material is not None and kind != "forming":
        raise HoleError(f"hole.pilot material= sizes a thread-forming screw's boss (kind='forming'); a machine "
                        f"screw's pilot is its tap drill, got kind={kind!r}", source=source)
    extra = {}
    if forming_table:
        try:
            b = boss(bolt, material)
        except PartError as err:
            raise HoleError(f"hole.pilot: {err.message}", source=source) from None
        fp, fo, fe = b.factors
        segment = Segment("circle", b.pilot * mm, None, allowance="none", label=f"pilot (forming, {b.plastic})",
                          note=f"{fp:g} x {bolt.d} (EJOT PT, {b.plastic})")
        sources = (str(IRWIN_PT), str(EJOT_PT))
        check = CheckSpec("pilot wall", b.wall * mm,
                          why=f"EJOT PT: a boss {fo:g}·d = {mm_text(b.outside)} across in {b.plastic}")
        extra = {"engagement": b.engagement * mm, "plastic": b.plastic}
    elif kind == "forming":
        segment = Segment("circle", bolt.d * 0.8, None, allowance="none", label="pilot (forming)",
                          note=f"0.8 x {bolt.d} (EJOT DELTA PT)")
        sources = (EJOT,)
        check = CheckSpec("pilot wall", bolt.d * 0.5, why="EJOT: a boss about 2·d")
    else:
        drill = tap_drill(bolt, "hole.pilot", source)
        segment = Segment("circle", drill + 0.1 * mm, None, allowance="none", label="pilot (machine screw)",
                          note=f"tap drill {mm_text(drill.value)} + 0.1mm")
        sources = (TAP, BAMBU, EJOT)
        check = CheckSpec("pilot wall", bolt.d * 0.5, why="EJOT: a boss about 2·d")
    call = (f"hole.pilot({_name(bolt)}, kind={kind!r}" + (f", material={material!r}" if material is not None else "")
            + (f", wall={_py(wall)}" if wall is not None else "") + ")")
    return HoleSpec("pilot", bolt, None, (segment,), checks=(check,), sources=sources, call=call, wall=wall, **extra)


def clinch(item) -> HoleSpec:
    """The hole a PEM self-clinching nut or standoff is pressed into, in a sheet (hardware spec §5): its maker's
    `hole` (+0.08/0), through the sheet, at its nominal size on every process. `item` a `ClinchSpec` or its name
    (`hole.clinch("CLS-M3-1")`, `"TSO-M3-8"`). Its sheet is read by the `sheet-clinch` lint: the least sheet, the
    least distance from the hole's centreline to an edge or a bend, a sheet too hard. Press the fastener in as a part
    (`ClinchNut`, `Standoff`): a screw is driven into its thread, which the fab pack finds as into a tap."""
    from aicad.parts.clinch_data import ClinchSpec, clinch as find
    from aicad.parts.data import PartError

    source = caller_source()
    try:
        spec = find(item)
    except PartError as err:
        raise CatalogError(f"hole.clinch: {err.message}", source=source) from None
    if not isinstance(spec, ClinchSpec):  # pragma: no cover - find() returns one or raises
        raise CatalogError(f"hole.clinch: expected a PEM clinch fastener, got {value_text(item)}", source=source)
    segment = Segment("circle", _plain(spec.hole), None, allowance="none", label=f"clinch hole ({spec.name})",
                      note=f"PEM's hole in sheet for {spec.name}, +0.08/0")
    return HoleSpec("clinch", spec, None, (segment,), sources=(str(spec.hole.source),),
                    call=f"hole.clinch({spec.name!r})")


def clinch_thread(item) -> HoleSpec:
    """A PEM clinch fastener's own thread (hardware spec §5), as `ClinchNut` and `Standoff` cut it: its tap drill
    (d - P), through or (a blind standoff) its thread's depth; a screw driven into it engages as the fastener's
    `engagement()` says (a nut's whole thread, a standoff's 1·d to its thread's length). The connection graph and
    the fab pack find a screw into it as into a tapped hole."""
    from aicad.parts.clinch_data import clinch as find

    source = caller_source()
    spec = find(item)
    least, most, why = spec.engagement()
    drill = tap_drill(spec.bolt, "hole.clinch_thread", source)
    depth = None if spec.thread_depth is None else _plain(spec.thread_depth)
    segment = Segment("circle", drill, depth, allowance="none", label=f"thread ({spec.name}, {designation(spec.bolt)})",
                      note=why)
    return HoleSpec("clinch_thread", spec, None, (segment,), thread=designation(spec.bolt),
                    sources=(str(spec.hole.source),), call=f"hole.clinch_thread({spec.name!r})",
                    engagement=least * mm, engage_most=None if most is None else most * mm)


def _plain(q: Quantity) -> Quantity:
    return Quantity(q.value, q.dim)


def insert(item: Insert) -> HoleSpec:
    """A heat-set insert's hole (M6a spec §1): the insert's `hole_d`, blind, its `depth` + 1mm (room for the
    plastic it displaces); on FDM plus `[fits] hole` (an M3: 4.2mm, CNC Kitchen's best). Checks: `insert wall`,
    the insert's `min_wall` of material round it (Ruthex), when it has one."""
    source = caller_source()
    if not isinstance(item, Insert):
        raise CatalogError(f"hole.insert: expected an insert like M3_HEATSET, got {value_text(item)}", source=source)
    who = _name(item)
    segment = Segment("circle", item.hole_d, item.depth + 1 * mm,
                      label=f"insert hole ({who}, its {item.depth} + 1mm deep)")
    checks = () if item.min_wall is None else (CheckSpec("insert wall", item.min_wall, why=f"{who}'s min wall"),)
    sources = tuple(s for s in (item.source, INSERT_DEPTH, FDM_HOLE) if s)
    return HoleSpec("insert", item, None, (segment,), checks=checks, sources=sources, call=f"hole.insert({who})")


SLOTS = ("+u", "-u", "+v", "-v")
FLATS = (*SLOTS, "+x", "-x", "+y", "-y", "+z", "-z")  # a D-bore's flat: the drilled face's axes, or the part's
ROOFS = ("bridge", None)
NUT_DEPTH = 0.5 * mm  # the pocket over the nut's thickness (NopSCADlib's M3 3mm for a 2.4mm nut)
ISO_4032 = ("ISO 4032 hex nuts, across flats and height (BOSL2's table, screws.scad): "
            "https://raw.githubusercontent.com/BelfrySCAD/BOSL2/master/screws.scad")
NUT_PLAY = ("a nut pocket 0.3 to 0.4mm over the nut's across-flats in all (BOSL2's 2·$slop; the EEVblog thread): "
            "https://www.eevblog.com/forum/3d-printing/i-am-nuts-a-nutty-question/msg4366915")
NUT_DEEP = ("a trap the nut's thickness + about 0.5mm deep (NopSCADlib's nut traps): "
            "https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/nuts.scad")
SUPPORTED = ("a one-layer sacrificial bridge over the screw hole, drilled out after printing (NopSCADlib's "
             "nut_trap(supported=true)): https://raw.githubusercontent.com/nophead/NopSCADlib/master/vitamins/nut.scad")


def nut_trap(screw: Bolt, depth: Quantity | None = None, slot: str | None = None, roof: str | None = "bridge",
             inset: Quantity | None = None, fit: str = "normal") -> HoleSpec:
    """A pocket for the screw's nut (a metric screw's ISO 4032 nut; an inch screw's the catalog's) and the screw's
    clearance bore through (D1 spec §2): the pocket the nut's across-flats + `[fits] nut` (0.3mm), `depth` deep (the
    nut's thickness + 0.5mm); across a horizontal FDM axis a flat faces the print direction (a short bridge).
    `slot="+u"|"-u"|"+v"|"-v"` (the drilled face's frame) adds a drop-in slot from the pocket out of the part, for a
    captive nut, its pocket `inset` below the face (the bore runs to it); the slot runs out through all material in its
    direction, so keep other material of the part out of its way. `roof="bridge"` leaves one layer over the bore where
    the pocket's floor prints as a ceiling (the hole drilled along the print direction); `None` leaves it open.
    `screw_fits(..., into=)` takes it."""
    source = caller_source()
    bolt = _bolt(screw, "hole.nut_trap", source)
    who = _name(bolt)
    metric = bolt.metric
    nut = f"{who}'s ISO 4032 nut" if metric else f"{who}'s nut"
    if depth is None:
        depth = bolt.nut_h + NUT_DEPTH
    else:
        depth = require(depth, "length", "hole.nut_trap depth", source)
        if depth.value < bolt.nut_h.value - 1e-9:
            raise HoleError(f"hole.nut_trap depth {depth} is shallower than the nut ({nut} is "
                            f"{bolt.nut_h} thick): leave depth out for {bolt.nut_h + NUT_DEPTH}", source=source)
    if slot is not None and slot not in SLOTS:
        raise HoleError(f"hole.nut_trap slot is '+u', '-u', '+v' or '-v' (the drilled face's frame), got "
                        f"{value_text(slot)}", source=source)
    if roof not in ROOFS:
        raise HoleError(f"hole.nut_trap roof is 'bridge' or None, got {value_text(roof)}", source=source)
    if slot is not None and inset is None:
        raise HoleError("a slotted nut trap is a captive nut, buried: give inset=, how far below the face its pocket "
                        "starts (the bore runs to it)", source=source)
    if slot is None and inset is not None:
        raise HoleError("hole.nut_trap inset= is for a slotted trap: an unslotted buried pocket cannot take its nut; "
                        "give slot=, or drop inset", source=source)
    bore = clearance(bolt, fit)
    wall = bore.segments[-1]
    head = ()
    if inset is not None:
        inset = require(inset, "length", "hole.nut_trap inset", source)
        if not inset.value > 0:
            raise HoleError(f"hole.nut_trap inset must be positive, got {inset}", source=source)
        head = (Segment("circle", wall.d, inset, label=f"bore to the pocket ({who})", note=wall.note),)
    pocket = Segment("hex", bolt.nut_af, depth, role="pocket", allowance="nut",
                     label=f"pocket ({nut}, {bolt.nut_af} across flats, {depth} deep)",
                     note=f"the nut's {bolt.nut_af} across flats")
    sizes = ISO_4032 if metric else f"{who}'s hex nut, across flats and height: the catalog's (aicad catalog {who})"
    sources = (sizes, NUT_PLAY, NUT_DEEP, *bore.sources, *((SUPPORTED,) if roof else ()))
    call = (f"hole.nut_trap({who}" + (f", depth={_py(depth)}" if depth != bolt.nut_h + NUT_DEPTH else "")
            + (f", slot={slot!r}" if slot else "") + (", roof=None" if roof is None else "")
            + (f", inset={_py(inset)}" if inset is not None else "") + (f", fit={fit!r}" if fit != "normal" else "")
            + ")")
    return HoleSpec("nut_trap", bolt, bore.fit, (*head, pocket, wall), sources=sources, call=call, slot=slot,
                    roof=roof, inset=inset)


LIP_TYPICAL = ("a linear bearing's retaining lip midway between its rod and its outside (typical: no maker gives a "
               "housing shoulder for an LM bushing; the outer sleeve's end bears on it)")


def _bearing_of(item):
    """A bought-in part (the mech kit's LinearBearing or BallBearing) as its spec; anything else as given."""
    from aicad.core.part import Part

    spec = getattr(item, "spec", None) if isinstance(item, Part) else None
    return spec if spec is not None else item


def _lip(item, shoulder, who: str, source) -> tuple[Quantity, str]:
    """The lip's diameter for `shoulder` (True: the item's own; a length: given) and its source."""
    from aicad.kits.mech.catalogue.data import BALL_BEARINGS, SHIELDED_BALL_BEARINGS, BallBearingSpec, LinearBearingSpec

    if shoulder is True:
        if isinstance(item, LinearBearingSpec):
            return (item.bore + item.od) / 2, LIP_TYPICAL
        if not isinstance(item, BallBearingSpec):  # a catalog Bearing: its mech kit twin's shoulders
            item = next((b for b in (*BALL_BEARINGS.values(), *SHIELDED_BALL_BEARINGS.values())
                         if (b.bore, b.od, b.width) == (item.bore, item.od, item.width)), None)
            if item is None:
                raise HoleError(f"hole.bore {who}: no shoulder data for this bearing; give the lip's diameter, "
                                "shoulder=20*mm", source=source)
        # a shielded 688 (its name ends ZZ, 5mm wide) has its own Da max; every other spec is the open bearing, and a
        # 2Z/2RS one of the same number (ball_bearing("608ZZ") is the open spec) is told apart only by shoulder=<lip>
        shielded = item.name.endswith("ZZ") and item.housing_shoulder_shielded is not None
        value = item.housing_shoulder_shielded if shielded else item.housing_shoulder
        if value is None:  # the 695 and F695 (G2b) have no sourced shoulders
            raise HoleError(f"hole.bore {who}: {item.name} has no sourced housing shoulder; give shoulder=<the lip's "
                            "diameter>, shoulder=11*mm", source=source)
        note = ("the shielded bearing's housing shoulder" if shielded else "the open bearing's housing shoulder")
        more = "" if shielded else " (a 2Z/2RS bearing's is smaller: give shoulder=<lip> for it)"
        return Quantity(value.value, "length"), f"{note}, {value.source} (Da max){more}"
    lip = require(shoulder, "length", "hole.bore shoulder", source)
    if not item.bore.value < lip.value < item.od.value:
        raise HoleError(f"hole.bore shoulder= lip {lip} must lie between the bore ({item.bore}) and the outside "
                        f"({item.od})", source=source)
    return lip, "the lip's diameter given"


def bore(shaft, fit: str = "snug", shoulder=None, flat: str | None = None) -> HoleSpec:
    """A hole a shaft or bearing fits in (M6a spec §1, D1 §2): a `Shaft` (a D-shaft's flat too), a `Bearing` (its
    OD; the mech kit's ball bearings too, by spec, `B608`, or number, `"608"`), a linear bearing (`LM8UU`, or the mech kit's `LinearBearing`) or a
    diameter (`6*mm`), at `fit` `"press"`, `"snug"` or `"slide"`. On FDM the bore is the shaft plus the fit's own
    allowance (0.1, 0.25, 0.4mm), on the flat too: never smaller than the shaft, so `no_interference` passes.
    Machined, the shaft's nominal size, the fit an ISO 286 class (H7) in the metadata. `shoulder=True` (a bearing's
    own lip: a ball bearing's housing shoulder, NSK's Da max, the open bearing's but for the shielded 688ZZ; a linear
    bearing's, typical; on FDM the opening is that + [fits] hole) or a lip's diameter leaves
    a retaining lip at the far end: the seat as deep as the bearing is long, the lip through, its thickness checked
    (`under seat`, the profile's min_wall). A D-shaft's flat faces +v of the drilled face, which a turned sketch
    flips; `flat="+y"` pins it: the part's own `"+x"` to `"-z"` (the part of that direction lying in the drilled
    face's plane, so a turned sketch leaves it) or the face's `"+u"`, `"-u"`, `"+v"`, `"-v"` (as a nut trap's `slot=`)."""
    from aicad.kits.mech.catalogue.data import LinearBearingSpec

    source = caller_source()
    if not isinstance(fit, str) or fit not in BORE_FITS:
        raise HoleError(f"hole.bore fit is 'press', 'snug' or 'slide', got {value_text(fit)}", source=source)
    if flat is not None and flat not in FLATS:
        raise HoleError(f"hole.bore flat is '+u', '-u', '+v' or '-v' (the drilled face's frame) or '+x', '-x', '+y', "
                        f"'-y', '+z' or '-z' (the part's own axes), got {value_text(flat)}", source=source)
    shaft = _bearing_of(shaft)
    if isinstance(shaft, str):  # a ball bearing by its number, as BallBearing("608") takes it
        from aicad.kits.mech.catalogue.data import ball_bearing

        try:
            shaft = ball_bearing(shaft)
        except AicadError as err:
            raise CatalogError(f"hole.bore: expected a shaft like D_SHAFT_6, a bearing like BEARING_608, B608 or LM8UU, "
                               f"a ball bearing's number like \"608\", or a diameter like 6*mm, got {shaft!r}: "
                               f"{err.message}", source=source) from None
    bearing = isinstance(shaft, (Bearing, LinearBearingSpec))
    if shoulder is not None and shoulder is not True and not isinstance(shoulder, Quantity):
        raise HoleError(f"hole.bore shoulder= is True or a lip's diameter, got {value_text(shoulder)}", source=source)
    if isinstance(shaft, Shaft):
        d, across, who, sources = shaft.d, shaft.flat, _name(shaft), (shaft.source, QIDI)
    elif bearing:
        d, across, who, sources = shaft.od, None, f"{_name(shaft)}'s outside", (QIDI,)
    elif isinstance(shaft, Quantity):
        d = require(shaft, "length", "hole.bore diameter", source)
        if not d.value > 0:
            raise HoleError(f"hole.bore diameter must be positive, got {d}", source=source)
        across, who, sources = None, _py(d), (QIDI,)
    else:
        raise CatalogError(f"hole.bore: expected a shaft like D_SHAFT_6, a bearing like BEARING_608 or LM8UU, or a "
                           f"diameter like 6*mm, got {value_text(shaft)}", source=source)
    if flat is not None and across is None:
        raise HoleError("hole.bore flat= aims a D-shaft's flat (D_SHAFT_6): a round bore or a bearing's has none",
                        source=source)
    if shoulder is not None and not bearing:
        raise HoleError("hole.bore shoulder= is for a bearing (a ball bearing or a linear bearing): a shaft's or a "
                        "diameter's bore has no lip; drill a smaller Holes() under it", source=source)
    name = _name(shaft) if bearing or isinstance(shaft, Shaft) else who
    if shoulder is not None:
        call = f"hole.bore({name}" + (f', fit="{fit}"' if fit != "snug" else "") + \
            (", shoulder=True" if shoulder is True else f", shoulder={_py(shoulder)}") + ")"
        lip, lip_source = _lip(shaft, shoulder, who, source)
        deep = shaft.width
        segments = (Segment("circle", d, deep, role="seat", allowance=fit, label=f"bearing seat ({who}, {fit}, "
                            f"{mm_text(deep.value)} deep)"),
                    Segment("circle", lip, None, label="shoulder lip", note=lip_source))
        return HoleSpec("bore", shaft, fit, segments, checks=(CheckSpec("under seat", why="the lip"),),
                        sources=(*sources, lip_source), call=call)
    call = f"hole.bore({name}" + (f", fit={fit!r}" if fit != "snug" else "") + \
        (f", flat={flat!r}" if flat is not None else "") + ")"
    segment = Segment("d" if across is not None else "circle", d, None, flat=across, allowance=fit,
                      label=f"{'D-bore' if across is not None else 'bore'} ({who}, {fit})", flat_toward=flat)
    return HoleSpec("bore", shaft, fit, (segment,), sources=sources, call=call)


def panel(part: PanelPart) -> HoleSpec:
    """A panel-mount part's hole (M6a spec §1): its maker's `hole_d` (with its anti-rotation flat, a D), through;
    on FDM plus `[fits] hole`. Checks: `panel`, the wall's thickness at the hole within `panel_min` to
    `panel_max`."""
    source = caller_source()
    if not isinstance(part, PanelPart):
        raise CatalogError(f"hole.panel: expected a panel part like PANEL_M8, got {value_text(part)}", source=source)
    who = _name(part)
    segment = Segment("d" if part.flat is not None else "circle", part.hole_d, None, flat=part.flat,
                      label=f"panel hole ({who})")
    check = CheckSpec("panel", part.panel_min, part.panel_max, why=f"{who}'s panel")
    return HoleSpec("panel", part, None, (segment,), checks=(check,), sources=(part.source, FDM_HOLE),
                    call=f"hole.panel({who})")


CLAMP_DEPTH = 0.5 * mm  # assumed: how far a belt clamp's slot runs past the belt's width (G2b)
CLAMP_PLAIN = 16 * mm  # a plain slot's default length: eight teeth (G2b; Polytech's six at least)
TEETH_ON = {"u": ("+v", "-v"), "v": ("+u", "-u")}


def belt_clamp(width: Quantity = 6 * mm, teeth=8, *, length: Quantity | None = None, along: str = "u",
               teeth_on: str | None = None) -> HoleSpec:
    """A printed clamp for a GT2 belt's end (G2b spec §2): a slot drilled into the face, `along` its u or v, as deep
    as the belt is wide + 0.5mm (assumed), as wide as the belt is thick (1.38mm, NopSCADlib) + `[fits] clearance`; with
    `teeth` (default 8: a printed clamp's 8 to 10, Polytech's six at least) ridges 0.75mm tall and 1mm wide at the 2mm
    pitch on its `teeth_on` wall (default "-v", or "-u" along v) that the belt's teeth drop between; `teeth=False` a
    plain slot `length` long (default 16mm) for a screwed plate. A port on it (`self.port("clamp_a", self.clamp_a)`)
    is a `mech.Belt` end: the belt leaves the slot's end that faces its next wrap, on its pitch line,
    `clamp_pitch_offset` from the slot's centre line away from the ridged wall (the belt centred in its play), on its
    mid-plane (`CLAMP_DEPTH` + half its width below the face)."""
    from aicad.kits.mech.catalogue.drive_data import CLAMP_PRINTED, CLAMP_TEETH, POLYTECH, gt2_belt

    source = caller_source()
    belt = gt2_belt(require(width, "length", "hole.belt_clamp width", source))
    if teeth is False:
        L = CLAMP_PLAIN if length is None else require(length, "length", "hole.belt_clamp length", source)
        if not L.value > 0:
            raise HoleError(f"hole.belt_clamp length must be positive, got {L}", source=source)
        count = None
    elif isinstance(teeth, int) and not isinstance(teeth, bool) and teeth >= 1:
        if length is not None:
            raise HoleError("hole.belt_clamp length= is a plain slot's (teeth=False); a toothed one is its teeth x "
                            "2mm long", source=source)
        count, L = teeth, teeth * Quantity(belt.pitch.value, "length")
    else:
        raise HoleError(f"hole.belt_clamp teeth is a whole number of teeth, one or more (default {CLAMP_TEETH}: six "
                        f"at least to hold the belt, Polytech) or False for a plain slot, got {value_text(teeth)}",
                        source=source)
    if along not in TEETH_ON:
        raise HoleError(f"hole.belt_clamp along is 'u' or 'v' (the drilled face's axis it runs along), got "
                        f"{value_text(along)}", source=source)
    wall = TEETH_ON[along][1] if teeth_on is None else teeth_on
    if wall not in TEETH_ON[along]:
        raise HoleError(f"hole.belt_clamp teeth_on is {' or '.join(repr(w) for w in TEETH_ON[along])} for a slot "
                        f"along {along}, got {value_text(teeth_on)}", source=source)
    depth = Quantity(belt.width.value, "length") + CLAMP_DEPTH
    thick = Quantity(belt.thickness.value, "length")
    slot = Segment("rect", thick, depth, role="clamp", allowance="clamp",
                   label=f"slot ({mm_text(L.value)} long, {mm_text(depth.value)} deep)",
                   note=f"the GT2 belt's {mm_text(thick.value)} thickness (NopSCADlib)")
    what = f"{count} teeth: ridges 0.75mm x 1mm at the 2mm pitch (typical)" if count else "a plain slot"
    sources = (f"{what}; engaged six teeth at least: {POLYTECH}", f"a printed clamp's 8 to 10 teeth: {CLAMP_PRINTED}",
               "the slot 0.5mm deeper than the belt is wide (assumed)")
    args = [f"width={_py(belt.width)}"] if belt.width.value != 6 else []
    if teeth is False:
        args.append("teeth=False")
        if length is not None:
            args.append(f"length={_py(L)}")
    elif teeth != CLAMP_TEETH:
        args.append(f"teeth={teeth}")
    if along != "u":
        args.append(f"along={along!r}")
    if teeth_on is not None:
        args.append(f"teeth_on={wall!r}")
    return HoleSpec("belt_clamp", belt, None, (slot,), sources=sources, call=f"hole.belt_clamp({', '.join(args)})",
                    teeth=count, clamp_length=L, along=along, teeth_on=wall)


def clamp_axes(spec: HoleSpec, u, v) -> tuple[tuple, tuple, int]:
    """`(a, c, side)` of a belt clamp drilled on a face with axes `u`, `v` (3-vectors): `a` along the slot, `c` across
    it (a x c = n), `side` the ridged wall's (+1: at +c, -1: at -c). The kernel's tool and the belt's exits
    (`kits.mech.kernel.belts.end_exits`) both read it, so the cut and the belt's line cannot part."""
    a, c = (tuple(u), tuple(v)) if spec.along == "u" else (tuple(v), tuple(-x for x in u))
    side = -1 if spec.teeth_on in ("-v", "+u") else 1  # along v, c is -u: "+u" is the -c wall
    return a, c, side


def clamp_pitch_offset(spec: HoleSpec) -> float:
    """How far (mm) a clamp's belt's pitch line lies from its slot's centre line, away from the ridged wall: the belt
    centred in its play, its tooth tips half its thickness from the centre, the pitch line 1.004mm over them."""
    belt = spec.item
    return belt.pitch_height.value - belt.thickness.value / 2
