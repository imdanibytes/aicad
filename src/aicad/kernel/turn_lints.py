"""Moved to `aicad.processes.turn.kernel.turn_lints` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.turn.kernel import turn_lints as _moved

sys.modules[__name__] = _moved
