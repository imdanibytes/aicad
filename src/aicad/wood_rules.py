"""Moved to `aicad.processes.wood.wood_rules` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.wood import wood_rules as _moved

sys.modules[__name__] = _moved
