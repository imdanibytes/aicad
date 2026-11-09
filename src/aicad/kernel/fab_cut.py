"""Moved to `aicad.processes.cut.kernel.fab_cut` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.cut.kernel import fab_cut as _moved

sys.modules[__name__] = _moved
