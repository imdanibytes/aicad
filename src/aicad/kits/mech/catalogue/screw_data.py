"""The router's ball-screw drive, bought in (R1 spec §2, §3): rolled SFU ball screws and their DIN 69051 form-B nuts
(TBI's table, Hiwin's pitch and root diameters), the machined journal ends that mate THK's BK/BF and FK/FF support
units, the support units themselves (THK's tables: envelope, centre height, counterbored holes and their screw, the
bearing's ratings and stiffness), and the formulas and limits the makers publish for checking a screw drive: the
efficiencies (Hiwin), critical speed and buckling with their end fixity (THK), the DN limit (TBI), play and lead
error (THK, TBI; C7). Every value is a `Sourced` value or a `Factor` on its `Source`; where the makers disagree the
conservative one is the value and the other is noted (`*_alt`, `tolerance`).

The numbers come from docs/superpowers/research/research_notes/Router drive parts and tool tip/ball_screws.md and
the report's defaults table (retrieved 2026-10-12).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field, fields, replace
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import M3, M4, M5, M6, Bolt
from aicad.core.graph import ModelError
from aicad.core.units import N, Quantity, g, m, mm, require, value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse, check_size
from aicad.core.sources import Factor
from aicad.kits.mech.catalogue.stock_data import SCREW_CUTS, CutStock
from aicad.parts.data import _s

# --- sources --------------------------------------------------------------------------------------------------------

_TBI = "https://anaheimautomation.com/media/anaheim/files/manuals/forms/L011848_-_Catalog.pdf"
_HIWIN = "https://hiwin.com/wp-content/uploads/Ballscrew-Catalog.pdf"
_THK_UNITS = "https://tech.thk.com/en/products/pdf/en_a15_319.pdf"
TBI_NUTS = Source("TBI Motion ball screw catalogue", "C76: SFNU/SFU (DIN 69051 form B) nuts, D/A/B/L/W/H/X, Ca, C0a, K; "
                  "C86: nut and shaft masses", "maker", url=_TBI)
HIWIN_SHAFT = Source("Hiwin Ballscrews Technical Information (S99TE22-2009)", "p. 43: pitch circle and root diameters "
                     "(12-4: 12.25, 9.792; 16-5 and 16-10: 16.6, 13.324; 20-5: 20.6, 17.324)", "maker", url=_HIWIN,
                     note="TBI publishes neither; TBI's 2.5mm ball on a 12x4 against Hiwin's 2.381 may put a clone's "
                          "root about 0.1mm under Hiwin's 9.792")
# (audit m2): the research's defaults table takes 9.7 for a 12x4 clone's root, typical (its last section)
CLONE_ROOT = Source("an SFU1204 clone's root diameter", "9.7mm: Hiwin's 9.792 (p. 43, a 2.381mm ball) rounded down",
                    "typical", url=_HIWIN,
                    note="derived: TBI publishes no root and draws a 2.5mm ball on the 12x4, which may put a clone's "
                         "root about 0.1mm under Hiwin's; the research's defaults table rounds it down to 9.7 (its "
                         "critical speed and buckling then 1% and 4% under Hiwin's figures)")
PHIDGETS = Source("Phidgets SFU01204 (product 654)", "'Static Load: 11.1 kN, Dynamic Load: 5.8 kN'", "typical",
                  url="https://www.phidgets.com/?prodid=654",
                  note="an unbranded SFU1204's lower published rating: TBI's own SFU01204-4 is 8.85 / 18.48kN")
HIWIN_ROLLED = Source("Hiwin Ballscrews Technical Information", "p. 155 FSZ rolled 16-5B1: Ca 860kgf, C0a 1760kgf; "
                      "p. 166-167 DIN 20-5K3: 1280kgf, 2410kgf", "maker", url=_HIWIN,
                      note="the lower published rating for a 16x5 and a 20x5 rolled nut; TBI's are 13.53/29.93 and "
                           "15.21/38.00kN")
NUT_SCREW = Source("the screw a DIN 69051 form-B flange's holes take", "X 4.5 M4, 5.5 M5, 6.6 M6: ISO 273's medium "
                   "clearances", "typical", note="assumed: standard practice; TBI's table names no screw")
THK_PLAY = Source("THK General Catalog A15-19, Table 13", "rolled screws' maximum axial clearance 0.05mm (6 to 12mm), "
                  "0.1mm (14 to 28mm)", "maker", url="https://tech.thk.com/en/products/pdf/en_a15_011.pdf",
                  note="TBI C07: 0.05 (Ø4-14), 0.08 (Ø15-40); Hiwin p.153: 0.02 (2-2.381 balls), 0.04 (3.175)")
TBI_PLAY = Source("TBI Motion ball screw catalogue", "C07, Table 1.3.5: rolled P0 maximum axial clearance 0.08mm for "
                  "Ø15 to 40", "maker", url=_TBI, note="THK allows 0.1mm for 14 to 28mm: R1's default is TBI's")
C7_LEAD = Source("C7 lead accuracy", "±50µm per 300mm (Hiwin rolled Table 7.1; TBI C64)", "maker", url=_HIWIN,
                 note="hobby SFU screws are sold as C7 (VXB)")
TBI_DN = Source("TBI Motion ball screw catalogue", "C16: 'For general industry (Rolled shaft) Dm x N <= 50,000'",
                "maker", url=_TBI, note="THK and Hiwin allow 70,000 (THK A15-33, Hiwin M33): R1's default is TBI's")
TBI_MU = Source("TBI Motion ball screw catalogue", "C02: friction coefficient 0.01 rolled, 0.005 ground", "maker",
                url=_TBI, note="Hiwin: 0.003 to 0.01")
# HIWIN_EFF: the drive check's record cites it for `efficiencies`, whose formulas it states
HIWIN_EFF = Source("Hiwin Ballscrews Technical Information", "M3-M6: forward η1 = tanθ/tan(θ+β), reverse "
                   "η2 = tan(θ-β)/tanθ, θ = atan(l/πDm), β = atan μ; M19: T = F·l/(2π·η1); M20: back-driving "
                   "T = F·l·η2/(2π)", "maker", url=_HIWIN)
THK_SPEED = Source("THK General Catalog A15-32, eq. 7", "critical speed N = λ2·dr/L²·10⁷ rpm, x0.8 included: λ2 3.4 "
                   "fixed-free, 9.7 supported-supported, 15.1 fixed-supported, 21.9 fixed-fixed; L the span between "
                   "the bearings", "maker", url="https://tech.thk.com/en/products/pdfs/en_a15_032.pdf")
TBI_BUCKLING = Source("TBI Motion ball screw catalogue", "C13 and C16: the buckling factor m for floated-floated "
                      "ends, 5.1 (in the kgf form, P = m·dr⁴/L²·10³ kgf, α 0.5)", "maker", url=_TBI,
                      note="derived: 5.1 kgf x 9.807 N/kgf / 10 = 5.0, THK's N form (P = η2·dr⁴/L²·10⁴ N); THK's table "
                           "has no factor for this case (1.3, 10 and 20 only)")
THK_BUCKLING = Source("THK General Catalog A15-30, eq. 5 and 6", "buckling P = η2·dr⁴/L²·10⁴ N, x0.5 included: η2 "
                      "1.3 fixed-free, 10 fixed-supported, 20 fixed-fixed; L the fixed bearing to the farthest nut "
                      "position; yield P2 = 116·dr²", "maker",
                      url="https://tech.thk.com/en/products/pdfs/en_a15_030.pdf",
                      note="supported-supported is TBI's (TBI_BUCKLING): THK gives no factor for it")
TBI_SLENDER = Source("TBI Motion ball screw catalogue", "C16: 'When ε, the ratio of screw length and shaft diameter "
                     "has exceeded 70, please contact' TBI", "maker", url=_TBI)
THK_UNITS = Source("THK General Catalog, support units BK, BF, FK, FF", "A15-332/333 (BK), 340/341 (BF), 336/337 "
                   "(FK), 342/343 (FF): envelope, centre height h1, holes and counterbores; A15-324: the bearings' "
                   "ratings and rigidity", "maker", url=_THK_UNITS,
                   note="TBI's BK sheet matches the BK10 in every dimension; its rigidity column (94 N/µm) is "
                        "mislabelled, so THK's 65 is the value")
THK_ENDS = Source("THK General Catalog, recommended shaft-end shapes", "A15-344 to 349: shape J (BK), H (FK), K "
                  "(BF, FF)", "maker", url=_THK_UNITS,
                  note="TBI and Hiwin draw the BK10's bearing journal 36mm (Hiwin's thread 12); THK's 39 leaves room "
                       "for the lock nut: R1's default, `journal=36*mm` for a clone")
UNIT_SCREW = Source("the screw a support unit's counterbored holes take", "Ø6.6 under Ø10.8 or Ø11: M6 cap screws; "
                    "Ø5.5 under Ø9.5: M5; Ø4.5 under Ø8: M4; Ø3.4 under Ø6.5: M3", "typical",
                    note="the research's reading of THK's counterbores (DIN 974-1's for M6, M5, M4, M3)")
UNIT_ASSUMED = Source("a support unit's lid and collar", "THK's L1 and L3 as cylinders of its T and D", "typical",
                      note="assumed: the drawing's lid and lock nut modelled as one cylinder, its collar as another")


def _given(value) -> str:
    """A spec field as the call that gives it shows it: a name quoted (`"FK99"`), "" as `""`, anything else its
    value's text."""
    return f'"{value}"' if isinstance(value, str) else value_text(value)


