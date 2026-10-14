"""The router's cabling parts (W2 baseline probe): the bought electronics the cables end on (the spindle's speed
controller, the three limit switches), the riser that carries the X chain's moving bracket and its junctions on X's
plate, and the helpers that add a cable's clip ports to a part.

Cable ends. The controller board's connectors are ports of its tray (lib/router_parts.py). Motors have JST XH
housings (the MKS DLC32's motor sockets are 2.54mm XH 4-pin; the limit inputs 3-pin XH); the speed controller takes
bare ferruled wires in screw terminals (a 500W DC spindle controller of the usual 130 x 100 x 51mm
kind, terminal wiring: the Amazon/eBay listings for the '500W 52mm DC spindle kit', found by search, typical).
"""
from dataclasses import replace

from aicad import *
from aicad.parts import FERRULE_15, JST_XH, Terminal

XH3 = replace(JST_XH, pins=3)
XH4 = replace(JST_XH, pins=4)
# a micro switch's solder lugs: strip and tin 6mm and a heat-shrink sleeve (typical, no maker's figure)
SOLDER_LUG = Terminal(name="SOLDER_LUG", allowance=8 * mm, rating=3.0, pins=3,
                      what="a micro switch's solder lugs, 3 wires tinned 6mm and sleeved",
                      source="typical: 6mm of tinned wire on a lug and a sleeve over the joint (no maker's figure)")
# the spindle's own plug: a GX16 aviation connector (the spindle kits' usual plug, sellers' listings, typical)
GX16_4 = replace(__import__("aicad.parts", fromlist=["GX16"]).GX16, pins=4)


def clip(part, name, at, normal):
    """Add a cable clip (a frame port: the cable's centre, the way it runs) to `part` in its own axes. Must be called
    from the part's build(). Returns the port name."""
    setattr(part, f"{name}_frame", Datum.frame(at=at, normal=normal))
    part.port(name, getattr(part, f"{name}_frame"))
    return name


def junction(part, name, at, normal, hardware):
    """Add a junction (a terminal port) to `part`."""
    setattr(part, f"{name}_frame", Datum.frame(at=at, normal=normal))
    part.port(name, getattr(part, f"{name}_frame"), hardware=hardware)
    return name


class Microswitch(Part):
    """A roller-lever micro limit switch (Omron SS-5GL / KW12-3 kind), 19.8 x 6.4 x 10.2mm, 3 solder lugs on its
    underside at one end (typical dimensions: KW12-3's drawing, a seller's). Origin its body's centre; the lever
    side is +z; the lugs' end is -x. Its cable leaves from a port `lugs` at its +x end (n -x), 3mm out."""

    process = "none"
    material = "abs"

    def build(self):
        self.body = Box(19.8 * mm, 6.4 * mm, 10.2 * mm)
        self.lugs_frame = Datum.frame(at=(-9.9 * mm - 3 * mm, 0 * mm, 5.1 * mm), normal="-x")
        self.port("lugs", self.lugs_frame, hardware=SOLDER_LUG)


class SpeedController(Part):
    """The DC spindle's speed controller (a 500W PWM governor with its own AC supply, 130 x 100 x 51mm, screw
    terminals): origin the underside's centre, the long side along x. Its spindle terminal block is on the top, at
    the -x end: port `spindle` 4mm over the top there, n +z (the cable arrives from above). Typical dimensions from
    the 500W 52mm DC spindle kits' sellers (130 x 100 x 51mm)."""

    process = "none"
    material = "pcb_assembly"

    def build(self):
        self.case = Box(130 * mm, 100 * mm, 51 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.spindle_frame = Datum.frame(at=(58 * mm, 30 * mm, 51 * mm + 4 * mm), normal="+z")
        self.port("spindle", self.spindle_frame, hardware=FERRULE_15)


class ChainRiser(Part):
    """X plate's riser for the cable chain's moving bracket (W2 baseline probe), 6061 bent plate: a wall up from the
    plate's top face (stage y 122.5, the slab's stage z 13 to 25) and a shelf over the beam under the bracket. In X
    stage axes (the travel +x; stage y up; stage z toward the carriages, world y = 134 - z), its origin on the plate
    at the bracket's x: it stands behind the bracket (x -80 to 0). The shelf's top is the bracket section's bottom
    (stage y 155.5); the Z motor's junction is on it and the clips for the spindle's and the Z limit's cables on the
    wall's top."""

    process = "cnc"
    material = "aluminium_6061"
    length: Length = 110 * mm
    top: Length = 155.5 * mm        # stage y of the shelf's top: the chain's bracket section's bottom
    rise: Length = 122.5 * mm       # the plate's top face (stage y)
    chain_z: Length = -26.5 * mm    # the chain's axis (stage z)

    def build(self):
        L = self.length
        # the wall on the plate's top face (stage z 13..25 is the plate's slab), 12mm thick
        self.wall = Box(L, self.top - self.rise, 12 * mm).at(-L / 2, (self.top + self.rise) / 2, 13 * mm)
        # the shelf: 8mm thick, from the wall back over the beam to stage z -41 (world y 175)
        self.shelf = Box(L, 8 * mm, 66 * mm).at(-L / 2, self.top - 4 * mm, -41 * mm)
        # a tower on the wall, behind the Z motor's lead, 70mm over the shelf: the spindle's cable is led up to its top
        # (world z 485), over the Z motor and bed, so its moving span from the spindle's lead rises clear of them
        self.tower = Box(20 * mm, 212.5 * mm - self.top, 12 * mm).at(-98 * mm, (212.5 * mm + self.top) / 2, 13 * mm)
        # and a boom from the tower's top forward over the bed (world y 121 to 45) with a crosspiece out to x -40: the
        # clip on its end is above and ahead of the spindle's lead, so the moving span rises nearly straight
        top = 212.5 * mm
        self.boom = Box(20 * mm, 7 * mm, 76 * mm).at(-98 * mm, top - 3.5 * mm, 13 * mm)
        clip(self, "boom_clip", (-98 * mm, top + 5.5 * mm, 81.5 * mm), "-z")
        cz = self.chain_z
        # clips on the wall's top (world y 109 to 121): the cable runs on toward the chain, along stage -z
        clip(self, "spindle_clip", (-98 * mm, 212.5 * mm + 5.5 * mm, 19 * mm), "-z")
        clip(self, "zlim_clip", (-73 * mm, self.top + 2.2 * mm, 19 * mm), "-z")
