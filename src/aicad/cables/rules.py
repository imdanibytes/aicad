"""The numbers `cables_ok` checks against (W1 spec §6, §7), each with its source: a cable's slot in a chain, the layout
across the chain's width, the cut length and its IPC/WHMA-A-620 band, loop resistance (IEC 60228 class 5), the
maker's guaranteed life, and the catalogue chain or cable that passes. Pure Python: arithmetic only."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.parts.drive_data import Factor

IGUS_FILL = Source("igus e-chain wiki, filling rule", "round electrical cables: at least 10% clearance all round, "
                   "'The minimum distance is always 1 mm'", "maker",
                   url="https://www.igus.eu/energy-chain/wiki/filling-rule",
                   note="Kabelschlepp p.2.04 the same (+10%, > 1.0mm)")
IGUS_SEPARATE = Source("igus designing/filling", "a separator between two cables when d1 + d2 ≤ 1.2·hi; heavy cables "
                       "at the outer walls, symmetric (assembly manual p.9-10)", "maker",
                       url="https://www.igus.com/wpck/3821/designing_filling")
IGUS_SHELF = Source("igus assembly manual", "p.13-14: stacked cables need a shelf above 0.5 m/s and 10,000 double "
                    "strokes a year; no more than two stacked", "maker",
                    url="https://www.igus.eu/contentData/Product_Files/Download/pdf/EN_assembly_the-chain_web.pdf")
KABEL_FILL = Source("Tsubaki Kabelschlepp technical handbook", "p.2.05: cavity fill at most 60% of each cavity's area; "
                    "p.2.37: a carrier 'may become unstable' when Bi < 2·hi, especially when KR exceeds 3x the link "
                    "height", "maker",
                    url="https://tsubaki.ca/wp-content/uploads/technical-handbook-and-design-guide-tsubaki-canada.pdf",
                    note="Dynatect gives the same 60%")
IGUS_STRAIN = Source("igus assembly manual", "p.11-12, 17, 19: strain relief at both ends (at least the moving end), "
                     "no more than 10-30·d from the end of the bend, or integrated in the bracket for chainflex",
                     "maker", url=IGUS_SHELF.url,
                     note="Kabelschlepp p.2.13, 2.36-2.37, 2.39: clamps at both ends")
IGUS_RADIUS = Source("igus assembly manual and bend-radius wiki", "the chain's bend radius 'is always determined by the "
                     "largest or stiffest cable' and 'should always be ≥ the minimum bend radius of the cable'", "maker",
                     url="https://www.igus.eu/flexible-cable/wiki/structure-and-shielding/bend-radius",
                     note="whether igus' R is to the centre line or the inner wall is unstated: the catalogue R is "
                          "compared with k·d (industry practice), the inner-wall radius reported")
A620 = Source("IPC/WHMA-A-620 cable length tolerance, as on Fairview Microwave's drawing FM1016-16", "+25mm up to "
              "305mm, +51mm to 1524mm, +102mm to 3048mm, +152mm to 7620mm, +5% beyond; all -0", "public",
              url="https://www.fairviewmicrowave.com/content/dam/infinite-electronics/product-assets/"
                  "fairview-microwave/2d-drawings/FM1016-16_2D.pdf",
              note="the standard itself is paywalled: vendor drawings reproduce its table")
SLACK_TYPICAL = Source("Solid Edge Harness", "slack 5% of the wire's true length by default (SolidWorks' is 0%)",
                       "typical", url="https://soliddna.com/SEHelp/ST5/EN/w_z/wireprod1d.htm",
                       note="on free spans only: slack inside a clamped chain is a fault")
IEC_60228 = Source("IEC 60228 class 5 (flexible) copper, maximum at 20 °C (mycableengineering's table; LAPP T11 below "
                   "0.5mm²)",
                   "0.5mm² 39.0, 0.75mm² 26.0, 1.0mm² 19.5, 1.5mm² 13.3, 2.5mm² 7.98 ohm/km; 0.14mm² 138, 0.25mm² 79, 0.34mm² 57 from "
                   "LAPP's table T11", "standard",
                   url="https://mycableengineering.com/knowledge-base/iec-60228-dc-resistance",
                   note="unchecked: not in the research's fact-check round. W3 Task 2 (2026-10-23) read 0.5, 0.75, 1.0, "
                        "1.5 and 2.5mm² on this page (plain copper; its tinned column is higher) and 0.14, 0.25 and "
                        "0.34mm² (not on this page) in LAPP's T11 table, plain copper "
                        "(https://t3.lappcdn.com/fileadmin/catalog/ko_T_pdf/"
                        "T11_Conductor_resistances_and_strand_structure_metric_kr.pdf), which igus' CF9 and CF10 "
                        "datasheets repeat (138, 79, 57)")
INVENTOR_ROUND = Source("Autodesk Inventor Help, Cable & Harness settings", "'Adjusted Length Round Up' sets the "
                        "rounding increment a harness's lengths are rounded up to", "typical",
                        url="https://help.autodesk.com/cloudhelp/2025/ENU/Inventor-Help/files/"
                            "GUID-EA41610E-ACFF-4F8B-9A05-339CA9CAEB1A.htm",
                        note="assumed: the increment is a setting; 10mm is the research's ceil₁₀ (W1 spec §7)")
AICAD_SEPARATOR = Source("aicad's own floor", "a separator of unpublished thickness is taken as at least 1mm thick: "
                         "less width than that for one is a slot overflow", "typical",
                         note="assumed: igus' series 08 and the generic chain publish no separator thickness (the "
                              "research's gap); 1mm is igus' least clearance beside one (filling rule), not its "
                              "thickness")
AICAD_SEAT = Source("aicad's own seat", "a clip's port is the cable's centre, so on its face it is d/2 off it: a port "
                    "up to 1mm further is taken as on the face, one further off floats", "typical",
                    note="assumed: a cable tie draws its cable onto the face, and a modelled port rounds; no maker "
                         "publishes a figure. 1mm still fails the two slips seen (a port on the face, d/2 short; one d "
                         "off it, d/2 over), each 2mm or more on every catalogue cable (W1 fix batch 3)")
AICAD_CONTACT = Source("aicad's own contact", "a cable lying on a part, or touching it, reaches no more than 0.01mm "
                       "into it: deeper, it passes through", "typical",
                       note="assumed: a modelling tolerance, as a chain's tray lift and its mount's end gap (0.01mm); "
                            "a cable on a face is exactly d/2 off it (W1 fix batch 3)")
CHAIN_FILL_TYPICAL = Source("igus series 08", "the clearance over the bend H + 15 counts a 0.3kg/m fill; the chain "
                            "itself 0.21 to 0.37kg/m over its widths", "maker",
                            url="https://static.chipdip.ru/lib/417/DOC038417326.pdf",
                            note="no weight per width is published: R1's envelope (about 0.61kg/m on an 08.20) "
                                 "counts the chain and a typical fill")

NEXANS_INNER = Source("Nexans, bending radius", "the bending radius is measured at the inside of the curve", "maker",
                      url="https://www.nexans.be/en/business/Building-Territories/Building/Distributors/"
                          "Bending-radius.html",
                      note="the one source the research found that states a convention; igus's is unstated "
                           "(IGUS_RADIUS)")
AICAD_INNER = Source("aicad's reading of a maker's bend radius", "a free span's arcs at k·d + D/2 on its centre line: "
                     "the maker's radius to the cable's (or the bundle's) inner surface", "typical",
                     note="the conservative reading: a run that passes it passes under either convention (W2 spec "
                          "§6); a chain keeps igus's own pairing of its R and the cable's k·d")
FAA_SLACK = Source("FAA AC 43.13-1B", "11-146c, 11-118: slack 'between the last clamp and the electrical equipment', "
                   "and on spans to movable equipment; deflection between supports at most 1/2in (12.7mm)", "standard",
                   url="https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_43.13-1B_w-chg1.pdf")
SAG_MAX = Factor(12.7, FAA_SLACK)  # mm: the most a span may sag between supports

CLEAR_FACTOR = Factor(0.1, IGUS_FILL)  # a slot's clearance: 10% of d ...
CLEAR_FLOOR = Factor(1.0, IGUS_FILL)  # ... at least 1mm
SEPARATE = Factor(1.2, IGUS_SEPARATE)  # a separator when d1 + d2 ≤ 1.2·hi
SEPARATOR_FLOOR = Factor(1.0, AICAD_SEPARATOR)  # mm: a separator of unpublished thickness, at least (fix batch 2)
FILL_MAX = Factor(0.6, KABEL_FILL)
NARROW = Factor(2.0, KABEL_FILL)  # Bi < 2·hi
NARROW_R = Factor(3.0, KABEL_FILL)  # ... and R over 3x the link's height
CLAMP_MAX = Factor(30.0, IGUS_STRAIN)  # an external clamp within 30·d of the bend
SLACK = Factor(0.05, SLACK_TYPICAL)
ROUND = Factor(10.0, INVENTOR_ROUND)  # mm: the cut rounds up to this, never down (A-620 is plus-only)
RESISTANCE = {0.14: 138.0, 0.25: 79.0, 0.34: 57.0, 0.5: 39.0, 0.75: 26.0, 1.0: 19.5, 1.5: 13.3,
              2.5: 7.98}  # ohm/km by mm², IEC_60228
FILL_TYPICAL = Factor(0.3, CHAIN_FILL_TYPICAL)  # kg/m: the fill R1's chain envelope counts
SEAT_CLIP = Factor(1.0, AICAD_SEAT)  # mm: a clip's port at most d/2 and this off its part (seated)
CONTACT = Factor(0.01, AICAD_CONTACT)  # mm: how far a cable may reach into a part it lies on (clear)


def slot(d: float) -> float:
    """A cable's slot in a chain (mm): d + max(0.1·d, 1mm) (igus, Kabelschlepp)."""
    return d + max(CLEAR_FACTOR.value * d, CLEAR_FLOOR.value)


