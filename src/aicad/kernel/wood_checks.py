"""Moved to `aicad.processes.wood.kernel.wood_checks` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.wood.kernel import wood_checks as _moved

sys.modules[__name__] = _moved
