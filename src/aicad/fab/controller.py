"""Moved to `aicad.kits.cnc.controller_tables` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.kits.cnc import controller_tables as _moved

sys.modules[__name__] = _moved
