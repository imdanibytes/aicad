"""Moved to `aicad.processes.timber.kernel.framing_measured` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.timber.kernel import framing_measured as _moved

sys.modules[__name__] = _moved
