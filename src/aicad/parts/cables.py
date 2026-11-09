"""Moved to `aicad.cables.cable` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.cables import cable as _moved

sys.modules[__name__] = _moved
