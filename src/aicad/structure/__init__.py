"""Frame strength for printed machines (E1): loads and supports (`Load`, `Support`), the load-path check `holds`,
the printed materials' allowables (`data`), section properties (`sections`) and the frame solver (`frame`); the
kernel measures them (`aicad.kernel.structure`). `aicad help structure` explains it all.

Pure Python: never imports OCP or `aicad.kernel`."""

from aicad.structure.help import structure_text
from aicad.structure.holds import Holds, Load, LoadError, Support, holds

__all__ = ["Holds", "Load", "LoadError", "Support", "holds", "structure_text"]