# --- the screws -----------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class BallScrewSpec(_BoughtIn):
    """A rolled ball screw (an SFU, TBI's DIN 69051 form-B family): `d` its outside, `lead`, `ball`; Hiwin's
    `pitch_d` (the balls' circle, Dm) and `root` (dr); its `nut` (a `BallNutSpec` name) and the support units its
    ends are machined for (`fixed`, `floating`); its nut's ratings `ca` and `c0a` (the lower published value for an
    unbranded nut, the other `ca_alt`, `c0a_alt`) and stiffness `nut_k`; `play` (the rolled nut's axial clearance,
    THK's and TBI's maximum) and `lead_error` (C7, per 300mm); `shaft_mass` per metre. Each value names its source:
    a `Sourced` value (`replace(SFU1204, play=sourced(0*mm, Source("your nut's listing", "its page", "typical")))`),
    or plain with the spec's own `source="..."` (a spec of your own); a plain value with no source is `bad-card`."""

    kind: ClassVar[str] = "ball_screw"
    aliases: ClassVar[tuple[str, ...]] = ("ball screw", "ballscrew", "sfu", "rolled ball screw")

    name: str
    d: Quantity
    lead: Quantity
    ball: Quantity
    pitch_d: Quantity
    root: Quantity
    ca: Quantity
    c0a: Quantity
    ca_alt: Quantity
    c0a_alt: Quantity
    nut_k: Quantity
    play: Quantity
    lead_error: Quantity
    shaft_mass: Quantity
    nut: str = ""
    # the support unit its fixed end is machined for (THK shape J or H); None: a plain thread to that tip
    fixed: str | None = ""
    floating: str | None = ""  # the floating end's (shape K); None: none (fixed-free, the far end a plain thread)
    journal: Quantity | None = None  # the fixed end's bearing journal, when not THK's (36mm on a TBI or Hiwin BK10)
    source: str = field(default="", compare=False)
    # a spec of your own's journals, from its drawing, when its units are not in FIXED_ENDS or
    # FLOATING_ENDS (`fixed`, `floating` then just name them); a FixedEnd as `floating_end` makes it fixed-fixed
    fixed_end: "FixedEnd | None" = None
    floating_end: "FloatingEnd | FixedEnd | None" = None
    cut: CutStock | None = field(default=None, compare=False)  # spec §6: its cut-to-length order (stock_data)

    def __post_init__(self):
        """(the after-probe's stuck point #4): every value names where it comes from, as R2's checks read it
        (the tip's play line, `drives`' accuracy line). A plain value is refused at your line naming `sourced(...)`
        when the spec has no `source` (a catalogue spec with one value replaced: `play=0*mm` failed in the kernel,
        "'Quantity' object has no attribute 'source'"); with `source=` (a spec of your own) it takes that source,
        labelled typical (Decision 38, as `CableSpec`'s own values). `journal` is a setting (`ball_screw(journal=)`)."""
        import dataclasses

        from aicad.cards._core import CardError, Sourced

        given = None
        for f in fields(self):
            value = getattr(self, f.name)
            if f.name == "journal" or not isinstance(value, Quantity) or isinstance(value, Sourced):
                continue
            if not (isinstance(self.source, str) and self.source):
                unit = value.to_plain()["unit"]
                raise CardError(f"BallScrewSpec {self.name}: {f.name} {value} has no source: give it one, "
                                f"{f.name}=sourced({value.value:g}*{unit}, Source(\"your nut's listing\", \"its table "
                                f"or page\", \"typical\")) (from aicad.parts.data import Source, sourced), its kind "
                                f"standard, maker, public or typical, or give the spec source=\"...\" for every value "
                                f"of your own: R2's checks print each value's source", code="bad-card",
                                source=caller_source(frozenset({dataclasses.__file__})))  # replace()'s line
            if given is None:
                given = Source(self.source, "given with BallScrewSpec(...)", "typical",
                               note="given with BallScrewSpec(...)")
            object.__setattr__(self, f.name, sourced(value, given))

    @property
    def part(self) -> str:
        return f'BallScrew("{self.name}", length=...)'

    @property
    def hand(self) -> str:
        return "right"

    def extra(self) -> dict:
        fixed = self.fixed or (self.fixed_end.unit if self.fixed_end is not None else "a plain thread")
        far = self.floating or (self.floating_end.unit if self.floating_end is not None else "free")
        return {"nut": self.nut, "ends": f"{fixed} / {far}"}

    def ends(self) -> tuple:
        """`(FixedEnd or None, FloatingEnd, FixedEnd or None)`: the journals its ends are machined for, its own
        `fixed_end` / `floating_end` or its units' from `FIXED_ENDS` / `FLOATING_ENDS`; None a plain thread to that
        tip. A unit aicad does not know, with no journal of its own, is refused naming the ones it does."""
        if self.fixed_end is not None:
            fixed = self.fixed_end
        elif self.fixed is None:
            fixed = None
        elif isinstance(self.fixed, str) and self.fixed in FIXED_ENDS:
            fixed = FIXED_ENDS[self.fixed]
        else:
            raise PartError(f"BallScrewSpec {self.name}: fixed={_given(self.fixed)} "
                            f"names no fixed end aicad knows ({', '.join(FIXED_ENDS)}): give fixed= one of those, "
                            f"fixed_end=FixedEnd(...) from your screw's drawing (its bearing journal, lock nut thread "
                            f"and motor journal), or fixed=None for a plain thread to that tip", source=caller_source())
        if self.floating_end is not None:
            floating = self.floating_end
        elif not self.floating:
            floating = None
        elif isinstance(self.floating, str) and self.floating in FLOATING_ENDS:
            floating = FLOATING_ENDS[self.floating]
        else:
            raise PartError(f"BallScrewSpec {self.name}: floating={_given(self.floating)} names no floating end "
                            f"aicad knows ({', '.join(FLOATING_ENDS)}): give floating= one of those, "
                            f"floating_end=FloatingEnd(...) from your screw's drawing (a FixedEnd(...) there: "
                            f"fixed-fixed), or floating=None for a plain thread to that tip (fixed-free)",
                            source=caller_source())
        return fixed, floating

    @property
    def end_length(self) -> Quantity:
        """The fixed end's journals' whole length (bearing journal + motor journal) beyond the thread; 0 for a plain
        end."""
        fixed, _ = self.ends()
        if fixed is None:
            return Quantity(0.0, "length")
        e = self.journal if self.journal is not None else fixed.e
        return Quantity(e.value + fixed.f.value, "length")


