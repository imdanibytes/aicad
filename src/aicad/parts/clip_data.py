"""Cable clips and the ties that hold cables to them (W2 spec §1): eight families of bought clip, each a row of fit
windows (the bundle it holds, the tie it takes, the hole, panel, edge or slot it mounts in), its envelope, its
material and temperature window, every value with its source. Makers publish windows, not holding strengths, so a
clip is chosen and checked by geometry; strength is advice (`cables_ok`'s `hold`).

The numbers come from docs/superpowers/research/reports/Cable clips and their mounts.md and its notes
(clip_catalogue.md, mount_features.md, support_spacing.md), retrieved and fact-checked 2026-10-14.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field, fields
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.core.units import Quantity, mm, value_text
from aicad.errors import caller_source
from aicad.parts.data import PartError, _BoughtIn, _refuse
from aicad.parts.drive_data import Factor

# --- sources --------------------------------------------------------------------------------------------------------


def _tds(article: str, what: str) -> Source:
    return Source(f"HellermannTyton TDS {article}", what, "maker",
                  url=f"https://www.hellermanntyton.com/shared/assets/TDS_{article}_com.pdf")


HT_04130 = _tds("157-04130", "T50SOSFT6E3 fir tree: hole 6.1-6.9, panel 0.7-3.5, bundle 1.0-35, tie 4.7, 150N, "
                "-40 to +105 °C")
HT_15493 = Source("HellermannTyton TDS 150-15493", "T80RSFT arrowhead: hole 5.7-6.3; panel 1.0-3.5 in its fields and "
                  "0.6-3.0 in its text (the intersection, 1.0-3.0, taken); bundle 7.0-45, tie 4.6, 355N", "maker",
                  url="https://www.hellermanntyton.com/shared/assets/TDS_150-15493_com.pdf",
                  note="the sheet contradicts itself: aicad takes the intersection of its two readings (spec §1)")
HT_00235 = _tds("156-00235", "T50RFT8GSD PA46 fir tree: hole 8.0-8.5, panel 1.5-4.0, bundle 1.0-45, tie 4.6, 225N, "
                "-40 to +130 °C")
HT_00229 = Source("HellermannTyton TDS 151-00229", "PBM push button: hole 6.25-6.55, panel 3.0 (also shown 3.2: the "
                  "lower, 3.0, both its minimum and maximum), 6.6 x 10.7 x 10.2, -40 to +85 °C", "maker",
                  url="https://www.hellermanntyton.com/shared/assets/TDS_151-00229_com.pdf")
HT_00229_HEAD = Source("HellermannTyton TDS 151-00229", "PBM push button 6.6 W x 10.7 L x 10.2 H, read as its "
                       "head: 6.6 along the cable, 10.7 across it (the tie threads its length, round the cable), "
                       "the whole 10.2 over the panel", "maker",
                       url="https://www.hellermanntyton.com/shared/assets/TDS_151-00229_com.pdf",
                       note="assumed: the sheet does not say which way the cable runs or how much of the 10.2mm stands "
                            "over the panel; all of it is taken, which seats the cable highest (never short)")
HT_PBM_SHEETS = Source("HellermannTyton PBM datasheets 151-00228, 151-00230, 151-00231, 151-00232", "the same push "
                       "button in other colours: hole 6.25-6.55, panel 3.0, max tie width 5.0mm (0.2in), T18 to T50 "
                       "ties", "maker",
                       url="https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/"
                           "HellermannTyton_151-00228_Datasheet_0526.pdf",
                       note="151-00229's own TDS gives no tie width; its colour variants' sheets, whose hole, panel "
                            "and head are its own, give 5.0mm, as HT's US page title does")
PANDUIT_B218 = Source("Panduit catalogue B2.18 (a distributor's copy)", "PBMS-H25 push button: a 0.250in (6.4mm) hole, "
                      "panel up to 0.125in (3.2mm), no lower limit; miniature to standard ties", "public",
                      url="https://www.expresselectrical.co.uk/files//f722647b-3877-4af7-8ab8-aac700d723f1/"
                          "Panduit%20Push%20Button%20Cable%20Tie%20Mounts.pdf",
                      note="a distributor's copy of the maker's page: no hole tolerance, no lower panel limit")
PANDUIT_TIE = Source("Panduit ABM100-A-C and ABM2S-A-D listings (Steiner Electric, Elliott Electric)", "Panduit's "
                     "standard tie, 0.19in (4.8mm) wide, the widest those bases take", "typical",
                     url="https://steinerelectric.com/Catalog/Wire-ConnectorsTermination-And-Management/"
                         "Cable-TiesStraps-And-Accessories/Cable-Tie-Holders-And-Mountings/"
                         "Panduit-ABM100-A-C-Cable-Tie-Mount4-WayAdhesive-Mount0-19-in-W-MaxNylonWhite-6054",
                     note="assumed: B2.18 says only 'miniature to standard ties' for the PBMS-H25; 4.8mm is "
                          "Panduit's standard tie from its ABM bases' listings, another part's")
HT_MB = Source("HellermannTyton MB series catalogue page", "adhesive tie mounts: MB3A 19 x 19 x 3.8 G 4.1, MB4A 28 x "
               "28 x 4.7 G 5.4, MB5A 37.7 x 37.7 x 7.1 G 8.9; synthetic rubber on PE foam", "maker",
               url="https://www.hellermanntyton.com/shared/assets/PDP_PS_MB_Series__co_uk.pdf",
               note="'subject to technical changes'")
HT_MB3A_PAGE = Source("HellermannTyton UK, MB3A (151-28320)", "fixing hole 3.1, F 13.2; adhesive -40 to +60 °C",
                      "maker", url="https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb3a/151-28320")
HT_MB4A3 = Source("HellermannTyton UK, MB4A3 (151-28430)", "fixing hole 4.0, F 20.2 (the MB4A's footprint)", "maker",
                  url="https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb4a3/151-28430",
                  note="the MB4A's fixing hole is read from its acrylate twin's page, the same footprint")
HT_MB5A_PAGE = Source("HellermannTyton UK, MB5A (151-28602)", "product -40 to +85 °C; its adhesive -18 to +66 °C",
                      "maker", url="https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb5a/151-28602")
HT_MB3APT = Source("HellermannTyton UK, MB3APT-A SolidTack (151-02244)", "19 x 19 x 3.8, G 4.4, fixing hole 3.1, F "
                   "13.2; acrylate on acrylic foam, -40 to +85 °C", "maker",
                   url="https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb3apt-a/151-02244")
HT_SCREW = Source("HellermannTyton TDS 151-00858, 151-00564, 151-00567", "MB2 12.5 x 20.5 x 3.3, hole 5.0; MB4 28 x 28 "
                  "x 6.5, hole 4.2; MB5 38 x 38 x 8.0, hole 4.7; each an M4 screw; PA66, -40 to +85 °C; no G "
                  "published", "maker", url="https://www.hellermanntyton.com/shared/assets/TDS_151-00564_com.pdf")
HT_RB = Source("HellermannTyton RB series catalogue page", "self-adhesive clips: RB5 19 x 19 x 6 (bundle up to 5), RB8 "
               "25 x 25 x 11.5 (8), RB14 27.4 x 33.2 x 16 (14), RB20 27 x 33 x 25 (20); -40 to +60 °C; 'can be "
               "re-opened and reused easily'", "maker",
               url="https://www.hellermanntyton.com/shared/assets/PDP_PS_RB_Series_co_uk.pdf")
HT_DCLIP = Source("HellermannTyton TDS 211-70001, 211-70101, 211-70203", "4D15, 6D15, 8D15 D-clips: bundle 15, hole "
                  "4.0, 6.0, 8.0; 15 wide, 25 long; POM, -40 to +90 °C", "maker",
                  url="https://www.hellermanntyton.com/shared/assets/TDS_211-70001_com.pdf")
OLANDER = Source("Olander, Essentra (Richco) N-4, N-6, N-8B", "P-clamps: opening 6.35, 9.53, 12.70; hole 5.18, 4.37, "
                 "5.18; width 12.7, 9.53, 12.7; strap 1.6; nylon", "public", url="https://www.olander.com/items/N-4",
                 note="a distributor's pages: Essentra's own blocked a read")
HT_00982 = Source("HellermannTyton 151-00982 datasheet", "edge 1.0-3.0, bundle 5.0-7.59, 13 wide, SS304", "maker",
                  url="https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/"
                      "HellermannTyton_151-00982_Datasheet_0526.pdf")
HT_01699 = Source("HellermannTyton 151-01699 datasheet", "edge 1.5-2.0, bundle 4.1-7.0, 9.5 wide, SS304", "maker",
                  url="https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/"
                      "HellermannTyton_151-01699_Datasheet_0526.pdf")
HT_01546 = Source("HellermannTyton 156-01546 datasheet", "two-piece, edge 0.5-2.5, its own 3.4mm tie (heat-stabilised "
                  "PA66), -40 to +105 °C", "maker",
                  url="https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/"
                      "HellermannTyton_156-01546_Datasheet_0526.pdf")
HT_00551 = _tds("156-00551", "T50REC9SD two-piece edge clip: edge 1.0-3.0, bundle 5-50, tie 4.6 wide, 225N, foot "
                "14.0, -40 to +105 °C")
HT_02866 = _tds("151-02866", "EC1640 edge clip: edge 1.6-4.0, 15 long, 13.3 high, PA66HSW, -40 to +110 °C")
MISUMI = Source("Misumi FA catalogue 2014, p.2-781", "HFCN (tie anchor) and HFCC (cable clamp) push-in clips for HFS5 "
                "(slot 6) and HFS6 (slot 8): heads read from the drawing, HFCN5 18 across x 14, HFCN6 25 x 19; HFCC5 "
                "12 / 18, HFCC6 16 / 25", "maker", url="https://vn.misumi-ec.com/pdf/fa/2014/p2_781.pdf",
                note="sizes read off the drawing (the research's reading); HFCC's smaller circle taken as its bore")
HT_T50R_SHEET = Source("HellermannTyton T50R (111-04878) datasheet", "4.6 x 1.2mm, bundle 1.5-50, 225N minimum loop "
                 "strength", "maker", url="https://res.cloudinary.com/iwh/image/upload/q_auto,g_center/assets/1/26/"
                                          "HellermannTyton_111-04878_Datasheet_0526.pdf")
HT_T18R_RS = Source("RS listings of HellermannTyton T18R (a search summary)", "2.5mm wide, 80N", "public",
                 note="unverified: the Mouser page did not open; the listings were seen in a search summary only")
NOPSCAD = Source("NopSCADlib zipties.scad", "a 2.5mm tie modelled 2.5 x 1.0mm", "public",
                 url="https://github.com/nophead/NopSCADlib/blob/master/vitamins/zipties.scad",
                 note="a modelling library's figure, not a maker's: the T18R's thickness")
AICAD_HEAD = Source("aicad's own push-mount head", "a push mount's head above the panel: the hole's maximum plus 6mm "
                    "across, 6mm high, the cable resting on it", "typical",
                    note="assumed: no drawing of these heads was read (the research's gap); measure yours and give a "
                         "ClipSpec of your own")
HT_MB_BASE = Source("an adhesive tie mount's base at its fixing hole", "about a third of the mount's height, rounded "
                    "down to 0.1mm: MB3A and MB3APT-A 1.2mm (3.8 high), MB4A 1.5mm (4.7 high)", "typical",
                    url="https://www.hellermanntyton.co.uk/products/cable-tie-mounts/mb4a3/151-28430",
                    note="assumed (spec §6, read 2026-10-28): HellermannTyton publishes no thickness at the fixing "
                         "hole: its MB series page, the MB4A3 product page and the distributors' sheets give W, L, H, "
                         "G, F, the hole and the adhesive's 0.8mm only, and its TDS and drawings refuse a fetch. A "
                         "moulded nylon flange's wall is taken; rounded down, so a thinner base picks the shorter "
                         "screw, which never bottoms in its tap. Measure yours: ClipSpec.with_base")
BEHIND_LENGTH = 15.0  # mm: how far behind its panel a push mount's envelope reaches (AICAD_BEHIND); a wall deeper than the
# panel's maximum plus this takes a fir tree's blind hole (`clip_rules.blind_from`)
BASE_GIVEN = Source("given", "the clip base's thickness at its fixing hole, as given (`ClipSpec.with_base`)", "typical",
                    note="given with its spec: no clip row publishes it")
AICAD_BEHIND = Source("aicad's own envelope behind the panel", "a cylinder the hole's maximum plus 4mm across and 15mm "
                      "long", "typical",
                      note="assumed: makers mostly publish no envelope behind the panel (spec §1)")
AICAD_EDGE = Source("aicad's own edge-clip sizes", "where a row's height or width is unpublished: 13.3mm high and 15mm "
                    "along the edge (EC1640's, the one seeded row that publishes both; HT's Edge-Clip25 is larger), "
                    "its jaws 3mm thicker than the thickest edge it takes, an edge height of 9.0mm (HT's larger "
                    "published minimum)", "typical",
                    note="assumed: no drawing of these clips' bodies was read; measure yours and give a ClipSpec of "
                         "your own")
AICAD_STRAP = Source("aicad's own P-clip strap", "1.6mm, Richco's (the only strap published)", "typical",
                     note="assumed: HT publishes no strap for its D-clips")
AICAD_TAB = Source("aicad's own P-clip tab", "a P-clip's tab across the cable: its opening plus 10mm (HT's D-clips: a "
                   "15mm opening, 25mm long)", "typical",
                   note="assumed: Richco's pages publish no length across; measure yours and give a ClipSpec of your "
                        "own")
AICAD_HFCC = Source("aicad's own HFCC height", "as its HFCN twin's (14mm, 19mm)", "typical",
                    note="assumed: the drawing gives no height for the clamp ring")
AICAD_TIE_SLOT = Source("aicad's own printed tie slot", "two slots the tie's section plus Nelco's margin and aicad's "
                        "0.2mm allowance (+0.4mm wide, +0.5mm high), a bundle's width apart, the bridge between them",
                        "typical", note="derived: Nelco's moulded margin plus `[fits] hole` (W2 spec §3)")

# --- the kinds ------------------------------------------------------------------------------------------------------

# Each family's mount window (W2 spec §1, §3): the fields a row of your own must give (its mount window, and what its
# drawing and its cable's axis read: a width and a height where aicad has no default), and how its cable sits on it:
# "rests" (a tie draws the cable onto its seat: the axis H + D/2 over the face) or "bore" (the clip holds it in its
# opening, the axis fixed).
FAMILIES = {
    "push": (("hole", "panel", "width", "height"), "rests"),
    "adhesive_base": (("footprint", "height", "tie_max"), "rests"),
    "screw_base": (("footprint", "height", "fixing"), "rests"),
    "adhesive_clip": (("footprint", "height", "bundle"), "bore"),
    "p_clip": (("opening", "fixing", "width"), "bore"),
    "edge": (("edge", "width", "height"), "rests"),
    "t_slot": (("slot", "height", "head", "width"), "rests"),
    "tie_slot": ((), "rests"),
}
_PAIRS = ("footprint", "bundle", "hole", "panel", "behind", "edge")  # (a, b) lengths; `values()` lists each half
_HALVES = {"footprint": ("along", "across"), "bundle": ("min", "max"), "hole": ("min", "max"),
           "panel": ("min", "max"), "behind": ("across", "long"), "edge": ("min", "max")}
_LENGTHS = ("width", "height", "tie_max", "fixing", "opening", "strap", "edge_height", "slot", "head", "base")


@dataclass(frozen=True, repr=False)
class TieSpec(_BoughtIn):
    """A cable tie (W2 spec §1): `width` and `thickness` its strap's section, `bundle` (min, max) the bundles it closes
    round (None: unpublished, not checked), `loop` its minimum loop strength in N (a `Factor`; None: unpublished).
    Your own's plain values are labelled given (a typical Source titled with `source=`), as a `CableSpec`'s are."""

    kind: ClassVar[str] = "tie"
    aliases: ClassVar[tuple[str, ...]] = ("tie", "cable tie", "zip tie", "tie wrap")

    name: str
    width: Quantity
    thickness: Quantity
    bundle: tuple | None = None
    loop: Factor | float | None = None
    source: str = field(default="", compare=False)

    def __post_init__(self):
        source = caller_source()
        _name(self, "TieSpec", source)
        given = _given(self.source, "your own tie")
        for what in ("width", "thickness"):
            _length(self, "TieSpec", what, getattr(self, what), given, source, required=True)
        _pair(self, "TieSpec", "bundle", given, source)
        _loop(self, "TieSpec", given, source)

    def values(self) -> dict:
        return _flat(self)

    @property
    def source_text(self) -> str:
        """Its values' sources, an unverified or assumed one's note with it."""
        return _noted_sources(self)

    @property
    def part(self) -> str:
        return f'Clip(..., tie="{self.name}")'

    def extra(self) -> dict:
        out = {"loop": "unpublished" if self.loop is None else f"{self.loop.value:g}N ({self.loop.source.title})"}
        if self.bundle is None:
            out["bundle"] = "unpublished: not checked"
        return out


@dataclass(frozen=True, repr=False)
class ClipSpec(_BoughtIn):
    """A cable clip (W2 spec §1): its `family` (`FAMILIES`), `width` its length along the cable (the straight the cable
    keeps through it), `height` its seat over the mounting face (a tie over a base rests the cable on it: the axis is
    height + D/2), `footprint` (along, across) on the face; `bundle` (min, max) the bundle it holds (a tie-based row's
    comes from its tie unless it gives its own), `tie_max` (G, the widest tie), `tie` its own tie's name; a push mount's
    `hole` and `panel` windows ((min or None, max): None where unpublished) and its envelope `behind` the panel (across,
    long); a base's or a P-clip's `fixing` hole and `screw` (the maker's, else aicad's clearance table picks one); a
    P-clip's `opening` and `strap`; an edge clip's `edge` window and `edge_height`; a T-slot clip's `slot` (the
    extrusion's slot width) and `head` (its head across); `loop` an integral tie's loop strength (N); `adhesive`, its
    `adhesive_temp` window and the product's `temp` (°C, `Factor`s, lowest first); `material`; `reopenable`;
    `grips_wall` a push mount whose barbs grip its hole's wall (a fir tree: a blind hole takes it); `source` your own's
    text. Your own's plain values are labelled given; a field its family needs (its mount window, and a push, edge or
    T-slot clip's width and height, which its drawing and its cable's axis read) is refused at your line if left out,
    naming it (`bad-part`); what only aicad's typical sizes give a catalogue row (a push mount's envelope behind its
    panel, an edge clip's edge height, a P-clip's strap and tab) is given yours the same way, labelled; a field only
    one rule needs leaves that rule "not checked"."""

    kind: ClassVar[str] = "clip"
    aliases: ClassVar[tuple[str, ...]] = ("clip", "p-clip", "d-clip")
    # whole phrases only (as a collet nut's): "tie" alone is a tie, "cable" alone a cable, not every clip
    phrases: ClassVar[tuple[str, ...]] = ("cable clip", "tie mount", "tie base", "push mount", "fir tree", "edge clip",
                                          "cable tie mount", "p clip")
    # a tie's own names, alone, are the tie kind's (`aicad catalog tie`), not a clip named for one (TIE_SLOT)
    not_alone: ClassVar[tuple[str, ...]] = TieSpec.aliases

    name: str
    family: str
    width: Quantity | None = None
    height: Quantity | None = None
    footprint: tuple | None = None
    bundle: tuple | None = None
    tie_max: Quantity | None = None
    tie: str | None = None
    hole: tuple | None = None
    panel: tuple | None = None
    behind: tuple | None = None
    fixing: Quantity | None = None
    screw: str | None = None
    opening: Quantity | None = None
    strap: Quantity | None = None
    edge: tuple | None = None
    edge_height: Quantity | None = None
    slot: Quantity | None = None
    head: Quantity | None = None
    loop: Factor | float | None = None
    adhesive: str | None = None
    adhesive_temp: tuple | None = None
    temp: tuple | None = None
    material: str = "nylon"
    reopenable: bool = False
    grips_wall: bool = False
    base: Quantity | None = None  # F1: the base's thickness at its fixing hole, which its screw clamps (None: unpublished)
    source: str = field(default="", compare=False)

    @property
    def source_text(self) -> str:
        """Its values' sources, an unverified or assumed one's note with it; a row with none (TIE_SLOT: sized from its
        tie) its own `source`."""
        return _noted_sources(self) or self.source

    def with_base(self, t: Quantity) -> "ClipSpec":
        """This row with its base's thickness at its fixing hole given (F1, spec §1.3): `bought` then names its screw's
        stock length by rule C (`clip_rules.bought`) instead of "length to suit". A plain length is labelled given."""
        from dataclasses import replace

        if isinstance(t, Quantity) and not isinstance(t, Sourced):
            t = sourced(t, BASE_GIVEN)
        return replace(self, base=t)

    def __post_init__(self):
        source = caller_source()
        _name(self, "ClipSpec", source)
        if self.family not in FAMILIES:
            raise PartError(f"ClipSpec {self.name}: family is one of {', '.join(FAMILIES)}, got "
                            f"{value_text(self.family)}", source=source)
        given = _given(self.source, "your own clip")
        for what in _LENGTHS:
            _length(self, "ClipSpec", what, getattr(self, what), given, source)
        for what in _PAIRS:
            _pair(self, "ClipSpec", what, given, source)
        _loop(self, "ClipSpec", given, source)
        for what in ("adhesive_temp", "temp"):
            value = getattr(self, what)
            if value is None:
                continue
            numbers = [getattr(v, "value", v) for v in value] if isinstance(value, (tuple, list)) else []
            ok = len(numbers) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                                           for v in numbers) and numbers[0] <= numbers[1]
            if not ok:
                raise PartError(f"ClipSpec {self.name}: {what} is (lowest, highest) in °C, two finite numbers, the "
                                f"lowest first ({what}=(-40, 60)), got {value_text(value)}", source=source)
            object.__setattr__(self, what, tuple(v if isinstance(v, Factor) else Factor(float(v), given)
                                                 for v in value))
        if not isinstance(self.grips_wall, bool) or (self.grips_wall and self.family != "push"):
            raise PartError(f"ClipSpec {self.name}: grips_wall is for a push mount whose barbs grip its hole's wall (a "
                            f"fir tree: grips_wall=True), got {value_text(self.grips_wall)} on a {self.family} clip",
                            source=source)
        for what in ("tie", "screw", "adhesive"):
            value = getattr(self, what)
            if value is not None and not isinstance(value, str):
                raise PartError(f"ClipSpec {self.name}: {what} is a name, text, got {value_text(value)}",
                                source=source)
        needs, _ = FAMILIES[self.family]
        for what in needs:
            if getattr(self, what) is None:
                raise PartError(f"ClipSpec {self.name}: a {self.family} clip needs {what}= ({_EXAMPLES[what]}): "
                                f"its {_WORDS[what]}", source=source)
        if self.family in ("adhesive_base", "screw_base", "adhesive_clip") and self.width is None:
            object.__setattr__(self, "width", self.footprint[0])  # along the cable: its footprint's first side
        self._defaults()
        self._bore_over_face(source)

    def _defaults(self) -> None:
        """What a family's drawing reads that only aicad's typical sizes give a catalogue row (Decision 10), given a
        row of your own the same way, labelled: a push mount's envelope behind its panel (and its head across, its
        width), an edge clip's edge height, a P-clip's strap and its tab across."""
        hole_max = self.hole[1].value if self.hole is not None else None
        if self.family == "push":
            if self.behind is None:
                object.__setattr__(self, "behind", (sourced((hole_max + 4.0) * mm, AICAD_BEHIND),
                                                    sourced(BEHIND_LENGTH * mm, AICAD_BEHIND)))
            if self.footprint is None:
                object.__setattr__(self, "footprint", (self.width, self.width))  # its head: its width across
        if self.family == "edge" and self.edge_height is None:
            object.__setattr__(self, "edge_height", EDGE_HEIGHT)
        if self.family == "p_clip":
            if self.strap is None:
                object.__setattr__(self, "strap", STRAP)
            if self.footprint is None:
                tab = sourced((self.opening.value + 10.0) * mm, AICAD_TAB)
                object.__setattr__(self, "footprint", (self.width, tab))

    def _bore_over_face(self, source) -> None:
        """A clip that holds its bundle in its opening holds it under its top: a one-piece clip's height, a clamp
        ring's head at least its largest bundle (else its axis, aicad's reading, sits the cable below its own face)."""
        if self.seat != "bore" or self.bundle is None or self.family == "p_clip":
            return
        what, top = ("height", self.height) if self.family == "adhesive_clip" else ("head", self.head)
        if top.value < self.bundle[1].value - 1e-9:
            raise PartError(f"ClipSpec {self.name}: {article(self.family)} {self.family} holds its bundle in its "
                            f"opening, under its top: its {what} ({top.value:g}mm) at least its largest bundle "
                            f"({self.bundle[1].value:g}mm): {what}=, or bundle=(None, {top.value:g}*mm)",
                            source=source)

    def values(self) -> dict:
        return _flat(self)

    @property
    def part(self) -> str:
        return f'Clip("{self.name}", on=self.<part>, face="+z", at=xyz(...), along="x")'

    @property
    def seat(self) -> str:
        """How the cable sits in it: "rests" (a tie draws it onto the seat: its axis `height` + D/2 over the face) or
        "bore" (held in the opening: the axis fixed, `axis_fixed`)."""
        if self.family == "t_slot" and self.bundle is not None and self.tie is None and self.tie_max is None:
            return "bore"  # a clamp ring (HFCC), not a tie anchor
        return FAMILIES[self.family][1]

    @property
    def axis_fixed(self) -> float | None:
        """mm: a bore's axis over the face (`seat` "bore"): a P-clip's strap plus half its opening, a one-piece clip's
        height less half its widest bundle (aicad's reading: the cable's top at its top), a clamp ring's half its
        head (a ring standing on the face); None for a clip the cable rests on."""
        if self.seat != "bore":
            return None
        if self.family == "p_clip":
            strap = self.strap.value if self.strap is not None else STRAP.value
            return strap + self.opening.value / 2
        if self.family == "t_slot":
            return self.head.value / 2  # a clamp ring standing on the slot's face (assumed: the drawing's reading)
        return self.height.value - self.bundle[1].value / 2

    def extra(self) -> dict:
        why = {"p_clip": "its strap plus half its opening", "t_slot": "half its head, a ring standing on the face"}.get(
            self.family, "its height less half its widest bundle")
        out = {"family": self.family, "seat": "the cable rests on it: axis height + D/2" if self.seat == "rests" else
               f"held in its opening: axis {self.axis_fixed:g}mm over the face (aicad's reading: {why})"}
        for what in ("tie", "screw", "adhesive"):
            if getattr(self, what):
                out[what] = getattr(self, what)
        for what in ("adhesive_temp", "temp"):
            value = getattr(self, what)
            if value is not None:
                out[what] = f"{value[0].value:g} to {value[1].value:g} °C ({value[0].source.title})"
        if self.loop is not None:
            out["loop"] = f"{self.loop.value:g}N ({self.loop.source.title})"
        if self.reopenable:
            out["reopenable"] = True
        if self.grips_wall:
            out["grips_wall"] = "grips its hole's wall (a fir tree): a blind hole takes it (HellermannTyton 157-00169)"
        return out


STRAP = sourced(1.6 * mm, AICAD_STRAP)  # a P-clip's strap where its row gives none
EDGE_HEIGHT = sourced(9.0 * mm, AICAD_EDGE)  # an edge clip's edge height where its row gives none
EDGE_JAWS = Factor(3.0, AICAD_EDGE)  # mm: an edge clip's body this much thicker than the thickest edge it takes
_NOTED = ("unverified", "assumed")  # a source note that the catalogue line shows beside the source


def article(word: str) -> str:
    """"a" or "an" before `word` as it is read aloud: "an M3", "an HT_MB4A", "an adhesive base", "an 8mm hole", "an
    11mm", "a 3.4mm clearance hole", "a MISUMI_HFCN6", "a T-slot clip"."""
    import re

    number = re.match(r"\d+", word)
    if number:
        n = number.group()
        return "an" if n.startswith("8") or (len(n) in (2, 5) and n[:2] in ("11", "18")) else "a"
    letters = re.match(r"[A-Za-z]+", word)
    token = letters.group() if letters else ""
    if token.isupper() and len(token) <= 3:  # an initialism, read letter by letter: "an HT", "an M3", "an FDM"
        return "an" if token[0] in "AEFHILMNORSX" else "a"
    return "an" if token[:1].lower() in "aeiou" else "a"


