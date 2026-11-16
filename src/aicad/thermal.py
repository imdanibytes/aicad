"""Moved to `aicad.kits.thermal` (analysis layer spec §2.8: the thermal kit): this name is the same module, kept so `from aicad import thermal` and `import aicad.thermal` work."""
import sys

from aicad.kits import thermal as _moved

sys.modules[__name__] = _moved