def _screw(name, d, lead, ball, pd, root, ratings, alt, k, play, play_src, kg_m, nut, fixed, floating):
    """`ratings` (Ca, C0a in kN) on their `Source`, `alt` the other source's (kN)."""
    (ca, c0a, src), (ca2, c0a2, src2) = ratings, alt
    return BallScrewSpec(name, *_s((d, lead, ball), TBI_NUTS), *_s((pd, root), HIWIN_SHAFT),
                         sourced(ca * 1000 * N, src), sourced(c0a * 1000 * N, src),
                         sourced(ca2 * 1000 * N, src2), sourced(c0a2 * 1000 * N, src2),
                         sourced(Quantity(k * 1000, "stiffness"), TBI_NUTS), sourced(play * mm, play_src),
                         sourced(0.05 * mm, C7_LEAD), sourced(kg_m * 1000 * g / m, TBI_NUTS), nut, fixed, floating,
                         cut=SCREW_CUTS.get(name))


_K = 9.80665e-3  # kN per kgf
SFU1204 = replace(_screw("SFU1204", 12, 4, 2.5, 12.25, 9.792, (5.8, 11.1, PHIDGETS), (8.85, 18.48, TBI_NUTS), 255,
                         0.05, THK_PLAY, 0.87, "SFU1204", "BK10", "BF10"), root=sourced(9.7 * mm, CLONE_ROOT))
