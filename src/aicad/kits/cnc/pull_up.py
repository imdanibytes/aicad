"""grbl's input pull-up (W3 Decision 13, moved from the core in O5 T3): what a signal input on a grbl controller
draws where its port states no `amps=`, declared for the boards the kit's controllers run on
(`aicad.electrics.pull_ups.declare`): the MKS DLC32 (grbl_esp32, FluidNC). A signal input on any other controller
states its own (`Power.signal("in", amps=)`), or its kit declares its board's. Pure Python: never imports OCP or
`aicad.kernel`."""
from aicad.cards._core import Source
from aicad.core.units import A
from aicad.electrics.pull_ups import PullUp, controllers, declare
from aicad.kits.cnc.board_data import BoardSpec

# the least pull-up a controller's input carries in the research's survey, 1kΩ at 5V (grbl's wiki gives 1 to 4.7kΩ)
PULL_UP = Source("grbl wiki, Wiring Limit Switches", "a 1 to 4.7kΩ pull-up on each input: 5V over the least, "
                 "1kΩ, is 5mA", "typical", url="https://github.com/gnea/grbl/wiki/Wiring-Limit-Switches",
                 note="derived: 5V / 1kΩ (docs/superpowers/research/reports/Limit switches and homing.md)")
SIGNAL_AMPS = 0.005 * A  # a grbl input's pull-up current: fit-checked, not rated
SIGNAL_RULE = "signal: 5mA (grbl's pull-up)"  # what a cable to a grbl input that states none is held to
GRBL_INPUT = PullUp(SIGNAL_AMPS, SIGNAL_RULE, PULL_UP)
BOARDS = ("mks_dlc32",)  # the controller boards that run grbl in the catalogue (`aicad.parts.BOARDS`)

controllers(BoardSpec)  # an input on any other board reads its own board's, never the model's grbl
for _board in BOARDS:
    declare(_board, GRBL_INPUT)

__all__ = ["BOARDS", "GRBL_INPUT", "PULL_UP", "SIGNAL_AMPS", "SIGNAL_RULE"]
