"""Moved to `aicad.processes.cast.kernel.fab_cast` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.cast.kernel import fab_cast as _moved

sys.modules[__name__] = _moved
