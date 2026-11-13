"""Moved to `aicad.catalog_kinds` (the design audit's layering: it reads every catalogue, so it sits above
`aicad.parts`): this name is the same module, kept so existing imports work."""
import sys

from aicad import catalog_kinds as _moved

sys.modules[__name__] = _moved
