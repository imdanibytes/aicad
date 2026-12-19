"""The numbers a clip's mount and its checks rest on (W2 spec §3, §5 to §7), each with its source: the feature a host's
process makes of a clip's mount window (a hole at the window's middle, a back pocket leaving the panel's thickest web,
an insert, a tap, a nut behind sheet, a T-nut, a printed tie slot), the screw a clip's hole takes. Pure Python:
arithmetic only; the kernel draws the feature (`aicad.cables.kernel.clip_bodies`)."""
import math
from dataclasses import dataclass, field

from aicad.cards._core import Source
from aicad.cables.clip_catalogue import article
from aicad.core.sources import Factor
from aicad.process import is_printed

AICAD_MIDDLE = Source("aicad's own mount sizing", "a push mount's hole at its window's middle (a nominal where only "
                      "one is published), the web at the panel's maximum where the wall is thicker", "typical",
                      note="the middle leaves the most margin both ways in a window 0.3-0.9mm wide; the thickest web "
                           "the anchor takes makes the strongest printed host (W2 spec, Decisions)")
AICAD_SHEET = Source("aicad's reading of sheet", "a CNC part whose wall at the mount is 3mm or thinner is sheet: a "
                     "nut behind, not a thread (1-3mm holds 2 to 6 turns of M3, only 3mm reaches 1·d)", "typical",
                     note="aicad has no sheet process (W2 spec §3); the turns are derived at ISO coarse pitch")
NORD_LOCK = Source("Nord-Lock, thread engagement in a tapped hole", "about 1·d in steel, 2·d in aluminium", "public",
                   url="https://www.nord-lock.com/insights/bolting-tips/2015/the-experts-thread-engagement-in-a-tapped-"
                       "hole/", note="the repo's screw_fits asks 1·d: the steel figure, a floor in aluminium")
PRUSAMENT_PETG = Source("Prusament PETG TDS (2021-10)", "interlayer adhesion 18 ± 4 MPa, in the layer plane 47 MPa",
                        "maker", url="https://prusament.com/wp-content/uploads/2022/10/"
                                     "PETG_Prusament_TDS_2021_10_EN.pdf")
HT_BLIND = Source("HellermannTyton 157-00169 fir tree spec sheet", "the disc covers the hole; the tree also fits threaded "
                  "blind holes", "maker",
                  url="https://assets.testequity.com/te1/Documents/pdf/hellermann_tyton/Hellermann_157-00169_Fir-Tree-"
                      "Mount-Cable-Tie_Spec_Sheet.pdf",
                  note="a fir tree grips the hole's wall; a push button or an arrowhead snaps behind a panel")
AICAD_LEG = Source("aicad's own tie-slot factor", "a printed tie slot's bridge holds 4 x its tie's loop strength",
                   "typical", note="assumed: no pull-out test of a printed tie slot is published (the research)")
AICAD_BRIDGE = Source("aicad's own bridge floor", "a printed tie slot's bridge at least 2mm thick", "typical",
                      note="assumed: five 0.4mm perimeters; thicker where its legs need it")
AICAD_FLOOR = Source("aicad's own floor under a tie slot", "1mm of the host left under a printed tie slot's channel",
                     "typical", note="assumed: no printed tie slot's drawing was read; it keeps the channel from "
                                     "breaking through the host's back face")
AICAD_FACING = Source("aicad's own reading of how a face prints", "a face whose normal is within about 45deg of the "
                      "print's Z (|cos| over 0.7) prints up or down: a hole in it runs along Z, a bridge on it is "
                      "pulled across its layers; one whose normal points down within about 8deg (cos under -0.99) "
                      "lies on the bed", "typical",
                      note="assumed: aicad's own thresholds; no source read gives one")

FDM_BRIDGE = Source("aicad's fdm guide: bridge (a flat roof)", "up to about 10mm with ordinary settings, longer with "
                    "good cooling", "typical", note="designing-for-fdm skill, resources/numbers.md; the figure the lints "
                    "leave a teardrop's clip and a clip's mount roof by (`kernel.holes.CLIP_BRIDGE_MAX`)")

SHEET_MAX = Factor(3.0, AICAD_SHEET)  # mm: a CNC wall this thin or under is sheet
BRIDGE_SPAN = Factor(10.0, FDM_BRIDGE)  # mm: a printed roof this wide or under is a bridge the lints leave alone
NELCO_SLOT = Source("Nelco cable tie mounts, with aicad's allowance", "a moulded slot the tie plus 0.2mm wide and 0.3mm "
                    "high (Nelco's 4.8 x 1.5 for a standard tie), plus `[fits] hole` 0.2mm each way", "maker",
                    url="https://www.nelcoproducts.com/product/cable-tie-mounts-8-screw/",
                    note="derived: Nelco's margin plus aicad's printed-hole allowance (W2 spec §3)")

SLOT_WIDE = Factor(0.4, NELCO_SLOT)  # mm: a printed tie slot is the tie's width plus this ...
SLOT_HIGH = Factor(0.5, NELCO_SLOT)  # ... and its thickness plus this
LEG_FACTOR = Factor(4.0, AICAD_LEG)
ACROSS_LAYERS = Factor(18.0, PRUSAMENT_PETG)  # MPa: a bridge pulled along the print's Z
IN_PLANE = Factor(47.0, PRUSAMENT_PETG)  # MPa: pulled in the layer plane
BRIDGE_MIN = Factor(2.0, AICAD_BRIDGE)  # mm
UNDER_CHANNEL = Factor(1.0, AICAD_FLOOR)  # mm under a tie slot's channel
UPRIGHT = Factor(0.7, AICAD_FACING)  # |cos| of a face's normal to the print's Z over this: it prints up or down
ON_BED = Factor(0.99, AICAD_FACING)  # cos under minus this: the face lies on the bed
TAP_DEPTH = Factor(2.0, NORD_LOCK)  # x d: a tapped hole's thread where the wall gives it (aluminium's figure)
SCREW_SIZES = ("M2", "M2_5", "M3", "M4", "M5", "M6", "M8")  # the catalogue's metric screws, smallest first
GLENAIR = Source("Glenair wire bundle diameter calculator", "N equal wires make d·f(N): f 2.0 for 2, 2.2 for 3, 2.4 for "
                 "4, 3.0 for 7, 4.0 for 10; mixed sizes the count-weighted mean diameter times f(N)", "maker",
                 url="https://www.glenair.com/circular-connector-backshells-and-accessories/"
                     "wire-bundle-diameter-calculator/")
BUNDLE_FIT = Source("the research's fit to Glenair's table", "D = 1.25·√(Σd²): within 1.6% under and 10% over the "
                    "table for N ≥ 3, the conservative one when sizes differ widely", "typical",
                    note="derived (the research); for 3 to 10 cables the larger of it and the table is taken")
GLENAIR_F = {1: 1.0, 2: 2.0, 3: 2.2, 4: 2.4, 7: 3.0, 10: 4.0}
CLOSED = Factor(1.25, BUNDLE_FIT)


def _bundle_of(ods: list) -> float:
    """Glenair's form for exactly these cables: one its own d; two side by side d̄·2.0; 3 to 10 the larger of f(N)·d̄
    (where the table gives N) and 1.25·√(Σd²); over 10 the closed form."""
    n = len(ods)
    mean = sum(ods) / n
    closed = CLOSED.value * math.sqrt(sum(d * d for d in ods))
    if n <= 2:
        return GLENAIR_F[n] * mean
    table = GLENAIR_F.get(n) if n <= 10 else None
    return max(table * mean, closed) if table is not None else closed


