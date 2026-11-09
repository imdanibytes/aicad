"""Moved to `aicad.electrics.nets` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.electrics import nets as _moved

sys.modules[__name__] = _moved
