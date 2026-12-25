"""The drone's wires, and what they end in."""
from aicad import g, m, mm
from aicad.core.units import mm2
from aicad.kits.wiring import CableSpec, Terminal

# Fine-stranded silicone wire bends to a few times its own thickness; a loose bundle's wires each bend alone (assumed: its
# sellers give no least radius).
MOTOR_LEAD = CableSpec(name="MOTOR_LEAD_18AWG", od=5 * mm, cores=3, k_moving=5, k_fixed=2.5, mm2=0.82 * mm2,  g_per_m=36 * g / m,
                       amps=17, flex_rated=False, source="three 18AWG silicone wires laid together (assumed: the motor's page gives no gauge)")
BATTERY_LEAD = CableSpec(name="BATTERY_LEAD_12AWG", od=6.5 * mm, cores=2, k_moving=5, k_fixed=2.5, mm2=3.3 * mm2,  g_per_m=84 * g / m,
                         amps=88, flex_rated=False, source="two 12AWG silicone wires, 4.5mm each, drawn as one round of their area")


VIDEO_LEAD = CableSpec(name="VIDEO_LEAD_24AWG", od=2.8 * mm, cores=2, k_moving=3, k_fixed=1.5, mm2=0.2 * mm2, g_per_m=6 * g / m,
                       amps=3.5, flex_rated=False, source="two loose 24AWG silicone wires, 1.4mm each")


def signal(cores: int, od: float) -> CableSpec:
    return CableSpec(name=f"SIGNAL_{cores}X26AWG", od=od * mm, cores=cores, k_moving=3, k_fixed=1.5, mm2=0.128 * mm2,
                     g_per_m=2.0 * cores * g / m, amps=2.2, flex_rated=False, source="loose 26AWG silicone wires, 1.3mm each")


XT60 = Terminal("XT60", allowance=8 * mm, rating=60, pins=2, what="an XT60 plug, soldered", form="plug", wire=(1.3, 3.5),
                source="Amass XT60 datasheet: 30A, 60A for a short time")
PADS = Terminal("SOLDER_PADS", allowance=4 * mm, rating=50, what="pads on a board, soldered", form="plug", wire=(0.05, 5.3),
                source="Holybro's sheet for the board: 50A a motor")
BATTERY_PADS = Terminal("BATTERY_PADS", allowance=6 * mm, rating=200, pins=2, what="the board's battery pads, soldered", form="plug",
                        wire=(2.0, 5.3), source="Holybro's sheet for the board: four motors at 50A")
DJI_PLUG = Terminal("DJI_PLUG", allowance=3 * mm, rating=3, what="the plug of the video unit's own lead", form="housing",
                    wire=(0.05, 0.33), source="assumed: DJI names no part")
JST_GH = Terminal("JST_GH", allowance=3 * mm, rating=1.0, what="a JST GH or SH plug", form="housing", wire=(0.05, 0.13),
                  source="JST GH datasheet: 1A a contact")
SOLDERED = Terminal("SOLDERED_IN", allowance=2 * mm, rating=17, what="the motor's own wires", form="plug", wire=(0.5, 2.1),
                    source="T-Motor's page: 17A for 180s")