def bundle_d(ods) -> float:
    """mm: the diameter of cables of `ods` (mm) tied together (W2 spec §5, Glenair): `_bundle_of` the thickest m of them
    at its largest over m, so a bundle is never thinner than part of it (the fuzz profile: Glenair's mean form makes
    3 + 3 + 2mm 5.87mm, under the 6.0mm of its two 3mm cables). 9.0 + 7.0 + 7.0mm make 16.9mm; 9.0 + 7.0 16.0mm."""
    ods = sorted((float(d) for d in ods), reverse=True)
    return max((_bundle_of(ods[:m]) for m in range(1, len(ods) + 1)), default=0.0)


def span_lane(d: float, ends, D: float, turn: float) -> float:
    """mm: how much longer a member of od `d` may run on a free span than the bundle's axis it is laid on (W2 spec §5,
    never short; the final review's Important 1): (D_end - d)/2 at each end in a clip it shares (`ends`: those clips'
    bundles' D; it may change lane there, at most that), plus (D - d)/2 per radian of the span's arcs (`turn`, rad;
    `D` the bundle the span itself carries, `d` on a span of its own: nothing), the outer lane round each arc, at
    R + (D - d)/2, whichever way it turns. 9 + 7mm (D 16) on a U-turn between two shared clips: 4.5·(2 + π) for the
    7mm cable."""
    return sum(max(e - d, 0.0) / 2 for e in ends) + max(D - d, 0.0) / 2 * turn


@dataclass(frozen=True)
class Cyl:
    """A cylinder in the clip's frame (its origin on the host's face, +z out of it): `d` across, from `top` down to
    `bottom` (z, mm), along z."""

    d: float
    top: float
    bottom: float


@dataclass(frozen=True)
class Block:
    """A box in the clip's frame: `centre` (x, y, z) and `size` (along x, y, z), mm."""

    centre: tuple
    size: tuple


@dataclass(frozen=True)
class Mount:
    """A clip's mount in its host (W2 spec §3): `shapes` to cut (`Cyl`s and `Block`s; none: no feature), `words` what it
    is ("a 6.6mm hole and a 10.9mm pocket from the back leaving a 3.5mm web"), `buy` ((item, count), ...) the screws,
    nuts and inserts it needs and `kinds` each one's kind (`KINDS`: the cut list's unit, never guessed from a name: an
    HNTT5-3 is a T-nut), `thread` a screw's length past the clip's base its mount takes, `(least, most or None, why)`
    mm (None: the hole goes through, nothing stops the tip), `web` the panel it leaves (push: the wall at the hole),
    `engagement` a screw's thread (mm) and `screw` its name, `refused` why the host can't take it (a `bad-clip`
    message), `warn` a warning's code and words, `leg` a tie slot's (section mm², need mm²)."""

    shapes: tuple = ()
    words: str = ""
    buy: tuple = ()
    kinds: dict = field(default_factory=dict)
    thread: tuple | None = None
    web: float | None = None
    hole: float | None = None
    engagement: float | None = None
    screw: str | None = None
    refused: str | None = None
    warn: tuple | None = None
    leg: tuple | None = None
    extra: dict = field(default_factory=dict)


def screw_for(spec) -> str | None:
    """The screw a clip's fixing hole takes: the maker's (`spec.screw`), else the largest catalogue metric screw whose
    ISO 273 close clearance fits in the hole (MB4A's 4.0mm takes M3; Richco N-6's 4.37mm an M4); None: no hole."""
    if spec.screw:
        return spec.screw
    if spec.fixing is None:
        return None
    from aicad.fastener.thread_sizes import clearances

    fits = [n for n in SCREW_SIZES if clearances(n.replace("_", "."))["close"] <= spec.fixing.value + 1e-9]
    return fits[-1] if fits else None


def tie_slot(width: float, thickness: float) -> tuple[float, float]:
    """A printed tie slot's drawn size (along the cable, across it), mm: the tie plus Nelco's margin and `[fits] hole`
    (+0.4mm wide, +0.5mm high): 2.9 x 1.5 for a 2.5 x 1.0 tie, 5.0 x 1.7 for the T50R's 4.6 x 1.2."""
    return round(width + SLOT_WIDE.value, 6), round(thickness + SLOT_HIGH.value, 6)


def leg_need(loop: float, across_layers: bool) -> float:
    """mm²: the section each leg of a printed tie slot's bridge needs, 4 x the tie's loop strength over PETG's strength
    (18 MPa across layers, 47 in the layer plane): 50 and 19.1mm² for the T50R's 225N."""
    sigma = (ACROSS_LAYERS if across_layers else IN_PLANE).value
    return LEG_FACTOR.value * loop / sigma


def blind_from(spec) -> float:
    """mm: the wall a push mount's panel and its envelope behind it fill (the panel's maximum plus the envelope's
    depth); a wall deeper takes a fir tree's blind hole (a row that grips a hole's wall), a wall up to it gets the
    back pocket, whatever the row."""
    return spec.panel[1].value + spec.behind[1].value


def blind_walls() -> dict:
    """{fir tree row: the wall (mm) it must exceed to take a blind hole instead of a back pocket}, read from the rows:
    the lint and `aicad help clips` quote it."""
    from aicad.cables.clip_catalogue import CLIPS

    return {n: blind_from(c) for n, c in CLIPS.items() if c.grips_wall}


