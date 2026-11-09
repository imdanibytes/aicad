"""Moved to `aicad.processes.board.kernel.board_lints` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.board.kernel import board_lints as _moved

sys.modules[__name__] = _moved
