"""Moved to `aicad.processes.gear.gear_rules` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.gear import gear_rules as _moved

sys.modules[__name__] = _moved
