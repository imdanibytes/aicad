"""Bought-in parts' data (D1 spec §1): motors, couplers, lead screws and their nuts, rods, linear bearings and their
housings, profile rails, ball bearings, pillow blocks, and the tools that reach their screws (DIN 911 hex keys,
screwdrivers). Every dimension is a `Sourced` value (the cards' type: a `Quantity` with its `Source`), so each cites
its drawing or standard; a value from a vendor listing or a search summary sits on a `typical` source and says
"typical, check your part". The NEMA 17 and 23 faces are the `nema_motor` card's own constants, so the card and
`aicad.parts.Nema` never disagree. A size the tables lack is `bad-part`, naming the sizes they have.

The numbers come from docs/superpowers/research/research_notes/Design know-how for printed mechanisms/
bought_in_parts.md (retrieved 2026-10-10), each source's URL below.

Pure Python: never imports OCP or `aicad.kernel`."""
import dataclasses
import math
import re
from dataclasses import dataclass, field, fields
from typing import ClassVar

from aicad.cards._core import Source, Sourced, sourced
from aicad.catalog import M2_5, M3, M4, M5, M6, Bearing, Bolt
from aicad.core.units import N, Quantity, deg, g, m, mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.hole import clearance
from aicad.parts.stock_data import RAIL_CUTS, CutStock


class PartError(AicadError):
    """A bought-in part with an unknown size or variant (D1 spec §7), naming the sizes that exist."""

    code = "bad-part"


# --- sources --------------------------------------------------------------------------------------------------------

_MOONS = "https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf"
MOONS_14 = Source("MOONS' hybrid stepper motors catalog", "p. 23, MS14HS dimensional drawing", "maker", url=_MOONS)
MOONS_LENGTHS = Source("MOONS' hybrid stepper motors catalog", "the body lengths (max) of each frame", "maker",
                       url=_MOONS)
LEISON = Source("Leison/Hanpose 17HS series catalog", "p. 1, the 17HS2xxx/3xxx/4xxx/8xxx body lengths", "maker",
                url="https://baa.vn/document/17hs-series-hanpose-dong-co-buoc-2-pha-lai-6877-catalog1.pdf")
NEMA_TYPICAL = Source("typical NEMA 17 body lengths", "a 20mm 'pancake' and a 60mm motor", "typical",
                      note="no primary drawing read gives them (Stepperonline's pages are blocked); MOONS' longest "
                           "NEMA 17 is 62.8mm max")
CONNECTOR_TYPICAL = Source("the connector's keep-out", "16 wide x 11 tall x 7 proud at the rear", "typical",
                           note="the D1 research's reading of MOONS' 7/11/16mm callouts (p. 37)")
COUPLER_VENDORS = Source("5x8mm aluminium helical couplers (vendor listings)", "Ø19 x 25mm, 2 x M3 set screws a "
                         "bore", "typical", url="https://handsontec.com/index.php/product/shaft-couplings/",
                         note="Vortex-RC the same; Misumi's GSASL20-5-8 slit coupling is Ø20 x 26mm")
COUPLER_SAME = Source("5x5 and 6.35x8 helical couplers (vendor listings, not verified)", "Ø19 x 25mm, the same envelope "
                      "as the 5x8mm coupler; the 6 and 6.35 bores take 2 x M4 set screws a side", "typical",
                      url="https://ifuturetech.org/?p=2608",
                      note="search summary only; no dimensioned source for these two sizes")
SET_SCREW_TYPICAL = Source("a coupler's set screws", "about 4.5mm from each end", "typical",
                           note="no dimensioned source; the research's estimate")
ISO_2904 = Source("ISO 2904 trapezoidal threads", "the designation's own major diameter and pitch, in ISO 2904's form",
                  "public",
                  url="https://accu-components.com/us/metric-trapezoidal-ring-thread-gauges/824967-JBO-RG-501198-CALIB",
                  note="only Tr8x1.5 is in ISO 2904's preferred series; Tr8x2 takes its form")
MULTI_START = Source("multi-start T8 lead screws (vendor listings)", "Tr8x8(P2): 4 starts, lead 8mm", "typical",
                     url="https://3dprintingusa.com/products/t8-brass-lead-nut")
T8_VENDORS = Source("T8 brass flange nuts (vendor listings)", "flange Ø22 x 3.5mm, 15mm long, body Ø10, 4 x Ø3.5 on "
                    "a 16mm circle", "typical", url="https://bc-robotics.com/shop/t8-brass-nut/",
                    note="3dprintingusa and makerstore the same; no maker drawing reached")
MYT_LM = Source("MYT linear bushings, metric LM series", "p. 8 (LM..UU); B read centre to centre, so the grooves sit "
                "(L - B)/2 = 3.25mm from each end of an LM8UU (the research read B between the grooves' inner edges: "
                "their centres 2.7mm from each end)", "maker",
                url="https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0015.pdf")
MYT_LML = Source("MYT linear bushings, metric LM..L series", "p. 11 (LM..LUU); B read centre to centre, as for the "
                 "LM..UU (the groove centres (L - B)/2 from each end)", "maker",
                 url="https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0018.pdf")
MYT_SC = Source("MYT linear motion ball slide unit SC", "p. 58", "maker",
                url="https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0065.pdf")
MYT_SH = Source("MYT slide support SH (the generic SK)", "p. 66", "maker",
                url="https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0073.pdf")
