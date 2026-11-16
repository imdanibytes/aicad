"""Moved to `aicad.kits.thermal.kernel.thermal_reader` (analysis layer spec §2.8): this name is the same module, kept so existing imports work."""
import sys

from aicad.kits.thermal.kernel import thermal_reader as _moved

sys.modules[__name__] = _moved