SFU1605 = _screw("SFU1605", 16, 5, 3.175, 16.6, 13.324, (860 * _K, 1760 * _K, HIWIN_ROLLED),
                 (13.53, 29.93, TBI_NUTS), 314, 0.08, TBI_PLAY, 1.56, "SFU1605", "BK12", "BF12")
SFU1610 = _screw("SFU1610", 16, 10, 3.175, 16.6, 13.324, (10.82, 23.55, TBI_NUTS), (10.82, 23.55, TBI_NUTS), 255,
                 0.08, TBI_PLAY, 1.56, "SFU1610", "BK12", "BF12")
SFU2005 = _screw("SFU2005", 20, 5, 3.175, 20.6, 17.324, (1280 * _K, 2410 * _K, HIWIN_ROLLED),
                 (15.21, 38.00, TBI_NUTS), 382, 0.08, TBI_PLAY, 2.45, "SFU2005", "BK15", "BF15")
BALL_SCREWS = {s.name: s for s in (SFU1204, SFU1605, SFU1610, SFU2005)}


def ball_screw(name: str = "SFU1204", *, fixed: str | None = None, floating: str | None = "",
               journal: Quantity | None = None) -> BallScrewSpec:
    """A rolled SFU ball screw by name, its ends machined for the support units `fixed` (default the size's BK) and
    `floating` (its BF; an FF; None for none), `journal` the fixed end's bearing journal when not THK's (36*mm)."""
    source = caller_source()
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in BALL_SCREWS:
        _refuse("BallScrew", name, ", ".join(BALL_SCREWS) + " (rolled SFU, C7)",
                "BallScrew(spec=BallScrewSpec(...)) from your screw's drawing")
    spec = BALL_SCREWS[key]
    if fixed is None and floating == "" and journal is None:
        return spec
    fixed = spec.fixed if fixed is None else fixed
    floating = spec.floating if floating == "" else floating
    if not isinstance(fixed, str) or fixed not in FIXED_ENDS:  # (audit m9): a list was a TypeError
        _refuse("BallScrew fixed end", fixed, f"fixed ends for {', '.join(FIXED_ENDS)}",
                "BallScrew(spec=BallScrewSpec(...)) from your screw's drawing")
    if floating is not None and (not isinstance(floating, str) or floating not in FLOATING_ENDS):
        _refuse("BallScrew floating end", floating, f"floating ends for {', '.join(FLOATING_ENDS)}, or None (no "
                "floating end: fixed-free)", "BallScrew(spec=BallScrewSpec(...)) from your screw's drawing")
    if abs(FIXED_ENDS[fixed].bearing.value - FIXED_ENDS[spec.fixed].bearing.value) > 1e-9:
        _refuse(f"BallScrew {spec.name} fixed end", fixed, f"{spec.name}'s fixed ends take a "
                f"{FIXED_ENDS[spec.fixed].bearing.value:g}mm journal: "
                f"{', '.join(k for k, v in FIXED_ENDS.items() if v.bearing == FIXED_ENDS[spec.fixed].bearing)}",
                "BallScrew(spec=BallScrewSpec(...)) from your screw's drawing")
    if floating is not None and FLOATING_ENDS[floating].d.value >= spec.d.value:
        _refuse(f"BallScrew {spec.name} floating end", floating, f"{spec.name}'s floating ends with a journal under "
                f"the {spec.d.value:g}mm thread: "
                f"{', '.join(k for k, v in FLOATING_ENDS.items() if v.d.value < spec.d.value)}",
                "BallScrew(spec=BallScrewSpec(...)) from your screw's drawing")
    if journal is not None:
        journal = require(journal, "length", "BallScrew journal", source)
        check_size(journal, "BallScrew journal", source)  # (fuzz B21)
        end = FIXED_ENDS[fixed]
        if not journal.value > end.thread_l.value:
            raise PartError(f"BallScrew journal {value_text(journal)}: {fixed}'s bearing journal carries its "
                            f"{end.thread} lock nut thread over its last {end.thread_l.value:g}mm, so it is longer "
                            f"than that, to leave the bearing its seat: give journal=36*mm (a TBI or Hiwin clone's) "
                            f"or any length over {end.thread_l.value:g}mm, or leave it off", source=source)
    return replace(spec, fixed=fixed, floating=floating, journal=journal)


