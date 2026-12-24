"""Feet, bought in (G2b spec §1; R1: rated feet with their load windows): 3M Bumpon self-adhesive bumpers, Keystone
screw-on feet, Sorbothane's, Newport's and RS PRO's rated feet. What a machine stands on (the core's `foot` trait,
`feet_ok`). Every value is a `Sourced` value with its `Source`. A size the tables lack is `bad-part`, naming the sizes
they have.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.cards._core import Source, sourced
from aicad.catalog import M2_5, M3, M4, M5, M6, M8, Bolt
from aicad.core.units import Quantity, kg, mm
from aicad.parts.bought import BoughtIn, each_sourced, refuse


# --- sources -----------------------------------------------------------------------------------------------------------

BUMPON = Source("3M Bumpon protective products (DigiKey's 3M supplier centre)", "diameter or side x height",
                "maker", url="https://www.digikey.com/en/supplier-centers/3m/bumpon-protective-products-and-rollstock")
KEYSTONE = Source("Keystone recessed bumpers", "catalogue p. 138: A, B, C, D, E", "maker",
                  url="https://www.keyelco.com/userAssets/file/K75p138.pdf")
KEYSTONE_SCREW = Source("a Keystone foot's metric screw", "#4 M3 (hole 3.2), #4 M2.5 (the 727's 2.9 hole), #6 M3, #8 M4, "
                        "#10 M5", "typical",
                        note="assumed: the research's reading of the through holes (a #4 is 2.84mm, so an M3 passes "
                             "only a 3.2 hole); #10 as M5 is a guess")
SORBOTHANE = Source("Sorbothane isolation hemisphere (PSA)", "load range per hemisphere, 50 and 70 duro; 'expect a "
                    "20 to 30% deflection when statically loaded'", "maker",
                    url="https://www.sorbothane.com/sorbothane-products/standard-industrial-products/product/"
                        "isolation-hemisphere-with-psa/",
                    note="lb converted at 0.4536kg; under the window it isolates poorly, over it it bottoms out")
NEWPORT_FOOT = Source("Newport M-SA2-FT-70 Sorbothane foot", "70 duro, M6 thread, 25.4mm tall, Ø38.1 base, 8 to 12kg "
                      "per mount", "maker", url="https://www.newport.com/p/M-SA2-FT-70")
RS_PRO_MOUNT = Source("RS PRO cylindrical anti-vibration mount 1264314", "30 x 30mm, M8, 60 Shore A, 54.56kg "
                      "compression", "typical", url="https://uk.rs-online.com/web/p/anti-vibration-mounts/1264314",
                      note="a reseller's search summary; no lower bound: so stiff a mount damps rather than isolates "
                           "at a desktop machine's load")
BUMPON_UNRATED = Source("3M Bumpon product pages", "hardness and size; 'high load-bearing capacity', no number",
                        "maker", url="https://www.3m.com/3M/en_US/p/dc/v000057377/",
                        note="3M publishes no load rating for a Bumpon")


# --- feet -------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True, repr=False)
class FootSpec(BoughtIn):
    """A bumper foot: `family` "dome", "cylinder" or "square" (a 3M Bumpon, self-adhesive: `d` across, `h` tall),
    "screw" (a Keystone recessed bumper: a `d` x `h` cylinder, a `cb_d` x `cb_depth` counterbore from its bottom for
    the head, a `hole_d` hole for its `screw`), "hemisphere" (a Sorbothane hemisphere, self-adhesive) or "stud" (a
    mount with a threaded stud up, its `screw`, into a tapped hole of the part it holds). R1: `load_min`/`load_max`
    (masses) are its load window per foot, the maker's; None where none is published (a Bumpon: `feet_ok` names
    it unrated)."""

    kind: ClassVar[str] = "foot"
    aliases: ClassVar[tuple[str, ...]] = ("foot", "feet", "bumper", "bumper foot", "bumpon", "rubber foot")

    name: str
    family: str
    d: Quantity
    h: Quantity
    cb_d: Quantity | None = None
    cb_depth: Quantity | None = None
    hole_d: Quantity | None = None
    screw: Bolt | None = None
    load_min: Quantity | None = None
    load_max: Quantity | None = None
    source: str = field(default="", compare=False)

    @property
    def part(self) -> str:
        return f'Foot("{self.name}")'

    @property
    def words(self) -> tuple[str, ...]:
        """Batch 8 (carry-over 20): the catalog's own words for a rated foot, as the spec and an agent name it (a
        Sorbothane hemisphere an isolator; a stud mount a rubber, vibration or levelling mount); none for a bumper."""
        return {"hemisphere": ("vibration", "isolator", "isolation", "damper", "anti-vibration"),
                "stud": ("mount", "vibration", "isolator", "isolation", "anti-vibration", "leveling", "levelling")
                }.get(self.family, ())

    def supplied(self) -> tuple:
        """F1: a stud mount's threaded stud, part of it (its `screw`'s thread, into the part it holds); a screw foot's
        screw is bought apart and is not listed."""
        from aicad.parts.bought import Supplied, spec_source

        if self.family != "stud" or self.screw is None:
            return ()
        return (Supplied(f"{self.screw.name} stud, part of the {self.name}", 1,
                         "its threaded stud, part of the mount", spec_source(self, self.d)),)

    def span(self) -> str:
        """`"6.35kg to 13.6kg"` or `"up to 54.6kg"`: its load window per foot, without its source (`feet_ok`'s
        refusals name it so); "" when it has none."""
        if self.load_max is None:
            return ""
        lo = f"{self.load_min.value / 1000:.3g}kg to " if self.load_min is not None else "up to "
        return f"{lo}{self.load_max.value / 1000:.3g}kg"

    def window(self) -> str:
        """`"6.35kg to 13.6kg per foot (Sorbothane ...)"`, or `"no load rating (3M ...)"`."""
        if self.load_max is None:
            return f"no load rating ({self._unrated()})"
        where = getattr(self.load_max, "source", None)
        own = self.source or "your own (no source given)"
        return f"{self.span()} per foot ({where.title if where is not None else own})"

    def _unrated(self) -> str:
        """Why a foot has no load window: 3M's Bumpons have none; aicad read Keystone's catalogue for its sizes; a
        foot of your own names its maker's."""
        made = getattr(self.d, "source", None)
        if made is BUMPON:
            return BUMPON_UNRATED.note
        if made is KEYSTONE:
            return "none recorded from Keystone's catalogue, read for its sizes"
        return "none given: FootSpec(..., load_min=, load_max=), its maker's window per foot"

    def extra(self) -> dict:
        out = {"load": self.window()}
        if self.screw is not None:
            out["screw"] = (f"{self.screw.name} ({KEYSTONE_SCREW.where})" if self.family == "screw" else
                            f"{self.screw.name} stud, into a tapped hole of the part it holds")
        return out


