"""Moved to `aicad.processes.tube.kernel.tube_lints` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.tube.kernel import tube_lints as _moved

sys.modules[__name__] = _moved