# --- the nuts -------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class BallNutSpec(_BoughtIn):
    """A DIN 69051 form-B flange nut (TBI's SFU/SFNU): for a `screw_d` screw, its body `body_d`, a round `flange_d`
    flange `flange_t` thick with two flats `flats` apart, `length` overall; `holes` (6) x `hole_d` on a `pcd` circle,
    one each end of the axis along the flats and four at 45deg to it, for its `screw`; `mass`."""

    kind: ClassVar[str] = "ball_nut"
    aliases: ClassVar[tuple[str, ...]] = ("ball nut", "ballnut", "sfu nut", "ball screw nut", "din 69051")

    name: str
    screw_d: Quantity
    body_d: Quantity
    flange_d: Quantity
    flange_t: Quantity
    length: Quantity
    pcd: Quantity
    flats: Quantity
    hole_d: Quantity
    mass: Quantity
    holes: int = 6
    screw: Bolt | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'BallNut("{self.name}")'

    def extra(self) -> dict:
        return {"holes": self.holes, **({"screw": f"{self.screw.name} ({NUT_SCREW.where})"} if self.screw else {})}

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The holes' centres about the nut's axis (u along the flats): 0, 45, 135, 180, 225, 315deg."""
        r = self.pcd.value / 2
        return [(Quantity(round(r * math.cos(math.radians(a)), 9), "length"),
                 Quantity(round(r * math.sin(math.radians(a)), 9), "length")) for a in (0, 45, 135, 180, 225, 315)]


def _nut(name, values, kg, screw) -> BallNutSpec:
    return BallNutSpec(name, *_s(values, TBI_NUTS), sourced(kg * 1000 * g, TBI_NUTS), screw=screw)


#                       d   D   A   B   L   W   H   X
NUT_1204 = _nut("SFU1204", (12, 24, 40, 10, 40, 32, 30, 4.5), 0.13, M4)
NUT_1605 = _nut("SFU1605", (16, 28, 48, 10, 45, 38, 40, 5.5), 0.183, M5)
NUT_1610 = _nut("SFU1610", (16, 28, 48, 10, 57, 38, 40, 5.5), 0.215, M5)
NUT_2005 = _nut("SFU2005", (20, 36, 58, 10, 51, 47, 44, 6.6), 0.306, M6)
BALL_NUTS = {n.name: n for n in (NUT_1204, NUT_1605, NUT_1610, NUT_2005)}


def ball_nut(name: str = "SFU1204") -> BallNutSpec:
    """A ball nut's spec by name (case ignored), as `BallNut(name)` reads it: `ball_nut("SFU1204")`."""
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in BALL_NUTS:
        _refuse("BallNut", name, ", ".join(BALL_NUTS) + " (DIN 69051 form B, TBI)",
                "BallNut(spec=BallNutSpec(...)) from your nut's drawing")
    return BALL_NUTS[key]


# --- the journal ends -----------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FixedEnd:
    """A fixed end's journal (THK shape J for a BK, H for an FK): from the shoulder out, the bearing journal `bearing`
    (h7) of length `e` whose outer `thread_l` is threaded `thread` for the lock nut, then the motor journal `motor`
    (h7) of length `f`."""

    unit: str
    bearing: Quantity
    e: Quantity
    thread: str
    thread_l: Quantity
    motor: Quantity
    f: Quantity


@dataclass(frozen=True)
class FloatingEnd:
    """A floating end's journal (THK shape K, for a BF or an FF): `d` (h7) of length `e` from the shoulder, its
    snap ring's groove `groove_d` x `groove_w` with its shoulder-side edge `groove_at` from the shoulder."""

    unit: str
    d: Quantity
    e: Quantity
    groove_d: Quantity
    groove_w: Quantity
    groove_at: Quantity


FIXED_ENDS = {
    "BK10": FixedEnd("BK10", *_s((10, 39), THK_ENDS), "M10x1", *_s((16, 8, 15), THK_ENDS)),
    "BK12": FixedEnd("BK12", *_s((12, 39), THK_ENDS), "M12x1", *_s((14, 10, 15), THK_ENDS)),
    "BK15": FixedEnd("BK15", *_s((15, 40), THK_ENDS), "M15x1", *_s((12, 12, 20), THK_ENDS)),
    "FK10": FixedEnd("FK10", *_s((10, 36), THK_ENDS), "M10x1", *_s((11, 8, 15), THK_ENDS)),
    "FK12": FixedEnd("FK12", *_s((12, 36), THK_ENDS), "M12x1", *_s((11, 10, 15), THK_ENDS)),
    "FK15": FixedEnd("FK15", *_s((15, 49), THK_ENDS), "M15x1", *_s((13, 12, 20), THK_ENDS)),
}
FLOATING_ENDS = {
    "BF10": FloatingEnd("BF10", *_s((8, 10, 7.6, 0.9, 7.9), THK_ENDS)),
    "BF12": FloatingEnd("BF12", *_s((10, 11, 9.6, 1.15, 9.15), THK_ENDS)),
    "BF15": FloatingEnd("BF15", *_s((15, 13, 14.3, 1.15, 10.15), THK_ENDS)),
}
FLOATING_ENDS.update({"FF" + k[2:]: FloatingEnd("FF" + k[2:], *(getattr(v, f) for f in
                                                                 ("d", "e", "groove_d", "groove_w", "groove_at")))
                      for k, v in list(FLOATING_ENDS.items())})


