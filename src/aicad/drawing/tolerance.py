"""Moved to `aicad.core.iso286` (the design audit's layering, phase 2): this name is the same module, kept so existing imports work."""
import sys

from aicad.core import iso286 as _moved

sys.modules[__name__] = _moved