def _noted_sources(spec) -> str:
    """Its values' sources, once each, a typical one marked "(typical)", and an unverified or assumed one's note in
    brackets beside it (W2 fix: "unverified" and "assumed" are visible on the catalogue line)."""
    from aicad.parts.data import _source_text

    own = getattr(spec, "source", "") or "your own (no source given)"
    texts = []
    for v in spec.values().values():
        if not isinstance(v, Sourced):
            texts.append(own)
            continue
        note = v.source.note or ""
        texts.append(_source_text(v, said=False) + (f" [{note}]" if note.startswith(_NOTED) else ""))
    return "; ".join(dict.fromkeys(texts))
_EXAMPLES = {"hole": "hole=(6.1*mm, 6.9*mm)", "panel": "panel=(0.7*mm, 3.5*mm)",
             "footprint": "footprint=(28*mm, 28*mm)", "height": "height=4.7*mm", "tie_max": "tie_max=5.4*mm",
             "fixing": "fixing=4.2*mm", "behind": "behind=(10.9*mm, 15*mm)",
             "bundle": "bundle=(None, 8*mm)", "opening": "opening=9.5*mm", "width": "width=12*mm",
             "edge": "edge=(1.0*mm, 3.0*mm)", "slot": "slot=6*mm", "head": "head=18*mm"}