# --- the support units ----------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class EndSupportSpec(_BoughtIn):
    """A ball screw's support unit (THK): `style` "fixed" (BK, FK: an angular-contact pair, the axial load's) or
    "supported" (BF, FF: one deep-groove bearing, free along the axis); `shape` "block" (BK, BF: a housing `length`
    along the screw, `width` across with ears `ear_h` tall and a raised middle `body_w` wide to `height`, the bore
    `centre_h` over its base, `holes` x `hole_d` under `cbore_d` x `cbore_h` counterbores `pitch` apart across and
    `pitch_along` along) or "flange" (FK, FF: a `width`-square flange turned to `flange_d`, `flange_t` thick, a
    `pilot` spigot, `length` overall, the holes on a `pcd` circle); its `bore` (the journal it takes), the lid
    (`lid_l` long, `lid_d` across) and collar (`collar_l`, `collar_d`) either side; the bearing's dynamic rating `ca`,
    its permissible axial load `axial` (fixed) or radial `c0` (supported), its axial `rigidity` (fixed), `mass`."""

    kind: ClassVar[str] = "end_support"
    aliases: ClassVar[tuple[str, ...]] = ("end support", "support unit", "bk", "bf", "fk", "ff", "ball screw support")

    name: str
    style: str
    shape: str
    bore: Quantity
    length: Quantity
    width: Quantity
    height: Quantity
    hole_d: Quantity
    cbore_d: Quantity
    cbore_h: Quantity
    pitch: Quantity
    mass: Quantity
    ca: Quantity
    axial: Quantity | None = None
    c0: Quantity | None = None
    rigidity: Quantity | None = None
    centre_h: Quantity | None = None
    body_w: Quantity | None = None
    ear_h: Quantity | None = None
    pitch_along: Quantity | None = None
    holes: int = 4
    flange_d: Quantity | None = None
    flange_t: Quantity | None = None
    pilot: Quantity | None = None
    lid_l: Quantity | None = None
    lid_d: Quantity | None = None
    collar_l: Quantity | None = None
    collar_d: Quantity | None = None
    bearing: str = ""
    screw: Bolt | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'EndSupport("{self.name}")'

    @property
    def words(self) -> tuple[str, ...]:
        """Batch 8 (carry-over 20): the catalog's own words for its style, "fixed support" a BK or FK, "floating
        support" a BF or FF."""
        return ("fixed",) if self.style == "fixed" else ("floating", "supported")

    def extra(self) -> dict:
        # audit m8: THK does not dimension a BF's two holes along its length (the R1 research: assume them centred)
        centred = ({"holes_along": "assumed: centred along its length (THK does not dimension them)"}
                   if self.shape == "block" and self.holes == 2 else {})
        return {"bearing": self.bearing, **({"screw": f"{self.screw.name} ({UNIT_SCREW.where})"} if self.screw else {}),
                **centred}


def _bk(name, d, L, L1, L3, B, H, h1, B1, H1, P, C1, d1, d2, h, T, D, bearing, ca, axial, k, kg, screw=M6):
    v = lambda x: sourced(x * mm, THK_UNITS)  # noqa: E731
    return EndSupportSpec(name, "fixed", "block", v(d), v(L), v(B), v(H), v(d1), v(d2), v(h), v(P),
                          sourced(kg * 1000 * g, THK_UNITS), sourced(ca * 1000 * N, THK_UNITS),
                          axial=sourced(axial * 1000 * N, THK_UNITS),
                          rigidity=sourced(Quantity(k * 1000, "stiffness"), THK_UNITS), centre_h=v(h1), body_w=v(B1),
                          ear_h=v(H1),
                          pitch_along=v(C1), lid_l=sourced(L1 * mm, UNIT_ASSUMED), lid_d=sourced(T * mm, UNIT_ASSUMED),
                          collar_l=sourced(L3 * mm, UNIT_ASSUMED), collar_d=sourced(D * mm, UNIT_ASSUMED),
                          bearing=bearing, screw=screw)


def _bf(name, d, L, B, H, h1, B1, H1, P, d1, d2, h, bearing, c, c0, kg, screw=M6):
    v = lambda x: sourced(x * mm, THK_UNITS)  # noqa: E731
    return EndSupportSpec(name, "supported", "block", v(d), v(L), v(B), v(H), v(d1), v(d2), v(h), v(P),
                          sourced(kg * 1000 * g, THK_UNITS), sourced(c * 1000 * N, THK_UNITS),
                          c0=sourced(c0 * 1000 * N, THK_UNITS), centre_h=v(h1), body_w=v(B1), ear_h=v(H1), holes=2,
                          bearing=bearing,
                          screw=screw)


