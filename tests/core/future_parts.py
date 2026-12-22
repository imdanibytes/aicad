"""Parts defined under `from __future__ import annotations`, where every
annotation is a string (see test_part.py)."""
from __future__ import annotations

from typing import TYPE_CHECKING

from aicad.catalog import M3, Bolt
from aicad.core.features import Box
from aicad.core.part import Part
from aicad.core.units import Angle, Length, deg, mm

if TYPE_CHECKING:
    from decimal import Decimal  # never imported at runtime: evaluating it fails


class Hinge(Part):
    width: Length = 40 * mm
    swing: Angle = 90 * deg

    def build(self):
        self.leaf = Box(self.width, 10 * mm, 2 * mm)


class Tagged(Part):
    """One annotation cannot be evaluated."""

    width: Length = 40 * mm
    note: Decimal = None

    def build(self):
        self.leaf = Box(self.width, 10 * mm, 2 * mm)


class OneNameMissing(Part):
    """A hardware param beside an annotation that cannot be evaluated."""

    width: Length = 10 * mm
    bolt: Bolt = M3
    note: Decimal = None

    def build(self):
        self.leaf = Box(self.width, 10 * mm, 2 * mm)
