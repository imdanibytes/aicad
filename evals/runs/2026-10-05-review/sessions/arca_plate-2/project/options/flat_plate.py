"""Option 2: the same plate with no lip, only a cork pad's friction."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from parts.arca_plate import ArcaPlate  # noqa: E402


class FlatPlate(ArcaPlate):
    lip = False


__main_part__ = FlatPlate