_WORDS = {"hole": "hole window (min or None, max)", "panel": "panel window (min or None, max)",
          "footprint": "footprint on the face (along the cable, across)", "height": "seat's height over the face",
          "tie_max": "widest tie (G)", "fixing": "fixing hole", "bundle": "bundle window (min or None, max)",
          "opening": "opening (bore)", "width": "length along the cable", "edge": "edge window (min, max)",
          "slot": "extrusion's slot width", "head": "head across"}


def _name(spec, kind: str, source) -> None:
    if not isinstance(spec.name, str) or not spec.name.strip():
        raise PartError(f"a {kind}'s name is its catalogue name, text (name=\"MY_CLIP\"), got {value_text(spec.name)}",
                        source=source)
    if not isinstance(spec.source, str):
        raise PartError(f"{kind} {spec.name}: source is your text naming where its values come from (source=\"its "
                        f"datasheet\"), got {value_text(spec.source)}", source=source)


def _given(text: str, what: str) -> Source:
    return Source(text or f"{what} (no source given)", "given with its spec", "typical", note="given with its spec")


def _length(spec, kind, what, value, given, source, required=False) -> None:
    if value is None and not required:
        return
    if not (isinstance(value, Quantity) and value.dim == "length" and math.isfinite(value.value) and value.value > 0):
        raise PartError(f"{kind} {spec.name}: {what} is a length over 0 ({what}=4*mm), got {value_text(value)}",
                        source=source)
    if not isinstance(value, Sourced):
        object.__setattr__(spec, what, sourced(value, given))