HIWIN = Source("HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K)", "tables 3.79 and 3.81", "maker",
               url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")
HIWIN_RATINGS = Source("HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K)", "table 3.76 (C over 50km, C0, M0X/M0Y/M0Z), "
                       "table 3.77 (radial rigidity Z0, Z1), table 3.79 (masses)", "maker",
                       url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf",
                       note="resellers drift from Hiwin (one lists the MGN12H at 4.27kN): Hiwin's are the values; "
                            "an unbranded rail is not Hiwin's (its play, its preload, its ratings unverified)")
HIWIN_HG = Source("HIWIN HG/QH catalog (GW-11-6-EN-2302-K)", "tables 3.4 (ratings), 3.5 (rigidity Z0, ZA, ZB), 3.6 "
                  "and 3.8 (HGH, HGW blocks), 3.9 (HGR rails, with their mass per metre)", "maker",
                  url="https://almotion.nl/wp-content/uploads/2020/01/HG_QH_serie.pdf")
HIWIN_HG_T2 = Source("HIWIN HG/QH catalog (GW-11-6-EN-2302-K)", "table 3.8: an HGW block's thread depth T2 (HGW15CC "
                     "7.0, HGW20CC 9.5)", "maker", url=HIWIN_HG.url,
                     note="T2, the through-hole thread depth; T1 8.9/10.0 per drawing (HGW15CC/HGW20CC): the smaller "
                          "is kept, the conservative depth for a screw's engagement")
HIWIN_RAIL_MASS = Source("HIWIN MGN/MGW catalog (GW-11-5-EN-2207-K)", "table 3.81: rail mass per metre", "maker",
                         url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")
NSK = Source("NSK miniature ball bearings (E126h)", "the abutment and fillet dimensions", "maker",
             url="https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/bearings/e126h.pdf")
NTN = Source("NTN 608 (MROSupply's listing quoting NTN)", "da max 12.2mm", "public",
             url="https://www.mrosupply.com/products/280159/as-markdown/")
KFL_VENDORS = Source("KFL08 flange bearings (vendor listings)", "bore 8, about 48 x 27 x 11mm, Ø5 holes 36 to 37mm "
                     "apart", "typical", url="https://grobotronics.com/pillow-block-flanged-8mm-kfl08.html?sl=en",
                     note="Sigmanortec 36mm, Grobotronics 37mm; holes 4.8 to 5mm")
KP_VENDORS = Source("KP08 pillow blocks (vendor listings)", "bore 8, 55mm long, 13mm thick, 29mm tall (the research "
                    "says 29 'wide': read as the height over the base), Ø5 holes 42mm apart", "typical", url="https://www.motedis.com/en/Pillow-blocks-8mm-KP08",
                    note="the axis 15mm over the base has no source: check your part")
DIN_911 = Source("DIN 911 hex keys (Böllhoff's data sheet)", "s, e max, l1, l2", "standard",
                 url="https://eshop-cz.boellhoff.com/out/media/pdf/DIN_911_Stahl_10.9___en.pdf")
WIHA_PH1 = Source("Wiha PicoFinish PH1 (261P series, Voltimum's listing)", "shaft Ø4, blade 60, handle Ø18",
                  "typical", url="https://cdn.automationdirect.com/static/specs/cutsheet/WT26110_cutsheet.pdf",
                  note="AutomationDirect's WT26110 sheet confirms 4.0 x 60mm")
WIHA_PH2 = Source("Wiha SoftFinish PH2", "shaft Ø6, handle Ø36 (search summary); blade 100mm", "typical",
                  url="https://aimsindustrial.com.au/products/wiha-softfinish-phillips-screwdriver")
FLANGE_23_TYPICAL = Source("a NEMA 23's flange", "5mm thick, its through holes in it", "typical",
                           note="MOONS' p. 43 drawing read gives no flange thickness; 57mm steppers' flanges are about "
                                "5mm: check your part")
SCREW_FOR_HOLE = Source("the screw a maker's hole takes", "the metric screw whose ISO 273 clearances (close to "
                        "loose) bracket the hole", "typical",
                        note="assumed: the drawings give the hole, not the screw (R1: aicad names the screw so "
                             "screw_fits and reach can read the hole)")
NEMA23_SCREW = Source("the screw a NEMA 23's flange holes take", "M4: the Ø5.0 +/-0.25 holes (Novanta) clear it at any "
                      "tolerance; #10 (4.83mm) only near nominal; M5 (5.0mm) not", "typical",
                      url="https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2026/01/"
                          "Nema23_motors_2022.pdf",
                      note="assumed: no maker drawing names the bolt; the hole equals M5's nominal diameter rather "
                           "than clearing it (R1 research)")
HELICAL_RATED = Source("a hobby D20L25 helical coupler's rating", "taken as Misumi's CPLCN20 slit coupling: 1N·m, "
                       "170N·m/rad", "typical", url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1124.pdf",
                       note="assumed: the hobby coupler has no published rating (R1 research); a NEMA 23's holding "
                            "torque outlasts it: the 25mm class at 2N·m is the safer choice")
MISUMI_SLIT = Source("Misumi slit couplings, clamping (CPLCN)", "2019 US catalogue p. 1124-1125: L, hub length, "
                     "rated torque, torsional stiffness, misalignment", "maker",
                     url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1124.pdf")
MISUMI_OLDHAM = Source("Misumi Oldham couplings, clamping (CPOC)", "2019 US catalogue p. 1114-1115", "maker",
                       url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1114.pdf",
                       note="'When more than one misalignments are occuring simultaneously, the allowable maximum "
                            "value of each will be reduced by 1/2'")
MISUMI_JAW = Source("Misumi jaw couplings, clamping (CPJC)", "2019 US catalogue p. 1118-1119: blue (80A) and red "
                    "(98A) spiders", "maker", url="https://mx.misumi-ec.com/en/pdf/fa/2019/2019_US_1118.pdf")
HUB_ASSUMED = Source("a clamping hub's screw", "at the hub's middle", "typical",
                     note="assumed: Misumi's Oldham and jaw drawings read give no hub length")
HAND_TYPICAL = Source("the hand turning a key or a driver", "a Ø20 x 20mm zone beyond its shaft", "typical",
                      note="the D1 spec's Ø20mm; no source on tool-swing room: the reach check is conservative")


def _plain(q: Quantity) -> Quantity:
    """`q` as a plain `Quantity` (a `Sourced` value's number and dimension): what a part's geometry takes."""
    return Quantity(q.value, q.dim)


# batch 8 (carry-over 1): how much wider than a maker's stated hole a screw's head must be to bear on it
HEAD_BEARS = Source("a screw head's bearing on a maker's stated hole", "the head at least 1mm wider than the hole "
                    "(0.5mm a side)", "typical",
                    note="assumed: no maker states one; it covers ISO 4762's least head diameter (0.22mm under the "
                         "nominal on an M4) and the hole's edge chamfer. An M4's 7mm head on a BK10's 6.6mm hole "
                         "bears 0.2mm a side and pulls through")
HEAD_MARGIN = sourced(1.0 * mm, HEAD_BEARS)

# batch 10 (fuzz B21): the largest size a part's length takes, aicad's bound (not a maker's number): far past it
# OpenCascade loses its fixed tolerances and fails, hangs (a BallScrew 3.6e81mm long spun in its fuse) or crashes (a
# face 1e200mm out segfaults: OCCT-050). The kernel refuses a sketch past it (`kernel.sketch.sketch_face`).
SIZE_LIMIT = Quantity(1e6, "length")


def check_size(value: Quantity, what: str, source) -> None:
    """Refuse a part's length `value` that is not finite or is larger than `SIZE_LIMIT` (a kilometre), naming `what`
    (`DragChain("IGUS_08_20_R38") stroke`) and the limit (batch 10, fuzz B17, B21). Its sign is the caller's to
    check."""
    v = value.value
    if not math.isfinite(v):
        raise PartError(f"{what} is {value}, not a size: give a finite length (up to {SIZE_LIMIT}, a kilometre)",
                        source=source)
    if abs(v) > SIZE_LIMIT.value:
        raise PartError(f"{what} is {value}: aicad takes a part's sizes up to {SIZE_LIMIT} (a kilometre; far past it "
                        f"OpenCascade fails or crashes, OCCT-050): give its real size", source=source)


def _maker_holes(screw, d: Quantity, cbore: tuple | None = None, named: bool = False):
    """What `Holes(...)` takes for a bought part's mounting holes (R1): the maker's hole of diameter `d` (and, with
    `cbore=(diameter, depth)`, its counterbore) for the spec's `screw`, as `hole.clearance(screw, d=, cbore=)`, so
    `screw_fits` (any screw thinner than `d`, its head wider) and `reach` read it; a bare diameter `d` when the spec
    names no `screw` (a spec of your own: `screw_fits` and `reach` then say which spec field to give). A bare hole cannot state its
    counterbore, so `cbore` is not cut here then: the part cuts it as its own blind hole, `_bare_cbore`. `d` and
    `cbore` may be `Sourced` values: they are read plain. W3 fix 5: `named=True`, the maker's drawing names `screw` for
    the hole (`hole.clearance(..., named=True)`: a hole no wider than the screw passes it at no clearance, said)."""
    d = _plain(d)
    if screw is None:
        return d
    return clearance(screw, d=d, cbore=None if cbore is None else tuple(_plain(c) for c in cbore), named=named)


def _bare_cbore(screw, cbore_d: Quantity, cbore_h: Quantity) -> tuple | None:
    """What a part cuts as its own blind counterbore, `Holes(*_bare_cbore(...), at=)`: `(diameter, depth)` plain when
    the spec names no `screw` (its hole is bare and cannot state one), else None (`_maker_holes` states it)."""
    return None if screw is not None else (_plain(cbore_d), _plain(cbore_h))


def _screw_hardware(screw) -> dict:
    """The `hardware=` keyword of a port on a part's mounting holes: `**_screw_hardware(s.screw)`, nothing when the
    spec names no screw."""
    return {} if screw is None else {"hardware": screw}


def _s(values, source: Source, unit: Quantity = mm) -> tuple:
    """`values` as `Sourced` quantities of `unit` (mm: lengths) on `source`."""
    return tuple(sourced(v * unit, source) for v in values)


def _sizes(values) -> str:
    return ", ".join(f"{v:g}" for v in values)


def _source_text(value: Sourced, said: bool = True) -> str:
    """`value`'s source with its URL; a typical one begins "typical, check your part: " (`said`) or ends "(typical)"."""
    text = str(value.source) + (f" ({value.source.url})" if value.source.url else "")
    if not value.typical:
        return text
    return ("typical, check your part: " + text) if said else text + " (typical)"


# The keys of a bought part's catalog reply (`aicad catalog`, `actions.catalog_item`): the reply is flat, a spec's
# dimensions and extras are added by name, so none may take one of these. `name` and `source` are the spec's own text
# fields (not dimensions), and `kind` its class variable, so only these three can be a spec's field.
REPLY_FIELDS = {"module": "the import's module (aicad.parts)", "part": "how to place it",
                "values": 'whether its values are "typical" or the "datasheet"\'s'}
REPLY_KEYS = ("kind", "name", "module", "part", "import", "values", "source")


def _own_annotations(cls) -> dict:
    """The annotations `cls` itself declares (its dataclass fields and class variables), by name."""
    try:
        import annotationlib  # Python 3.14: annotations are evaluated lazily; a forward reference stays a name
    except ImportError:
        import inspect

        return inspect.get_annotations(cls)
    return annotationlib.get_annotations(cls, format=annotationlib.Format.FORWARDREF)


def check_reply_keys(item) -> None:
    """Refuses a bought part whose dimension or extra takes a key of the catalog reply (`REPLY_KEYS`), naming it."""
    for where, keys in (("field", item.values()), ("extra", item.extra())):
        for key in keys:
            if key in REPLY_KEYS:
                raise PartError(f"{type(item).__name__} {item.name} has the {where} `{key}`, a key of the catalog's "
                                f"reply: rename it (`grid` rather than `module`), or the line loses what it names",
                                source=caller_source())


@dataclass(frozen=True)
class Supplied:
    """Something a bought part comes with that the model draws no part for (F1, spec §1.1): a coupler's clamp screws,
    a foot's stud. `designation` what it is ("ISO 4762 M3, length as supplied"), `qty` how many per part, `why` the
    words the BOM's "comes with" row prints, `source` the spec's `Source` it is read from (its text where none)."""

    designation: str
    qty: int
    why: str
    source: object


def _spec_source(spec, value):
    """`value`'s `Source` where it is sourced, else `spec`'s own text (your own's)."""
    return value.source if isinstance(value, Sourced) else (getattr(spec, "source", "") or "your own (no source given)")


class _BoughtIn:
    """What every bought-in spec has: its values with their sources, how to place it, its catalog words. A spec's
    dimensions are fields (and `extra()` keys) that the catalog reply lists by name: none may be called `module`,
    `part` or `values`, which the reply keeps for itself (`REPLY_FIELDS`)."""

    bought_in: ClassVar[bool] = True
    aliases: ClassVar[tuple[str, ...]] = ()
    words: ClassVar[tuple[str, ...]] = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        for name in _own_annotations(cls):
            if name in REPLY_FIELDS:
                raise PartError(f"{cls.__name__} has a field `{name}`, which the catalog's reply keeps for "
                                f"{REPLY_FIELDS[name]}: rename it (`grid` rather than `module`), or its catalog line "
                                f"loses what that key names", source=caller_source())

    def values(self) -> dict[str, Quantity]:
        """Its dimensions by field name, in field order (a `Sourced` value each in the tables)."""
        out = {}
        for f in fields(self):
            value = getattr(self, f.name)
            if isinstance(value, Quantity):
                out[f.name] = value
        return out

    def sources(self) -> dict[str, str]:
        """Each dimension's source as text; a user's plain value its item's `source`."""
        own = getattr(self, "source", "") or "your own (no source given)"
        return {k: _source_text(v) if isinstance(v, Sourced) else own for k, v in self.values().items()}

    @property
    def source_text(self) -> str:
        """Its sources, once each, a typical one marked "(typical)": the catalog line says "typical values: check
        your part" once."""
        own = getattr(self, "source", "") or "your own (no source given)"
        texts = (_source_text(v, said=False) if isinstance(v, Sourced) else own for v in self.values().values())
        return "; ".join(dict.fromkeys(texts))

    @property
    def typical(self) -> bool:
        return any(isinstance(v, Sourced) and v.typical for v in self.values().values())

    @property
    def import_name(self) -> str | None:
        """The name `from aicad.parts import ...` takes for this very item, or None (looked up in the module that
        defines its class: `data` or `drive_data`)."""
        import sys

        module = sys.modules.get(type(self).__module__)
        found = vars(module) if module is not None else globals()
        return next((k for k, v in found.items() if v is self and k.isupper()), None)

    def extra(self) -> dict:
        """More to show in the catalog than its dimensions (a motor's lengths)."""
        return {}

    def supplied(self) -> tuple:
        """What it comes with that the model draws no part for (F1: `Supplied` rows, the BOM's "comes with"): none."""
        return ()

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name})"


def _screw_extra(screw, source: Source = SCREW_FOR_HOLE) -> dict:
    """The catalog's line for the screw a part's holes take (R1), its source named; nothing when it names none."""
    return {} if screw is None else {"screw": f"{screw.name} ({source.where})"}


def _refuse(what: str, given, have: str, own: str):
    raise PartError(f"{what} {value_text(given)}: aicad.parts has {have}; a part of your own is {own}",
                    source=caller_source())


# --- motors ---------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class NemaSpec(_BoughtIn):
    """A NEMA hybrid stepper motor: its face (`flange` square at most, the `pilot` boss `pilot_h` proud, four `screw`s
    on a `bolts` square, `tapped` deep into the motor, or through `flange_hole`s in a `flange_t` flange on NEMA 23),
    its `shaft` (`shaft_length` from the boss face, a D-flat `flat` across over its last `flat_length`), its body
    `length` (one of `lengths`) and a `connector` keep-out (width, height, proud). Its `torque`: holding torque, rotor
    inertia and the pull-out fractions, NEMA 17 at 34, 40 and 48mm only (G2b); R1: a NEMA 23 `model` brings its own,
    with pull-out curves by supply, and a `brake` its power-off brake's static torque (None: none)."""

    kind: ClassVar[str] = "motor"
    aliases: ClassVar[tuple[str, ...]] = ("motor", "stepper", "stepper motor", "nema", "nema motor")

    size: int
    length: Quantity
    lengths: tuple
    flange: Quantity
    bolts: Quantity
    pilot: Quantity
    pilot_h: Quantity
    shaft: Quantity
    shaft_length: Quantity
    flat_length: Quantity
    flat: Quantity
    tapped: Quantity | None
    flange_hole: Quantity | None
    screw: Bolt | None
    connector: tuple
    flange_t: Quantity | None = None
    source: str = field(default="", compare=False)
    torque: object = None  # a drive_data.MotorTorque, or None
    screw_source: Source | None = None  # why `screw` is the one it is, where its drawing does not name it (assumed)
    model: str = ""  # R1: a NEMA 23's catalogue model (drive_data.NEMA23_MODELS)
    brake: Quantity | None = None  # R1: a power-off brake's static torque (None: none)
    lead: str = ""  # W1: its stock lead's catalogue name (aicad.cables.catalogue: LEAD_23HS22), "" for none
    full_steps: int = 200  # its full steps a turn: a 1.8deg hybrid stepper (every catalogue row; `controller_ok`)

    @property
    def name(self) -> str:
        return f"NEMA{self.size}" + (f" {self.model}" if self.model else "")

    @property
    def words(self) -> tuple[str, ...]:
        return (str(self.size), f"nema{self.size}")

    @property
    def part(self) -> str:
        """The call that makes this spec: a model's, or the size and length; a brake that is not the model's own
        said (`brake=1.5*N*m`)."""
        from aicad.parts.drive_data import NEMA23_MODELS

        own = NEMA23_MODELS[self.model].brake if self.model in NEMA23_MODELS else None
        brake = (f", brake={self.brake.value:g}*N*m" if self.brake is not None and (
            own is None or abs(self.brake.value - own.value) > 1e-9) else "")
        if self.model:
            return f'Nema({self.size}, model="{self.model}"{brake})'
        return f"Nema({self.size}, length={self.length.value:g}*mm{brake})"

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The four screws' centres about the shaft's axis, counter-clockwise from (-u, -v), for `Holes(at=)`."""
        h = Quantity(self.bolts.value / 2, "length")
        return [(-h, -h), (h, -h), (h, h), (-h, h)]

    def extra(self) -> dict:
        out = {"lengths": "/".join(f"{x.value:g}" for x in self.lengths) + "mm"}
        if self.screw is None:
            out["screw"] = "none: its spec names no screw (NemaSpec(..., screw=M4): screw_fits and reach read it)"
        elif self.screw_source is not None and self.screw == getattr(_NEMA.get(self.size), "screw", None):
            # the catalog NEMA 23's own bolt: its drawing gives the hole, not the bolt (a screw of your own is not)
            out["screw"] = f"{self.screw.name} ({self.screw_source.note})"
        else:
            out["screw"] = self.screw.name
        if self.torque is not None:
            holding = self.torque.holding  # the keys are the paths a part file types: spec.torque.holding
            band = getattr(holding, "tolerance", None)
            out["torque.holding"] = f"{holding}" + (f" (tolerance {band[0].value:g} to {band[1]})" if band else "")
            if self.torque.curves:
                out["torque.supplies()"] = "/".join(f"{v:g}" for v in self.torque.supplies()) + "V" + (
                    f" ({self.torque.twin}'s curves)" if self.torque.twin else "")
        if self.brake is not None:
            out["brake"] = f"{self.brake}"
        if self.lead:
            out["lead"] = self.lead
        return out


FLANGE_14, BOLTS_14, TAPPED_14, PILOT_14, PILOT_H_14, SHAFT_14, SHAFT_L_14, FLAT_L_14, FLAT_14 = _s(
    (35.3, 26, 3, 22, 2, 5, 24, 15, 4.5), MOONS_14)
CONNECTOR = _s((16, 11, 7), CONNECTOR_TYPICAL)
_LENGTHS = {
    14: _s((27.3, 36, 55.5), MOONS_LENGTHS),
    17: (sourced(20 * mm, NEMA_TYPICAL), *_s((34, 40, 48), LEISON), sourced(60 * mm, NEMA_TYPICAL)),
    23: _s((39, 45, 55, 77, 112), MOONS_LENGTHS),
}
_DEFAULT_LENGTH = {14: 36, 17: 40, 23: 55}


def nema(size: int = 17, length: Quantity | None = None, torque: Quantity | None = None,
         inertia: Quantity | None = None, *, model: str | None = None, brake: Quantity | None = None,
         lead: str | None = None) -> NemaSpec:
    """A NEMA 14, 17 or 23 stepper of body `length` (one of the drawings' families; default 36, 40 and 55mm): at its
    default length the module's `NEMA14`, `NEMA17` or `NEMA23` itself. `torque` (holding, N·m) and `inertia` (rotor,
    g·cm²) from your motor's datasheet replace the table's (G2b: NEMA 17 at 34, 40 and 48mm has one). R1: a NEMA 23
    `model` ("23HS22-2804S", ...: `drive_data.NEMA23_MODELS`) brings its length, shaft, torque and pull-out curves by
    supply (and a braked model its brake); `brake` a power-off brake's static torque from your datasheet. W1: `lead` its
    stock lead's catalogue name (`"LEAD_17HS19"`; a NEMA 23 model names its own)."""
    if model is not None:
        spec = _model23(size, model, length)
    else:
        spec = _nema(size, length)
    if lead is not None:
        spec = dataclasses.replace(spec, lead=_lead(lead))
    if brake is not None:
        brake = require(brake, "torque", "Nema brake", caller_source())
        if brake.value < 0:  # batch 7 (audit m10)
            raise PartError(f"Nema brake {brake}: a power-off brake's static torque is 0N·m or more, from your motor's "
                            f"datasheet (brake=1.5*N*m)", source=caller_source())
        spec = dataclasses.replace(spec, brake=brake)
    if torque is not None or inertia is not None:
        return dataclasses.replace(spec, torque=_torque(spec, torque, inertia))
    if model is not None or brake is not None or lead is not None:
        return spec
    constant = _NEMA.get(size) if isinstance(size, int) else None
    return constant if constant is not None and spec == constant else spec


def _lead(name) -> str:
    """A stock lead's catalogue name (W1: a `CableSpec` with a `stock` length; the catalogue's own spec passed as
    itself is taken by its name), else `bad-part` naming them and the route for a lead of your own: no `lead=`, and a
    `Cable` of its `CableSpec` from the motor's `lead` port (the name only words one `reaches` line)."""
    from aicad.cables.catalogue import CABLES

    if isinstance(getattr(name, "name", None), str) and CABLES.get(name.name.upper()) is name:
        name = name.name
    key = name.strip().upper() if isinstance(name, str) else None
    if key not in CABLES or CABLES[key].stock is None:
        leads = ", ".join(k for k, c in CABLES.items() if c.stock is not None)
        raise PartError(f"Nema lead {value_text(name)}: aicad.parts has stock leads {leads}; a lead of your own is no "
                        f"lead= here and Cable(CableSpec(name=\"MY_LEAD\", od=4*mm, cores=4, flex_rated=False, "
                        f"stock=500*mm, source=\"its drawing\"), ends=(motor.lead, junction)) (its length line and "
                        f"reaches read its stock)", source=caller_source())
    return key


def _model23(size, model, length=None) -> NemaSpec:
    """A NEMA 23 catalogue model's spec (R1): NEMA 23's face, the model's length, shaft, torque and brake."""
    from aicad.parts.drive_data import NEMA23_MODELS, nema23_model

    if size != 23 or isinstance(size, bool):
        known = isinstance(model, str) and model.strip().upper() in NEMA23_MODELS
        fix = (f'Nema(23, model="{model.strip().upper()}")' if known else
               "Nema(23, model=...) with one of them" + (f", or a NEMA {size} by length, Nema({size}, length=40*mm)"
                                                         if isinstance(size, int) and size in _LENGTHS and size != 23
                                                         else ""))
        given = "Nema(model=...) with no size" if size is None else f"Nema({value_text(size)}, model=...)"
        raise PartError(f"{given}: aicad.parts has models for NEMA 23 only ({', '.join(NEMA23_MODELS)}): {fix}",
                        source=caller_source())
    found = nema23_model(model)
    if length is not None and abs(require(length, "length", "Nema length", caller_source()).value
                                  - found.length.value) > 1e-6:
        _refuse("Nema length", length, f"{found.name} at {found.length} only",
                f'Nema(23, model="{found.name}") without length= (the model has its own), or Nema(23, length=...) '
                f"with no model")
    base = _nema(23, None)
    return dataclasses.replace(base, length=found.length, lengths=(found.length,), shaft=found.shaft,
                               torque=found.torque, model=found.name, brake=found.brake, lead=found.lead)


def _torque(spec, torque, inertia):
    """The motor's torque data (G2b): NEMA 17's table by length, the user's datasheet values replacing it; a NEMA 23
    of no model the lower of Novanta's two curves (R1), a supply then needed."""
    from aicad.parts.drive_data import NEMA23_SHAPE, NEMA23_SHAPE_SOURCE, MotorTorque

    table = spec.torque
    source = caller_source()
    holding = require(torque, "torque", "Nema torque", source) if torque is not None else (
        table.holding if table is not None else None)
    rotor = require(inertia, "inertia", "Nema inertia", source) if inertia is not None else (
        table.rotor if table is not None else None)
    if holding is None or rotor is None:
        raise PartError(f"Nema({spec.size}) of {spec.length} has no torque data in aicad.parts (it has NEMA 17 at 34, "
                        f"40 and 48mm, and NEMA 23 by model: Nema(23, model=\"23HS22-2804S\"), aicad catalog nema23): "
                        f"give both, Nema({spec.size}, torque=1.26*N*m, inertia=300*g*cm**2) from your motor's "
                        f"datasheet", source=source)
    if table is None and spec.size == 23:  # R1: no curve of its own: Novanta's lower, by supply
        return MotorTorque(holding, rotor, None, None, None, None, NEMA23_SHAPE_SOURCE, curves=NEMA23_SHAPE)
    return MotorTorque(holding, rotor, *((table.current, table.resistance, table.inductance, table.pullout,
                                          table.source) if table is not None else (None,) * 5),
                       **({"curves": table.curves, "twin": table.twin, "current_source": table.current_source}
                          if table is not None else {}))


_NEMA: dict[int, NemaSpec] = {}


def _nema(size, length) -> NemaSpec:
    from aicad.cards import nema_motor as card  # the card's own values: NEMA 17 and 23's face and shaft

    n = size if isinstance(size, int) and not isinstance(size, bool) else None
    if n not in _LENGTHS:
        _refuse("Nema size", size, "NEMA 14, 17 and 23 (Nema(17))", "a NemaSpec(...) of your own: Nema(spec=...)")
    lengths = _LENGTHS[n]
    want = _DEFAULT_LENGTH[n] if length is None else require(length, "length", "Nema length", caller_source()).value
    chosen = next((x for x in lengths if abs(x.value - want) < 1e-6), None)
    if chosen is None:
        _refuse(f"Nema({n}) length", length, f"the body lengths {_sizes(x.value for x in lengths)}mm",
                f"Nema(spec=dataclasses.replace(parts.nema({n}), length={want:g}*mm, torque=None, "
                f"source=\"your motor's drawing\"))")
    from aicad.parts.drive_data import motor_torque  # lazy: drive_data imports this module's _BoughtIn

    torque = motor_torque(n, chosen)
    if n == 14:
        return NemaSpec(14, chosen, lengths, FLANGE_14, BOLTS_14, PILOT_14, PILOT_H_14, SHAFT_14, SHAFT_L_14, FLAT_L_14,
                        FLAT_14, TAPPED_14, None, M3, CONNECTOR, torque=torque)
    face = card.face(n)
    if n == 17:
        return NemaSpec(17, chosen, lengths, face.flange, face.bolts, face.pilot, face.pilot_h, face.shaft,
                        card.SHAFT_L_17, card.FLAT_L_17, card.FLAT_17, face.tapped, None, M3, CONNECTOR,
                        torque=torque)
    return NemaSpec(23, chosen, lengths, face.flange, face.bolts, face.pilot, face.pilot_h, face.shaft,
                    card.SHAFT_L_23, card.FLAT_L_23, card.FLAT_23, None, face.flange_hole, face.screw, CONNECTOR,
                    sourced(5 * mm, FLANGE_23_TYPICAL), torque=torque, screw_source=NEMA23_SCREW)


@dataclass(frozen=True, repr=False)
class CouplerSpec(_BoughtIn):
    """A shaft coupler joining a `d1` and a `d2` shaft: `od` x `length`, its `set_screw`s `set_from_end` from each
    end (a clamping hub's cap screws, `clamped`). `style` "helical", or (R1, Misumi) "slit", "oldham" or "jaw" (its
    `spider`); its rated `torque`, its torsional `stiffness` (a torque per radian: N·m/rad), the misalignment it
    takes, `lateral` and `angular`."""

    kind: ClassVar[str] = "coupler"
    aliases: ClassVar[tuple[str, ...]] = ("coupler", "coupling", "shaft coupler", "flexible coupler", "helical coupler",
                                          "slit coupler", "oldham coupler", "jaw coupler")

    name: str
    d1: Quantity
    d2: Quantity
    od: Quantity
    length: Quantity
    set_from_end: Quantity
    style: str = "helical"
    set_screw: Bolt = M3
    torque: Quantity | None = None  # R1: its rated torque
    stiffness: Quantity | None = None  # R1: torsional, N·m per radian (stored as a torque: per radian)
    lateral: Quantity | None = None  # R1: the parallel misalignment it takes
    angular: Quantity | None = None  # R1: the angular misalignment it takes
    clamped: bool = False  # R1: clamping hubs, their screws cap screws (not set screws)
    spider: str = ""  # R1: a jaw coupler's spider ("blue", "red")
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        more = "" if self.style == "helical" else f', kind="{self.style}", od={self.od.value:g}*mm' + (
            f', spider="{self.spider}"' if self.spider else "")
        return f"Coupler({self.d1.value:g}*mm, {self.d2.value:g}*mm{more})"

    def extra(self) -> dict:
        # the rated torque is the `torque` field, which the line already lists with the dimensions
        return {"set_screw": self.set_screw.name + (" (the clamp screw)" if self.clamped else ""), "style": self.style}

    def supplied(self) -> tuple:
        """F1: a clamping coupler's two clamp screws, one per hub, which come in it (its maker's catalogue gives their
        size, not their length: "length as supplied"); a set-screw coupler's grub screws are not cap screws and are
        not listed."""
        if not self.clamped:
            return ()
        return (Supplied(f"ISO 4762 {self.set_screw.name}, length as supplied", 2,
                         "the clamp screws, supplied with the coupler", _spec_source(self, self.set_from_end)),)


def _coupler(d1: float, d2: float) -> CouplerSpec:
    name = "COUPLER_" + f"{d1:g}X{d2:g}".replace(".", "_")
    source = COUPLER_VENDORS if (d1, d2) == (5, 8) else COUPLER_SAME
    return CouplerSpec(name, *_s((d1, d2), source), *_s((19, 25), source), sourced(4.5 * mm, SET_SCREW_TYPICAL),
                       set_screw=M4 if 6.35 in (d1, d2) else M3, torque=sourced(1 * N * m, HELICAL_RATED),
                       stiffness=sourced(170 * N * m, HELICAL_RATED))


COUPLER_5X8, COUPLER_5X5, COUPLER_6_35X8 = _coupler(5, 8), _coupler(5, 5), _coupler(6.35, 8)


def _misumi(style, od, length, d1, d2, torque, stiffness, lateral, angular, screw, from_end, source, spider=""):
    """A Misumi clamping coupling (R1): `from_end` where its clamp screws sit (a slit hub's middle, Misumi's hub
    length; else the hub's middle assumed), the rest its catalogue's."""
    tag = {"slit": "SLIT", "oldham": "OLDHAM", "jaw": "JAW"}[style] + f"_{od:g}" + (spider[:1].upper() if spider
                                                                                      else "")
    name = f"COUPLER_{tag}_" + f"{d1:g}X{d2:g}".replace(".", "_")
    at = sourced(from_end * mm, source if style == "slit" else HUB_ASSUMED)
    return CouplerSpec(name, *_s((d1, d2, od, length), source), at, style, screw,
                       torque=sourced(torque * N * m, source), stiffness=sourced(stiffness * N * m, source),
                       lateral=sourced(lateral * mm, source), angular=sourced(angular * deg, source), clamped=True,
                       spider=spider)


#                                    style    od  L   d1    d2  torque stiff lat  ang screw from_end source
COUPLER_SLIT_20_6_35X8 = _misumi("slit", 20, 26, 6.35, 8, 1, 170, 0.10, 2, M2_5, 3.75, MISUMI_SLIT)
COUPLER_SLIT_25_6_35X8 = _misumi("slit", 25, 31, 6.35, 8, 2, 380, 0.15, 2, M3, 4.25, MISUMI_SLIT)
COUPLER_SLIT_25_6_35X10 = _misumi("slit", 25, 31, 6.35, 10, 2, 380, 0.15, 2, M3, 4.25, MISUMI_SLIT)
COUPLER_SLIT_25_8X10 = _misumi("slit", 25, 31, 8, 10, 2, 380, 0.15, 2, M3, 4.25, MISUMI_SLIT)
COUPLER_OLDHAM_20_6_35X8 = _misumi("oldham", 20, 33, 6.35, 8, 1.2, 60, 1.5, 3, M2_5, 5, MISUMI_OLDHAM)
COUPLER_OLDHAM_25_6_35X10 = _misumi("oldham", 25, 39, 6.35, 10, 2, 140, 2.0, 3, M3, 6, MISUMI_OLDHAM)
COUPLER_JAW_20B_6_35X8 = _misumi("jaw", 20, 30, 6.35, 8, 1.8, 16, 0.20, 1, M2_5, 5, MISUMI_JAW, "blue")
COUPLER_JAW_20R_6_35X8 = _misumi("jaw", 20, 30, 6.35, 8, 5, 55, 0.10, 1, M2_5, 5, MISUMI_JAW, "red")
CLAMPING_COUPLERS = (COUPLER_SLIT_20_6_35X8, COUPLER_SLIT_25_6_35X8, COUPLER_SLIT_25_6_35X10, COUPLER_SLIT_25_8X10,
                     COUPLER_OLDHAM_20_6_35X8, COUPLER_OLDHAM_25_6_35X10, COUPLER_JAW_20B_6_35X8,
                     COUPLER_JAW_20R_6_35X8)
COUPLERS = (COUPLER_5X8, COUPLER_5X5, COUPLER_6_35X8, *CLAMPING_COUPLERS)
COUPLER_KINDS = ("helical", "slit", "oldham", "jaw")


def coupler(d1: Quantity = 5 * mm, d2: Quantity = 8 * mm, kind: str = "helical", od: Quantity | None = None,
            spider: str | None = None) -> CouplerSpec:
    """The coupler joining a `d1` and a `d2` shaft (either order): `kind` "helical" (vendor-typical Ø19 x 25), or
    Misumi's clamping "slit", "oldham" or "jaw" (R1, with their rated torque and stiffness); `od` picks a class (20
    or 25mm; default the highest rated that has the bores: a NEMA 23 needs the 25mm class's 2N·m), `spider` a jaw
    coupler's ("blue" or "red", default red, the stiffer)."""
    source = caller_source()
    if kind not in COUPLER_KINDS:
        _refuse("Coupler kind", kind, ", ".join(COUPLER_KINDS) + " couplers", "a CouplerSpec(...) of your own: "
                "Coupler(spec=...)")
    a = require(d1, "length", "Coupler d1", source).value
    b = require(d2, "length", "Coupler d2", source).value
    size = None if od is None else require(od, "length", "Coupler od", source).value
    bored = [c for c in COUPLERS if c.style == kind and {round(c.d1.value, 6), round(c.d2.value, 6)} ==
             {round(a, 6), round(b, 6)} and (size is None or abs(c.od.value - size) < 1e-6)]
    found = [c for c in bored if spider is None or c.spider == spider]
    if not found and bored:  # the bores exist: it is the spider that does not
        spiders = sorted({c.spider for c in bored if c.spider})
        if spiders:
            fix = " or ".join(f'spider="{x}"' for x in spiders)
            raise PartError(f"Coupler jaw spider {value_text(spider)}: the {a:g}x{b:g}mm jaw coupler has the spiders "
                            f"{', '.join(spiders)}: {fix}", source=source)
        raise PartError(f"Coupler {kind} spider {value_text(spider)}: a {kind} coupler has no spider, only "
                        f"kind=\"jaw\" does (blue or red): drop spider=, or give kind=\"jaw\"", source=source)
    if not found:
        have = sorted({f"{c.d1.value:g}x{c.d2.value:g}mm" + ("" if c.style == "helical" else f" (od {c.od.value:g})")
                       for c in COUPLERS if c.style == kind})
        bores = {round(v.value, 6) for c in COUPLERS for v in (c.d1, c.d2)}
        if round(max(a, b), 6) not in bores:  # batch 8 (carry-over 4): an SFU2005's 12mm journal, say
            # batch 9: the D30's blue spider (4N·m, 46N·m/rad: its least, Misumi's), and a small bore it has (7 to
            # 12mm: a 5mm motor shaft gets the 8mm a motor with an 8mm shaft takes)
            big, little = max(a, b), min(a, b)
            if little < 7:
                little = 8.0
            mine = f"MY_JAW_{little:g}X{big:g}".replace(".", "_")
            small = ("; its bores start at 7mm, so the call here has an 8mm bore: a motor with an 8mm shaft, or "
                     "another maker's coupler" if min(a, b) < 7 else "")
            raise PartError(
                f"Coupler {kind} bores {a:g}x{b:g}mm: no catalogue coupler has a {big:g}mm bore (an SFU2005's motor "
                f"journal on a BK15 or FK15 is 12mm; aicad.parts has {kind}: {', '.join(have)}). Misumi's 30mm jaw "
                f"class (CPJC D30: 35mm long, bores 7 to 12mm, 4 / 7.5 / 12.5N·m and 46 / 73 / 130N·m/rad with its "
                f"blue / white / red spider, {MISUMI_JAW.where.split(':')[0]}{small}) is not tabulated here: a coupler "
                f"of your own from its drawing, Coupler(spec=CouplerSpec(name=\"{mine}\", d1={little:g}*mm, "
                f"d2={big:g}*mm, od=30*mm, length=35*mm, set_from_end=8*mm, style=\"jaw\", set_screw=M4, "
                f"torque=4*N*m, stiffness=46*N*m, spider=\"blue\", clamped=True, source=\"Misumi CPJC D30, blue "
                f"spider\")) (set_screw= and set_from_end= are placeholders: read them off its drawing; for a white or "
                f"red spider, its torque and stiffness above)", source=source)
        _refuse(f"Coupler {kind} bores", f"{a:g}x{b:g}mm" + ("" if size is None else f", od {size:g}mm"),
                f"{kind}: {', '.join(have)}", "a CouplerSpec(...) of your own")
    if kind == "jaw" and spider is None:
        found = [c for c in found if c.spider == "red"] or found
    return max(found, key=lambda c: c.torque.value if c.torque is not None else 0.0)


# --- lead screws and their nuts --------------------------------------------------------------------------------------

_LEAD = re.compile(r"Tr\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)(?:\s*\(\s*P\s*(\d+(?:\.\d+)?)\s*\))?")


@dataclass(frozen=True, repr=False)
class LeadScrewSpec(_BoughtIn):
    """A trapezoidal lead screw: `d` major diameter, `pitch`, `starts`; its `lead` is pitch x starts, its `thread`
    `thread.trapezoidal`'s form. `name` is the designation (`Tr8x2`, or `Tr8x8(P2)` for four starts)."""

    kind: ClassVar[str] = "lead_screw"
    aliases: ClassVar[tuple[str, ...]] = ("lead screw", "leadscrew", "trapezoidal", "acme")

    name: str
    d: Quantity
    pitch: Quantity
    starts: int = 1
    source: str = field(default="", compare=False)

    @property
    def lead(self) -> Quantity:
        return Quantity(self.pitch.value * self.starts, "length")

    @property
    def thread(self):
        from aicad.thread.spec import trapezoidal

        return trapezoidal(f"Tr{self.d.value:g}x{self.pitch.value:g}")

    @property
    def part(self) -> str:
        return f'LeadScrew("{self.name}", length=...)'

    def extra(self) -> dict:
        return {"starts": self.starts, "lead": self.lead}


def lead_screw(designation: str = "Tr8x2") -> LeadScrewSpec:
    """A lead screw by its designation: `"Tr8x2"` (one start, ISO 2904's form) or `"Tr8x8(P2)"` (lead 8, pitch 2:
    four starts, the vendors' common T8)."""
    m = _LEAD.fullmatch(designation.strip()) if isinstance(designation, str) else None
    if m is None:
        _refuse("LeadScrew designation", designation, 'designations like "Tr8x2" or "Tr8x8(P2)" (diameter x lead, '
                "(P pitch) for several starts)", 'LeadScrew("Tr10x3")')
    d, lead, pitch = float(m.group(1)), float(m.group(2)), float(m.group(3) or m.group(2))
    starts = round(lead / pitch)
    if starts < 1 or abs(starts * pitch - lead) > 1e-9 or not 0 < pitch < d / 2:
        _refuse("LeadScrew designation", designation, "a lead that is a whole number of pitches, the pitch under "
                "half the diameter", 'LeadScrew("Tr8x8(P2)")')
    source = ISO_2904 if starts == 1 else MULTI_START
    name = f"Tr{d:g}x{lead:g}" + (f"(P{pitch:g})" if starts > 1 else "")
    return LeadScrewSpec(name, sourced(d * mm, source), sourced(pitch * mm, source), starts)


TR8X2, TR8X8 = lead_screw("Tr8x2"), lead_screw("Tr8x8(P2)")


@dataclass(frozen=True, repr=False)
class FlangeNutSpec(_BoughtIn):
    """A lead screw's flange nut: for a `thread_d` screw, a `flange_d` x `flange_t` flange, `length` overall, the
    `body_d` body rising from the flange, `holes` x `hole_d` on a `pcd` circle (the first at 45deg)."""

    kind: ClassVar[str] = "flange_nut"
    aliases: ClassVar[tuple[str, ...]] = ("flange", "flange nut", "lead screw nut", "lead nut", "brass nut", "t8 nut")

    name: str
    thread_d: Quantity
    flange_d: Quantity
    flange_t: Quantity
    length: Quantity
    body_d: Quantity
    hole_d: Quantity
    pcd: Quantity
    holes: int = 4
    screw: Bolt | None = None  # R1: the screw its holes take (None: a spec of your own that names none)
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'FlangeNut("{self.name}")'

    def extra(self) -> dict:
        return {"holes": self.holes, **_screw_extra(self.screw)}

    def pattern(self) -> list[tuple[Quantity, Quantity]]:
        """The holes' centres about the nut's axis, from 45deg counter-clockwise, for `Holes(at=)`."""
        r = self.pcd.value / 2
        return [(Quantity(round(r * math.cos(a), 9), "length"), Quantity(round(r * math.sin(a), 9), "length"))
                for a in (math.radians(45 + 360 * k / self.holes) for k in range(self.holes))]


T8 = FlangeNutSpec("T8", *_s((8, 22, 3.5, 15, 10, 3.5, 16), T8_VENDORS), screw=M3)
FLANGE_NUTS = {"T8": T8}


def flange_nut(name: str = "T8") -> FlangeNutSpec:
    if name not in FLANGE_NUTS:
        _refuse("FlangeNut", name, ", ".join(FLANGE_NUTS), "a FlangeNutSpec(...) of your own: FlangeNut(spec=...)")
    return FLANGE_NUTS[name]


# --- linear motion ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class RodSpec(_BoughtIn):
    """A hardened guide rod of diameter `d`."""

    kind: ClassVar[str] = "rod"
    aliases: ClassVar[tuple[str, ...]] = ("rod", "guide rod", "linear rod", "linear shaft", "smooth rod")

    name: str
    d: Quantity
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f"Rod({self.d.value:g}*mm, length=...)"


ROD8, ROD10, ROD12 = (RodSpec(f"ROD{d}", sourced(d * mm, MYT_LM)) for d in (8, 10, 12))
RODS = (ROD8, ROD10, ROD12)


def rod(d: Quantity = 8 * mm) -> RodSpec:
    v = require(d, "length", "Rod d", caller_source()).value
    found = next((r for r in RODS if abs(r.d.value - v) < 1e-6), None)
    if found is None:
        _refuse("Rod d", d, "8, 10, 12mm (the LM bearings' rods)", 'RodSpec(name="ROD6", d=6*mm, source="...")')
    return found


@dataclass(frozen=True, repr=False)
class LinearBearingSpec(_BoughtIn):
    """A recirculating-ball linear bushing: `bore` (its rod) x `od` x `length`, two retaining-ring grooves
    `groove_pitch` apart (centre to centre, about its middle), `groove_w` wide, `groove_d` at their bottom."""

    kind: ClassVar[str] = "linear_bearing"
    aliases: ClassVar[tuple[str, ...]] = ("linear bearing", "linear bushing", "ball bushing", "lmuu")

    name: str
    bore: Quantity
    od: Quantity
    length: Quantity
    groove_pitch: Quantity
    groove_w: Quantity
    groove_d: Quantity
    source: str = field(default="", compare=False)

    @property
    def width(self) -> Quantity:  # as a ball `Bearing`'s, so a bore's depth reads either
        return self.length

    @property
    def part(self) -> str:
        return f'LinearBearing("{self.name}")'

    def grooves(self) -> tuple[Quantity, Quantity]:
        """The grooves' centres from the end face at z = 0."""
        mid, half = self.length.value / 2, self.groove_pitch.value / 2
        return Quantity(mid - half, "length"), Quantity(mid + half, "length")


_LM = {  # d, D, L, B, W, D1 (MYT; B centre to centre, Decision 9)
    "LM8UU": ((8, 15, 24, 17.5, 1.1, 14.3), MYT_LM), "LM10UU": ((10, 19, 29, 22, 1.3, 18), MYT_LM),
    "LM12UU": ((12, 21, 30, 23, 1.3, 20), MYT_LM), "LM8LUU": ((8, 15, 45, 35, 1.1, 14.3), MYT_LML),
    "LM10LUU": ((10, 19, 55, 44, 1.3, 18), MYT_LML), "LM12LUU": ((12, 21, 57, 46, 1.3, 20), MYT_LML),
}
LINEAR_BEARINGS = {name: LinearBearingSpec(name, *_s(v, src)) for name, (v, src) in _LM.items()}
LM8UU, LM10UU, LM12UU, LM8LUU, LM10LUU, LM12LUU = LINEAR_BEARINGS.values()


def linear_bearing(name: str = "LM8UU") -> LinearBearingSpec:
    if name not in LINEAR_BEARINGS:
        _refuse("LinearBearing", name, ", ".join(LINEAR_BEARINGS) + " (the LM series: 15mm outside for 8mm; the "
                "European LME series differs)", 'LinearBearingSpec(name="LMK8UU", bore=8*mm, od=15*mm, length=24*mm, '
                'groove_pitch=17.5*mm, groove_w=1.1*mm, groove_d=14.3*mm, source="...")')
    return LINEAR_BEARINGS[name]


@dataclass(frozen=True, repr=False)
class ShaftSupportSpec(_BoughtIn):
    """A rod's end support (SK, MYT's SH): the rod's axis `axis_h` over the base; `width` x `thickness` (along the
    rod) base `base_t` thick, a `block_w` upright `height` tall; two `hole_d` holes `hole_pitch` apart; an M4 clamp."""

    kind: ClassVar[str] = "shaft_support"
    aliases: ClassVar[tuple[str, ...]] = ("shaft support", "rod support", "rod end support", "sk", "sh")

    name: str
    shaft: Quantity
    axis_h: Quantity
    width: Quantity
    height: Quantity
    base_t: Quantity
    hole_pitch: Quantity
    thickness: Quantity
    hole_d: Quantity
    block_w: Quantity
    screw: Bolt | None = None  # R1: the screw its holes take
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'ShaftSupport("{self.name}")'

    def extra(self) -> dict:
        return _screw_extra(self.screw)


_SH = {"SK8": (8, 20, 42, 32.8, 6, 32, 14, 5.5, 21), "SK10": (10, 20, 42, 32.8, 6, 32, 14, 5.5, 21),
       "SK12": (12, 23, 42, 37.5, 6, 32, 14, 5.5, 21)}
SHAFT_SUPPORTS = {n: ShaftSupportSpec(n, *_s(v, MYT_SH), screw=M5) for n, v in _SH.items()}
SK8, SK10, SK12 = SHAFT_SUPPORTS.values()


def shaft_support(name: str = "SK8") -> ShaftSupportSpec:
    if name not in SHAFT_SUPPORTS:
        _refuse("ShaftSupport", name, ", ".join(SHAFT_SUPPORTS), "a ShaftSupportSpec(...) of your own")
    return SHAFT_SUPPORTS[name]


@dataclass(frozen=True, repr=False)
class BearingBlockSpec(_BoughtIn):
    """A linear bearing's housing (SC..UU): `width` x `length` (along the rod) x `height`, the rod's axis `axis_h`
    over its base; four `tap` holes `tap_depth` deep in its top at `pitch_across` x `pitch_along`, `hole_d` through."""

    kind: ClassVar[str] = "bearing_block"

    name: str
    shaft: Quantity
    axis_h: Quantity
    width: Quantity
    height: Quantity
    pitch_across: Quantity
    pitch_along: Quantity
    length: Quantity
    tap_depth: Quantity
    hole_d: Quantity
    tap: Bolt = M4
    screw: Bolt | None = None  # R1: the screw its `hole_d` through holes take, from below
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'BearingBlock("{self.name}")'

    @property
    def aliases(self) -> tuple[str, ...]:  # the retailers' SCS..UU is this very block
        return ("bearing block", "linear bearing block", "pillow linear", "scs", "sc", "scs" + self.name[2:].lower())

    def extra(self) -> dict:
        return {"tap": self.tap.name, **_screw_extra(self.screw)}


_SC = {"SC8UU": ((8, 11, 34, 22, 24, 18, 30, 8, 3.4), M4, M3),
       "SC10UU": ((10, 13, 40, 26, 28, 21, 35, 12, 4.3), M5, M4),
       "SC12UU": ((12, 15, 42, 28, 30.5, 26, 36, 12, 4.3), M5, M4)}
BEARING_BLOCKS = {n: BearingBlockSpec(n, *_s(v, MYT_SC), tap, screw) for n, (v, tap, screw) in _SC.items()}
SC8UU, SC10UU, SC12UU = BEARING_BLOCKS.values()


def bearing_block(name: str = "SC8UU") -> BearingBlockSpec:
    if name not in BEARING_BLOCKS:
        _refuse("BearingBlock", name, ", ".join(BEARING_BLOCKS) + " (SCS8UU is SC8UU)",
                "a BearingBlockSpec(...) of your own")
    return BEARING_BLOCKS[name]


@dataclass(frozen=True, repr=False)
class RailSpec(_BoughtIn):
    """A linear rail (HIWIN MGN, or R1's HGR): `width` x `height`; `hole_d` holes, counterbored `cbore_d` x
    `cbore_h`, `pitch` apart, the first at least `end_min` and at most `end_max` from an end (the research's "standard
    end distance" 30 and 35 is larger than both, so it is not carried); `screw` its thread (the rail table's; its
    length is `screw_fits`' to choose by engagement: HIWIN prints M3x10 and M3x8 for an MGN12), `mass_per_m`."""

    kind: ClassVar[str] = "rail"
    aliases: ClassVar[tuple[str, ...]] = ("rail", "linear rail", "linear guide", "mgn", "hgr", "profile rail")

    name: str
    width: Quantity
    height: Quantity
    cbore_d: Quantity
    cbore_h: Quantity
    hole_d: Quantity
    pitch: Quantity
    end_min: Quantity
    end_max: Quantity
    screw: Bolt = M3
    mass_per_m: Quantity | None = None  # R1: HIWIN's kg/m
    source: str = field(default="", compare=False)
    cut: CutStock | None = field(default=None, compare=False)  # spec §6: its cut-to-length order (stock_data)

    @property
    def part(self) -> str:
        return f'Rail("{self.name}", length=...)'

    def extra(self) -> dict:
        return {"screw": self.screw.name}

    def holes(self, length: Quantity) -> list[Quantity]:
        """The holes' x along a rail of `length`: as many `pitch` apart as leave `end_min` at each end, centred."""
        L, p, e = length.value, self.pitch.value, self.end_min.value
        n = math.floor((L - 2 * e) / p + 1e-9) + 1
        first = (L - (n - 1) * p) / 2
        return [Quantity(round(first + k * p, 9), "length") for k in range(n)]


def _rail(name, values, source, screw, kg_m, mass_source=HIWIN_RAIL_MASS) -> RailSpec:
    return RailSpec(name, *_s(values, source), screw=screw, mass_per_m=sourced(kg_m * 1000 * g / m, mass_source),
                    cut=RAIL_CUTS.get(name))


RAILS = {"MGN9": _rail("MGN9", (9, 6.5, 6.0, 3.5, 3.5, 20, 5, 15), HIWIN, M3, 0.38),
         "MGN12": _rail("MGN12", (12, 8, 6.0, 4.5, 3.5, 25, 5, 20), HIWIN, M3, 0.65),
         "MGN15": _rail("MGN15", (15, 10, 6.0, 4.5, 3.5, 40, 6, 34), HIWIN, M3, 1.06),
         "HGR15": _rail("HGR15", (15, 15, 7.5, 5.3, 4.5, 60, 6, 54), HIWIN_HG, M4, 1.45, HIWIN_HG),  # table 3.9
         "HGR20": _rail("HGR20", (20, 17.5, 9.5, 8.5, 6.0, 60, 7, 53), HIWIN_HG, M5, 2.21, HIWIN_HG)}
MGN9, MGN12, MGN15, HGR15, HGR20 = RAILS.values()


def rail(name: str = "MGN12") -> RailSpec:
    if name not in RAILS:
        _refuse("Rail", name, ", ".join(RAILS), "a RailSpec(...) of your own")
    return RAILS[name]


@dataclass(frozen=True, repr=False)
class CarriageSpec(_BoughtIn):
    """A profile rail's block (HIWIN MGN, or R1's HG): `height` from the rail's base to its top, its underside
    `clearance` over the rail's base, `edge` from the rail's edge to its own, `width`; four `tap` holes `tap_depth`
    deep at `pitch_across` x `pitch_along`; `body` long, `length` with its end caps. R1: its ratings `c` (dynamic,
    over 50km), `c0` (static) and the static moments `m0x` (roll), `m0y` (pitch), `m0z` (yaw: taken equal to
    `m0y`); `rigidity`, the radial stiffness by preload class (`stiffness("Z0")`); its `mass`."""

    kind: ClassVar[str] = "carriage"
    aliases: ClassVar[tuple[str, ...]] = ("carriage", "rail block", "linear block", "mgn block")

    name: str
    rail: str
    height: Quantity
    clearance: Quantity
    edge: Quantity
    width: Quantity
    pitch_across: Quantity
    pitch_along: Quantity
    body: Quantity
    length: Quantity
    tap_depth: Quantity
    tap: Bolt = M3
    # R1: its ratings (HIWIN, C over 50km), its static moments (roll M0X, pitch M0Y, yaw M0Z), its radial rigidity by
    # preload class ((class, N/µm as N/mm), ...: Z0 and Z1 on an MGN, Z0, ZA and ZB on an HG), its mass
    c: Quantity | None = None
    c0: Quantity | None = None
    m0x: Quantity | None = None
    m0y: Quantity | None = None
    m0z: Quantity | None = None
    rigidity: tuple = field(default=(), compare=False)
    mass: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Carriage("{self.name}")'

    def extra(self) -> dict:
        out = {"tap": self.tap.name}
        if self.c is not None:
            out["rigidity"] = ", ".join(f"{cls} {k.value / 1000:g}N/µm" for cls, k in self.rigidity)
        return out

    def stiffness(self, preload: str = "Z0") -> Quantity:
        """Its radial rigidity at preload class `preload` (HIWIN publishes radial only: lateral and reverse-radial are
        other makers' 0.7 x radial, band 0.5 to 1.0, unverified, as `aicad.structure.springs.guide` reads them)."""
        found = dict(self.rigidity).get(preload) if isinstance(preload, str) else None
        if found is None and not self.rigidity:
            raise PartError(f"Carriage({self.name}) has no rigidity: give its radial rigidity by preload class from "
                            f"your block's catalog, CarriageSpec(..., rigidity=((\"Z0\", 63000*N/mm), ...))",
                            source=caller_source())
        if found is None:
            classes = [c for c, _ in self.rigidity]
            calls = " or ".join(f"stiffness('{c}')" for c in classes)
            raise PartError(f"Carriage({self.name}) has no preload class {value_text(preload)}: it is sold in "
                            f"classes {', '.join(classes)}: call {calls} (Z0 on an unmachined face: its allowances "
                            f"are the loosest)", source=caller_source())
        return found


_BLOCKS = {"MGN9C": ("MGN9", (10, 2.0, 5.5, 20, 15, 10, 18.9, 28.9, 3), M3),
           "MGN9H": ("MGN9", (10, 2.0, 5.5, 20, 15, 16, 29.9, 39.9, 3), M3),
           "MGN12C": ("MGN12", (13, 3.0, 7.5, 27, 20, 15, 21.7, 34.7, 3.5), M3),
           "MGN12H": ("MGN12", (13, 3.0, 7.5, 27, 20, 20, 32.4, 45.4, 3.5), M3),
           "MGN15C": ("MGN15", (16, 4.0, 8.5, 32, 25, 20, 26.7, 42.1, 4), M3),
           "MGN15H": ("MGN15", (16, 4.0, 8.5, 32, 25, 25, 43.4, 58.8, 4), M3),
           "HGH15CA": ("HGR15", (28, 4.3, 9.5, 34, 26, 26, 39.4, 61.4, 5), M4),
           "HGH20CA": ("HGR20", (30, 4.6, 12.0, 44, 32, 36, 50.5, 77.5, 6), M5),
           "HGW15CC": ("HGR15", (24, 4.3, 16.0, 47, 38, 30, 39.4, 61.4, 7.0), M5),
           "HGW20CC": ("HGR20", (30, 4.6, 21.5, 63, 53, 40, 50.5, 77.5, 9.5), M6)}
# C (kN, 50km), C0 (kN), M0X, M0Y = M0Z (N·m), rigidity by class (N/µm), mass (kg): HIWIN tables 3.76/3.77, 3.4/3.5
_RATINGS = {"MGN9C": (1.86, 2.55, 11.8, 7.4, (("Z0", 37), ("Z1", 48)), 0.020),
            "MGN9H": (2.55, 4.02, 19.6, 18.6, (("Z0", 56), ("Z1", 73)), 0.030),
            "MGN12C": (2.84, 3.92, 25.5, 13.7, (("Z0", 44), ("Z1", 56)), 0.030),
            "MGN12H": (3.72, 5.88, 38.2, 36.3, (("Z0", 63), ("Z1", 81)), 0.050),
            "MGN15C": (4.61, 5.59, 45.1, 21.6, (("Z0", 57), ("Z1", 74)), 0.060),
            "MGN15H": (6.37, 9.11, 73.5, 57.8, (("Z0", 87), ("Z1", 113)), 0.090),
            "HGH15CA": (14.7, 23.47, 120, 100, (("Z0", 196), ("ZA", 365), ("ZB", 483)), 0.18),
            "HGH20CA": (27.1, 36.68, 270, 200, (("Z0", 232), ("ZA", 460), ("ZB", 678)), 0.30),
            "HGW15CC": (14.7, 23.47, 120, 100, (("Z0", 196), ("ZA", 365), ("ZB", 483)), 0.17),
            "HGW20CC": (27.1, 36.68, 270, 200, (("Z0", 232), ("ZA", 460), ("ZB", 678)), 0.40)}


def _block(name, rail_name, values, tap) -> CarriageSpec:
    hg = rail_name.startswith("HG")
    dims, ratings = (HIWIN_HG, HIWIN_HG) if hg else (HIWIN, HIWIN_RATINGS)
    c, c0, mx, my, k, kg = _RATINGS[name]
    sized = list(_s(values, dims))
    if name in ("HGW15CC", "HGW20CC"):  # the drawing prints T1 and T2 for their threads: T2 is kept, and labelled
        sized[-1] = sourced(values[-1] * mm, HIWIN_HG_T2)
    return CarriageSpec(name, rail_name, *sized, tap, sourced(c * 1000 * N, ratings),
                        sourced(c0 * 1000 * N, ratings), sourced(mx * N * m, ratings), sourced(my * N * m, ratings),
                        sourced(my * N * m, ratings),
                        tuple((cls, sourced(Quantity(v * 1000, "stiffness"), ratings)) for cls, v in k),
                        sourced(kg * 1000 * g, ratings))


CARRIAGES = {n: _block(n, r, v, tap) for n, (r, v, tap) in _BLOCKS.items()}
MGN9C, MGN9H, MGN12C, MGN12H, MGN15C, MGN15H, HGH15CA, HGH20CA, HGW15CC, HGW20CC = CARRIAGES.values()


def carriage(name: str = "MGN12C") -> CarriageSpec:
    if name not in CARRIAGES:
        _refuse("Carriage", name, ", ".join(CARRIAGES), "a CarriageSpec(...) of your own")
    return CARRIAGES[name]


# --- rotary -----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class BallBearingSpec(_BoughtIn, Bearing):
    """A deep-groove ball bearing (a catalog `Bearing`, so `hole.bore` and `fit()` take it): `bore` x `od` x
    `width`; the shoulders a spacer or a housing lip must keep to (NSK's abutment dimensions): `shaft_shoulder` the
    least diameter of a shaft-side shoulder or spacer, `housing_shoulder` the most of a housing lip, each for an open
    bearing and `_shielded`; `shaft_shoulder_max` where a maker gives one (NTN 608); a flanged one's `flange_d` x
    `flange_w`; the basic load ratings `dynamic_load` (C) and `static_load` (C0) where the catalogue gives them (the
    62 series: `mech.ShaftLoads` reads them for the bearing's life)."""

    kind: str = field(default="bearing", init=False, repr=False)
    shaft_shoulder: Quantity | None = None
    housing_shoulder: Quantity | None = None
    shaft_shoulder_shielded: Quantity | None = None
    housing_shoulder_shielded: Quantity | None = None
    shaft_shoulder_max: Quantity | None = None
    flange_d: Quantity | None = None
    flange_w: Quantity | None = None
    source: str = field(default="", compare=False)
    dynamic_load: Quantity | None = None
    static_load: Quantity | None = None

    aliases: ClassVar[tuple[str, ...]] = ("ball bearing", "miniature bearing", "flanged bearing", "deep groove")

    def __post_init__(self):
        """Your own's shoulders and flange checked at your line, each refusal naming the field; a plain length
        labelled given (a typical Source titled with your source= text), as a CableSpec's are, so hole.bore(shoulder=
        True) reads its source (probe FINDINGS quick fix 9: the orrery's 6806 crashed there)."""
        source = caller_source()
        given = None
        for what in ("shaft_shoulder", "housing_shoulder", "shaft_shoulder_shielded", "housing_shoulder_shielded",
                     "shaft_shoulder_max", "flange_d", "flange_w"):
            value = getattr(self, what)
            if value is None or isinstance(value, Sourced):
                continue
            if not (isinstance(value, Quantity) and value.dim == "length" and math.isfinite(value.value)
                    and value.value > 0):
                raise PartError(f"BallBearingSpec {self.name}: {what} is a diameter, a length over 0 ({what}=39*mm), "
                                f"got {value_text(value)}", source=source)
            if given is None:
                given = Source(self.source or "your own bearing (no source given)", "given with BallBearingSpec(...)",
                               "typical", note="given with BallBearingSpec(...)")
            object.__setattr__(self, what, sourced(value, given))

    @property
    def part(self) -> str:
        return f'BallBearing("{self.name}")'


_NSK = {  # d, D, B, da min open, da min shielded, Da max open, Da max shielded
    "623": (3, 10, 4, 4.2, 4.3, 8.8, 8.0), "624": (4, 13, 5, 5.6, 6.0, 11.4, 11.3),
    "625": (5, 16, 5, 7.0, 7.5, 14.0, 13.8), "626": (6, 19, 6, 8.0, 8.5, 17.0, 16.5),
    "688": (8, 16, 4, 9.6, 10.2, 14.4, 14.2), "608": (8, 22, 7, 10.0, 10.5, 20.0, 19.0),
}
_FLANGES = {"623": (11.5, 1), "624": (15, 1), "625": (18, 1), "626": (22, 1.5), "688": (18, 1), "608": (25, 1.5)}
# NSK's 688 is 4mm wide open and 5mm shielded, its flanged F688 flange 1mm and 1.1mm; the other five do not change
_SHIELDED_688 = {"B": 5, "C": 1.1}


def _ball(name: str, flanged: bool, shielded: bool = False) -> BallBearingSpec:
    d, D, B, da, da_s, Da, Da_s = _s(_NSK[name], NSK)
    flange = _FLANGES[name]
    if shielded:
        B = sourced(_SHIELDED_688["B"] * mm, NSK)
        flange = (flange[0], _SHIELDED_688["C"])
    extra = dict(zip(("flange_d", "flange_w"), _s(flange, NSK))) if flanged else {}
    most = sourced(12.2 * mm, NTN) if name == "608" else None
    return BallBearingSpec(("F" if flanged else "") + name + ("ZZ" if shielded else ""), d, D, B,
                           shaft_shoulder=da, housing_shoulder=Da, shaft_shoulder_shielded=da_s,
                           housing_shoulder_shielded=Da_s, shaft_shoulder_max=most, **extra)


BALL_BEARINGS = {b.name: b for b in [*(_ball(n, False) for n in _NSK), *(_ball(n, True) for n in _NSK)]}
B623, B624, B625, B626, B688, B608, F623, F624, F625, F626, F688, F608 = BALL_BEARINGS.values()
B688ZZ, F688ZZ = _ball("688", False, True), _ball("688", True, True)
SHIELDED_BALL_BEARINGS = {"688": B688ZZ, "F688": F688ZZ}  # the shielded 688 is wider than the open one
NSK_695 = Source("NSK F695ZZ (the flanged twin; the open 695 shares its d, D and B)", "d 5, D 13, B 4, flange 15mm",
                 "maker", url="https://www.oss.nsk.com/f695zzmc5-apn.html")
F695_FLANGE = Source("F695's flange thickness", "1.0mm", "typical",
                     note="assumed: NSK's page read gives the flange's diameter only; F623 to F625 are 1.0mm")
B695 = BallBearingSpec("695", *_s((5, 13, 4), NSK_695))  # G2b: Voron's idler stack; no sourced shoulders
F695 = BallBearingSpec("F695", *_s((5, 13, 4), NSK_695), flange_d=sourced(15 * mm, NSK_695),
                       flange_w=sourced(1.0 * mm, F695_FLANGE))
MORE_BALL_BEARINGS = {"695": B695, "F695": F695}  # G2b: kept out of BALL_BEARINGS, so D1's order stays
SKF_62 = Source("SKF deep groove ball bearings, the 62 series (SKF Rolling bearings catalogue)",
                "d, D, B, the basic load ratings C and C0, the abutments da min and Da max", "maker",
                url="https://www.skf.com/group/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings",
                note="read 2026-10-27: skf.com's product pages render no text without a browser, so the figures "
                     "were read in SKF's data as its distributors print it: every d, D, B, C, C0, da min and Da max "
                     "matches simplybearings.co.uk/products/62NN-skf (6202 to 6206), and C and C0 match RS's SKF 6204 "
                     "(2867990) and an SKF table of the series (haxb-bearings.com, DEEP-GROOVE-BALL-BEARING-SKF-"
                     "BEARINGS-DATA.pdf)")
_SKF_62 = {  # d, D, B, C kN, C0 kN, da min, Da max (the helical reducer, 2026-10-27)
    "6202": (15, 35, 11, 8.06, 3.75, 19.2, 30.8), "6203": (17, 40, 12, 9.95, 4.75, 21.2, 35.8),
    "6204": (20, 47, 14, 13.5, 6.55, 25.6, 41.4), "6205": (25, 52, 15, 14.8, 7.8, 30.6, 46.4),
    "6206": (30, 62, 16, 20.3, 11.2, 35.6, 56.4),
}


def _deep_groove(name: str) -> BallBearingSpec:
    d, D, B, c, c0, da, Da = _SKF_62[name]
    da_q, Da_q = _s((da, Da), SKF_62)
    return BallBearingSpec(name, *_s((d, D, B), SKF_62), shaft_shoulder=da_q, housing_shoulder=Da_q,
                           shaft_shoulder_shielded=da_q, housing_shoulder_shielded=Da_q,
                           dynamic_load=sourced(c * 1000 * N, SKF_62), static_load=sourced(c0 * 1000 * N, SKF_62))


DEEP_GROOVE_BEARINGS = {n: _deep_groove(n) for n in _SKF_62}  # kept out of BALL_BEARINGS, so D1's order stays
B6202, B6203, B6204, B6205, B6206 = DEEP_GROOVE_BEARINGS.values()


def ball_bearing(name: str = "608") -> BallBearingSpec:
    """A ball bearing by its number: 623, 624, 625, 626, 688, 608, 695 (G2b: no shoulders), or F (flanged) before it;
    6202 to 6206 (SKF's 62 series, with their load ratings; no flanged ones); a 2Z or 2RS suffix
    names the same bearing (use its `_shielded` shoulders), except that a shielded 688 is 5mm wide, not 4: `688ZZ`
    (`B688ZZ`, `F688ZZ`) has that width."""
    key = re.sub(r"(-?2?(ZZ|Z|RS|2RS))$", "", name.strip().upper()) if isinstance(name, str) else None
    if key in SHIELDED_BALL_BEARINGS and name.strip().upper() != key:
        return SHIELDED_BALL_BEARINGS[key]
    if key in MORE_BALL_BEARINGS:
        return MORE_BALL_BEARINGS[key]
    if key in DEEP_GROOVE_BEARINGS:
        return DEEP_GROOVE_BEARINGS[key]
    if key not in BALL_BEARINGS:
        _refuse("BallBearing", name, ", ".join(_NSK) + " and their flanged F versions, 695 and F695, "
                + ", ".join(_SKF_62),
                'Bearing(name="6000", bore=10*mm, od=26*mm, width=8*mm)')
    return BALL_BEARINGS[key]


@dataclass(frozen=True, repr=False)
class PillowBlockSpec(_BoughtIn):
    """A housed bearing: `style` "flange" (KFL: its axis square to its `length` x `width` plate, `height` thick) or
    "pillow" (KP: its axis along `width`, `axis_h` over the base, `height` tall); two `hole_d` holes `hole_pitch`
    apart. Vendor-typical: each value's `tolerance` holds the vendors' spread."""

    kind: ClassVar[str] = "pillow_block"
    aliases: ClassVar[tuple[str, ...]] = ("pillow block", "flange bearing", "bearing housing", "kfl", "kp")

    name: str
    bore: Quantity
    length: Quantity
    width: Quantity
    height: Quantity
    hole_d: Quantity
    hole_pitch: Quantity
    axis_h: Quantity | None = None
    style: str = "flange"
    screw: Bolt | None = None  # R1: the screw its holes take (None: a spec of your own that names none)
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'PillowBlock("{self.name}")'

    def extra(self) -> dict:
        return _screw_extra(self.screw)


def _span(v: float, lo: float, hi: float, source: Source) -> Sourced:
    return sourced(v * mm, source, tolerance=(lo * mm, hi * mm))


KFL08 = PillowBlockSpec("KFL08", *_s((8,), KFL_VENDORS), _span(48, 47, 48, KFL_VENDORS), *_s((27, 11), KFL_VENDORS),
                        _span(5, 4.8, 5, KFL_VENDORS), _span(36.5, 36, 37, KFL_VENDORS), screw=M4)
KP08 = PillowBlockSpec("KP08", *_s((8, 55, 13, 29), KP_VENDORS), _span(5, 4.8, 5, KP_VENDORS),
                       *_s((42, 15), KP_VENDORS), style="pillow", screw=M4)
PILLOW_BLOCKS = {"KFL08": KFL08, "KP08": KP08}


def pillow_block(name: str = "KFL08") -> PillowBlockSpec:
    if name not in PILLOW_BLOCKS:
        _refuse("PillowBlock", name, ", ".join(PILLOW_BLOCKS), "a PillowBlockSpec(...) of your own")
    return PILLOW_BLOCKS[name]


# --- the tools that reach the screws ---------------------------------------------------------------------------------

@dataclass(frozen=True, repr=False)
class HexKey(_BoughtIn):
    """A DIN 911 hex key: `s` across flats, `e` across corners (max), `l1` the long arm, `l2` the short."""

    kind: ClassVar[str] = "hex_key"
    aliases: ClassVar[tuple[str, ...]] = ("hex key", "allen key", "allen wrench", "key")

    s: Quantity
    e: Quantity
    l1: Quantity
    l2: Quantity

    @property
    def name(self) -> str:
        return f"KEY{self.s.value:g}"

    @property
    def part(self) -> str:
        return f"reach(..., tool=hex_key({self.s.value:g}))"


KEYS = {s: HexKey(*_s((s, e, l1, l2), DIN_911)) for s, e, l1, l2 in (
    (1.5, 1.68, 45, 14), (2, 2.25, 50, 16), (2.5, 2.82, 56, 18), (3, 3.39, 63, 20), (4, 4.53, 70, 25),
    (5, 5.67, 80, 28), (6, 6.81, 90, 32), (8, 9.09, 100, 36))}
# thread d -> key s: DIN 912 (Böllhoff's data sheet, https://eshop-cz.boellhoff.com/out/media/pdf/DIN_912_Stahl_8.8___en.pdf;
# M2 1.5mm and M2.5 2mm from ISO 4762's table, not in the sheet read)
KEY_FOR = {2: 1.5, 2.5: 2, 3: 2.5, 4: 3, 5: 4, 6: 5, 8: 6}
# thread d -> key s of a socket countersunk (flat) head: ISO 10642's s, one size under the cap screw's from M4 (the
# vise's finding: an M6 flat head takes a 4mm key, not the cap screw's 5mm)
ISO_10642_KEYS = Source("ISO 10642 socket countersunk head screws", "s, the socket's across-flats, by thread",
                        "standard", url="https://engineersedge.com/hardware/bs_en_iso_10642_14583.htm",
                        note="M3 2mm, M4 2.5mm, M5 3mm, M6 4mm, M8 5mm: from the standard's table")
FLAT_KEY_FOR = {3: 2, 4: 2.5, 5: 3, 6: 4, 8: 5}
# thread d -> key s of a hex socket set screw (a grub screw): ISO 4026 (DIN 913), the key across flats; M2 and M2.5
# take 0.9 and 1.3mm keys, which DIN 911 (KEYS) does not list, so they are left out (SMALL_SET_KEYS: named in the
# refusal)
ISO_4026 = Source("ISO 4026 (DIN 913) hex socket set screws", "s, the socket's across-flats, by thread", "standard",
                  note="M2 0.9mm, M2.5 1.3mm, M3 1.5mm, M4 2mm, M5 2.5mm, M6 3mm, M8 4mm: from the standard's table")
SET_KEY_FOR = {3: 1.5, 4: 2, 5: 2.5, 6: 3, 8: 4}
SMALL_SET_KEYS = {2: 0.9, 2.5: 1.3}


@dataclass(frozen=True, repr=False)
class SetScrew(Bolt):
    """A hex socket set screw (a grub screw, ISO 4026) of a catalog `Bolt`'s thread: `set_screw(M3)`. It is a
    `Bolt` (its thread, its name "M3", its kind "bolt"), but headless: its key is ISO 4026's, smaller than a socket
    head's (`key_for`), and it reads "M3 set screw" (`str`: in reach's messages, the tree), its `source` ISO 4026.
    A coupler's `set_a`/`set_b` ports carry one."""

    def __str__(self) -> str:
        return f"{self.name} set screw"

    def __repr__(self) -> str:
        return f"SetScrew({self.name})"


def set_screw(bolt: Bolt) -> SetScrew:
    """The set screw of `bolt`'s thread (`set_screw(M3)`: an M3 grub screw, a 1.5mm key)."""
    if not isinstance(bolt, Bolt):
        _refuse("a set screw of", bolt, "set screws of a catalog Bolt (set_screw(M3))", "a Bolt(...) of your own")
    if isinstance(bolt, SetScrew):
        return bolt
    return SetScrew(**({f.name: getattr(bolt, f.name) for f in fields(bolt) if f.init} | {"source": str(ISO_4026)}))


def hex_key(s: float) -> HexKey:
    """The DIN 911 key of size `s` (mm across flats, a number: `hex_key(2.5)`)."""
    if isinstance(s, Quantity):
        s = s.value
    if s not in KEYS:
        _refuse("hex key", s, f"DIN 911's {', '.join(f'{k:g}' for k in KEYS)}mm keys", "reach(..., room=...)")
    return KEYS[s]


def key_for(screw: Bolt) -> HexKey:
    """The key a socket screw of `screw`'s thread takes: a cap screw DIN 912's, a flat (countersunk) head ISO 10642's
    (`FLAT_KEY_FOR`, one smaller from M4: an M6's 4mm); a `SetScrew` (a grub screw) takes ISO 4026's, smaller: an
    M3's 1.5mm."""
    if not isinstance(screw, Bolt):
        _refuse("a hex key for", screw, "keys for a catalog Bolt, M2 to M8 (key_for(M3))",
                "reach(..., tool=hex_key(<its key>))")
    d = round(screw.d.value, 6)
    if isinstance(screw, SetScrew):
        if d not in SET_KEY_FOR:
            small = (f"ISO 4026 gives it a {SMALL_SET_KEYS[d]:g}mm key, which DIN 911 does not list: check it with "
                     f"DIN 911's smallest, 1.5mm, a conservative stand-in, reach(..., tool=hex_key(1.5))"
                     if d in SMALL_SET_KEYS else
                     f"give the key it takes, one of DIN 911's {', '.join(f'{k:g}' for k in KEYS)}mm: reach(..., "
                     f"tool=hex_key(4))")
            raise PartError(f"a hex key for the {screw}: aicad.parts has set-screw keys for M3 to M8 (ISO 4026); "
                            f"{small}", source=caller_source())
        return KEYS[SET_KEY_FOR[d]]
    if getattr(screw, "head", None) == "flat" and d in FLAT_KEY_FOR:
        return KEYS[FLAT_KEY_FOR[d]]
    if d not in KEY_FOR:
        _refuse("a hex key for", screw.name, "keys for M2 to M8", "reach(..., tool=hex_key(<its key>))")
    return KEYS[KEY_FOR[d]]


@dataclass(frozen=True, repr=False)
class Screwdriver(_BoughtIn):
    """A Phillips screwdriver: `shaft_d` x `blade` (its shaft's length), then a `handle_d` handle."""

    kind: ClassVar[str] = "screwdriver"
    aliases: ClassVar[tuple[str, ...]] = ("screwdriver", "driver", "phillips")

    tip: str
    shaft_d: Quantity
    blade: Quantity
    handle_d: Quantity

    @property
    def name(self) -> str:
        return self.tip

    @property
    def part(self) -> str:
        return f'reach(..., tool=screwdriver("{self.tip}"))'


PH1 = Screwdriver("PH1", *_s((4, 60, 18), WIHA_PH1))
PH2 = Screwdriver("PH2", *_s((6, 100, 36), WIHA_PH2))
SCREWDRIVERS = {"PH1": PH1, "PH2": PH2}


def screwdriver(tip: str) -> Screwdriver:
    if tip not in SCREWDRIVERS:
        _refuse("screwdriver", tip, "PH1 and PH2", "reach(..., room=...)")
    return SCREWDRIVERS[tip]


HAND_D, HAND_L = (sourced(20 * mm, HAND_TYPICAL),) * 2
FINGERS = sourced(20 * mm, HAND_TYPICAL)  # a thumb screw's finger zone: its knob + this across

# _nema imports drive_data here (for each motor's torque); drive_data needs _BoughtIn and _refuse, defined above, and
# aicad.parts/__init__ imports this module before drive_data: keep both orders (tests/parts/test_drive_data.py)
NEMA14, NEMA17, NEMA23 = _nema(14, None), _nema(17, None), _nema(23, None)
_NEMA.update({14: NEMA14, 17: NEMA17, 23: NEMA23})
# R1: NEMA 23 catalogue models, with their pull-out curves by supply (drive_data.NEMA23_MODELS)
NEMA23_23HS22, NEMA23_23HS30, NEMA23_PKP268, NEMA23_PKP268_BRAKE, NEMA23_M_2222, NEMA23_M_2231 = (
    nema(23, model=name) for name in ("23HS22-2804S", "23HS30-2804S", "PKP268D28AA", "PKP268D28M-L", "M-2222-3.0",
                                      "M-2231-3.0"))
NEMA23_MODEL_ITEMS = (NEMA23_23HS22, NEMA23_23HS30, NEMA23_PKP268, NEMA23_PKP268_BRAKE, NEMA23_M_2222,
                      NEMA23_M_2231)

ITEMS = [NEMA14, NEMA17, NEMA23, *NEMA23_MODEL_ITEMS, *COUPLERS, TR8X2, TR8X8, T8, *RODS, *LINEAR_BEARINGS.values(),
         *SHAFT_SUPPORTS.values(), *BEARING_BLOCKS.values(), *RAILS.values(), *CARRIAGES.values(),
         *BALL_BEARINGS.values(), B688ZZ, F688ZZ,
         *PILLOW_BLOCKS.values(), *KEYS.values(), PH1, PH2, B695, F695, *DEEP_GROOVE_BEARINGS.values()]

__all__ = [
    "B608", "B623", "B624", "B625", "B626", "B688", "B688ZZ", "B695", "F695", "B6202", "B6203", "B6204", "B6205",
    "B6206", "DEEP_GROOVE_BEARINGS", "COUPLER_5X5", "COUPLER_5X8", "COUPLER_6_35X8",
    "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
    "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10", "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8",
    "F608", "F623",
    "F624", "F625", "F626", "F688", "F688ZZ", "FINGERS", "HAND_D", "HAND_L", "ITEMS", "KEYS", "KFL08", "KP08", "LM10LUU",
    "LM10UU", "LM12LUU", "LM12UU", "LM8LUU", "LM8UU", "MGN12", "MGN12C", "MGN12H", "MGN9", "MGN9C", "MGN9H",
    "MGN15", "MGN15C", "MGN15H", "HGR15", "HGR20", "HGH15CA", "HGH20CA", "HGW15CC", "HGW20CC",
    "NEMA14", "NEMA17", "NEMA23", "NEMA23_23HS22", "NEMA23_23HS30", "NEMA23_PKP268", "NEMA23_PKP268_BRAKE",
    "NEMA23_M_2222", "NEMA23_M_2231", "PH1", "PH2", "ROD10", "ROD12", "ROD8", "SC10UU", "SC12UU", "SC8UU", "SK10",
    "SK12", "SK8", "T8", "TR8X2", "TR8X8",
    "BallBearingSpec", "BearingBlockSpec", "CarriageSpec", "CouplerSpec", "FlangeNutSpec", "HexKey",
    "LeadScrewSpec", "LinearBearingSpec", "NemaSpec", "PartError", "PillowBlockSpec", "RailSpec", "RodSpec",
    "Screwdriver", "ShaftSupportSpec",
    "ball_bearing", "bearing_block", "carriage", "coupler", "flange_nut", "hex_key", "key_for", "lead_screw",
    "SET_KEY_FOR", "SetScrew", "set_screw",
    "linear_bearing", "nema", "pillow_block", "rail", "rod", "screwdriver", "shaft_support",
]


def _key(name) -> str | None:
    return " ".join(name.strip().upper().replace("_", " ").split()) if isinstance(name, str) else None


def _find(table: dict, what: str, name, own: str):
    key = _key(name)
    found = {_key(k): v for k, v in table.items()}
    if key not in found:
        _refuse(what, name, ", ".join(table), own)
    return found[key]
