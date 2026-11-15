"""Frame strength for printed machines (E1): loads and supports (`Load`, `Support`), the load-path check `holds`,
the printed materials' allowables (`data`), section properties (`sections`) and the frame solver (`frame`); R1: a
machine's weight over its rated feet, `feet_ok`; a space frame of round tubes (`space_frame`: the weld kit's
`weld.frame_checks`); E6: the deflection at any point under a stated load, `stiffness_ok` (`mech.tip_ok` its
machine-tool case). The kernel measures them (`aicad.structure.kernel.structure_measured`,
`aicad.structure.kernel.feet_measured`). `aicad help structure` explains it all.

Pure Python: never imports OCP or `aicad.kernel`."""

from aicad.structure.feet import FeetOk, feet_ok
from aicad.structure.help import structure_text
from aicad.structure.holds import Holds, Load, LoadError, Support, holds_ok
from aicad.structure.stiffness import StiffnessOk, stiffness_ok

__all__ = ["FeetOk", "Holds", "Load", "LoadError", "StiffnessOk", "Support", "feet_ok", "holds_ok", "stiffness_ok",
           "structure_text"]


from aicad.core.deprecated import module_getattr as _deprecated  # noqa: E402
from aicad.core.deprecated import old_function as _old_function  # noqa: E402

holds = _old_function(__name__, "holds", holds_ok)  # the module `holds` shares the old name

__getattr__ = _deprecated(__name__)  # the names renamed in the audit's phase 5 (`aicad.core.deprecated`)