def mount_plan(spec, fix: str | None, tie, process: str, wall: float, *, slot: float | None = None,
               allowance: float = 0.0, across_layers: bool = True, bundle: float = 0.0, suggest: bool = True,
               case: "ClipCase | None" = None) -> Mount:
    """The feature a clip of `spec` (fixed by `fix`, with `tie`, a `TieSpec` or None) makes in a host of `process`
    ("fdm", "cnc", "sls", "none") whose wall under the clip is `wall` mm (along −n); `slot` the host's slot width when
    it is a T-slot extrusion (else None); `allowance` the printed-hole allowance (`[fits] hole`); `across_layers`
    whether the face prints up (a tie slot's bridge is pulled across its layers); `bundle` the bundle's D (a tie slot's
    two slots sit that far apart). W2 spec §3's table, a row per family, a column per process. A refusal names the
    catalogue rows that pass this very case (`offer`), never `spec` itself, chosen by `case` where the caller has it
    (the kernel's, with the host's face, temperature and load: W2 fix D), else by these arguments; `suggest=False`
    names none (`passes` asks whether a row's plan is refused, not what to do instead)."""
    from aicad.catalog import data as cat
    from aicad import hole
    from aicad.hole.checks import min_engagement

    case = case if case is not None else ClipCase(process, wall, slot, allowance, across_layers, bundle)

    def say(*groups, before=()):
        if not suggest:
            return ", ".join(before) or "another row"
        return offer(case, *groups, before=before, not_=(spec.name,))

    family = spec.family
    fdm = is_printed(process)
    sheet = not fdm and slot is None and wall <= SHEET_MAX.value + 1e-9
    where = ("a T-slot extrusion" if slot is not None else "a printed part" if fdm else
             f"sheet ({wall:g}mm: 3mm or under)" if sheet else f"a {process} part")
    screwed = family in ("screw_base", "p_clip") or fix in ("screw", "both")
    if family == "push":
        if slot is not None:
            return Mount(refused=f"{spec.name} is a push mount, and {where} takes none: " + say(
                ("a T-slot clip for its slot", {"families": ("t_slot",)}),
                ("a clip screwed into a T-nut", {"families": SCREWED, "fix": "screw"}),
                ("an adhesive base", {"families": ("adhesive_base",)})))
        lo, hi = spec.panel
        if lo is not None and wall < lo.value - 1e-9:
            return Mount(refused=f"the wall under {spec.name} is {wall:g}mm, under its {lo.value:g}mm panel minimum "
                                 f"({lo.source.title}): " + say(
                                     (f"a push mount whose window takes {wall:g}mm", {
                                         "families": ("push",), "where": lambda c: c.panel[0] is not None or
                                         wall >= c.panel[1].value - 1e-9}),  # never an unpublished minimum
                                     ("an adhesive clip", {"families": ("adhesive_clip",)}),
                                     before=("a thicker boss there",)))
        h0, h1 = spec.hole
        middle = h1.value if h0 is None else (h0.value + h1.value) / 2
        d = middle + (allowance if fdm else 0.0)
        web = min(wall, hi.value)
        words = f"a {d:g}mm hole ({middle:g}, its window's middle{f', + {allowance:g}mm [fits] hole' if fdm else ''})"
        reach = blind_from(spec)  # its envelope behind the face: a wall deeper is a blind hole
        if wall > reach + 1e-9:
            if not spec.grips_wall:
                return Mount(refused=f"the wall under {spec.name} is {wall:g}mm, deeper than its {hi.value:g}mm panel "
                                     f"and the {spec.behind[1].value:g}mm behind it; it snaps behind a panel, and a "
                                     f"fir tree fits a blind hole ({HT_BLIND.title}): " + say(
                                         ("a fir tree", {"families": ("push",), "where": lambda c: c.grips_wall}),
                                         before=(f"a pocket from the back {wall - hi.value:g}mm deep",)))
            return Mount((Cyl(d, 0.0, -reach),), words + f", blind, {reach:g}mm deep (a fir tree fits a blind hole: "
                                                         f"{HT_BLIND.title})", web=hi.value, hole=d,
                         extra={"blind": reach})
        shapes = [Cyl(d, 0.0, -wall)]
        if wall > hi.value + 1e-9:
            across = spec.behind[0].value
            shapes.append(Cyl(across, -hi.value, -wall))
            words += (f" and a {across:g}mm pocket {'printed into' if fdm else 'counterbored up from'} the back face, "
                      f"{wall - hi.value:g}mm deep, leaving a {web:g}mm web (its panel's maximum)")
        else:
            words += f" through the {wall:g}mm wall"
        return Mount(tuple(shapes), words, web=web, hole=d)
    if family == "tie_slot":
        if not fdm:
            return Mount(refused=f"a TIE_SLOT is printed, and {where} is not: " + say(
                ("a screwed base", {"families": ("screw_base", "adhesive_base"), "fix": "screw"}),
                ("an adhesive base", {"families": ("adhesive_base",)})))
        sw, st = tie_slot(tie.width.value, tie.thickness.value)
        need = leg_need(tie.loop.value, across_layers) if tie.loop is not None else None
        gap = bundle + sw  # the two slots' centres, across the cable: a bundle's width apart, edge to edge
        span = gap - st  # the bridge across, between the slots: held along its two sides by the host (its legs)
        bridge = max(BRIDGE_MIN.value, (need / span) if need is not None else 0.0)
        room = wall - st - UNDER_CHANNEL.value
        if room < BRIDGE_MIN.value - 1e-9:
            return Mount(refused=f"the wall under the tie slot is {wall:g}mm: its {BRIDGE_MIN.value:g}mm bridge, "
                                 f"{st:g}mm channel and {UNDER_CHANNEL.value:g}mm under it ({AICAD_FLOOR.title}) "
                                 f"need {BRIDGE_MIN.value + st + UNDER_CHANNEL.value:g}mm: " + say(
                                     ("an adhesive clip", {"families": ("adhesive_clip",)}),
                                     ("an adhesive base", {"families": ("adhesive_base",)}), before=("a boss there",)))
        bridge = min(bridge, room)
        y = gap / 2
        shapes = (Block((0.0, -y, -(bridge + st) / 2), (sw, st, bridge + st)),
                  Block((0.0, y, -(bridge + st) / 2), (sw, st, bridge + st)),
                  Block((0.0, 0.0, -(bridge + st / 2)), (sw, gap + st, st)))
        section = bridge * span
        warn = None
        if need is not None and section < need - 1e-9:
            warn = ("clip-printed", f"its bridge's legs are {section:.3g}mm² each, under the {need:.3g}mm² 4 x "
                                    f"{tie.loop.value:g}N needs ({LEG_FACTOR.source.title}): a thicker host there")
        words = (f"two {sw:g} x {st:g}mm slots {gap:g}mm apart, a {bridge:.3g}mm bridge over a {st:g}mm channel")
        return Mount(shapes, words, leg=(section, need), warn=warn, extra={"slot": (sw, st), "bridge": bridge})
    if family == "t_slot":
        if slot is None:
            return Mount(refused=f"{spec.name} pushes into a T-slot extrusion's slot: {where} takes " + say(
                ("an adhesive base", {"families": ("adhesive_base",)}),
                ("a screwed one", {"families": ("screw_base", "adhesive_base"), "fix": "screw"})))
        return Mount((), f"pushed into the {slot:g}mm slot, no feature")
    if family == "edge":
        if slot is not None:
            return Mount(refused=f"{spec.name} grips a sheet's edge: {where} takes " + say(
                ("a T-slot clip for its slot", {"families": ("t_slot",)}),
                ("a clip screwed into a T-nut", {"families": SCREWED, "fix": "screw"}),
                ("an adhesive base", {"families": ("adhesive_base",)})))
        warn = ("clip-printed", "an edge clip on a printed flange: its retention is untested (the research)") \
            if fdm else None
        return Mount((), "on the edge, no feature", warn=warn)
    if screwed:
        name = screw_for(spec)
        if name is None:
            return Mount(refused=f"{spec.name} has no fixing hole to screw through: " + say(
                ("a screw base", {"families": ("screw_base",)}),
                before=('fix="adhesive"',) if spec.adhesive is not None else ()))
        bolt = getattr(cat, name)
        d, pitch = bolt.d.value, bolt.pitch.value
        if slot is not None:
            nut = next((n for n, t in _tnuts().items() if t.slot.value == slot and t.screw.name == name), None)
            if nut is None:
                return Mount(refused=f"no catalogue T-nut takes {article(name)} {name} in {article(f'{slot:g}')} "
                                     f"{slot:g}mm slot: " + say(
                                         (f"a clip whose screw {article(f'{slot:g}')} {slot:g}mm-slot T-nut "
                                          f"takes", {"families": SCREWED, "fix": "screw"}),
                                         ("a T-slot clip for its slot", {"families": ("t_slot",)}),
                                         ("an adhesive base", {"families": ("adhesive_base",)}),
                                         before=('fix="adhesive"',) if spec.adhesive is not None else ()))
            free = _tnuts()[nut].free
            floor = _tnuts()[nut].height.value + free.value  # its tapped hole runs on to the slot's floor
            return Mount((), f"{article(name)} {name} into a {nut} T-nut in the {slot:g}mm slot",
                         buy=((name, 1), (nut, 1)), kinds={name: "screw", nut: "t-nut"},
                         thread=(ENGAGE_MIN.value * d, floor,
                                 f"at least 1·d ({SCREW_FITS.title}) into the {nut}, its tip no deeper than the "
                                 f"slot's floor, {floor:g}mm under its mouth ({free.source.title})"),
                         screw=name, engagement=None)
        if fdm:
            insert = getattr(cat, f"{name}_HEATSET", None)
            if insert is None:
                return Mount(refused=f"FDM refuses threads under M5 and aicad has no {name} heat-set insert: " + say(
                    ("a clip whose screw has one", {"families": SCREWED, "fix": "screw"}),
                    ("an adhesive base", {"families": ("adhesive_base",)}),
                    before=('fix="adhesive"',) if spec.adhesive is not None else ()))
            spec_hole = hole.insert(insert)
            r = spec_hole.resolve(process).segments[0]
            depth = min(r.length, wall)
            need, why = min_engagement(spec_hole)
            through = depth >= wall - 1e-9
            return Mount((Cyl(r.d, 0.0, -depth),), f"{article(name)} {name} heat-set insert's {r.d:g}mm hole, "
                                                   f"{depth:g}mm deep",
                         buy=((name, 1), (insert.name, 1)), kinds={name: "screw", insert.name: "insert"},
                         thread=(need.value, None if through else depth,
                                 f"at least {need.value:g}mm into the {insert.name} ({why})"
                                 + ("" if through else f", no deeper than its {depth:g}mm hole")),
                         screw=name, engagement=insert.depth.value,
                         extra={"insert": insert, "insert_depth": r.length})
        if sheet:
            clear = hole.clearance(bolt).resolve(process).segments[0].d
            nut_h = bolt.nut_h.value
            return Mount((Cyl(clear, 0.0, -wall),), f"{article(f'{clear:g}')} {clear:g}mm clearance hole for "
                                                    f"{article(name)} {name}, a nut behind ({AICAD_SHEET.title})",
                         buy=((name, 1), (f"{name} nut", 1)), kinds={name: "screw", f"{name} nut": "nut"},
                         thread=(wall + nut_h, None, f"through the {wall:g}mm sheet and its {nut_h:g}mm nut "
                                                     f"(ISO 4032)"),
                         screw=name, engagement=None)
        from aicad.process import tapping_of

        drill = d - pitch
        depth = min(TAP_DEPTH.value * d, wall)
        through = depth >= wall - 1e-9
        # a blind tap's drill runs 0.5·D past its thread (Hubs, the cnc-tap-depth rule), through where the wall left
        # under it would be thinner than Hubs' recommended wall (plastic's 1.5mm, the larger: cnc-thin-wall): the
        # tap's last full thread is at its depth (the small gaps: the router's 6mm taps were drilled 6mm): the host's
        # process's tapping, else the shop's machine's (`aicad.process.tapping_of`: the machining kit's cnc)
        relief, floor = tapping_of(process)(d)
        deep = depth + relief
        deep = wall if through or deep > wall - floor + 1e-9 else deep
        thread = ((depth, None, f"all of the {depth:g}mm wall it is tapped through") if through else
                  (ENGAGE_MIN.value * d, depth, f"at least 1·d ({SCREW_FITS.title}), no deeper than its thread, "
                                                f"tapped {depth:g}mm deep"))
        drilled = "" if through else (" in a hole drilled through" if deep >= wall - 1e-9 else
                                      f" in a hole drilled {deep:g}mm")
        return Mount((Cyl(drill, 0.0, -deep),), f"tapped {name} (a {drill:g}mm drill, d - P), {depth:g}mm of thread"
                     f"{drilled}", buy=((name, 1),), kinds={name: "screw"}, thread=thread, screw=name,
                     engagement=depth)
    return Mount((), "adhesive, no feature")  # an adhesive base or clip


