"""Moved to `aicad.cables.kernel.span_measured` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.cables.kernel import span_measured as _moved

sys.modules[__name__] = _moved
