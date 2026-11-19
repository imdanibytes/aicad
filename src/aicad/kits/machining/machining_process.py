"""The machining kit's processes (`process = "cnc"`, `process = "turn"`, `process = "gear"`): each an
`aicad.process.Process`, registered by the kit's `Kit(processes=...)` (open core spec §4.3). Light: it imports
`aicad.process` alone (never OCP, `aicad.kernel` or the kit's heavier modules); its kernel modules are named as
strings, read on first use."""
from aicad.process import Process

BLUE = "#4A78A8"  # decision 15: machined steel blue

CNC = Process("cnc", "CNC machining (metal or wood)", "cnc",
              ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner",
               "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-setups", "cnc-stock", "cnc-acute-edge",
               "hole-edge"),
              lints_module="aicad.kits.machining.kernel.cnc_lints", machined=True, tolerance=True, colour=BLUE,
              # the setups and the stock read the whole part
              scopable=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-inside-corner",
                        "cnc-pocket-depth", "cnc-thin-wall", "cnc-undercut", "cnc-acute-edge", "hole-edge"),
              blank="aicad.kits.machining.kernel.cnc_lints:blank")

# turned on a lathe from round bar about the part's turn axis (`turn_axis_of`); its drilled holes as a milled part's
# (`aicad.kits.machining.kernel.turn_lints`)
TURN = Process("turn", "turned on a lathe from round bar (its axis the part's turn_axis, +z by default); cross "
               "holes and flats drilled or milled after", None,
               ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-thin-wall", "turn-stock",
                "turn-off-axis", "hole-edge"),
               lints_module="aicad.kits.machining.kernel.turn_lints", machined=True, tolerance=True,
               scopable=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-thin-wall",
                         "turn-off-axis", "hole-edge"),
               blank="aicad.kits.machining.kernel.turn_lints:blank")

# a blank turned on a lathe, its teeth then hobbed or shaped (its class's `gear_method`,
# `aicad.kits.machining.gear_rules`): the turned part's lints, and the cutter's room and the hub's keyways
# (`aicad.kits.machining.kernel.gear_lints`)
GEAR = Process("gear", "a gear: its blank turned on a lathe about its turn_axis (+z by default), its teeth hobbed or "
               "shaped (gear_method), a hub's keyway broached", None,
               ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-thin-wall", "turn-stock",
                "turn-off-axis", "gear-runout", "gear-keyway", "gear-teeth", "hole-edge"),
               lints_module="aicad.kits.machining.kernel.gear_lints", machined=True, tolerance=True,
               # the teeth's info reads the whole part
               scopable=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-thin-wall",
                         "turn-off-axis", "gear-runout", "gear-keyway", "hole-edge"),
               blank="aicad.kits.machining.kernel.gear_lints:blank",
               part_check="aicad.kits.machining.gear_rules:check_part")

PROCESSES = (CNC, TURN, GEAR,)  # the kit's `processes`, in this order
