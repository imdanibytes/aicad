"""Moved to `aicad.cables.kernel.clip_reach` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.cables.kernel import clip_reach as _moved

sys.modules[__name__] = _moved
