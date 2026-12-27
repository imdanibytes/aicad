"""The resin kit's materials: cured photopolymers, by density alone. A resin's strength depends on its cure, so a
project gives its own resin's figures in `[materials.<name>]`. `PROPERTIES` are the limits a resin may give its own of
there: each is `[sla]`'s setting of the same name, which stands for a resin that gives none.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.sources import Source
from aicad.core.units import Quantity
from aicad.kits.resin.resin_settings import SlaSettings
from aicad.materials import DENSITY_UNIT, Material, Property, Value
from aicad.settings import declared

ACRYLATE = Source("typical cured acrylate photopolymer", "about 1.18g/cm3 cured", "typical",
                  note="check your resin's data sheet")
SIRAYA_BLU = Source("Siraya Tech, Blu Tough Resin TDS for regular Blu", "solid density 1.15 (ASTM D792)", "maker",
                    url="https://siraya.tech/pages/blu-tough-resin-tds-for-regular-blu",
                    note="one tough resin's figure, standing for its kind")

LIMITS = {
    "min_wall": "the thinnest wall this resin prints and keeps through washing",
    "max_overhang": "the flattest face, from vertical, this resin prints with no support",
    "max_ledge": "how far a ledge of this resin reaches with no support",
    "max_bridge": "how far a ceiling of this resin spans, held on both sides, with no support",
    "max_cup_area": "the largest sealed hollow this resin lifts off the film",
    "max_layer_area": "the largest layer this resin lifts off the film",
    "bottom_layers": "how many first layers this resin gets at the long exposure",
    "transition_layers": "how many layers fade this resin from the long exposure to the normal one",
    "first_layer_bevel": "the bevel that takes up this resin's first-layer swelling",
    "roof_fill": "how far at most a roof over the plate fills in downward in this resin",
}  # the setting -> what it means of a resin


def _property(name: str, meaning: str) -> Property:
    """The material property that `[sla] name` is overridden by, in the setting's unit and held to its check."""
    setting, default = declared(SlaSettings)[name], getattr(SlaSettings(), name)
    if not isinstance(default, Quantity):
        return Property(name, "1", f"{meaning} (else [sla] {name})", "resin", example=str(default), check=setting.check)
    return Property(name, UNITS[default.dim], f"{meaning} (else [sla] {name})", "resin", example=f"{default.value:g}",
                    check=lambda number: setting.check(Quantity(number, default.dim)))


UNITS = {"length": "mm", "angle": "deg", "area": "mm2"}
PROPERTIES = tuple(_property(name, meaning) for name, meaning in LIMITS.items())

MATERIALS = (
    Material("resin_standard", "plastic", values={"density": Value(1.18, DENSITY_UNIT, ACRYLATE)}),
    Material("resin_tough", "plastic", values={"density": Value(1.15, DENSITY_UNIT, SIRAYA_BLU)}),
)
