"""Moved to `aicad.processes.wood.kernel.wood_lints` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.wood.kernel import wood_lints as _moved

sys.modules[__name__] = _moved
