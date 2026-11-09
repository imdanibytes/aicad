"""Moved to `aicad.processes.board.board_rules` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.board import board_rules as _moved

sys.modules[__name__] = _moved
