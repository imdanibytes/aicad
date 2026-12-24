"""Bought-in parts (D1 spec §1; open core spec §4.7): the joining hardware every process uses (`from aicad.parts import
Screw, Nut, Washer, DowelPin, ClinchNut, Circlip`: fasteners, nuts, washers, pins, inserts, retaining rings and seals),
and feet. The kits sell their own: cables, clips and their checks are the wiring kit's (`from aicad.kits.wiring import
Cable, Clip, cables_ok`), motion parts the
mech kit's (`from aicad.kits.mech import Nema, LM8UU`), a machine's frame, head, boards and drag chains the cnc kit's
(`from aicad.kits.cnc import Extrusion, Spindle, Board, DragChain`), switches, supplies, drivers and mains parts the
devices kit's (`from aicad.kits.devices import LimitSwitch, PowerSupply`). Each part's data is sourced (`aicad
catalog m8 washer` prints it with its sources) and each is a `Part`: `process = "none"`, a material, a simple but
dimensionally correct body, ports naming its mating faces and axes. Pure Python."""
from aicad.parts.data import *  # noqa: F403 (the data's names are the package's)
from aicad.parts import fastener_data  # hardware spec §2: pivot hardware
from aicad.parts.fastener_data import *  # noqa: F403
from aicad.parts import pin_data  # hardware spec §3: dowel pins
from aicad.parts.pin_data import *  # noqa: F403
from aicad.parts import clinch_data  # hardware spec §5: PEM clinch nuts and standoffs
from aicad.parts.clinch_data import *  # noqa: F403
from aicad.parts import plastic_screw_data  # hardware spec §5: thread-forming screws for plastics
from aicad.parts.plastic_screw_data import *  # noqa: F403
from aicad.parts import gearbox_data  # hardware spec §5: gearbox hardware
from aicad.parts.gearbox_data import *  # noqa: F403
from aicad.parts.bought import PartError
from aicad.parts.data import ITEMS, hex_key, key_for, screwdriver
from aicad.parts import foot_data  # G2b, R1: feet
from aicad.parts.foot_data import *  # noqa: F403
from aicad.parts.foot import Foot
from aicad.parts.pins import DowelPin
from aicad.parts.fastener_parts import Nut, Screw, Stud, Washer
from aicad.parts.fasteners import (BlindRivet, ChicagoScrew, Grip, Pivot, ShoulderBolt, Sleeve, SolidRivet, grip_ok,
                                   grips_ok)
from aicad.parts.pem import ClinchNut, Standoff
from aicad.parts.gearbox import Breather, Circlip, LipSeal, ScrewPlug, SealingRing, Shim, circlip_groove

__all__ = [
    "Foot", "foot_data", *foot_data.__all__,
    "fastener_data", *fastener_data.__all__, "BlindRivet", "ChicagoScrew", "Grip", "Nut", "Pivot", "Screw", "Stud",
    "ShoulderBolt", "Sleeve", "SolidRivet", "Washer", "grip_ok", "grips_ok",
    "pin_data", *pin_data.__all__, "DowelPin",
    "clinch_data", *clinch_data.__all__, "ClinchNut", "Standoff", "plastic_screw_data", *plastic_screw_data.__all__,
    "gearbox_data", *gearbox_data.__all__, "Breather", "Circlip", "LipSeal", "ScrewPlug", "SealingRing", "Shim",
    "circlip_groove",
    "FINGERS", "HAND_D", "HAND_L", "HexKey", "ITEMS", "KEYS", "PH1", "PH2", "PartError", "Screwdriver",
    "SetScrew", "hex_key", "key_for", "screwdriver", "set_screw", "HandSocket", "Ratchet", "HAND_SOCKETS", "RATCHETS",
    "hand_socket", "socket_for",
]