KINDS = {"screw": "screws", "nut": "nuts", "t-nut": "T-nuts", "insert": "inserts"}  # a kind: its cut-list unit


def bought(spec, plan: Mount) -> tuple:
    """What `plan` (a clip of `spec`'s mount) buys, `((kind, item, count, why), ...)` (W2 spec §9): each
    item by its kind (`plan.kinds`), a screw named with its length under its head (ISO 4762). The clip's base at its
    hole, which the screw clamps, is unpublished, and at most the clip's height. Where nothing stops the tip
    (`plan.thread`'s most is None) the base is taken at that height and the shortest stock length (`aicad.hole`'s
    ISO 4762 preferred lengths) that engages all of the thread past it is named ("M3x10"): never short, its tip
    standing past the thread by up to the base's thickness more. Where something stops it (a blind tapped hole, a
    T-nut's slot floor, an insert's hole) no one length is right for every base: "length to suit", the range past the
    base given; so too where the clip gives no height (a P-clip's tab)."""
    from aicad import catalog
    from aicad.hole.checks import fitting_length

    out = []
    for item, n in plan.buy:
        kind = plan.kinds[item]
        if kind != "screw" or plan.thread is None:
            out.append((kind, item, n, f"{spec.name}'s mount: {plan.words}"))
            continue
        lo, hi, words = plan.thread
        part = "tab" if spec.family == "p_clip" else "base"
        if spec.base is not None:  # F1 (spec §1.3): the base given, its stock length by rule C
            name, why = _rule_c(spec, plan, item, lo, hi, words)
            out.append((kind, name, n, why))
            continue
        high = spec.height.value if spec.height is not None and spec.family != "p_clip" else None
        length = None if hi is not None or high is None else fitting_length(getattr(catalog, item), high, lo, None)
        if length is not None:
            out.append((kind, f"{item}x{length:g}", n,
                        f"{length:g}mm under its head: {spec.name}'s {part} at its hole is unpublished, so taken at "
                        f"its full {high:g}mm height ({spec.height.source.title}), + {lo:g}mm {words}: the "
                        f"shortest of ISO 4762's preferred lengths that takes it; a thinner {part} leaves its tip up "
                        f"to {length - lo:g}mm past the thread"))
            continue
        span = f"{lo:g}mm or more" if hi is None else f"{lo:g} to {hi:g}mm" if hi - lo > 1e-9 else f"{lo:g}mm"
        unknown = (f"{spec.name}'s {part} at its hole is unpublished" if high is None or hi is None else
                   f"{spec.name}'s {part} at its hole is unpublished (at most its {high:g}mm height)")
        out.append((kind, f"{item}, length to suit ({spec.name}'s {part} + {span})", n,
                    f"length to suit: {unknown}, so no one length is right; its length under its head is that "
                    f"{part} + {span}: {words}"))
    return tuple(out)


