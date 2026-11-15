"""Bought-in parts (D1 spec §1): `from aicad.parts import LM8UU, Nema, LinearBearing`. Each part's data is sourced
(`aicad.parts.data`; `aicad catalog lm8uu` prints it with its sources) and each is a `Part`: `process =
"none"`, a material, a simple but dimensionally correct body, ports naming its mating faces and axes. Pure Python."""
from aicad.parts.data import *  # noqa: F403 (the data's names are the package's)
from aicad.parts import drive_data  # after data: data loads drive_data itself for its NEMA torque
from aicad.parts.drive_data import *  # noqa: F403 (G2b: the drive's data, sourced)
from aicad.parts import screw_data  # R1: the ball-screw drive's data
from aicad.parts.screw_data import *  # noqa: F403
from aicad.kits.cnc import tool_data  # R1: spindles, collets and cutters
from aicad.kits.cnc.tool_data import *  # noqa: F403
from aicad.parts import frame_data  # R1: extrusions, T-nuts, brackets
from aicad.parts.frame_data import *  # noqa: F403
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
from aicad.parts.data import (ITEMS, PartError, ball_bearing, bearing_block, carriage, coupler, flange_nut, hex_key,
                              key_for, lead_screw, linear_bearing, nema, pillow_block, rail, rod, screwdriver,
                              shaft_support)
from aicad.parts.ballscrews import BallNut, BallScrew, EndSupport
from aicad.parts.boards import Board, Foot
from aicad.parts.drives import Idler, Pulley
from aicad.parts.frame import Bracket, DragChain, Extrusion, SlotPort, TNut
from aicad.parts.linear import BearingBlock, Carriage, LinearBearing, Rail, Rod, ShaftSupport
from aicad.parts.motors import Coupler, Nema
from aicad.parts.dc_motors import DcMotor, dc_motor
from aicad.parts.dc_motor_data import BLF42_01, BLF42_02, BLF42_03, DC_MOTORS, DcMotorSpec
from aicad.parts.rotary import BallBearing, PillowBlock
from aicad.parts.screws import FlangeNut, LeadScrew
from aicad.parts.servos import Servo, ServoHorn
from aicad.kits.cnc.tools import EndMill, Spindle
from aicad.electrics.devices import (LimitSwitch, PowerSupply, SpeedController, StepperDriver, SwitchActuator,
                              SwitchCase)
from aicad.kits.cnc.cutting import cutting_force
from aicad.cables.cable import Cable, CableError, WiringError
from aicad.cables.clips import Clip, ClipError, MountCut
from aicad.cables.sheaths import Sheath
from aicad.cables.ok import CableRule, ChainRule, ClipRule, SheathRule, cables_ok
from aicad.electrics.electrics_ok import ElectricsRule, electrics_ok, estop_ok
from aicad.electrics.wiring_ok import WiringRule, wiring_ok
from aicad.electrics.mains import (GLAND_M16, ButtonHead, CableGland, Contactor, DinRail, EarthStud, GlandNut, IecInlet,
                               MainsButton, Splice)
from aicad.parts.controller import ControllerOk, controller_ok  # the old path: keeps `aicad.parts.controller` the module, not elec_data.controller
from aicad.parts.pins import DowelPin
from aicad.parts.fasteners import (BlindRivet, ChicagoScrew, Grip, HexBolt, HexNut, Pivot, ShoulderBolt, Sleeve,
                                   SolidRivet, Washer, grip_ok, grips_ok)
from aicad.parts.pem import ClinchNut, Standoff
from aicad.parts.gearbox import Breather, Circlip, LipSeal, ScrewPlug, SealingRing, Shim, circlip_groove

