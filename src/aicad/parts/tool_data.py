"""Moved to `aicad.kits.cnc.tool_data` (engine spec §2.7, E7: CNC out of the core, into `aicad.kits.cnc`): this name is the same module, kept so existing imports work."""
import sys

from aicad.kits.cnc import tool_data as _moved

sys.modules[__name__] = _moved
