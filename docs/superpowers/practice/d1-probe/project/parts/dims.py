"""Shared dimensions of the focus stage. Origin: x across the stage, y front (-y, the microscope's side) to back,
z up with z = 0 on the base plate's top face.

Bought-in sizes are from MEMORY of typical catalog parts (no datasheet was read); each says so."""
from aicad import Bearing, mm
from aicad.cards import nema_motor

MOTOR = nema_motor.face(17)  # NEMA ICS 16 frame 17: the card's values, each with its source

# --- bought in (typical values from memory; no datasheet) ---
ROD_D = 8 * mm  # given: 8mm guide rods
LM8UU = Bearing("LM8UU", bore=8 * mm, od=15 * mm, width=24 * mm)  # typical LM8UU, from memory
BEAR_L = 24 * mm
BEAR_OD = 15 * mm
LEAD_D = 8 * mm  # given: Tr8x2
LEAD_L = 150 * mm  # given
NUT_BODY_D = 10.2 * mm  # T8 brass flange nut body: typical, from memory
NUT_BODY_L = 11.5 * mm  # below the flange: 15mm overall less the flange (typical, from memory)
NUT_FLANGE_D = 22 * mm  # typical, from memory
NUT_FLANGE_T = 3.5 * mm  # typical, from memory
NUT_PCD = 16 * mm  # four holes on a 16mm circle, 3.4mm each: typical, from memory
COUPLER_D = 19 * mm  # 5mm to 8mm flexible coupler, 19 x 25: typical, from memory
COUPLER_L = 25 * mm
MOTOR_BODY = 40 * mm  # NEMA 17 body length: a 40mm "pancake" is typical, from memory (the card has no length)
SHAFT_L = 24 * mm  # shaft past the flange: typical, from memory
BOARD_W, BOARD_H, BOARD_T = 40 * mm, 30 * mm, 1.6 * mm  # given 40 x 30; thickness typical
BOARD_HOLES = (33 * mm, 23 * mm)  # ASSUMED: M3 holes 3.5mm in from each corner; the user gave none
BOARD_PARTS_H = 10 * mm  # ASSUMED: tallest component above the board
TUBE_D = 32 * mm  # given

# --- the stack, bottom to top ---
PEDESTAL_H = 20 * mm
SCREW_BOTTOM = 6 * mm  # the lead screw's free end, above the base plate
SCREW_TOP = SCREW_BOTTOM + LEAD_L
COUPLER_IN = 8 * mm  # the lead screw's end goes this far into the coupler
COUPLER_BOTTOM = SCREW_TOP - COUPLER_IN
COUPLER_TOP = COUPLER_BOTTOM + COUPLER_L
PLATE_GAP = 2 * mm  # coupler top to the motor plate's underside
PLATE_BOTTOM = COUPLER_TOP + PLATE_GAP
PLATE_T = 8 * mm
PLATE_TOP = PLATE_BOTTOM + PLATE_T  # the motor's flange face
ROD_BOTTOM = 10 * mm  # the rods' lower ends in the pedestal's blind holes
ROD_L = PLATE_TOP - ROD_BOTTOM  # flush with the plate's top

# --- plan ---
ROD_X = 26 * mm  # rods at x = +-26 on y = 0
FRAME_W = 72 * mm
SPINE_Y0, SPINE_T = 22 * mm, 10 * mm  # the spine's front face and thickness
PEDESTAL_Y0 = -14 * mm
TUBE_Y = -42 * mm