_SIZES = ("footprint", "behind")  # two sizes, both given, in no order; the others are windows (min, max)


def _pair(spec, kind, what, given, source) -> None:
    value = getattr(spec, what)
    if value is None:
        return
    sizes = what in _SIZES
    ok = isinstance(value, (tuple, list)) and len(value) == 2 and all(
        v is None or (isinstance(v, Quantity) and v.dim == "length" and math.isfinite(v.value) and v.value > 0)
        for v in value) and value[1] is not None and (
        all(v is not None for v in value) if sizes else (value[0] is None or value[0].value <= value[1].value))
    if not ok:
        words = (f"{what} is ({_HALVES[what][0]}, {_HALVES[what][1]}), two lengths over 0 ({_EXAMPLES.get(what, '')})"
                 if sizes else f"{what} is (min, max), lengths over 0, min no more than max (min None where "
                               f"unpublished: {what}=(None, 3.2*mm))")
        raise PartError(f"{kind} {spec.name}: {words}, got {value_text(value)}", source=source)
    object.__setattr__(spec, what, tuple(None if v is None else v if isinstance(v, Sourced) else sourced(v, given)
                                         for v in value))


def _loop(spec, kind, given, source) -> None:
    value = spec.loop
    if value is None:
        return
    number = value.value if isinstance(value, Factor) else value
    if isinstance(number, bool) or not isinstance(number, (int, float)) or not (math.isfinite(number) and number > 0):
        raise PartError(f"{kind} {spec.name}: loop is its loop strength in N, a number over 0 (loop=225), got "
                        f"{value_text(number)}", source=source)
    if not isinstance(value, Factor):
        object.__setattr__(spec, "loop", Factor(float(value), given))


