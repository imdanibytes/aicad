"""Moved to `aicad.processes.mould.kernel.fab_mould` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.mould.kernel import fab_mould as _moved

sys.modules[__name__] = _moved
