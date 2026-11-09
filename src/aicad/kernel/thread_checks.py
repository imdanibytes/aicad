"""Moved to `aicad.thread.kernel.thread_checks` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.thread.kernel import thread_checks as _moved

sys.modules[__name__] = _moved
