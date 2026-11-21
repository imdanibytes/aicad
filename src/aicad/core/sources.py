"""Where a value comes from (`Source`, cited by cards, catalogue data and features) and the base of a card's spec
(`SpecBase`): the low layer's half of `aicad.cards`, so `aicad.core` can take and check them without importing the
cards (the design audit's layering, phase 2). `aicad.cards` re-exports all of it. `Factor` is a sourced plain number,
the drive and structure data's.

Pure Python: imports nothing of aicad but `aicad.core.units` and `aicad.errors`."""
from dataclasses import dataclass

from aicad.core.units import value_text
from aicad.errors import AicadError

SOURCE_KINDS = ("standard", "maker", "public", "typical")


class CardError(AicadError):
    """A malformed card (`bad-card`), a card that does not exist (`unknown-card`), a size a spec constructor has
    none of (`unknown-spec`: `vesa.MIS_D(90)`, naming the sizes it has), or a value a rule cannot measure
    (`not-measurable`)."""

    code = "bad-card"


@dataclass(frozen=True)
class Source:
    """Where a card value, rule or convention comes from. `title` names the publication, `where` the section,
    table or figure, `kind` is one of `SOURCE_KINDS`: `standard`, `maker` (a manufacturer's published drawing or
    datasheet), `public` (a public summary, only where no standard or maker source is open) or `typical`
    (common practice, `note` names the sources it is drawn from). `str()` reads `<title>, <where>`."""

    title: str
    where: str
    kind: str
    url: str | None = None
    note: str | None = None

    def __post_init__(self):
        if self.kind not in SOURCE_KINDS:
            raise CardError(f"source kind {value_text(self.kind)} of {value_text(self.title)} is not one of "
                            f"{', '.join(SOURCE_KINDS)}",
                            code="bad-card")

    def __str__(self) -> str:
        return f"{self.title}, {self.where}"


@dataclass(frozen=True)
class Factor:
    """A sourced plain number (an efficiency, a safety factor, a friction coefficient, a ratio): the drive and
    structure data's (`aicad.kits.mech.catalogue.drive_data`, `aicad.structure.data`)."""

    value: float
    source: Source


class SpecBase:
    """The base of every card spec (`aicad.cards.Spec`): what `Part.follows()` takes."""