def _flat(spec) -> dict:
    """Its dimensions by name, a window's halves each (`hole_min`, `hole_max`), in field order."""
    out = {}
    for f in fields(spec):
        value = getattr(spec, f.name)
        if isinstance(value, Quantity):
            out[f.name] = value
        elif f.name in _PAIRS and value is not None:
            for half, v in zip(_HALVES[f.name], value):
                if v is not None:
                    out[f"{f.name}_{half}"] = v
    return out


# --- the rows -------------------------------------------------------------------------------------------------------

def _q(v, src):
    return None if v is None else sourced(v * mm, src)


def _w(lo, hi, src, lo_src=None):
    return (None if lo is None else sourced(lo * mm, lo_src or src), sourced(hi * mm, src))


def _temp(lo, hi, src):
    return (Factor(float(lo), src), Factor(float(hi), src))


TIES = {t.name: t for t in (
    TieSpec("HT_T50R", sourced(4.6 * mm, HT_T50R_SHEET), sourced(1.2 * mm, HT_T50R_SHEET), _w(1.5, 50, HT_T50R_SHEET),
            Factor(225.0, HT_T50R_SHEET)),
    TieSpec("HT_T18R", sourced(2.5 * mm, HT_T18R_RS), sourced(1.0 * mm, NOPSCAD), None, Factor(80.0, HT_T18R_RS)),
)}


