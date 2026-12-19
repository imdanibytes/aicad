"""The devices kit's catalogue kinds (open core spec §4.7; `Kit(kinds=...)`): the kinds of its rows (W3's switches,
supplies, drivers and speed controllers; W4's inlets, fuses, pushbuttons and contactors), each with a query that finds
it (`aicad catalog` alone prints it). Pure Python."""
from aicad.library.lookup_kinds import Kind

KINDS = (
    Kind("limit_switch", "limit switch"),
    Kind("power_supply", "psu"),
    Kind("stepper_driver", "stepper driver"),
    Kind("speed_controller", "speed controller"),
    Kind("inlet", "iec inlet"),
    Kind("fuse", "fuse"),
    Kind("pushbutton", "e-stop"),
    Kind("contactor", "contactor"),
    Kind("vibration_pump", "vibration pump"),
    Kind("relief_valve", "relief valve"),
    Kind("pressurestat", "pressurestat"),
    Kind("thermostat", "thermostat"),
    Kind("heating_element", "heating element"),
    Kind("pressure_gauge", "pressure gauge"),
)