def _fk(name, d, L, H, D, A, pcd, B, d1, d2, h, bearing, ca, axial, k, kg, screw):
    v = lambda x: sourced(x * mm, THK_UNITS)  # noqa: E731
    return EndSupportSpec(name, "fixed", "flange", v(d), v(L), v(B), v(A), v(d1), v(d2), v(h), v(pcd),
                          sourced(kg * 1000 * g, THK_UNITS), sourced(ca * 1000 * N, THK_UNITS),
                          axial=sourced(axial * 1000 * N, THK_UNITS),
                          rigidity=sourced(Quantity(k * 1000, "stiffness"), THK_UNITS), flange_d=v(A), flange_t=v(H),
                          pilot=v(D), bearing=bearing, screw=screw)


def _ff(name, d, L, H, D, A, pcd, B, d1, d2, h, bearing, c, c0, kg, screw):
    v = lambda x: sourced(x * mm, THK_UNITS)  # noqa: E731
    return EndSupportSpec(name, "supported", "flange", v(d), v(L), v(B), v(A), v(d1), v(d2), v(h), v(pcd),
                          sourced(kg * 1000 * g, THK_UNITS), sourced(c * 1000 * N, THK_UNITS),
                          c0=sourced(c0 * 1000 * N, THK_UNITS), flange_d=v(A), flange_t=v(H), pilot=v(D),
                          bearing=bearing, screw=screw)


#           name   d  L  L1 L3 B   H   h1 B1  H1    P   C1  d1   d2    h    T   D     bearing       Ca    axial k   kg
BK10 = _bk("BK10", 10, 25, 5, 5, 60, 39, 22, 34, 32.5, 46, 13, 6.6, 10.8, 5, 16, 13.9, "7000 DF P5", 6.08, 3.1, 65,
           0.39)
BK12 = _bk("BK12", 12, 25, 5, 5, 60, 43, 25, 35, 32.5, 46, 13, 6.6, 10.8, 1.5, 19, 14.9, "7001 DF P5", 6.66, 3.25,
           88, 0.41)
BK15 = _bk("BK15", 15, 27, 6, 6, 70, 48, 28, 40, 38, 54, 15, 6.6, 11, 6.5, 22, 19.5, "7002 DF P5", 7.6, 4, 100, 0.57)
#           name   d  L   B   H   h1 B1  H1    P   d1   d2    h    bearing          C     C0    kg
BF10 = _bf("BF10", 8, 20, 60, 39, 22, 34, 32.5, 46, 6.6, 10.8, 5, "608ZZ, C8 ring", 3.35, 1.4, 0.29)
BF12 = _bf("BF12", 10, 20, 60, 43, 25, 35, 32.5, 46, 6.6, 10.8, 1.5, "6000ZZ, C10 ring", 4.55, 1.96, 0.30)
BF15 = _bf("BF15", 15, 20, 70, 48, 28, 40, 38, 54, 6.6, 11, 6.5, "6002ZZ, C15 ring", 5.6, 2.84, 0.38)
#           name   d  L   H  D   A   PCD B   d1   d2   h    bearing       Ca    axial k   kg    screw
FK10 = _fk("FK10", 10, 27, 10, 34, 52, 42, 42, 4.5, 8, 4, "7000 DF P5", 6.08, 3.1, 65, 0.21, M4)
FK12 = _fk("FK12", 12, 27, 10, 36, 54, 44, 44, 4.5, 8, 4, "7001 DF P5", 6.66, 3.25, 88, 0.22, M4)
FK15 = _fk("FK15", 15, 32, 15, 40, 63, 50, 52, 5.5, 9.5, 6, "7002 DF P5", 7.6, 4, 100, 0.39, M5)
#           name   d   L   H  D   A   PCD B   d1   d2   h    bearing           C     C0    kg    screw
FF10 = _ff("FF10", 8, 12, 7, 28, 43, 35, 35, 3.4, 6.5, 4, "608ZZ, C8 ring", 3.35, 1.4, 0.07, M3)
FF12 = _ff("FF12", 10, 15, 7, 34, 52, 42, 42, 4.5, 8, 4, "6000ZZ, C10 ring", 4.55, 1.96, 0.11, M4)
FF15 = _ff("FF15", 15, 17, 9, 40, 63, 50, 52, 5.5, 9.5, 5.5, "6002ZZ, C15 ring", 5.6, 2.84, 0.20, M5)
END_SUPPORTS = {s.name: s for s in (BK10, BK12, BK15, BF10, BF12, BF15, FK10, FK12, FK15, FF10, FF12, FF15)}


def end_support(name: str = "BK10") -> EndSupportSpec:
    """A ball screw end support's spec by name (case ignored), as `EndSupport(name)` reads it: `end_support("BK10")`."""
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in END_SUPPORTS:
        _refuse("EndSupport", name, ", ".join(END_SUPPORTS) + " (THK)",
                "EndSupport(spec=EndSupportSpec(...)) from your unit's drawing")
    return END_SUPPORTS[key]


# --- the checks' formulas and limits (R1 spec §3) ----------------------------------------------------------------------

MU_ROLLED = Factor(0.01, TBI_MU)
DN_ROLLED = Factor(50_000.0, TBI_DN)  # Dm (mm) x n (rpm)
SLENDER = Factor(70.0, TBI_SLENDER)
SPEED_FACTOR = {k: Factor(v, THK_SPEED) for k, v in
                {"fixed-free": 3.4, "supported-supported": 9.7, "fixed-supported": 15.1, "fixed-fixed": 21.9}.items()}
