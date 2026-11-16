"""Moved to `aicad.kits.electrics_facets.kernel.heat_reader` (analysis layer spec §2.8): this name is the same module, kept so existing imports work."""
import sys

from aicad.kits.electrics_facets.kernel import heat_reader as _moved

sys.modules[__name__] = _moved
