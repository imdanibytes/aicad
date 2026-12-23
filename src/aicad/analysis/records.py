"""Facet values a part states in its `checks()` (analysis layer spec §2.8): a record, as `buy` is, never a check.
One kit spells it (`thermal.source(part, W)`, a `Stated` of `heat`) and another reads it (the electrics kit's
`stated_heat` view: every `Stated` record of its facet), so neither imports the other: they meet on the facet's
name.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.fab.declare import PackRecord


@dataclass(frozen=True)
class Stated(PackRecord):
    """A value `part` states for the facet `facet` (a class attribute: its subclass's), held in the field named by
    `field_name`; `stated()` reads it as a float."""

    facet: ClassVar[str] = ""
    field_name: ClassVar[str] = "value"
    part: object = None

    def stated(self) -> float:
        return float(getattr(self, self.field_name))