_BUMPON = {"SJ5382": ("dome", 6.4, 1.9), "SJ5302": ("dome", 7.9, 2.2), "SJ5306": ("dome", 9.5, 3.8),
           "SJ5303": ("dome", 11.2, 5.1), "SJ5312": ("dome", 12.7, 3.6), "SJ5003": ("dome", 11.2, 5.1),
           "SJ5027": ("dome", 16.0, 7.9), "SJ5017": ("dome", 19.1, 9.7), "SJ5009": ("dome", 22.4, 10.2),
           "SJ5076": ("cylinder", 8.0, 2.8), "SJ5012": ("cylinder", 12.7, 3.6), "SJ5744": ("cylinder", 19.1, 4.1),
           "SJ5532": ("cylinder", 47.8, 16.8), "SJ5007": ("square", 10.4, 2.5), "SJ5008": ("square", 12.7, 3.0),
           "SJ5018": ("square", 12.7, 5.8), "SJ5023": ("square", 20.6, 7.6), "SJ5514": ("square", 20.6, 13.2),
           "SJ5705": ("square", 32.4, 6.4)}
BUMPONS = {name: FootSpec(name, family, *each_sourced((d, h), BUMPON)) for name, (family, d, h) in _BUMPON.items()}
_KEYSTONE = {"720": (12.7, 6.4, 6.4, 4.7, 3.2, M3), "721": (15.9, 7.9, 6.4, 4.7, 3.2, M3),
             "722": (18.2, 11.1, 6.4, 5.5, 3.2, M3), "723": (23.8, 9.5, 9.5, 5.5, 4.7, M4),
             "724": (17.4, 6.4, 8.7, 3.2, 3.9, M3), "725": (22.2, 7.9, 10.3, 4.7, 4.7, M4),
             "726": (27.0, 11.1, 11.9, 5.9, 5.1, M5), "727": (14.3, 9.5, 5.5, 4.7, 2.9, M2_5),
             "728": (19.1, 11.1, 6.7, 6.4, 3.8, M3), "729": (23.8, 15.9, 9.1, 8.3, 4.4, M4)}
