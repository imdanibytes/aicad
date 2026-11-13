"""Moved to `aicad.fab_help` (the design audit's layering: the page reads the hole and clip rules as well as the fab
pack's tables, so it sits above them): this name is the same module, kept so existing imports work."""
import sys

from aicad import fab_help as _moved

sys.modules[__name__] = _moved
