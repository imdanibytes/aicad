"""Moved to `aicad.kits.thermal.thermal_network` (analysis layer spec §2.8): this name is the same module, kept so existing imports work."""
import sys

from aicad.kits.thermal import thermal_network as _moved

sys.modules[__name__] = _moved