def _rule_c(spec, plan: Mount, item: str, lo: float, hi: float | None, words: str) -> tuple[str, str]:
    """`(item, why)`: a clip's screw past its given base (`spec.base`) by F1's rule C (`hole.checks.derived_length`):
    into its own tap, the shortest stock length engaging 2·d (aluminium's figure, which the tap is cut to:
    `TAP_DEPTH`) within the tap (a tap through the wall: the wall); else the mount's own least (`plan.thread`); else
    the longest within the cap that engages 1·d (the mount's least), short; none: length to suit, naming why."""
    from aicad import catalog
    from aicad.hole.checks import derived_length

    bolt = getattr(catalog, item)
    base = spec.base.value
    tapped = plan.engagement is not None and "insert" not in plan.extra and set(plan.kinds.values()) == {"screw"}
    cap = hi if hi is not None else (lo if tapped else None)
    target = max(lo, ENGAGE_ALU.value * bolt.d.value) if tapped else lo
    least = min(lo, ENGAGE_MIN.value * bolt.d.value) if tapped else lo  # a tap through the wall: 1·d of it at least
    n, short = derived_length(bolt, base, target, least, cap)
    given = f"the {base:g}mm base ({spec.base.source.title})"
    if n is None:
        return (f"{item}, length to suit ({spec.name}'s base + {lo:g}mm or more)",
                f"length to suit: no stock length past {given} engages {least:g}mm"
                f"{'' if cap is None else f' within {cap:g}mm'} ({words})")
    why = f"{n:g}mm under its head by rule C: {given} + {n - base:g}mm of thread ({words})"
    src = getattr(spec.base, "source", None)
    if getattr(spec.base, "typical", False) and getattr(src, "title", "given") != "given":
        # spec §6: a catalogue row's typical base says which bases the length still suits (a given one is measured)
        # to 0.01mm, inward: the ends said are bases the length suits
        lo_base = math.ceil(max(0.0, n - cap) * 100 - 1e-6) / 100 if cap is not None else 0.0
        hi_base = math.floor(min(n - least, spec.height.value if spec.height is not None else n - least) * 100
                             + 1e-6) / 100
        why += (f"; the base is typical, not the maker's: this length engages {least:g}mm or more"
                f"{'' if cap is None else f' within {cap:g}mm'} under any base from {lo_base:g} to {hi_base:g}mm "
                f"(measure it: ClipSpec.with_base)")
    if short:
        why += (f"; short: engages {n - base:g}mm of the {target:g}mm target (2·d, aluminium's: Nord-Lock), the "
                f"longest within {cap:g}mm" if cap is not None else f"; short of the {target:g}mm target")
    return f"{item}x{n:g}", why


# --- the rows a failure offers (one catalogue-driven helper) -------------------------------------------------

SCREWED = ("screw_base", "adhesive_base", "p_clip")  # the families a screw can fix (a base's fixing hole, a P-clip's)
FIXED = {"adhesive_base": "adhesive", "adhesive_clip": "adhesive", "screw_base": "screw", "p_clip": "screw"}
STUCK = ("adhesive_base", "adhesive_clip")  # the families whose footprint is stuck on (fix "adhesive" or "both")
NONE_FITS = "a ClipSpec of your own (no catalogue row takes it)"
HT_SCREWS_TOO = Source("HellermannTyton UK, self-adhesive cable tie mounts", "'If a higher load is expected we "
                       "recommend additionally securing the mount with screws'", "maker",
                       url="https://www.hellermanntyton.co.uk/competences/self-adhesive-cable-tie-mounts-and-clips")


@dataclass(frozen=True)
class ClipCase:
    """What a clip meets where it sits (W2 spec §3, §7), for its rules' verdicts (`mount_fault`, `adhesive_faults`) and
    for choosing the rows a failure offers (`passes`): the host's `process`, its `wall` under the clip (mm; None: not
    known, at a `Clip` line before the host is built: its mount is then the mount rule's to check where it sits), a
    T-slot extrusion's `slot` (else None), the printed-hole `allowance`, whether the face prints up (`across_layers`),
    the `bundle` through it (D mm, 0: none yet), the face's extent across the run (`edge`: an edge's thickness) and
    along it (`edge_along`: the edge's straight length), the host's service temperature (`temp` °C), the steady load
    (`load` g), whether a vertical span hangs from it (`hangs`), the host's `material`, `off_face` (the kernel's:
    where a footprint `along` x `across` mm at the clip's seat leaves its planar face, or None), and `up` (the cosine
    of the face's normal to the print's up: a face on the bed is -1); None where not read."""

    process: str
    wall: float | None = math.inf
    slot: float | None = None
    allowance: float = 0.0
    across_layers: bool = True
    bundle: float = 0.0
    edge: float | None = None
    temp: float | None = None
    load: float | None = None
    edge_along: float | None = None
    off_face: object = None
    hangs: bool = False
    material: str | None = None
    up: float | None = None


def default_tie(spec):
    """The tie a row takes when none is named (as `Clip` picks it): its own row's `tie`, else the widest catalogue tie
    within its G; None for a clip that holds the cable itself or comes with its own tie, or when none fits."""
    from aicad.cables.clip_catalogue import TIES

    if spec.seat == "bore" or (spec.loop is not None and spec.bundle is not None):
        return None
    if spec.tie is not None:
        return TIES.get(spec.tie.strip().upper())
    g = spec.tie_max.value if spec.tie_max is not None else math.inf
    fits = sorted((t for t in TIES.values() if t.width.value <= g + 1e-9), key=lambda t: -t.width.value)
    return fits[0] if fits else None


def _window_holds(window, D: float, opening: float | None = None) -> bool:
    """Whether a published `window` holds a `D` bundle (never over or under it): a tie a failure offers."""
    lo, hi = window
    return fit_verdict(D, None if lo is None else lo.value, hi.value, opening) not in ("over", "under")


def shapes_reach(shapes) -> tuple:
    """`(along, across)` mm: the extent of a mount's `shapes` (`Cyl`s and `Block`s, in the clip's frame) about the
    clip's seat, both ways, as a footprint centred on it."""
    along = across = 0.0
    for s in shapes:
        if isinstance(s, Cyl):
            along, across = max(along, s.d), max(across, s.d)
        else:
            along = max(along, 2 * (abs(s.centre[0]) + s.size[0] / 2))
            across = max(across, 2 * (abs(s.centre[1]) + s.size[1] / 2))
    return along, across


def mount_fault(spec, fix: str | None, plan: Mount, case: ClipCase) -> tuple | None:
    """`(cause, facts)`: the first reason `cables_ok`'s mount rule fails a clip of `spec`, fixed by `fix`, whose mount
    where it meets `case` is `plan` (`mount_plan`'s there); None: it passes. The one predicate the rule
    (`kernel.clip_checks._mount`, which words each cause and its fix) and the rows a failure offers (`passes`) read
    (an offered row never fails the rule it is offered for). The causes, in order:

    - "slot": a T-slot clip off its slot (`got`: the host's slot, None: no extrusion);
    - "refused": the host can't take its mount (`plan.refused`, its `why`);
    - "feature": its holes, pockets or slots run off the face (`where`; the cut would break through the host's side,
      or split it), read where `case.off_face` is given;
    - "engagement": a tapped or inserted screw's thread under 1·d (`got`, `need`; SCREW_FITS);
    - "insert": a heat-set insert deeper than the wall (`insert`, `need`);
    - "footprint": an adhesive footprint off its planar face (`where`; 3M: the tape 'will not flow to fill gaps'),
      read where `case.off_face` is given (the kernel's seat);
    - "edge": an edge clip's edge outside its window (`got`, None: no edge read);
    - "edge-short": the edge stands under the clip's height, or runs straight under its width."""
    family = spec.family
    if family == "t_slot" and (case.slot is None or abs(case.slot - spec.slot.value) > 1e-9):
        return "slot", {"got": case.slot}
    if plan.refused is not None:
        return "refused", {"why": plan.refused}
    if plan.shapes and case.off_face is not None:
        where = case.off_face(*shapes_reach(plan.shapes))
        if where:
            return "feature", {"where": where}
    if plan.screw is not None and plan.engagement is not None:
        from aicad import catalog

        need = ENGAGE_MIN.value * getattr(catalog, plan.screw).d.value
        if plan.engagement < need - 1e-9:
            return "engagement", {"got": plan.engagement, "need": need}
        insert = plan.extra.get("insert")
        if insert is not None and case.wall is not None and plan.extra["insert_depth"] > case.wall + 1e-9:
            return "insert", {"insert": insert, "need": plan.extra["insert_depth"]}
    if family in STUCK and fix in ("adhesive", "both") and case.off_face is not None:
        where = case.off_face(spec.footprint[0].value, spec.footprint[1].value)
        if where:
            return "footprint", {"where": where}
    if family == "edge":
        lo, hi = spec.edge
        if case.edge is None or not lo.value - 1e-9 <= case.edge <= hi.value + 1e-9:
            return "edge", {"got": case.edge}
        if (case.wall is not None and case.wall < spec.edge_height.value - 1e-9) or (
                case.edge_along is not None and case.edge_along < spec.width.value - 1e-9):
            return "edge-short", {}
    return None


