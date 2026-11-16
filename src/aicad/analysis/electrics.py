"""Moved to `aicad.kits.electrics_facets` (analysis layer spec §2.8: the electrics facets as a kit): this name is the same module, kept so existing imports work."""
import sys

from aicad.kits import electrics_facets as _moved

sys.modules[__name__] = _moved
