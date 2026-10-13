"""Router b's toe clamp: a printed PETG clamp for the spoilboard's 6 x 6 grid of Ø6.6 holes over the table's M6 taps
(lib/router_parts.py ToeClamp). Its stepped nose bears on the work's edge; an M6 x 35 cap screw through it (16), the 12mm
spoilboard and 7mm into the table's 8mm M6 tap (by hand: no screw_fits, it is not in the assembly) pulls it down; the heel rests on a packer as thick as the work.

Placed per job, outside the toolpath (the router's turns does not carry it: a clamp the cutter can reach is a
toolpath error the CAM must avoid, not a machine collision). Print on its side (print_direction +y) so the screw's
pull bends the bar along its layers (designing-for-fdm); 70 x 24 x 20 fits the 220 x 220 bed whole, print 4.
Not checked: its strength under the screw's clamp (about 300N at a hand torque, assumed); holds() needs the
clamp's supports (the work and the packer), which are not parts here.
"""
from aicad import *

from lib.router_parts import ToeClamp

__main_part__ = ToeClamp