def adhesive_faults(spec, fix: str | None, case: ClipCase) -> tuple:
    """`((cause, facts), ...)`: what `cables_ok`'s adhesive rule warns of (clip-adhesive) for a clip of `spec` stuck on
    (`fix` "adhesive" or "both") where it meets `case`; none for one not stuck on, or a value `case` does not read. The
    one predicate the rule (`kernel.clip_checks._adhesive`) and the rows a warning offers (`passes`) read:

    - "temp": the host's `case.temp` outside its adhesive's own window (`lo`, `hi`; unpublished: not checked);
    - "surface": no source tests its adhesive on `case.material` (`surface_class`);
    - "load": `case.load` over what its footprint holds by 3M's rule (`cap`, `area`);
    - "hang": a vertical span hangs from it (FAA: tape is no clamping means).

    With fix="both" its screw carries the load and holds a hanging span (HT advises screws as well where a higher load
    is expected): neither is a fault; its adhesive's window and surface still are."""
    if spec.adhesive is None or fix not in ("adhesive", "both"):
        return ()
    out = []
    if case.temp is not None and spec.adhesive_temp is not None:
        lo, hi = spec.adhesive_temp
        if not lo.value <= case.temp <= hi.value:
            out.append(("temp", {"lo": lo, "hi": hi}))
    if case.material is not None and surface_class(case.material) == "untested":
        out.append(("surface", {}))
    if fix == "adhesive":
        area = spec.footprint[0].value * spec.footprint[1].value
        cap = adhesive_capacity(area)
        if case.load is not None and case.load > cap + 1e-9:
            out.append(("load", {"cap": cap, "area": area}))
        if case.hangs:
            out.append(("hang", {}))
    return tuple(out)


def _bundle_passes(spec, tie, D: float, how: str) -> bool:
    """Whether a row (with `tie`) passes a `D` bundle: `how` "rule" as the fits and tie rules read it (never over or
    under a published window: an unpublished one is "not checked" and passes); "holding" where the bundle is what the
    offer is for (a fits or tie failure: W2 fix D, fix A's re-review m1): its window, its own else its tie's, published,
    and the bundle well within each published one ("fits": not near its top, nor loose in a P-clip, which warn
    clip-fit), so an offer never rests on an unpublished window."""
    own, tied = spec.bundle, (tie.bundle if tie is not None else None)
    if how == "holding" and own is None and tied is None:
        return False
    opening = spec.opening.value if spec.family == "p_clip" else None
    for window, op in ((own, opening), (tied, None)):
        if window is None:
            continue
        verdict = fit_verdict(D, None if window[0] is None else window[0].value, window[1].value, op)
        if verdict in ("over", "under") or (how == "holding" and verdict != "fits"):
            return False
    return True


def passes(spec, case: ClipCase, fix: str | None = None, *, bundle: str = "rule") -> bool:
    """Whether a row of `spec` is a fix that works for `case` (W2 spec §3, §7): fixed by `fix` (a base's or
    P-clip's: else its family's default), with the tie `Clip` would give it, no rule of `cables_ok` failing it there,
    by the rules' own predicates: its fixing there, a tie for a tie-based row, the bundle (`bundle`: "rule" as the fits
    and tie rules read it, "holding" where the offer is for the bundle, "same" for the row itself by another fixing,
    whose windows are its own whatever holds it: `_bundle_passes`), its mount (`mount_fault`, read where the wall is
    known: not at a `Clip` line, where the mount rule checks it where it sits), and no adhesive warning
    (`adhesive_faults`)."""
    family = spec.family
    fix = fix if fix is not None and family in FIXED else FIXED.get(family)
    if (fix in ("screw", "both") and spec.fixing is None) or (fix in ("adhesive", "both") and spec.adhesive is None):
        return False
    tie = default_tie(spec)
    own_tie = spec.loop is not None and spec.bundle is not None
    if spec.seat == "rests" and tie is None and not own_tie:
        return False
    if case.bundle > 0 and bundle != "same" and not _bundle_passes(spec, tie, case.bundle, bundle):
        return False
    if case.wall is not None:
        plan = mount_plan(spec, fix, tie, case.process, case.wall, slot=case.slot, allowance=case.allowance,
                          across_layers=case.across_layers, bundle=case.bundle, suggest=False)
        if mount_fault(spec, fix, plan, case) is not None:
            return False
    return not adhesive_faults(spec, fix, case)


WARNED_FIX = {"short-engagement": "a thicker wall", "clip-printed": "turn the part so the face prints up or down",
              "clip-face": "turn the part so it prints face down", "clip-fit": "the next size",
              "cable-bundle-ties": "tie it along its length"}  # what a warning a proposal names says to do


def warnings_of(spec, fix: str | None, case: ClipCase) -> tuple:
    """The codes `cables_ok`'s rules warn for a clip of `spec` fixed by `fix` (a base's: else its family's default)
    where it meets `case` and passes there (`passes`), in the rules' order (E's re-review m1: a proposal
    prefers a row that warns nothing, else names what its row will warn): fits' clip-fit (the bundle near the top of
    its window, or loose in a P-clip), and mount's clip-printed (a push mount's hole across the print, or the plan's
    own: a tie slot's legs, an edge clip on a printed flange), short-engagement (a tapped screw under 2·d in
    aluminium) and clip-face (an adhesive face printed off the bed, where `case.up` is read)."""
    fix = fix if fix is not None and spec.family in FIXED else FIXED.get(spec.family)
    tie = default_tie(spec)
    out = []
    window = spec.bundle if spec.bundle is not None else (tie.bundle if tie is not None else None)
    if window is not None and case.bundle > 0:
        verdict = fit_verdict(case.bundle, None if window[0] is None else window[0].value, window[1].value,
                              spec.opening.value if spec.family == "p_clip" else None)
        if verdict in ("near", "loose"):
            out.append("clip-fit")
    if case.wall is None:
        return tuple(out)
    plan = mount_plan(spec, fix, tie, case.process, case.wall, slot=case.slot, allowance=case.allowance,
                      across_layers=case.across_layers, bundle=case.bundle, suggest=False, case=case)
    printed = is_printed(case.process)
    if spec.family == "push" and printed and not case.across_layers:
        out.append("clip-printed")
    elif plan.screw is not None and plan.engagement is not None and "insert" not in plan.extra:
        from aicad import catalog

        if (case.material or "").startswith("aluminium") and \
                plan.engagement < ENGAGE_ALU.value * getattr(catalog, plan.screw).d.value - 1e-9:
            out.append("short-engagement")
    if spec.family in STUCK and fix in ("adhesive", "both") and printed and case.up is not None and \
            case.up > -ON_BED.value:
        out.append("clip-face")
    if plan.warn is not None and plan.warn[0] not in out:
        out.append(plan.warn[0])
    return tuple(out)