@dataclass(frozen=True)
class ChainLayout:
    """A chain's cables across its width, as aicad lays them (W1 spec §6): `names` left to right, `ods`, `slots`,
    `separators` (between neighbours: True where d1 + d2 ≤ 1.2·hi), `offsets` (each cable's centre across the width,
    mm from the chain's middle), `used` the slots and known separators' width."""

    names: tuple
    ods: tuple
    slots: tuple
    separators: tuple
    offsets: tuple
    used: float

    @property
    def count(self) -> int:
        return sum(self.separators)

    def text(self, names: dict | None = None) -> str:
        """`| CF10_4G15C | sep | CF10_4X05C |`: each cable by its name, or by `names[name]` where given (a path's
        spec name)."""
        out = []
        for i, name in enumerate(self.names):
            out.append((names or {}).get(name, name))
            if i < len(self.separators) and self.separators[i]:
                out.append("sep")
        return "| " + " | ".join(out) + " |"


def layout(cables, inner_w: float, inner_h: float, separator: float | None = None) -> ChainLayout:
    """`cables` ((name, od mm, g/m or None, key), ...) laid in one row: heaviest at the walls, alternately left and
    right, working inward (igus), a separator between neighbours whose diameters sum to 1.2·hi or less; each wall's
    group packed from its wall, the spare width in the middle, and an odd one out (the lightest) centred in it, so a
    lone cable lies on the chain's centre line. `separator` its thickness, or None (unknown: counted 0 in `used`)."""
    order = sorted(cables, key=lambda c: (-(c[2] if c[2] is not None else -1.0), -c[1], str(c[0])))
    left, right = order[0::2], order[1::2]
    row = left + right[::-1]
    ods = tuple(c[1] for c in row)
    slots = tuple(slot(d) for d in ods)
    seps = tuple(ods[i] + ods[i + 1] <= SEPARATE.value * inner_h + 1e-9 for i in range(len(row) - 1))
    t = separator or 0.0
    middle = len(left) - 1 if len(row) % 2 else None
    offsets = [0.0] * len(row)
    lo = -inner_w / 2
    for i in range(len(left) - (middle is not None)):  # the left group from the left wall
        offsets[i] = lo + slots[i] / 2
        lo += slots[i] + (t if i < len(seps) and seps[i] else 0.0)
    hi = inner_w / 2
    for i in range(len(row) - 1, len(left) - 1, -1):  # the right group from the right wall
        offsets[i] = hi - slots[i] / 2
        hi -= slots[i] + (t if i - 1 >= 0 and seps[i - 1] else 0.0)
    if middle is not None:
        offsets[middle] = (lo + hi) / 2
    used = sum(slots) + t * sum(seps)
    return ChainLayout(tuple(c[0] for c in row), ods, slots, seps, tuple(offsets), used)


