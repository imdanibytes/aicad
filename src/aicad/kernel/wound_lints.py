"""Moved to `aicad.processes.wound.kernel.wound_lints` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.wound.kernel import wound_lints as _moved

sys.modules[__name__] = _moved
