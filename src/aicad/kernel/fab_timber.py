"""Moved to `aicad.processes.timber.kernel.fab_timber` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.timber.kernel import fab_timber as _moved

sys.modules[__name__] = _moved
