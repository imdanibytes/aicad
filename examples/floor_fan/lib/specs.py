"""Shared dimensions, four-bar kinematics, and bought-in specifications for the 16in oscillating floor fan."""
import math

from aicad import A, N, Shaft, V, cm, g, kg, m, mm, rpm, M3
from aicad.kits import mech
from aicad.kits.mech import DcMotorSpec
from aicad.parts import FootSpec

# --- Stand & telescoping column (world z=0 is the floor, -y is forward airflow) ---------------------------------------
BASE_FOOT_H = 8.0          # mm: EPDM foot height (z = 0..8)
BASE_FOOT_R = 187.0        # mm: bolt circle radius of the 5 feet
BASE_FOOT_COUNT = 5
BASE_COVER_OD = 410.0      # mm: ABS base shroud outer diameter
BASE_COVER_H = 25.0        # mm: z = 8..33 (top deck z = 29..33)
BASE_WEIGHT_H = 18.0       # mm: cast grey iron ballast hub height (z = 11..29)
OUTER_POLE_OD = 38.0       # mm
OUTER_POLE_WALL = 1.5      # mm
OUTER_POLE_H = 620.0       # mm: z = 33..653
OUTER_FLANGE_T = 6.0       # mm: z = 33..39
OUTER_FLANGE_R = 50.0      # mm
BASE_BOLT_R = 38.0         # mm: 4 x M6 flange bolt circle
INNER_POLE_OD = 28.0       # mm
INNER_POLE_WALL = 1.5      # mm
INNER_POLE_L = 520.0       # mm
INNER_STICKOUT_BASE = 140.0  # mm above outer pole top (z=653) at extension=0
DEFAULT_EXTENSION = 150.0  # mm (valid 0..250mm)
NECK_HEADROOM = 20.0       # mm from inner pole top to oscillation pivot plane Z_PIVOT

# --- Oscillation four-bar linkage (in plane z = Z_PIVOT, normal +z) --------------------------------------------------
G_Y = 75.0                 # mm: pivot O=(0,0) to OscMotor shaft G=(0, G_Y) on Head
R_CRANK = 26.0             # mm: crank length G-C
A_ARM = 40.0               # mm: NeckBase anchor arm length O-A
L_DRAG = 69.0              # mm: DragLink length A-C

# Symmetric anchor point A=(AX, AY) so Head sweeps symmetrically about y-axis (straight ahead = 0deg)
_c1 = (G_Y**2 + A_ARM**2 - (L_DRAG - R_CRANK)**2) / (2.0 * G_Y * A_ARM)
_c2 = (G_Y**2 + A_ARM**2 - (L_DRAG + R_CRANK)**2) / (2.0 * G_Y * A_ARM)
_a_min = math.acos(_c1)
_a_max = math.acos(_c2)
_a_mid = 0.5 * (_a_min + _a_max)
AX = A_ARM * math.sin(_a_mid)
AY = A_ARM * math.cos(_a_mid)
SWEEP_HALF_DEG = math.degrees(0.5 * (_a_max - _a_min))

# Branch +1 intersection of circles (G, R_CRANK) and (A, L_DRAG) at Head angle 0deg (crank drive = 0deg)
_dx, _dy = AX, AY - G_Y
_d = math.hypot(_dx, _dy)
_ex, _ey = _dx / _d, _dy / _d
_x = (R_CRANK**2 - L_DRAG**2 + _d**2) / (2.0 * _d)
_h = math.sqrt(R_CRANK**2 - _x**2)
CX0 = _x * _ex - _h * _ey
CY0 = G_Y + _x * _ey + _h * _ex
PHI0_DEG = math.degrees(math.atan2(CY0 - G_Y, CX0))
BETA0_DEG = math.degrees(math.atan2(CY0 - AY, CX0 - AX))

# --- Vertical stacking inside Head / Neck (relative to Z_PIVOT) ------------------------------------------------------
TILT_Z = 50.0              # mm: tilt clevis axis height above Z_PIVOT
FAN_Y = 65.0               # mm: FanUnit rotor axis height above tilt axis (in FanUnit frame)
BULKHEAD_Z = 55.0          # mm: front face of MotorMount bulkhead (in FanUnit frame)
BULKHEAD_T = 6.0           # mm: MotorMount bulkhead thickness (z = 49..55)
BULKHEAD_R = 52.0          # mm

# --- Bought-in part specifications -----------------------------------------------------------------------------------
FAN_FOOT = FootSpec(
    name="FAN_EPDM_24X8",
    family="cylinder",
    d=24 * mm,
    h=BASE_FOOT_H * mm,
    load_max=10 * kg,
    source="typical Ø24x8mm 65A EPDM self-adhesive appliance foot, rated up to 10kg static compression each",
)

# 24V / 10 rpm no-load => kt = 24 / (10 * 2*pi/60) ≈ 22.918 V·s/rad
OSC_MOTOR = DcMotorSpec(
    name="OSC_24V_5RPM",
    commutation="brushed",
    length=22 * mm,
    flange=37 * mm,
    bolts=26 * mm,
    tapped=4.5 * mm,
    pilot=12 * mm,
    pilot_h=2 * mm,
    shaft=6 * mm,
    shaft_length=20 * mm,
    flat_length=12 * mm,
    flat=5.5 * mm,
    volts=24 * V,
    rated_torque=0.8 * N * m,
    rated_speed=5 * rpm,
    rated_current=0.25 * A,
    peak_torque=1.5 * N * m,
    kt=24.0 / (10.0 * 2.0 * math.pi / 60.0),
    inertia=5 * g * cm**2,
    mass=110 * g,
    screw=M3,
    source="typical 24V 5rpm synchronous/geared pedestal-fan oscillation motor (TYC-50 / 37GB class)",
)

OSC_SHAFT = Shaft("OSC_SHAFT_6", d=6 * mm, source="OSC_MOTOR Ø6mm output shaft")
PIN_5_SHAFT = Shaft("PIN_5", d=5 * mm, source="bought Ø5mm hardened steel dowel/pivot pin")
INNER_POLE_SHAFT = Shaft("INNER_POLE_28", d=INNER_POLE_OD * mm, source="bought Ø28x1.5mm chromed steel telescoping tube")
OUTER_POLE_SHAFT = Shaft("OUTER_POLE_38", d=OUTER_POLE_OD * mm, source="bought Ø38x1.5mm powder-coated steel column tube")

FAN_DRAG = mech.FanLaw(
    0.055 * N * m,
    at=1200 * rpm,
    source="axial momentum / fan-law estimate for Ø392mm 5-blade pedestal fan at 1200rpm (~0.45 m³/s, ~7W shaft power)",
)
