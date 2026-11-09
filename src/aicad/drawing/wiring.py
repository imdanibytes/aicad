"""Moved to `aicad.electrics.wiring_drawing` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.electrics import wiring_drawing as _moved

sys.modules[__name__] = _moved
