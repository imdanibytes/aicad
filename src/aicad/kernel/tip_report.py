"""Moved to `aicad.kits.mech.kernel.tip_report` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.kits.mech.kernel import tip_report as _moved

sys.modules[__name__] = _moved