BUCKLING_FACTOR = {**{k: Factor(v, THK_BUCKLING) for k, v in
                      {"fixed-free": 1.3, "fixed-supported": 10.0, "fixed-fixed": 20.0}.items()},
                   "supported-supported": Factor(5.0, TBI_BUCKLING)}
YIELD_FACTOR = Factor(116.0, THK_BUCKLING)  # N per mm² of root area: 116·dr² (147MPa)


def efficiencies(lead: float, pitch_d: float, mu: float = MU_ROLLED.value) -> tuple[float, float, float]:
    """`(η1, η2, θ deg)` (Hiwin M3-M6): a ball screw's forward and reverse efficiency at lead `lead` and pitch
    circle `pitch_d` (mm), friction `mu`; η2 0 when the lead angle is under the friction angle (it cannot back-drive)."""
    theta = math.atan(lead / (math.pi * pitch_d))
    beta = math.atan(mu)
    eta1 = math.tan(theta) / math.tan(theta + beta)
    eta2 = max(math.tan(theta - beta) / math.tan(theta), 0.0)
    return eta1, eta2, math.degrees(theta)


def _end_factor(table: dict, ends: str, who: str) -> Factor:
    """`table`'s factor for the end fixity `ends`; a fixity with none (`fixity()`'s "free") is refused."""
    if not isinstance(ends, str) or ends not in table:
        raise ModelError(f"{who}: a screw whose ends are {value_text(ends)} has no THK factor (they publish "
                         f"{', '.join(table)}): give it a fixed end held by a BK or FK unit, and a floating one (BF, "
                         f"FF) or none; fixity(('fixed', 'supported')) reads 'fixed-supported'",
                         code="bad-check-args", source=caller_source())
    return table[ends]


def critical_speed(root: float, span: float, fixity: str) -> float:
    """THK eq. 7 (x0.8 included): the critical speed (rpm) of a screw of root `root` over `span` (mm) between its
    bearings, its ends `fixity` ("fixed-supported", ...; "free" is refused)."""
    return _end_factor(SPEED_FACTOR, fixity, "critical_speed").value * root / span ** 2 * 1e7


def dn_speed(pitch_d: float, limit: float = DN_ROLLED.value) -> float:
    """TBI C16: the highest rpm a rolled screw of pitch circle `pitch_d` (mm) runs at, Dm·n ≤ `limit`."""
    return limit / pitch_d


def buckling(root: float, length: float, fixity: str) -> float:
    """THK eq. 5 (x0.5 included): the permissible compressive load (N) on a screw of root `root` over `length`
    (mm, the fixed bearing to the farthest nut position), its ends `fixity` ("free" is refused)."""
    return _end_factor(BUCKLING_FACTOR, fixity, "buckling").value * root ** 4 / length ** 2 * 1e4


def screw_yield(root: float) -> float:
    """THK eq. 6: the permissible tensile or compressive load (N) of the shaft's root, 116·dr²."""
    return YIELD_FACTOR.value * root ** 2


def stall_thrust(holding: float, lead: float, eta1: float) -> float:
    """The thrust (N) a motor's holding torque `holding` (N·m) drives through lead `lead` (mm) at `eta1`: the crash
    case, F = 2π·T·η1/l (from Hiwin M19)."""
    return 2 * math.pi * holding * 1000 * eta1 / lead


def backdrive_torque(force: float, lead: float, eta2: float) -> float:
    """Hiwin M20: the torque (N·m) a load `force` (N) along the screw puts on it through lead `lead` (mm) at
    reverse efficiency `eta2`, T = F·l·η2/(2π)."""
    return force * lead / 1000 * eta2 / (2 * math.pi)


def fixity(ends: tuple) -> str:
    """The end fixity of a screw held by `ends` (each "fixed", "supported" or None): "fixed-supported", ..."""
    kinds = sorted(e for e in ends if e is not None)
    if kinds == ["fixed", "supported"]:
        return "fixed-supported"
    if kinds == ["fixed", "fixed"]:
        return "fixed-fixed"
    if kinds == ["supported", "supported"]:
        return "supported-supported"
    if kinds == ["fixed"]:
        return "fixed-free"
    return "free"


ITEMS = [*BALL_SCREWS.values(), *BALL_NUTS.values(), *END_SUPPORTS.values()]

__all__ = [
    "BALL_NUTS", "BALL_SCREWS", "BF10", "BF12", "BF15", "BK10", "BK12", "BK15", "BUCKLING_FACTOR", "BallNutSpec",
    "BallScrewSpec", "DN_ROLLED", "END_SUPPORTS", "EndSupportSpec", "FF10", "FF12", "FF15", "FIXED_ENDS", "FK10",
    "FK12", "FK15", "FLOATING_ENDS", "FixedEnd", "FloatingEnd", "MU_ROLLED", "NUT_1204", "NUT_1605", "NUT_1610",
    "NUT_2005", "SFU1204", "SFU1605", "SFU1610", "SFU2005", "SLENDER", "SPEED_FACTOR", "YIELD_FACTOR",
    "backdrive_torque", "ball_nut", "ball_screw", "buckling", "critical_speed", "dn_speed", "efficiencies",
    "end_support", "fixity", "screw_yield", "stall_thrust",
]
