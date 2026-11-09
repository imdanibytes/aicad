"""Moved to `aicad.structure.kernel.sections_solved` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.structure.kernel import sections_solved as _moved

sys.modules[__name__] = _moved
