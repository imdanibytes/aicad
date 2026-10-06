"""Option 2 for the drawer: three columns of 3 units (126mm pieces) instead of 5 + 4, so six
baseplates and six strips. Kept out of parts/ (aicad test builds each file there); compared
with the chosen four-piece layout by `aicad compare`."""
from parts.gridfinity_baseplate import DrawerBaseplates


class DrawerBaseplatesThirds(DrawerBaseplates):
    COLUMNS = (3, 3, 3)


__main_part__ = DrawerBaseplatesThirds
