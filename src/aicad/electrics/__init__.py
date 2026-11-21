"""A machine's electrics, one domain in one package (the design audit's phase 4). The model: the sockets a
cable ends at (`device_sockets`) and the pins of a device whose maker names none (`device_pins`), the circuits a
machine's cables make and the current at each link (`circuits`, `links`, `ampacity`, `pull_ups`), `electrics_ok`
and `estop_ok` (`electrics_ok`), the wiring to the pin (`landing`, `nets`, `wiring_ok`), and what the
fab pack and the drawings write of them (`wiring_tables`, `wiring_drawing`). In `kernel`, what reads the built model:
`electrics_measured`, `wiring_measured`, `fab_electrics`, `drawing_wiring`. The motion controller's settings
(`controller_ok`, `controller_tables`, `kernel.controller_measured`, `kernel.fab_controller`) moved to the CNC kit,
`aicad.kits.cnc` (engine spec §2.7, E7). The devices themselves (`LimitSwitch`, `PowerSupply`, the drivers, the
mains side) and their catalogues are the devices kit's, `aicad.kits.devices`, and an input's pull-up a controller's
kit's (`pull_ups`: the cnc kit's grbl 5mA) (open core O5 T3).

The model modules are pure Python (never OCP or `aicad.kernel`); `aicad.electrics.kernel` is the kernel side."""

# The electrics sit on the parts catalogue (cables, motors, terminals), and `aicad.parts` re-exports their names: load
# the catalogue first, so either package can be imported first (the order they had as one).
import aicad.parts  # noqa: E402, F401
