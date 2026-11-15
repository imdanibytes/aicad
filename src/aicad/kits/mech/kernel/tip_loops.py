"""Moved to `aicad.structure.kernel.stiffness_loops` (engine spec §2.6, E6: the generic stiffness loop, `structure.stiffness_ok`,
under `tip_ok`): this name is the same module, kept so existing imports work."""
import sys

from aicad.structure.kernel import stiffness_loops as _moved

sys.modules[__name__] = _moved