def _size(spec) -> tuple:
    """A row's order among those offered: one holding its bundle in its own window first, the smallest that holds it;
    then by its footprint's area (the smallest base)."""
    area = spec.footprint[0].value * spec.footprint[1].value if spec.footprint is not None else spec.width.value ** 2 \
        if spec.width is not None else 0.0
    return (spec.bundle is None, spec.bundle[1].value if spec.bundle is not None else area)


def rows_for(case: ClipCase, *, families=None, fix: str | None = None, not_=(), where=None, prefer: str | None = None,
             holding: bool = False):
    """The catalogue rows that pass `case` (`passes`, fixed by `fix`; `holding`: the offer is for the bundle, its
    window published and holding it well), of `families` (None: any) and `where` (a predicate), never those named in
    `not_` (the failing row): its own family (`prefer`) first, then the smallest."""
    from aicad.cables.clip_catalogue import CLIPS

    how = "holding" if holding else "rule"
    rows = [c for c in CLIPS.values() if c.name not in not_ and (families is None or c.family in families)
            and (where is None or where(c)) and passes(c, case, fix, bundle=how)]
    return sorted(rows, key=lambda c: (prefer is not None and c.family != prefer, *_size(c)))


def ties_holding(D: float, g: float | None, *, not_=()) -> list:
    """The catalogue ties whose published bundle range holds a `D` bundle and whose width is within a G of `g` mm
    (None: any), never those named in `not_`: narrowest first (a tie whose range is unpublished is never offered as
    holding it)."""
    from aicad.cables.clip_catalogue import TIES

    found = [t for t in TIES.values() if t.name not in not_ and t.bundle is not None and _window_holds(t.bundle, D)
             and (g is None or t.width.value <= g + 1e-9)]
    return sorted(found, key=lambda t: t.width.value)


def row_text(spec, fix: str | None = None) -> str:
    """A row as a fix names it: its name, and the `fix=` it needs where that is not its family's default."""
    return spec.name + (f', fix="{fix}"' if fix is not None and FIXED.get(spec.family) != fix else "")


def offer(case: ClipCase, *groups, before=(), after=(), not_=(), none: str = NONE_FITS) -> str:
    """What a failure offers (messages name a fix that works): `before` (fixes that are not rows: "a thicker
    boss there"), then each group `(words, rows_for's keywords)` that has a row passing `case`, as "words (ROW)", then
    `after` (a fix of the row itself the caller has checked passes: `fix="both"`), joined "a, b, or c"; `none` when
    nothing is left."""
    parts = list(before)
    for words, kw in groups:
        rows = rows_for(case, not_=not_, **kw)
        if rows:
            parts.append(f"{words} ({row_text(rows[0], kw.get('fix'))})")
    parts += list(after)
    if not parts:
        return none
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + ", or " + parts[-1]


# --- the clip rules' thresholds (W2 spec §7) ------------------------------------------------------------------------

AICAD_NEAR = Source("aicad's own fit margin", "a bundle over 95% of a clip's largest warns: the next size", "typical",
                    note="Glenair advises the next size when a bundle 'almost exceeds' the limit; 95% is aicad's")
FAA_CLAMP = Source("FAA AC 43.13-1B", "11-146a: a clamp snug, not pinching, the bundle not sliding through it; tape may "
                   "be wrapped to reach that fit", "standard",
                   url="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_43.13-1B_w-chg1.pdf")
AICAD_SNUG = Source("aicad's own P-clip fit", "a bundle under 85% of a P-clip's opening warns: wrap tape", "typical",
                    note="FAA 11-146a accepts tape to make a clamp snug; 85% is aicad's own")
THREE_M = Source("3M VHB 4941F technical data sheet", "static design: about 57 cm² of tape per kg; 'will not flow to "
                 "fill gaps between the materials'", "typical",
                 url="https://www.3market.cz/user/related_files/3m_vhb_tape_4941f.pdf",
                 note="a proxy from another product: HT publishes no force for its adhesive mounts (the research)")
THREE_M_CURE = Source("3M VHB surface preparation bulletin", "50% of full strength at 20 minutes, 90% at 24 hours, 100% "
                      "at 72 hours; IPA and water to clean", "maker",
                      url="https://multimedia.3m.com/mws/media/66019O/vhb-tm-tape-surface-preparation-technical-bulletin."
                          "pdf")
THREE_M_PET = Source("3M IATD brochure and Prusament PETG TDS", "3M classes PET as a medium-surface-energy plastic; Prusa "
                     "calls PETG a PET copolymer", "typical",
                     url="https://multimedia.3m.com/mws/media/1851597O/3m-iatd-best-seller-brochure-lock-function.pdf",
                     note="inferred, not tested: no source read classes PLA, ASA or ABS")
FAA_HANG = Source("FAA AC 43.13-1B", "11-146: adhesive tapes 'are not acceptable as a clamping means'", "standard",
                  url="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_43.13-1B_w-chg1.pdf")
SCREW_FITS = Source("aicad's screw_fits", "a screw's thread engaged at least 1·d (the repo's rule, Nord-Lock's steel "
                    "figure)", "typical", note="aicad.hole's help: its floor; Nord-Lock asks about 2·d in aluminium")

FIT_NEAR = Factor(0.95, AICAD_NEAR)
SNUG = Factor(0.85, AICAD_SNUG)
AREA_PER_KG = Factor(57.0, THREE_M)  # cm² of tape per kg of steady load
ENGAGE_MIN = Factor(1.0, SCREW_FITS)  # x d
ENGAGE_ALU = Factor(2.0, NORD_LOCK)  # x d in aluminium
GRAVITY = 9.80665  # m/s²
SURFACES = {"aluminium": "fine", "steel": "fine", "petg": "inferred", "pet": "inferred"}  # else untested


def fit_verdict(D: float, lo: float | None, hi: float, opening: float | None = None) -> str:
    """A bundle `D` in a clip's window [lo, hi] (W2 spec §7): "over" or "under" it (an error), "near" (over 95% of hi:
    clip-fit), "loose" (under 85% of a P-clip's `opening`: clip-fit, wrap tape), else "fits"."""
    if D > hi + 1e-9:
        return "over"
    if lo is not None and D < lo - 1e-9:
        return "under"
    if D > FIT_NEAR.value * hi:
        return "near"
    if opening is not None and D < SNUG.value * opening:
        return "loose"
    return "fits"


def adhesive_capacity(area_mm2: float) -> float:
    """g: the steady load 3M's static rule allows an adhesive base of `area_mm2`: area ÷ 57 cm² per kg (typical, a
    proxy): 63g for a 19mm base, 138g for 28mm, 249g for 37.7mm."""
    return area_mm2 / 100 / AREA_PER_KG.value * 1000


def surface_class(material: str | None) -> str:
    """How well an adhesive base takes to a host of `material` (W2 spec §7): "fine" (metals), "inferred" (PETG, as
    PET), "untested" (any other: PLA, ASA, ABS, no source classes them)."""
    name = (material or "").lower()
    return next((v for k, v in SURFACES.items() if name.startswith(k)), "untested")


# --- spans (W2 spec §7, §8) -----------------------------------------------------------------------------------------

IET = Source("IET On-Site Guide, Appendix E, as squote reproduces it", "mm between clips by overall diameter: up to 9mm "
             "250 horizontal, 400 vertical (squote's flat-cable row, extrapolated); 9-15mm 300 / 400; 15-20mm 350 / 450; "
             "20-40mm 400 / 550", "typical", url="https://squote.app/knowledge/electrical/cable-clipping-and-fixings",
             note="the guide itself is paywalled and was not opened; its round-cable row up to 9mm extrapolates the "
                  "flat-cable figures (the research)")
