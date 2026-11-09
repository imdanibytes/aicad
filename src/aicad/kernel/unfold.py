"""Moved to `aicad.processes.sheet.kernel.unfold` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.sheet.kernel import unfold as _moved

sys.modules[__name__] = _moved
