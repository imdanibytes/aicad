"""Moved to `aicad.processes.tube.kernel.fab_welds` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.tube.kernel import fab_welds as _moved

sys.modules[__name__] = _moved
