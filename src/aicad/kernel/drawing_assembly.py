"""Moved to `aicad.drawing.kernel.drawing_assembly` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.drawing.kernel import drawing_assembly as _moved

sys.modules[__name__] = _moved
