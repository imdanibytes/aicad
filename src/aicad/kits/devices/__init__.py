"""The devices kit (open core O5 T3): the electrical devices a machine buys, moved out of `aicad.electrics`, whose
circuits, ratings and wiring checks read only the devices' ports (`power=`, `pins=`), never their classes.

    from aicad.kits.devices import LimitSwitch, PowerSupply, StepperDriver

- `devices`: `LimitSwitch` (its `SwitchCase` and `SwitchActuator`), `PowerSupply`, `StepperDriver` and
  `SpeedController`, and their catalogue (`device_catalogue`: `SWITCHES`, `SUPPLIES`, `DRIVERS`, `CONTROLLERS`, each
  row by name, `switch()`, `supply()`, `driver()`, `controller()`);
- `mains`: the mains side, an `IecInlet`, `MainsButton` and `ButtonHead`, a `Contactor` on a `DinRail`, `CableGland`
  and `GlandNut`, an `EarthStud`, a `Splice`, and their catalogue (`mains_catalogue`: `INLETS`, `FUSES`, `BUTTONS`,
  `CONTACTORS`, `MAINS_SOCKETS`);
- `appliance`: a small appliance's (an espresso machine's) `VibrationPump`, `ReliefValve`, `Pressurestat`,
  `Thermostat`, `HeatingElement` and `PressureGauge`, and their catalogue (`appliance_catalogue`: `PUMPS`, `VALVES`,
  `PRESSURESTATS`, `THERMOSTATS`, `HEATERS`, `GAUGES`).

A general kit: any machine's supply, drivers, switches and mains box (the router's, the plotter's, the mouse's
buttons, the cabinet kit's glands). The sockets a cable ends at stay in the core (`aicad.electrics.device_sockets`,
sold by `aicad.parts`), as do the pins of a device whose maker names none (`aicad.electrics.device_pins`). Pure
Python: never imports OCP or `aicad.kernel`."""
# the catalogue first, as `aicad.electrics` loads it: the devices build on its data (PartError, the boards' pins)
import aicad.parts  # noqa: F401, E402
from aicad.kit import Kit, register  # noqa: E402
from aicad.kits.devices import appliance_catalogue, device_catalogue, devices_kinds, mains_catalogue  # noqa: E402
from aicad.kits.devices.device_catalogue import *  # noqa: F403, E402
from aicad.kits.devices.devices import (LimitSwitch, PowerSupply, SpeedController, StepperDriver,  # noqa: E402
                                        SwitchActuator, SwitchCase)
from aicad.kits.devices.mains import (GLAND_M16, ButtonHead, CableGland, Contactor, DinRail,  # noqa: E402
                                      EarthStud, GlandNut, IecInlet, MainsButton, Splice)
from aicad.kits.devices.mains_catalogue import *  # noqa: F403, E402
from aicad.kits.devices.appliance_catalogue import *  # noqa: F403, E402
from aicad.kits.devices.appliance import (HeatingElement, PressureGauge, Pressurestat, ReliefValve,  # noqa: E402
                                          Thermostat, VibrationPump)

__all__ = [
    "device_catalogue", *device_catalogue.__all__,
    "LimitSwitch", "PowerSupply", "SpeedController", "StepperDriver", "SwitchActuator", "SwitchCase",
    "mains_catalogue", *mains_catalogue.__all__,
    "GLAND_M16", "ButtonHead", "CableGland", "Contactor", "DinRail", "EarthStud", "GlandNut", "IecInlet", "MainsButton",
    "Splice",
    "appliance_catalogue", *appliance_catalogue.__all__,
    "HeatingElement", "PressureGauge", "Pressurestat", "ReliefValve", "Thermostat", "VibrationPump",
]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/devices.kit`
KIT = register(Kit(
    name="devices", module=__name__,
    summary="electrical devices: limit switches, supplies, stepper drivers, speed controllers, the mains side and "
            "an appliance's pump, valves, pressurestat, thermostats, element and gauge",
    # its catalogue (`aicad.kit.catalog_section`): the devices' rows, then the mains side's, and the kinds they are of
    rows=("aicad.kits.devices.device_catalogue:ITEMS", "aicad.kits.devices.mains_catalogue:ITEMS",
          "aicad.kits.devices.appliance_catalogue:ITEMS"), rank="wiring",
    kinds=devices_kinds.KINDS))
