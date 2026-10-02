"""A printed wall hook for a coat or a bag.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hang one coat or bag by its loop, behind a door (given);
- what it carries: up to about 3kg, pulling straight down on the hook's seat
  (assumed: a heavy winter coat);
- plain or fancy: plain, printed, no visible fixings needed (given);
- constraints: PETG on a 0.4mm printer; two 4mm screws into a timber door;
  loops up to 25mm thick (given).

Options considered:
1. a J hook: a back plate screwed to the door, an arm out from its foot and an
   upturned tip, printed on its side so the arm's bend runs along the layers;
2. a straight peg with a knob, printed standing on its plate: less to print,
   but the peg's root is loaded across the layer lines and snaps there.
Chosen: 1, because the load decides the print orientation, and only the J
can be printed with its bend along the layers.

Pieces: one part, printed (fdm, PETG). The seat, where the loop rests, is a
port with its load (`load="down"`); the plate's back is the port the door
holds it by (`load="up"`). The size the user gave, the 25mm loop, is checked
below and measured: `aicad measure parts/hook.py
"distance(hook.body.side[front], hook.body.side[tip_inside])"` gives 27mm.

Departures from a skill's convention, and why: mounting-and-bracing asks for
a brace below the arm and an arm 2/3 to 3/4 of a shelf's depth; this hook
carries a loop at its root, not a shelf along its arm, so the arm is as
short as the loop needs and the fillet at its root does the bracing."""
from aicad import M4, Bolt, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm


class Hook(Part):
    width: Length = 20 * mm  # across, along y: the height it prints
    plate: Length = 5 * mm  # the back plate's thickness
    height: Length = 70 * mm  # the back plate, up the door
    arm: Length = 8 * mm  # the arm's thickness
    seat_len: Length = 27 * mm  # the plate's front to the tip's inside: a 25mm loop and 2mm to spare
    tip: Length = 6 * mm  # the tip's thickness
    tip_rise: Length = 14 * mm  # how far the tip stands above the seat
    corner: Length = 4 * mm  # the root's fillet: where the bending is greatest
    screw: Bolt = M4

    def build(self):
        reach = self.plate + self.seat_len + self.tip
        # drawn on a plane square to y (n -y, u +x, v +z), half the width to +y, so the extrude along -y is centred
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.body = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((reach, 0 * mm), key="underside")
            .line_to((reach, self.arm + self.tip_rise), key="tip_front")
            .line_to((reach - self.tip, self.arm + self.tip_rise), key="tip_top")
            .line_to((reach - self.tip, self.arm), key="tip_inside").fillet(2 * mm)
            .line_to((self.plate, self.arm), key="seat").fillet(self.corner)
            .line_to((self.plate, self.height), key="front")
            .line_to((0 * mm, self.height), key="head")
            .close(key="back")
            .on(self.side_plane),
            self.width)
        # the plate's front, side[front]: n +x, u +y, v +z, at its centre; two screws up the plate
        mid = (self.arm + self.height) / 2
        self.screws = Holes(clearance(self.screw), at=[(0 * mm, 32 * mm - mid), (0 * mm, 60 * mm - mid)]).through(
            self.body.side["front"])
        self.port("seat", self.body.side["seat"], load="down")  # the loop pulls straight down on the seat
        self.port("back", self.body.side["back"], load="up")  # the door holds it up, through the screws

    def checks(self):
        yield min_wall()
        yield check("the gap between the plate and the tip takes a 25mm-thick loop (given)", self.seat_len >= 25 * mm)
        yield check("the tip stands 10mm or more above the seat, so the loop stays on",
                    self.tip_rise >= 10 * mm)
        yield check("the lower screw's head clears the root's fillet",
                    32 * mm - self.screw.head_d / 2 > self.arm + self.corner)


__main_part__ = Hook
