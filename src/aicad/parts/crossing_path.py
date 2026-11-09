"""Moved to `aicad.cables.crossing_path` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.cables import crossing_path as _moved

sys.modules[__name__] = _moved