def _push(name, hole, panel, src, *, bundle=None, tie_w=None, tie_src=None, loop=None, temp=None, tie=None,
          material="nylon", panel_src=None, head=None, head_src=None, grips_wall=False):
    """A push mount: its head (`head`, (along, across, height) from its drawing on `head_src`) and the envelope
    behind its panel aicad's own where no drawing gives them."""
    lo, hi = hole
    across = hi + 6.0
    along, wide, high, hs = (*head, head_src) if head is not None else (across, across, 6.0, AICAD_HEAD)
    return ClipSpec(name, "push", width=_q(along, hs), height=_q(high, hs), footprint=(_q(along, hs), _q(wide, hs)),
                    bundle=None if bundle is None else _w(*bundle, src), tie_max=_q(tie_w, tie_src or src), tie=tie,
                    hole=_w(lo, hi, src), panel=_w(*panel, panel_src or src),
                    behind=(_q(hi + 4.0, AICAD_BEHIND), _q(BEHIND_LENGTH, AICAD_BEHIND)),
                    loop=None if loop is None else Factor(float(loop), src),
                    temp=None if temp is None else _temp(*temp, src), material=material, grips_wall=grips_wall)


def _base(name, family, w, l, h, src, *, g=None, fixing=None, screw=None, fix_src=None, adhesive=None,
          adhesive_temp=None, temp=None, ad_src=None, material="nylon", base=None, base_src=HT_MB_BASE):
    return ClipSpec(name, family, height=_q(h, src), footprint=(_q(w, src), _q(l, src)), tie_max=_q(g, src),
                    fixing=_q(fixing, fix_src or src), screw=screw, adhesive=adhesive,
                    adhesive_temp=None if adhesive_temp is None else _temp(*adhesive_temp, ad_src or src),
                    temp=None if temp is None else _temp(*temp, src), material=material, base=_q(base, base_src))


