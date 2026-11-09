"""Moved to `aicad.processes.sheet.kernel.compare_sheet` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.sheet.kernel import compare_sheet as _moved

sys.modules[__name__] = _moved
