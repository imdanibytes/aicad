"""Bought-in parts (D1 spec §1; open core spec §4.7): the joining hardware every process uses (`from aicad.parts import
Screw, Nut, Washer, DowelPin, ClinchNut, Circlip`: fasteners, nuts, washers, pins, inserts, retaining rings and seals),
feet, and (until milestone B) the cables, clips and electrics' checks. The kits sell their own: motion parts are the
mech kit's (`from aicad.kits.mech import Nema, LM8UU`), a machine's frame, head, boards and drag chains the cnc kit's
(`from aicad.kits.cnc import Extrusion, Spindle, Board, DragChain`), switches, supplies, drivers and mains parts the
devices kit's (`from aicad.kits.devices import LimitSwitch, PowerSupply`). Each part's data is sourced (`aicad
catalog m8 washer` prints it with its sources) and each is a `Part`: `process = "none"`, a material, a simple but
dimensionally correct body, ports naming its mating faces and axes. Pure Python."""
from aicad.parts.data import *  # noqa: F403 (the data's names are the package's)
from aicad.cables import catalogue as cable_data  # W1: cables (and Task 2: terminals)
from aicad.cables.catalogue import *  # noqa: F403
from aicad.electrics import device_sockets as socket_data  # W3: the sockets a cable ends at (the devices: kits.devices)
from aicad.electrics.device_sockets import *  # noqa: F403
from aicad.cables import clip_catalogue as clip_data  # W2: clips and ties
from aicad.cables.clip_catalogue import *  # noqa: F403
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
from aicad.parts.data import ITEMS, PartError, hex_key, key_for, screwdriver
from aicad.parts import foot_data  # G2b, R1: feet
from aicad.parts.foot_data import *  # noqa: F403
from aicad.parts.foot import Foot
from aicad.cables.cable import Cable, CableError, WiringError
from aicad.cables.clips import Clip, ClipError, MountCut
from aicad.cables.sheaths import Sheath
from aicad.cables.ok import CableRule, ChainRule, ClipRule, SheathRule, cables_ok
from aicad.electrics.electrics_ok import ElectricsRule, electrics_ok, estop_ok
from aicad.electrics.wiring_ok import WiringRule, wiring_ok
from aicad.parts.pins import DowelPin
from aicad.parts.fastener_parts import Nut, Screw, Stud, Washer
from aicad.parts.fasteners import (BlindRivet, ChicagoScrew, Grip, Pivot, ShoulderBolt, Sleeve, SolidRivet, grip_ok,
                                   grips_ok)
from aicad.parts.pem import ClinchNut, Standoff
from aicad.parts.gearbox import Breather, Circlip, LipSeal, ScrewPlug, SealingRing, Shim, circlip_groove

__all__ = [
    "Foot", "foot_data", *foot_data.__all__,
    "Cable", "CableError", "WiringError", "CableRule", "ChainRule", "ClipRule", "SheathRule", "Sheath", "cables_ok", "cable_data", *cable_data.__all__,
    "socket_data", *socket_data.__all__,
    "ElectricsRule", "electrics_ok", "estop_ok", "WiringRule", "wiring_ok",
    "fastener_data", *fastener_data.__all__, "BlindRivet", "ChicagoScrew", "Grip", "Nut", "Pivot", "Screw", "Stud",
    "ShoulderBolt", "Sleeve", "SolidRivet", "Washer", "grip_ok", "grips_ok",
    "pin_data", *pin_data.__all__, "DowelPin",
    "clinch_data", *clinch_data.__all__, "ClinchNut", "Standoff", "plastic_screw_data", *plastic_screw_data.__all__,
    "gearbox_data", *gearbox_data.__all__, "Breather", "Circlip", "LipSeal", "ScrewPlug", "SealingRing", "Shim",
    "circlip_groove",
    "Clip", "ClipError", "MountCut", "clip_data", *clip_data.__all__,
    "FINGERS", "HAND_D", "HAND_L", "HexKey", "ITEMS", "KEYS", "PH1", "PH2", "PartError", "Screwdriver",
    "SetScrew", "hex_key", "key_for", "screwdriver", "set_screw", "HandSocket", "Ratchet", "HAND_SOCKETS", "RATCHETS",
    "hand_socket", "socket_for",
]