def _clip(name, w, l, h, most, src):
    return ClipSpec(name, "adhesive_clip", height=_q(h, src), footprint=(_q(w, src), _q(l, src)),
                    bundle=(None, _q(most, src)), adhesive="synthetic rubber", adhesive_temp=_temp(-40, 60, src),
                    temp=_temp(-40, 60, src), reopenable=True)


def _pclip(name, opening, fixing, width, src, strap=None, temp=None, material="nylon", length=None):
    """A P-clip: its tab across the cable its published `length`, else aicad's own (`AICAD_TAB`)."""
    across = _q(length, src) if length is not None else _q(opening + 10, AICAD_TAB)
    return ClipSpec(name, "p_clip", width=_q(width, src), footprint=(_q(width, src), across),
                    bundle=(None, _q(opening, src)), opening=_q(opening, src), fixing=_q(fixing, src),
                    strap=_q(strap, src) if strap is not None else STRAP,
                    temp=None if temp is None else _temp(*temp, src), material=material)


def _edge(name, edge, src, *, bundle=None, width=None, height=None, tie_w=None, tie=None, loop=None, temp=None,
          material="nylon"):
    return ClipSpec(name, "edge", width=_q(width, src) if width else _q(15.0, AICAD_EDGE),
                    height=_q(height, src) if height else _q(13.3, AICAD_EDGE),
                    bundle=None if bundle is None else _w(*bundle, src), tie_max=_q(tie_w, src), tie=tie,
                    edge=_w(*edge, src), edge_height=EDGE_HEIGHT,
                    loop=None if loop is None else Factor(float(loop), src),
                    temp=None if temp is None else _temp(*temp, src), material=material)


def _tslot(name, slot, head, h, src, *, bore=None, h_src=None):
    return ClipSpec(name, "t_slot", width=_q(head, src), height=_q(h, h_src or src),
                    footprint=(_q(head, src), _q(head, src)), slot=_q(slot, src), head=_q(head, src),
                    bundle=None if bore is None else (None, _q(bore, src)), material="polyamide")


