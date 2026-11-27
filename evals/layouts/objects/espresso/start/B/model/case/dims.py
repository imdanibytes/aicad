"""Dimensions shared by the case's parts (mm)."""
from model.dims import HALF_W, SHEET

FOOT_X = 112.0      # the feet's places, from the middle
FOOT_Y = 92.0
FOOT_D = 24.0       # a foot's diameter
BEND_R = 1.2        # the sheet's inside bend radius ([sheet] radius in project.toml)
FASCIA_W = 2 * HALF_W - 2 * SHEET   # the fascia and the back panel, between the side panels
TRAY_W = 150.0                      # the drip tray's outside width
SLOT_W = TRAY_W + 4.0               # its opening in the fascia
TRAY_LEN = 190.0                    # the drip tray's outside length
TRAY_FRONT = -245.0                 # its front edge (the case's front is at -130; the handle stands out to -288)
TRAY_PULL = 160.0                  # how far the tray is pulled out to empty it
