"""Moved to `aicad.core.iso286_tables` (the design audit's layering, phase 2): this name is the same module, kept so existing imports work."""
import sys

from aicad.core import iso286_tables as _moved

sys.modules[__name__] = _moved
