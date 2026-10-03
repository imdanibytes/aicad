"""Option B of the lid, for `aicad compare`: two screws at the far end only, the lip alone at the USB end."""
from parts.enclosure import Case, Enclosure, Lid


class CaseTwo(Case):
    SCREWS = 2


class LidTwo(Lid):
    SCREWS = 2


class EnclosureTwo(Enclosure):
    LID_SCREWS = 2
    CASE = CaseTwo
    LID = LidTwo


__main_part__ = EnclosureTwo
