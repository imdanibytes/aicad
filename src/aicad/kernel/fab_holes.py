"""Moved to `aicad.hole.kernel.fab_holes` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.hole.kernel import fab_holes as _moved

sys.modules[__name__] = _moved