FAA_SPAN = Source("FAA AC 43.13-1B", "11-146: clamps at intervals not exceeding 24in (610mm); 11-158b: bundle ties where "
                  "supports are more than 12in (305mm) apart", "standard",
                  url="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_43.13-1B_w-chg1.pdf")
ALLPCB = Source("ALLPCB, wheel speed sensor harnesses", "at most 300mm between moving fixing points", "typical",
                url="https://www.allpcb.com/allelectrohub/wheel-speed-sensor-harness-function-and-common-structures",
                note="one automotive article")
NASA_LEAD = Source("NASA-STD-8739.4A, Table 9-2", "the first harness tie from a connector: 25-51mm for bundles under "
                   "12.7mm, 51-76mm up to 25.4mm, 76-102mm above", "standard",
                   url="https://nepp.nasa.gov/files/27631/nstd87394a.pdf",
                   note="borrowed by aicad for a clip: the lower bound, as 'no closer than'")
IGUS_FIX = Source("igus assembly manual", "fix the cable no more than 10-30 x d from the end of the bending motion",
                  "maker", url="https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf")
AICAD_VERTICAL = Source("aicad's own span orientation", "a span is vertical when its chord is steeper than 45deg to "
                        "gravity's plane", "typical", note="the IET table splits on orientation; 45deg is aicad's")
IET_ROWS = ((9.0, 250.0, 400.0), (15.0, 300.0, 400.0), (20.0, 350.0, 450.0), (40.0, 400.0, 550.0))
SPAN_CAP = Factor(610.0, FAA_SPAN)
BUNDLE_TIES = Factor(305.0, FAA_SPAN)
MOVING_SPAN = Factor(300.0, ALLPCB)
LEAD_IN = ((12.7, 25.0), (25.4, 51.0), (math.inf, 76.0))  # NASA_LEAD: (bundle under, first clip at least)
STEEP = Factor(45.0, AICAD_VERTICAL)  # deg
AICAD_PROPOSAL = Source("aicad's own proposal geometry", "a proposed clip goes on a planar face square to the run "
                        "(its normal within about 3deg of square: |n.t| at most 0.05), the cable's axis no further from it "
                        "than the clip's own axis height plus 2mm; a face whose normal is within about 45deg of up "
                        "(n.down under -0.7) is under the cable, and is preferred; a clip that can't go at its even "
                        "place is tried every 5mm either way, nearest first, up to a quarter of the spacing", "typical",
                        note="W2 spec §8: the quarter of the spacing is the spec's; the 2mm, the 5mm step and the "
                             "angles are aicad's own")
REACH = Factor(2.0, AICAD_PROPOSAL)  # mm past the clip's axis height a proposal's face may lie from the cable's axis
SQUARE = Factor(0.05, AICAD_PROPOSAL)  # |n·t| at most this: the face is square to the run
UNDER = Factor(-0.7, AICAD_PROPOSAL)  # n·down under this: the face looks up, under the cable
STEP = Factor(5.0, AICAD_PROPOSAL)  # mm: a proposed clip's places along its span this far apart
AICAD_CLEAR = Source("aicad's own search for a clip's clear place", "a clip that runs into a neighbour is moved along "
                     "its run, then across its face, 1mm at a time to 50mm either way (then to 0.1mm), to the nearest "
                     "place where its body clears every part but its host, every other clip and every cable it doesn't "
                     "hold, its own cables' spans still turning and within their limits, then 1mm further where that "
                     "still clears",
                     "typical",
                     note="assumed: the steps, the 50mm reach and the 1mm margin are aicad's own (the margin: a "
                          "clearance-hole fixing and a moulded clip's tolerance take up about that); a clear place is "
                          "read by the clear rule's own reading (W2 fix E2; the run first, the spans kept and the "
                          "margin: W2 fix E3)")
MOVE_STEP = Factor(1.0, AICAD_CLEAR)  # mm: the move search's step
MOVE_REACH = Factor(50.0, AICAD_CLEAR)  # mm: the farthest the move search looks, each way
MOVE_MARGIN = Factor(1.0, AICAD_CLEAR)  # mm: past the least move, where that still clears


def span_limit(d: float, vertical: bool, stated: float | None = None) -> tuple:
    """`(mm or None, words)`: the most a still span of cable `d` (its smallest member's) may run between supports
    (W2 spec §7): the agent's `stated` limit (never past FAA's 610mm), else the IET row for its diameter and
    orientation; None past the table's 40mm (give span=)."""
    if stated is not None:
        return min(stated, SPAN_CAP.value), f"span= {stated:g}mm (stated; never past {SPAN_CAP.value:g}mm, FAA 11-146)"
    for top, horizontal, upright in IET_ROWS:
        if d <= top + 1e-9:
            way = "vertical" if vertical else "horizontal"
            ext = ", extrapolated from flat cable" if top == 9.0 else ""
            return (upright if vertical else horizontal), (f"IET, {way}, d ≤ {top:g}mm: typical{ext}")
    return None, "no IET row past 40mm: give span="


def lead_in(bundle: float) -> float:
    """mm: how far from a terminal its first clip should be at least (NASA Table 9-2's lower bound): 25mm for a bundle
    under 12.7mm, 51mm up to 25.4mm, 76mm above."""
    return next(at for under, at in LEAD_IN if bundle < under)


def clip_axis(spec, bundle: float) -> float:
    """mm: the cable's axis over the face in a clip of `spec` for a bundle `bundle` mm across (W2 spec §4): its opening's
    centre for one that holds the cable (`axis_fixed`), else its seat plus D/2 (H + D/2 on a tie base). `Clip.axis`
    and a span's proposals read this one rule."""
    if spec.axis_fixed is not None:
        return spec.axis_fixed
    return (spec.height.value if spec.height is not None else 0.0) + bundle / 2


def clip_width(spec, tie) -> float:
    """mm: a clip of `spec` along the cable, the straight the cable keeps through it (W2 spec §4): its row's width, a
    printed tie slot's its slot's for `tie` (`tie_slot`). `Clip.width` and a span's proposals read this one rule."""
    if spec.family == "tie_slot":
        return tie_slot(tie.width.value, tie.thickness.value)[0]
    return spec.width.value


def proposal_count(length: float, limit: float) -> int:
    """How many clips split a span `length` long into pieces no longer than `limit`: ⌈L ÷ limit⌉ − 1."""
    return max(math.ceil(length / limit - 1e-9) - 1, 0)


def split_at(length: float, limit: float) -> list:
    """mm along a span `length` long where its proposed clips go (W2 spec §8): `proposal_count` of them, evenly: each
    piece `length` ÷ (n + 1), no longer than `limit`, with the fewest clips that do it."""
    n = proposal_count(length, limit)
    return [length * i / (n + 1) for i in range(1, n + 1)]


def _tnuts() -> dict:
    """The catalogue's T-nuts by name (its rows of kind "t-nut", a kit's: the cnc kit's frame), each with its `slot`,
    `screw`, core `height` and `free` depth under it."""
    from aicad.library.catalogue_search import all_items

    return {t.name: t for t in all_items() if t.kind == "t-nut"}


def __getattr__(name: str):
    """`FIR_TREES`: the catalogue's push mounts that grip a hole's wall (a blind hole takes them), read from their rows'
    `grips_wall` (a fir tree is known by its data, not its name)."""
    if name == "FIR_TREES":
        from aicad.cables.clip_catalogue import CLIPS

        return tuple(n for n, c in CLIPS.items() if c.grips_wall)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")  # builtin-ok: a module __getattr__ raises it
