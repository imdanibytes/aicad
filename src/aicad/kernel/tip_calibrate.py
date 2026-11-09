"""Moved to `aicad.kits.mech.kernel.tip_calibrate` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.kits.mech.kernel import tip_calibrate as _moved

sys.modules[__name__] = _moved