KEYSTONE_FEET = {n: FootSpec(n, "screw", *each_sourced(v[:5], KEYSTONE), screw=v[5]) for n, v in _KEYSTONE.items()}
# R1: rated feet. Sorbothane's hemispheres (diameter in inches, height half of it) at 50 and 70 duro, lb per foot
_SORBOTHANE = {(1.5, 50): (7, 14), (1.75, 50): (12, 19), (2.0, 50): (17, 24), (2.25, 50): (31, 42),
               (2.5, 50): (45, 60), (1.5, 70): (14, 30), (1.75, 70): (15, 27), (2.0, 70): (25, 38),
               (2.25, 70): (38, 52), (2.5, 70): (60, 80)}
LB = 0.4536  # kg per lb


def _sorbothane(d_in: float, duro: int, lo_lb: float, hi_lb: float) -> FootSpec:
    d = d_in * 25.4
    return FootSpec(f"SORBOTHANE_{round(d_in * 100)}_{duro}", "hemisphere", sourced(d * mm, SORBOTHANE),
                    sourced(d / 2 * mm, SORBOTHANE), load_min=sourced(lo_lb * LB * kg, SORBOTHANE),
                    load_max=sourced(hi_lb * LB * kg, SORBOTHANE))


SORBOTHANE_FEET = {f.name: f for f in (_sorbothane(d, duro, lo, hi) for (d, duro), (lo, hi) in _SORBOTHANE.items())}
NEWPORT_M_SA2_FT_70 = FootSpec("NEWPORT_M_SA2_FT_70", "stud", *each_sourced((38.1, 25.4), NEWPORT_FOOT), screw=M6,
                               load_min=sourced(8 * kg, NEWPORT_FOOT), load_max=sourced(12 * kg, NEWPORT_FOOT))
RS_PRO_1264314 = FootSpec("RS_PRO_1264314", "stud", *each_sourced((30, 30), RS_PRO_MOUNT), screw=M8,
                          load_max=sourced(54.56 * kg, RS_PRO_MOUNT))
RATED_FEET = {**SORBOTHANE_FEET, NEWPORT_M_SA2_FT_70.name: NEWPORT_M_SA2_FT_70, RS_PRO_1264314.name: RS_PRO_1264314}
globals().update(SORBOTHANE_FEET)  # SORBOTHANE_150_70 ... importable by name
FEET = {**BUMPONS, **KEYSTONE_FEET, **RATED_FEET}
globals().update({name: spec for name, spec in BUMPONS.items()})  # SJ5003 ... importable by name
globals().update({f"KEYSTONE_FOOT_{n}": spec for n, spec in KEYSTONE_FEET.items()})


def foot(name: str = "SJ5003") -> FootSpec:
    """A foot by name: a 3M Bumpon ("SJ5003"), a Keystone foot ("720"), a rated foot ("SORBOTHANE_150_70", a maker's
    part number as written: "Newport M-SA2-FT-70", "RS PRO 1264314")."""
    key = (name.strip().upper().replace("-", "_").replace(" ", "_").removeprefix("KEYSTONE").strip("_ ")
           if isinstance(name, str) else None)
    if key not in FEET:
        refuse("Foot", name, f"3M Bumpons {', '.join(BUMPONS)}, Keystone feet {', '.join(KEYSTONE_FEET)} and "
                f"rated feet {', '.join(RATED_FEET)}", "Foot(spec=FootSpec(...))")
    return FEET[key]



ITEMS = [*FEET.values()]

__all__ = ["BUMPONS", "FEET", "FootSpec", "KEYSTONE_FEET", "RATED_FEET", "SORBOTHANE_FEET", "NEWPORT_M_SA2_FT_70",
           "RS_PRO_1264314", "foot", *BUMPONS, *(f"KEYSTONE_FOOT_{n}" for n in KEYSTONE_FEET), *SORBOTHANE_FEET]
