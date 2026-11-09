"""Moved to `aicad.electrics.ampacity` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.electrics import ampacity as _moved

sys.modules[__name__] = _moved
