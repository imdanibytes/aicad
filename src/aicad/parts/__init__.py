"""Bought-in parts (D1 spec §1; open core spec §4.7): the joining hardware every process uses (`from aicad.parts import
HexBolt, Washer, DowelPin, ClinchNut, Circlip`: fasteners, nuts, washers, pins, inserts, retaining rings and seals),
feet, and (until milestone B) the cables, clips and electrics. The kits sell their own: motion parts are the mech
kit's (`from aicad.kits.mech import Nema, LM8UU`), a machine's frame, head and boards the cnc kit's (`from
aicad.kits.cnc import Extrusion, Spindle, Board`). Each part's data is sourced (`aicad catalog m8 washer` prints it with
its sources) and each is a `Part`: `process = "none"`, a material, a simple but dimensionally correct body, ports
naming its mating faces and axes. Pure Python."""
from aicad.parts.data import *  # noqa: F403 (the data's names are the package's)
from aicad.cables import catalogue as cable_data  # W1: cables (and Task 2: terminals)
from aicad.cables.catalogue import *  # noqa: F403
from aicad.electrics import device_catalogue as elec_data  # W3: sockets, switches, supplies, drivers and speed controllers
from aicad.electrics.device_catalogue import *  # noqa: F403
from aicad.electrics import mains_catalogue as mains_data  # W4: inlets, fuses, pushbuttons, contactors
from aicad.electrics.mains_catalogue import *  # noqa: F403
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
from aicad.parts import chain_data  # R1: drag chains
from aicad.parts.chain_data import *  # noqa: F403
from aicad.parts import foot_data  # G2b, R1: feet
from aicad.parts.foot_data import *  # noqa: F403
from aicad.parts.foot import Foot
from aicad.parts.frame import DragChain, SlotPort
from aicad.electrics.devices import (LimitSwitch, PowerSupply, SpeedController, StepperDriver, SwitchActuator,
                              SwitchCase)
from aicad.cables.cable import Cable, CableError, WiringError
from aicad.cables.clips import Clip, ClipError, MountCut
from aicad.cables.sheaths import Sheath
from aicad.cables.ok import CableRule, ChainRule, ClipRule, SheathRule, cables_ok
from aicad.electrics.electrics_ok import ElectricsRule, electrics_ok, estop_ok
from aicad.electrics.wiring_ok import WiringRule, wiring_ok
from aicad.electrics.mains import (GLAND_M16, ButtonHead, CableGland, Contactor, DinRail, EarthStud, GlandNut, IecInlet,
                               MainsButton, Splice)
from aicad.parts.pins import DowelPin
from aicad.parts.fasteners import (BlindRivet, ChicagoScrew, Grip, HexBolt, HexNut, Pivot, ShoulderBolt, Sleeve,
                                   SolidRivet, Washer, grip_ok, grips_ok)
from aicad.parts.pem import ClinchNut, Standoff
from aicad.parts.gearbox import Breather, Circlip, LipSeal, ScrewPlug, SealingRing, Shim, circlip_groove

__all__ = [
    "DragChain", "SlotPort", "chain_data", *chain_data.__all__, "Foot", "foot_data", *foot_data.__all__,
    "Cable", "CableError", "WiringError", "CableRule", "ChainRule", "ClipRule", "SheathRule", "Sheath", "cables_ok", "cable_data", *cable_data.__all__,
    "elec_data", *elec_data.__all__,
    "LimitSwitch", "PowerSupply", "SpeedController", "StepperDriver", "SwitchActuator", "SwitchCase",
    "ElectricsRule", "electrics_ok", "estop_ok", "WiringRule", "wiring_ok",
    "mains_data", *mains_data.__all__, "ButtonHead", "CableGland", "GlandNut", "GLAND_M16", "Contactor", "DinRail",
    "EarthStud", "IecInlet", "MainsButton", "Splice",
    "fastener_data", *fastener_data.__all__, "BlindRivet", "ChicagoScrew", "Grip", "HexBolt", "HexNut", "Pivot",
    "ShoulderBolt", "Sleeve", "SolidRivet", "Washer", "grip_ok", "grips_ok",
    "pin_data", *pin_data.__all__, "DowelPin",
    "clinch_data", *clinch_data.__all__, "ClinchNut", "Standoff", "plastic_screw_data", *plastic_screw_data.__all__,
    "gearbox_data", *gearbox_data.__all__, "Breather", "Circlip", "LipSeal", "ScrewPlug", "SealingRing", "Shim",
    "circlip_groove",
    "Clip", "ClipError", "MountCut", "clip_data", *clip_data.__all__,
    "FINGERS", "HAND_D", "HAND_L", "HexKey", "ITEMS", "KEYS", "PH1", "PH2", "PartError", "SET_KEY_FOR", "Screwdriver",
    "SetScrew", "hex_key", "key_for", "screwdriver", "set_screw",
]
