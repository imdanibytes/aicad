"""Moved to `aicad.structure.kernel.stiffness_measured` (the design audit's phase 4, then E6: the generic stiffness loop): this name is the same module, kept so
existing imports work."""
import sys

from aicad.structure.kernel import stiffness_measured as _moved

sys.modules[__name__] = _moved
