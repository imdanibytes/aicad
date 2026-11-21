"""The pottery kit's catalog parts (`Kit.parts`): read by `aicad catalog` once the kit is registered."""
from aicad import Box, Length, Part, mm

__all__ = ["KilnShelfPost"]


class KilnShelfPost(Part):
    """A kiln shelf post: a square prop of fired refractory that holds one kiln shelf above the next."""

    traits = frozenset({"kiln-shelf"})  # the kit's own trait (`aicad help traits`)

    side: Length = 25 * mm
    height: Length = 50 * mm

    def build(self):
        self.body = Box(self.side, self.side, self.height)