CLIPS = {c.name: c for c in (
    _push("HT_157_04130", (6.1, 6.9), (0.7, 3.5), HT_04130, bundle=(1.0, 35), tie_w=4.7, loop=150, temp=(-40, 105),
          grips_wall=True),
    _push("HT_150_15493", (5.7, 6.3), (1.0, 3.0), HT_15493, bundle=(7.0, 45), tie_w=4.6, loop=355, temp=(-40, 105)),
    _push("HT_156_00235", (8.0, 8.5), (1.5, 4.0), HT_00235, bundle=(1.0, 45), tie_w=4.6, loop=225, temp=(-40, 130),
          material="pa46", grips_wall=True),
    _push("HT_151_00229", (6.25, 6.55), (3.0, 3.0), HT_00229, tie_w=5.0, tie_src=HT_PBM_SHEETS, temp=(-40, 85),
          head=(6.6, 10.7, 10.2), head_src=HT_00229_HEAD),
    _push("PANDUIT_PBMS_H25", (6.4, 6.4), (None, 3.2), PANDUIT_B218, tie_w=4.8, tie_src=PANDUIT_TIE),
    _base("HT_MB3A", "adhesive_base", 19, 19, 3.8, HT_MB, g=4.1, fixing=3.1, fix_src=HT_MB3A_PAGE,
          adhesive="synthetic rubber", adhesive_temp=(-40, 60), temp=(-40, 60), ad_src=HT_MB3A_PAGE, base=1.2),
    _base("HT_MB4A", "adhesive_base", 28, 28, 4.7, HT_MB, g=5.4, fixing=4.0, fix_src=HT_MB4A3,
          adhesive="synthetic rubber", adhesive_temp=(-40, 60), temp=(-40, 60), base=1.5),
    _base("HT_MB5A", "adhesive_base", 37.7, 37.7, 7.1, HT_MB, g=8.9, adhesive="synthetic rubber",
          adhesive_temp=(-18, 66), temp=(-40, 85), ad_src=HT_MB5A_PAGE),
    _base("HT_MB3APT_A", "adhesive_base", 19, 19, 3.8, HT_MB3APT, g=4.4, fixing=3.1, adhesive="acrylate",
          adhesive_temp=(-40, 85), temp=(-40, 85), base=1.2),
    _base("HT_MB2", "screw_base", 12.5, 20.5, 3.3, HT_SCREW, fixing=5.0, screw="M4", temp=(-40, 85), material="pa66"),
    _base("HT_MB4", "screw_base", 28, 28, 6.5, HT_SCREW, fixing=4.2, screw="M4", temp=(-40, 85), material="pa66"),
    _base("HT_MB5", "screw_base", 38, 38, 8.0, HT_SCREW, fixing=4.7, screw="M4", temp=(-40, 85), material="pa66"),
    _clip("HT_RB5", 19, 19, 6, 5, HT_RB), _clip("HT_RB8", 25, 25, 11.5, 8, HT_RB),
    _clip("HT_RB14", 27.4, 33.2, 16, 14, HT_RB), _clip("HT_RB20", 27, 33, 25, 20, HT_RB),
    _pclip("HT_4D15", 15, 4.0, 15, HT_DCLIP, temp=(-40, 90), material="pom", length=25),
    _pclip("HT_6D15", 15, 6.0, 15, HT_DCLIP, temp=(-40, 90), material="pom", length=25),
    _pclip("HT_8D15", 15, 8.0, 15, HT_DCLIP, temp=(-40, 90), material="pom", length=25),
    _pclip("RICHCO_N4", 6.35, 5.18, 12.7, OLANDER, strap=1.6),
    _pclip("RICHCO_N6", 9.53, 4.37, 9.53, OLANDER, strap=1.6),
    _pclip("RICHCO_N8B", 12.70, 5.18, 12.7, OLANDER, strap=1.6),
    _edge("HT_151_00982", (1.0, 3.0), HT_00982, bundle=(5.0, 7.59), width=13, material="ss304"),
    _edge("HT_151_01699", (1.5, 2.0), HT_01699, bundle=(4.1, 7.0), width=9.5, material="ss304"),
    _edge("HT_156_01546", (0.5, 2.5), HT_01546, tie_w=3.4, temp=(-40, 105)),  # its PA66 is its tie's
    _edge("HT_T50REC9SD", (1.0, 3.0), HT_00551, bundle=(5, 50), tie_w=4.6, loop=225, width=14, temp=(-40, 105)),
    _edge("HT_EC1640", (1.6, 4.0), HT_02866, width=15, height=13.3, temp=(-40, 110), material="pa66"),
    _tslot("MISUMI_HFCN5", 6, 18, 14, MISUMI), _tslot("MISUMI_HFCN6", 8, 25, 19, MISUMI),
    _tslot("MISUMI_HFCC5", 6, 18, 14, MISUMI, bore=12, h_src=AICAD_HFCC),
    _tslot("MISUMI_HFCC6", 8, 25, 19, MISUMI, bore=16, h_src=AICAD_HFCC),
    ClipSpec("TIE_SLOT", "tie_slot", material="printed", source=f"{AICAD_TIE_SLOT} (typical)"),
)}


def clip(name: str = "HT_MB4A") -> ClipSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in CLIPS:
        _refuse("Clip", name, ", ".join(CLIPS) + " (aicad catalog clip)",
                'ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20*mm, 20*mm), height=4*mm, '
                'tie_max=4.8*mm, source="its datasheet")')
    return CLIPS[key]


def tie(name: str = "HT_T50R") -> TieSpec:
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in TIES:
        _refuse("Tie", name, ", ".join(TIES) + " (aicad catalog tie)",
                'TieSpec(name="MY_TIE", width=3.6*mm, thickness=1.2*mm, bundle=(1.5*mm, 35*mm), loop=180, '
                'source="its datasheet")')
    return TIES[key]


ITEMS = [*CLIPS.values(), *TIES.values()]  # the catalog's (`all_items`); not exported: aicad.parts' is data's
globals().update(CLIPS)
globals().update(TIES)
__all__ = ["CLIPS", "ClipSpec", "FAMILIES", "TIES", "TieSpec", "clip", "tie", *CLIPS, *TIES]