def fill(ods, inner_w: float, inner_h: float) -> float:
    """The cables' share of the chain's inner section: Σπd²/4 over Bi·hi."""
    return sum(math.pi * d * d / 4 for d in ods) / (inner_w * inner_h)


BANDS = ((305.0, 25.0), (1524.0, 51.0), (3048.0, 102.0), (7620.0, 152.0))  # A620: (up to mm, plus mm), all -0
BEYOND = 0.05  # A620: past the last band, plus this share of the length


def band(length: float) -> float:
    """IPC/WHMA-A-620's plus tolerance for a cut `length` (mm; all -0)."""
    for upto, plus in BANDS:
        if length <= upto + 1e-9:
            return plus
    return BEYOND * length


def cut(free: float, slack: float, chain: float, clamps: float, ends: float, loops: float,
        clips: float = 0.0, taut: float = 0.0) -> tuple[float, float]:
    """`(L_cut, L)`: L = free·(1 + slack) + taut + chain + clamps + clips + ends + loops (the harness tools' formula;
    W2 spec §6: slack on the terminal and moving spans, `free`, none on `taut`, the still spans between supports, nor
    on `clips`, the straights through catalogue clips), L_cut it rounded up to `ROUND` (A-620 is plus-only: never
    down)."""
    exact = free * (1 + slack) + taut + chain + clamps + clips + ends + loops
    return round_up(exact), exact


