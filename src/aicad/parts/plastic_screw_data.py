"""Thread-forming screws for plastics, bought (hardware spec §5): EJOT PT-style screws (a 30deg thread, about 0.45·d
pitch, pan head) and the boss each wants in a moulded or printed part, by the plastic: its pilot hole, the boss's
outside diameter and the least depth the screw engages, as multiples of the screw's d (`boss`). `hole.pilot(PT_K30,
"forming", material="abs")` reads them; the `mould-boss-sink` lint holds the boss's wall against the wall it stands
on (the ~60% rule, `SINK_SHARE`).

Read on 2026-10-28 (WebFetch): Irwin Industrial's PT screws catalogue (the EJOT PT design table: hole, external
diameter and least insertion depth by plastic; the sizes' d and pitch; WN 1452's pan head), EJOT's PT flyer (the sizes
K10 to K100, pilot 0.7 to 0.8·d, the stock lengths) and a distributor's metric hole-size table for PT alternatives
(the pilots by plastic, M2.2 to M4, the same factors).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import Bolt
from aicad.core.units import mm
from aicad.parts.data import PartError, _refuse

_DAY = "read 2026-10-28 (hardware spec §5)"

IRWIN_PT = Source("Irwin Industrial, PT screws (EJOT PT design recommendations)", "Hole Ø, External Ø, Minimum "
                  "insertion depth by plastic, as x d; the sizes K30 to K100, d and pitch",
                  "public", url="https://www.irwin-ind.com/pdf/PT_SCREWS.pdf",
                  note=f"{_DAY}; EJOT's own figures restated by a distributor ('a guideline: actual application "
                       "conditions may vary'); its head columns name no head: PT_HEAD")
EJOT_PT = Source("EJOT, PT flyer 08.23", "sizes K10 to K100 (K22 2.2mm, K25 2.5mm), pilot 0.7 to 0.8 x d by "
                 "material, lengths 3 to 100mm", "maker",
                 url="https://www.ejot.de/medias/sys_master/Industry_Flyer/Industry_Flyer/h54/h3c/9331729760286/"
                     "EJOT-PT-Flyer-08.23-en.pdf", note=_DAY)
PT_HOLES = Source("Hole size recommendations for EJOT Type-PT alternatives (a distributor's metric catalogue, p. 542)",
                  "pilot by plastic for M2.2 to M4: ABS 0.80d, PA 6 0.75d, PP 0.70d, ...", "public",
                  url="https://cdn.shopify.com/s/files/1/0056/7856/3437/files/MetPTholesize.pdf",
                  note=f"{_DAY}; the same factors as IRWIN_PT's")
PT_SMALL = Source("PT K22 and K25", "the pitch at PT's 0.447 x d (K30's 1.34, K40's 1.79 read) and the pan head at "
                  "K30's proportions (dk 1.87d, k 0.43d)", "typical",
                  note="the K22 and K25 rows were not in the tables read; scaled from K30 to K50")
PT_HEAD = Source("PT K30 to K50 pan heads (dk, k)", "dk 5.6 to 9.2mm, k 1.3 to 2.1mm (about 0.43·d)", "typical",
                 url=IRWIN_PT.url,
                 note="re-read 2026-10-28: IRWIN_PT prints three K30 to K70 head blocks with no head named on each "
                      "(dk 6.0 / total k 2.1; dk 5.3 / k 2.0; dk 5.5 / k 1.3 at K30): which is WN 1452's pan head did "
                      "not read. k 1.3mm at K30 matches the third, likely a countersunk head's; a pan head's is more "
                      "like 2 to 2.4mm (ISO 7045's M3 2.4mm). Check EJOT's WN 1452 sheet before a head's height "
                      "matters (a counterbore's depth, a reach's stand-off)")
PT_DRIVE = Source("EJOT PT WN 1452 (Bossard's and Böllhoff's listings)", "a pan head with a hexalobular socket (Torx)",
                  "public", url="https://www.bossard.com/my-en/eshop/direct-assembly-screws-for-plastics/ejot-pt/p/20138",
                  note="read 2026-12-22; the cross recess is another works standard's")
SINK = Source("a boss's wall against the wall it stands on", "at most about 60% of the nominal wall, else it sinks "
              "on the face behind it; core the boss, or stand it on ribs", "typical",
              note="the moulders' common rule (Protolabs and Fabcon give 40 to 60% for ribs and bosses): a "
                   "cosmetic finding, not a strength one")

SINK_SHARE = 0.6  # a boss's wall at most this share of the nominal wall (`SINK`)
PITCH_SHARE = 0.447  # a PT thread's pitch over d (K30 1.34, K40 1.79: `IRWIN_PT`)

# the EJOT PT design table (`IRWIN_PT`): plastic -> (pilot, boss outside, least engagement) as multiples of d
PT_BOSS = {
    "ABS": (0.80, 2.00, 2.00), "ABS/PC": (0.80, 2.00, 2.00), "ASA": (0.78, 2.00, 2.00),
    "PA 4.6": (0.73, 1.85, 1.80), "PA 4.6-GF30": (0.78, 1.85, 1.80), "PA 6": (0.75, 1.85, 1.70),
    "PA 6-GF30": (0.80, 2.00, 1.90), "PA 6.6": (0.75, 1.85, 1.70), "PA 6.6-GF30": (0.82, 2.00, 1.80),
    "PBT": (0.75, 1.85, 1.70), "PBT-GF30": (0.80, 1.80, 1.70), "PC": (0.85, 2.50, 2.20), "PC-GF": (0.85, 2.20, 2.00),
    "PE-LD": (0.70, 2.00, 2.00), "PE-HD": (0.75, 1.80, 1.80), "PET": (0.75, 1.85, 1.70),
    "PET-GF30": (0.80, 1.80, 1.70), "POM": (0.75, 1.95, 2.00), "PP": (0.70, 2.00, 2.00), "PP-GF30": (0.72, 2.00, 2.00),
    "PP-TF20": (0.72, 2.00, 2.00), "PPO": (0.85, 2.50, 2.20), "PS": (0.80, 2.00, 2.00), "PVC": (0.80, 2.00, 2.00),
    "PEEK": (0.85, 2.00, 2.00), "SAN": (0.77, 2.00, 1.90),
}
# aicad's materials (`aicad.materials`) as the table's plastics; a print's PLA or PETG is read as PET, the
# nearest the table has (typical)
MATERIAL_PLASTIC = {"abs": "ABS", "asa": "ASA", "pa": "PA 6", "pa_wet": "PA 6", "nylon": "PA 6", "pa12": "PA 6",
                    "pa66": "PA 6.6", "petg": "PET", "pla": "PET"}
DEFAULT_PLASTIC = "ABS"  # hole.pilot's 0.8·d before this table: EJOT's ABS row


@dataclass(frozen=True)
class PlasticScrew(Bolt):
    """A thread-forming screw for plastics (EJOT PT-style, `PT_K30`): a `Bolt` (its d, pan head `head_d` x `head_h`
    bearing like a socket head, its `drive` Torx (`PT_DRIVE`), its thread's `pitch`) with its `standard` (the head's works standard), its stock
    `lengths` (mm) and no nut (`nut_af`, `nut_h` None). `hole.pilot(PT_K30, "forming", material=...)` sizes its hole
    and boss; the fab pack names it `PT K30x10 (EJOT WN 1452 pan head)`."""

    standard: str = "EJOT WN 1452 pan head"
    lengths: tuple = ()
    aliases: ClassVar[tuple[str, ...]] = ("thread-forming screw", "thread forming screw", "plastite", "pt screw",
                                          "self-tapping screw", "forming screw", "plastic screw")
    # found by a word naming them ("plastite", "pt k30", "plastic screw"); "screw" and "m3" stay the cap screws
    needs: ClassVar[tuple[str, ...]] = ("pt", "plastite", "forming", "ejot", "plastic", "plastics", "self", "tapping",
                                        "k22", "k25", "k30", "k35", "k40", "k50")

    def designation_for(self, length: float | None) -> str:
        """Its BOM designation at `length` (mm): `PT K30x10 (EJOT WN 1452 pan head)`."""
        size = self.name.replace("_", " ")
        return f"{size}x{length:g} ({self.standard})" if length is not None else f"{size} ({self.standard})"

    def __repr__(self) -> str:
        return f"PlasticScrew({self.name})"


#        name, d, pitch, dk, k, sources (pitch and head)
_SIZES = (("PT_K22", 2.2, PT_SMALL), ("PT_K25", 2.5, PT_SMALL), ("PT_K30", 3.0, IRWIN_PT), ("PT_K35", 3.5, IRWIN_PT),
          ("PT_K40", 4.0, IRWIN_PT), ("PT_K50", 5.0, IRWIN_PT))
_PITCH = {3.0: 1.34, 3.5: 1.57, 4.0: 1.79, 5.0: 2.24}
_HEAD = {3.0: (5.6, 1.3), 3.5: (6.5, 1.5), 4.0: (7.5, 1.8), 5.0: (9.2, 2.1)}  # PT_HEAD: typical, k likely low
_LENGTHS = (3, 3.5, 4, 4.5, 5, 6, 7, 8, 10, 12, 14, 16, 18, 20, 22, 25, 30, 35, 40, 50)  # EJOT_PT's list


def _screw(name: str, d: float, src: Source) -> PlasticScrew:
    pitch = _PITCH.get(d, round(PITCH_SHARE * d, 2))
    dk, k = _HEAD.get(d, (round(1.87 * d, 1), round(0.43 * d, 1)))
    lengths = tuple(float(v) for v in _LENGTHS if 1.5 * d - 1e-9 <= v <= 12 * d + 1e-9)  # assumed: 1.5d to 12d
    head = PT_HEAD if d in _HEAD else src
    return PlasticScrew(name=name, d=sourced(d * mm, EJOT_PT), head_d=sourced(dk * mm, head),
                        head_h=sourced(k * mm, head), nut_af=None, nut_h=None, pitch=sourced(pitch * mm, src), drive="hexalobular",  # PT_DRIVE
                        source=str(IRWIN_PT), lengths=lengths)


PLASTIC_SCREWS = {name: _screw(name, d, src) for name, d, src in _SIZES}
PT_K22, PT_K25, PT_K30, PT_K35, PT_K40, PT_K50 = (PLASTIC_SCREWS[n] for n, _, _ in _SIZES)


def plastic_screw(name) -> PlasticScrew:
    """`plastic_screw("PT K30")`: a thread-forming screw by its size (`PT_K30` is the same)."""
    if isinstance(name, PlasticScrew):
        return name
    key = name.strip().upper().replace(" ", "_") if isinstance(name, str) else None
    if key not in PLASTIC_SCREWS:
        _refuse("thread-forming screw", name, ", ".join(PLASTIC_SCREWS),
                "PlasticScrew(name=..., d=..., head_d=..., head_h=..., nut_af=None, nut_h=None, pitch=...)")
    return PLASTIC_SCREWS[key]


def plastic_of(material: str | None) -> str:
    """The design table's plastic for `material` (an aicad material, `"abs"`, or the table's own name, `"PC"`):
    `DEFAULT_PLASTIC` for None; a material the table lacks is refused."""
    if material is None:
        return DEFAULT_PLASTIC
    if not isinstance(material, str):
        raise PartError(f"a thread-forming screw's material is a plastic's name (\"abs\", \"PC\"), got {material!r}")
    if material in MATERIAL_PLASTIC:
        return MATERIAL_PLASTIC[material]
    upper = material.strip().upper().replace("_", " ")
    found = {k.upper().replace("-", " ").replace("/", " "): k for k in PT_BOSS}
    key = upper.replace("-", " ").replace("/", " ")
    if key in found:
        return found[key]
    raise PartError(f"no thread-forming screw design figures for {material!r}: the table (EJOT PT) has "
                    f"{', '.join(PT_BOSS)}, and aicad's {', '.join(MATERIAL_PLASTIC)}")


@dataclass(frozen=True)
class Boss:
    """A thread-forming screw's boss in `plastic` (the table's name): its `pilot` hole, the boss's `outside`
    diameter, the least `engagement` (mm) and the `factors` (pilot, outside, engagement) x d they come from."""

    plastic: str
    d: float
    pilot: float
    outside: float
    engagement: float
    factors: tuple

    @property
    def wall(self) -> float:
        """The boss's wall round its pilot (mm): (outside - pilot) / 2."""
        return (self.outside - self.pilot) / 2


def boss(screw, material: str | None = None) -> Boss:
    """The boss `screw` (a `PlasticScrew`, or any `Bolt` by its d) wants in `material`: EJOT PT's design table
    (`PT_BOSS`, `IRWIN_PT`) by d."""
    plastic = plastic_of(material)
    fp, fo, fe = PT_BOSS[plastic]
    d = float(screw.d.value)
    return Boss(plastic, d, fp * d, fo * d, fe * d, (fp, fo, fe))


def sinks(boss_wall: float, nominal_wall: float) -> bool:
    """A boss whose wall is over `SINK_SHARE` of the `nominal_wall` it stands on sinks the face behind it (`SINK`)."""
    return boss_wall > SINK_SHARE * nominal_wall + 1e-9


ITEMS = [*PLASTIC_SCREWS.values()]

__all__ = ["Boss", "PLASTIC_SCREWS", "PT_BOSS", "PT_K22", "PT_K25", "PT_K30", "PT_K35", "PT_K40", "PT_K50",
           "PlasticScrew", "SINK_SHARE", "boss", "plastic_of", "plastic_screw", "sinks"]
