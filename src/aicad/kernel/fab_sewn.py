"""Moved to `aicad.processes.sewn.kernel.fab_sewn` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.sewn.kernel import fab_sewn as _moved

sys.modules[__name__] = _moved
