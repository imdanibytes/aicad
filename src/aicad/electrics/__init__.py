"""A machine's electrics, one domain in one package (the design audit's phase 4). The model: the devices
(`devices`: `LimitSwitch`, `PowerSupply`, drivers; `device_catalogue`; `mains`, `mains_catalogue`: inlets, fuses,
contactors), the circuits a machine's cables make and the current at each link (`circuits`, `links`, `ampacity`),
`electrics_ok` and `estop_ok` (`electrics_ok`), the wiring to the pin (`landing`, `nets`, `wiring_ok`), and what the
fab pack and the drawings write of them (`wiring_tables`, `wiring_drawing`). In `kernel`, what reads the built model:
`electrics_measured`, `wiring_measured`, `fab_electrics`, `drawing_wiring`. The motion controller's settings
(`controller_ok`, `controller_tables`, `kernel.controller_measured`, `kernel.fab_controller`) moved to the CNC kit,
`aicad.kits.cnc` (engine spec §2.7, E7); their old paths here are its modules.

The model modules are pure Python (never OCP or `aicad.kernel`); `aicad.electrics.kernel` is the kernel side. The old
paths (`aicad.electrics.electrics_ok`, `aicad.electrics.kernel.wiring_measured`, ...) are the same modules, kept so existing imports work."""

# The electrics sit on the parts catalogue (cables, motors, terminals), and `aicad.parts` re-exports their names: load
# the catalogue first, so either package can be imported first (the order they had as one).
import aicad.parts  # noqa: E402, F401

from aicad.core.deprecated import moved_names as _moved_names  # noqa: E402

# the controller's modules, moved to the CNC kit (E7): `aicad.electrics.controller_ok` reads as the kit's module
__getattr__ = _moved_names(__name__, {}, modules=("controller_ok", "controller_tables"))
