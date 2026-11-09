"""Moved to `aicad.processes.board.kernel.fab_boards` (the design audit's phase 4: one domain, one package): this name is the same module, kept so
existing imports work."""
import sys

from aicad.processes.board.kernel import fab_boards as _moved

sys.modules[__name__] = _moved
