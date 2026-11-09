"""Moved to `aicad.processes.timber.kernel.timber_lints` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.timber.kernel import timber_lints as _moved

sys.modules[__name__] = _moved