__all__ = [
    "BallNut", "BallScrew", "EndSupport", "screw_data", *screw_data.__all__,
    "EndMill", "Spindle", "cutting_force", "tool_data", *tool_data.__all__,
    "Bracket", "DragChain", "Extrusion", "SlotPort", "TNut", "frame_data", *frame_data.__all__,
    "Cable", "CableError", "WiringError", "CableRule", "ChainRule", "ClipRule", "SheathRule", "Sheath", "cables_ok", "cable_data", *cable_data.__all__,
    "elec_data", *elec_data.__all__,
    "LimitSwitch", "PowerSupply", "SpeedController", "StepperDriver", "SwitchActuator", "SwitchCase",
    "ElectricsRule", "electrics_ok", "estop_ok", "WiringRule", "wiring_ok",
    "mains_data", *mains_data.__all__, "ButtonHead", "CableGland", "GlandNut", "GLAND_M16", "Contactor", "DinRail",
    "EarthStud", "IecInlet", "MainsButton", "Splice",
    "ControllerOk", "controller_ok",
    "fastener_data", *fastener_data.__all__, "BlindRivet", "ChicagoScrew", "Grip", "HexBolt", "HexNut", "Pivot",
    "ShoulderBolt", "Sleeve", "SolidRivet", "Washer", "grip_ok", "grips_ok",
    "pin_data", *pin_data.__all__, "DowelPin",
    "clinch_data", *clinch_data.__all__, "ClinchNut", "Standoff", "plastic_screw_data", *plastic_screw_data.__all__,
    "gearbox_data", *gearbox_data.__all__, "Breather", "Circlip", "LipSeal", "ScrewPlug", "SealingRing", "Shim",
    "circlip_groove",
    "Clip", "ClipError", "MountCut", "clip_data", *clip_data.__all__,
    "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8", "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
    "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10", "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8",
    "BallBearing", "BearingBlock", "Board", "Carriage", "Coupler", "FlangeNut", "Foot", "Idler", "LeadScrew",
    "LinearBearing", "Nema", "DcMotor", "dc_motor", "DC_MOTORS", "DcMotorSpec", "BLF42_01", "BLF42_02", "BLF42_03", "PillowBlock", "Pulley", "Rail", "Rod", "Servo", "ServoHorn", "ShaftSupport",
    "drive_data", "B695", "F695", *drive_data.__all__,
    "BallBearingSpec", "BearingBlockSpec", "CarriageSpec", "CouplerSpec", "FINGERS", "FlangeNutSpec", "HAND_D",
    "HAND_L", "HexKey", "KEYS", "LeadScrewSpec", "LinearBearingSpec", "NemaSpec", "PillowBlockSpec", "RailSpec",
    "RodSpec", "Screwdriver", "SetScrew", "ShaftSupportSpec",
    "B608", "B623", "B624", "B625", "B626", "B688", "B688ZZ", "COUPLER_5X5", "COUPLER_5X8", "COUPLER_6_35X8", "F608",
    "F623", "F624", "F625", "F626", "F688", "F688ZZ", "ITEMS", "KFL08", "KP08", "LM10LUU", "LM10UU", "LM12LUU",
    "LM12UU",
    "LM8LUU", "LM8UU", "MGN12", "MGN12C", "MGN12H", "MGN9", "MGN9C", "MGN9H", "MGN15", "MGN15C", "MGN15H", "HGR15",
    "HGR20", "HGH15CA", "HGH20CA", "HGW15CC", "HGW20CC", "NEMA14", "NEMA17", "NEMA23", "NEMA23_23HS22", "NEMA23_23HS30",
    "NEMA23_PKP268", "NEMA23_PKP268_BRAKE", "NEMA23_M_2222", "NEMA23_M_2231", "PH1",
    "PH2",
    "PartError", "ROD10", "ROD12", "ROD8", "SC10UU", "SC12UU", "SC8UU", "SK10", "SK12", "SK8", "T8", "TR8X2",
    "TR8X8", "SET_KEY_FOR", "ball_bearing", "bearing_block", "carriage", "coupler", "flange_nut", "hex_key", "key_for",
    "lead_screw", "linear_bearing", "nema", "pillow_block", "rail", "rod", "screwdriver", "set_screw",
    "shaft_support",
]


from aicad.core.deprecated import module_getattr as _deprecated  # noqa: E402

from aicad.core.deprecated import moved_names as _moved_names  # noqa: E402

# the names renamed in the audit's phase 5 (`aicad.core.deprecated`); the submodules moved to the CNC kit (engine spec
# §2.7, E7), each read as the kit's module
__getattr__ = _moved_names(__name__, {}, modules=("tools", "cutting"), then=_deprecated(__name__))