def free_radius(k: float, d: float, bundle: float | None = None) -> float:
    """mm: a free span's arc radius on its centre line (W2 spec §6): k·d + D/2, the maker's radius read to the
    cable's inner surface (D = d alone, a bundle's D on a span its cables share): R49.5 for a 9mm cable at 5·d."""
    return k * d + (d if bundle is None else bundle) / 2


def sag(length: float, extra: float) -> float:
    """mm: how far a shallow span `length` long holding `extra` mm of cable sags, √(3·L·ΔL/8) (derived, the research):
    1.4mm on 300mm sags 12.7mm (FAA's limit), 5% (15mm) 41mm."""
    return math.sqrt(3 * length * max(extra, 0.0) / 8)


def round_up(length: float) -> float:
    """`length` (mm) rounded up to `ROUND`, never down."""
    return ROUND.value * math.ceil(length / ROUND.value - 1e-9)


def loop_resistance(mm2: float, length_mm: float) -> float | None:
    """Ohms of a core out and back over `length_mm` at IEC 60228 class 5 (None: a section aicad has no value for)."""
    per_km = next((v for k, v in RESISTANCE.items() if abs(k - mm2) < 1e-9), None)
    return None if per_km is None else 2 * length_mm / 1e6 * per_km


def in_chain_band(inner_h: float, d: float) -> float:
    """±π·e (mm), e = (hi − d)/2: how much longer or shorter a cable lying off the neutral line is through the bend."""
    return math.pi * max(inner_h - d, 0.0) / 2


def life(steps, k: float) -> int | None:
    """The guaranteed double strokes at bend factor `k` from a cable's `life` ((k, strokes), ...): the step with the
    highest factor at or under k, in whatever order they are given; None below the lowest (or none given)."""
    found = [(f, n) for f, n in steps if f <= k + 1e-9]
    return max(found)[1] if found else None
