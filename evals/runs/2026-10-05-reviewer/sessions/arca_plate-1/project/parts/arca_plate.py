"""An Arca-Swiss camera plate: a machined aluminium plate that screws to the
camera's 1/4-20 tripod socket and clicks into a tripod head's Arca-Swiss
clamp by its dovetail edges, with a cork pad that stops the camera twisting
on it.

Intake:
- purpose: a quick-release plate for one camera, into a tripod head that
  takes the usual Arca-Swiss plates (given);
- what it carries: the camera and lens, about 1.5kg, on its flat top; the
  clamp holds the dovetail's two 45deg bevels (assumed: a mirrorless or
  small DSLR body with a lens, a generous everyday load);
- how it is fixed: one screw into the camera's tripod socket, 1/4-20 UNC
  (given: "screws into the camera's tripod socket"; the thread is the
  standard tripod socket, assumed);
- it must not twist on the camera when the lens is tilted up or down: an
  anti-twist feature is part of the design (given);
- size: about 90mm long, the length of the camera's base (given); width,
  thickness and dovetail from the Arca-Swiss standard (assumed, below);
- plain or fancy: plain, a functional machined plate (assumed);
- process, material: machined aluminium 6061, CNC milled (given);
- it comes off the camera by undoing the one screw (assumed).

Options considered:
1. a plain plate, one round 6.6mm hole for the screw, metal on metal
   (options/plain_plate.py: modelled, kept out of parts/ so aicad test does
   not build it);
2. a slotted plate with a cork pad, the screw in a counterbored slot
   (chosen, this file);
3. a plate with an anti-twist pin or a lip against the camera's body: not
   modelled, because it needs a hole or a straight edge in the camera's base
   that the user did not give (cameras differ).
aicad compare of the two plates (`aicad compare parts/arca_plate.py:Plate
--option "plain options/plain_plate.py"`): both 90 x 38 x 12mm and both
build with no lint; the slotted plate is 83.2g against the plain one's
96.7g (the pocket and the slot take 13.5g out), has 4 Extrude cuts and 11
edge chamfers against 1 Extrude and 2 Holes, and needs the pad (0.8g) as
a second bought-in piece beside the screw (6.7g). Chosen: 2. Metal on metal
holds only by the screw's tension and the base's friction, and a single
screw is what lets the camera twist; the cork pad (a high-friction face,
about 0.4 against a smooth base, typical) raises the torque that holds it;
the slot lets the plate slide along the base to balance the camera (the
conventional slotted plate). It costs one extra bought-in part, one
shallow pocket and a second milling cut.

Bill of materials (bought in):
- 1 x 1/4-20 UNC socket head cap screw, 1/2in (12.7mm) long, ASME B18.3 (head
  9.53mm across, 6.35mm tall); modelled as the Screw part;
- 1 x cork sheet 1.5mm thick, cut to the pad, bonded in the pocket with
  contact adhesive (modelled as the Pad part).
- the camera, its tripod socket and the tripod head's clamp are not
  modelled.

The Arca-Swiss dovetail (working-to-a-standard, read by name). aicad's
numbers have no Arca-Swiss table, so every value below is typical and from
the maker's published clamp drawing as I remember it (not from the public
sources I was given): check them against your head's clamp:
- ARCA_WIDTH 38mm, the dovetail across its widest (the clamp's jaw opening);
- ARCA_ANGLE 45deg, each bevel's slope from the plate's face;
- the plate's width is a locating face, the only tolerance tighter than the
  shop's default: 38.00mm, +0 to -0.1mm (assumed), so the clamp closes on
  the bevels and not on the plate's land;
- the plate's thickness (12mm) and the land (5mm, the vertical strip under
  the camera) are the plate's own: typical 10 to 14mm thick, a jaw grips the
  bevel's 7mm.

The design for machining (machining-parts), rule by rule:
- stock: a 40 x 12mm flat bar of 6061, 100mm long (a stock bar, typical): the
  12mm is the plate's thickness, so top and bottom are the bar's own
  faces; the width is skimmed 1mm a side (40 to 38), and the length cut
  from 100 to 90mm;
- setups, two. Setup 1 (the camera face down): the bar lies on parallels on
  its top face (the datum, the stock's own face), gripped across its 40mm
  width by the vice on the land (the bar's top 5mm, which this setup does
  not cut); the cutter comes from the underside: the two 45deg bevels with
  a 45deg chamfer mill (a standard cutter, not an undercut: the bevels face
  up and out), the counterbore (6.75mm deep, an 11mm slot), then the 6.6mm
  slot through from its floor, the bottom edges broken. Setup 2 (the
  camera face up): the plate stands on its bottom face (the datum) in soft
  jaws cut to the 45deg bevels, so it is held by the bevels and the bottom
  face, already finished; the cutter comes from the top: the cork pocket,
  the land trimmed from 40 to 38 and the ends cut to length, the top edges
  broken. No feature is cut through a clamped face: the land's sides, held in
  setup 1, are cut in setup 2, where the bevels, finished in setup 1, are
  held;
- the slot (6.6mm wide, 30mm end to end): its corners are 3.3mm round,
  1.3 times a 5mm end mill's radius (3.25mm) or more, and a third of its
  cut depth (5.25mm, the plate under the counterbore: the slot is cut after
  the counterbore) or more: 1.75mm; the counterbore's ends are 5.5mm round,
  for the same cutter; the cork pocket's corners are 4mm round;
- depths: the counterbore is 6.75mm deep in an 11mm slot, the slot 5.25mm in
  6.6mm, the cork pocket 1mm in 30mm: all well under 4 times their width;
- walls: the counterbore's wall to the plate's side at the bottom is 6.5mm,
  and 5.25mm of plate stays under it (3mm or more);
- holes: the slot is the screw's clearance: clearance(UNC_1_4) is 6.6mm,
  ISO 273's medium for a 6mm screw (the 1/4-20's 6.35mm is a custom Bolt
  with the M6's clearances), with [fits] clearance at 0mm (a milled slot comes
  out at its size); the thread is in the camera, so nothing here is tapped
  (the screw's thread is named: 1/4-20 UNC);
- heads: the counterbore is 11mm across, DIN 974-1's M6 value, close to the
  1/4in cap screw's 9.53mm head, and 0.4mm deeper than the head (6.35mm), so
  the head sits below the bottom face and the clamp closes on a flat;
- tolerances: only the plate's width (the locating face above); no fits;
- edges: 0.5mm chamfer on every outside edge (two end outlines, the six long
  edges), the counterbore's and the pocket's mouths and the slot's mouth
  in the counterbore floor.

The load: the camera rests on the cork pad (and the plate's top face
carries it, load "down", on the pocket's floor); the clamp's jaws hold the
bevels, so each bevel's load points into its face (square to it) and up:
(0, 1, 1) on the -y bevel and (0, -1, 1) on the +y bevel. The screw's head
presses "up" on the counterbore's floor.

Anti-twist: the torque the plate must hold about the screw's axis when the
lens is tilted: about 1.5kg x 9.81 x 50mm from the screw to the camera's
centre of mass (assumed) is 0.74N.m. The screw hand-tight, about 4N.m, with
a nut factor of 0.2, gives a clamping force of about 3.1kN, and the pad's
friction torque at 15mm (half the pad's width) is 0.4 x 3.1kN x 15mm, 18N.m:
24 times as much (typical, not measured on a real camera: a test fit on the
camera is still due)."""
import math

from aicad import (Assembly, Bolt, Chamfer, Cylinder, Datum, Extrude, Length, Part, Sketch, check, clearance, deg,
                   gap, joint, min_wall, mm, no_interference)

# the screw: a 1/4-20 UNC socket head cap screw (ASME B18.3), the tripod-socket thread; not in the catalog
UNC_1_4 = Bolt(name="UNC_1_4", d=6.35 * mm, head_d=9.53 * mm, head_h=6.35 * mm, nut_af=11.1 * mm, nut_h=5.6 * mm,
               clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm})  # clearance as ISO 273 M6

ARCA_WIDTH = 38 * mm  # the Arca-Swiss dovetail across its widest, typical (the maker's clamp drawing)
ARCA_ANGLE = 45 * deg  # each bevel's slope, typical (the maker's clamp drawing)


def rounded_rect(w, h, r):
    """A w x h rectangle about the origin, its corners r round: a pocket's outline, as the cutter leaves it."""
    x, y = w / 2, h / 2
    return (Sketch.path(start=(-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r)
            .line_to((-x, y)).fillet(r).close(fillet=r))


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"
    length: Length = 90 * mm  # given: about 90mm, the camera base's length
    width: Length = ARCA_WIDTH
    thick: Length = 12 * mm  # a stock bar's thickness: not machined
    land: Length = 5 * mm  # the vertical strip under the camera, above the bevels
    edge: Length = 0.5 * mm  # the edge break
    stock_w: Length = 40 * mm  # the flat bar
    stock_t: Length = 12 * mm
    stock_l: Length = 100 * mm
    skim: Length = 1 * mm  # skimmed from each side of the bar
    pad_l: Length = 84 * mm  # the cork pocket
    pad_w: Length = 30 * mm
    pad_depth: Length = 1 * mm
    pad_corner: Length = 4 * mm
    cutter: Length = 5 * mm  # the end mill for the slots and the pocket
    slot_l: Length = 30 * mm  # end to end
    cbore_d: Length = 11 * mm  # DIN 974-1, M6 cap screw (typical shop value)
    head_extra: Length = 0.4 * mm  # the counterbore is this much deeper than the head
    screw: Bolt = UNC_1_4

    def cbore_depth(self):
        return self.screw.head_h + self.head_extra

    def build(self):
        w, t = self.width / 2, self.thick
        z_land = t - self.land
        x_foot = w - z_land  # the bevel is 45deg, down to the bottom face: it narrows as much as it is tall
        self.section = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(
            Sketch.path(start=(-x_foot, 0 * mm))
            .line_to((x_foot, 0 * mm), key="bottom")
            .line_to((w, z_land), key="bevel_r")
            .line_to((w, t), key="land_r")
            .line_to((-w, t), key="top")
            .line_to((-w, z_land), key="land_l")
            .close(key="bevel_l").on(self.section),
            self.length)
        self.pocket = Extrude(rounded_rect(self.pad_l, self.pad_w, self.pad_corner).on(self.body.side["top"]),
                              self.pad_depth, cut=True)
        slot_w = clearance(self.screw)
        # the counterbore first (a wide slot from the bottom), then the slot through, from its floor
        self.cbore = Extrude(Sketch.slot(self.slot_l + self.cbore_d - slot_w, self.cbore_d, along="u")
                             .on(self.body.side["bottom"]), self.cbore_depth(), cut=True)
        self.slot = Extrude(Sketch.slot(self.slot_l, slot_w, along="u").on(self.body.side["bottom"]), t, cut=True)
        # break every outside edge: the two end faces' outlines, then the six long edges of the profile
        self.break_ends = Chamfer(self.edge, edges_of=self.body.start)
        self.break_far_end = Chamfer(self.edge, edges_of=self.body.end)
        side = self.body.side
        for name, (a, b) in {"bottom_r": ("bottom", "bevel_r"), "shoulder_r": ("bevel_r", "land_r"),
                             "top_r": ("land_r", "top"), "top_l": ("top", "land_l"),
                             "shoulder_l": ("land_l", "bevel_l"), "bottom_l": ("bevel_l", "bottom")}.items():
            self.add("break_" + name, Chamfer(self.edge, edges_between=(side[a], side[b])))
        # the openings' mouths: the counterbore's on the bottom, the pocket's on the top, the slot's in the floor
        self.break_cbore = Chamfer(self.edge, edges_between=(side["bottom"], self.cbore.side))
        self.break_pocket = Chamfer(self.edge, edges_between=(side["top"], self.pocket.side))
        self.break_slot = Chamfer(self.edge, edges_between=(self.cbore.end, self.slot.side))
        self.port("camera", self.pocket.end, load="down")  # the camera, through the pad, rests on the pocket's floor
        self.port("clamp_r", side["bevel_r"], load=(0, -1, 1))  # the jaw holds the bevel: square into it, and up
        self.port("clamp_l", side["bevel_l"], load=(0, 1, 1))
        self.port("screw_seat", self.cbore.end, load="up")  # the head presses up on the counterbore's floor
        self.port("slot_wall", self.slot.side["+v"])  # for the screw's clearance gap
        self.port("cbore_wall", self.cbore.side["+v"])  # for the head's clearance gap
        self.port("pocket_wall", self.pocket.side[2])  # the +v flat (the outline's third segment)
        self.port("pocket_end", self.pocket.side[1])  # the +u flat  # for the pad's clearance gap

    def checks(self):
        slot_w = clearance(self.screw)
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: the 40 x 12mm bar holds the plate, skimmed 1mm a side, 12mm thick as bought",
                    self.width + 2 * self.skim <= self.stock_w and self.thick == self.stock_t
                    and self.length <= self.stock_l - 5 * mm)
        yield check("the thickness is a stock bar size, so it is not machined (6, 8, 10, 12, 15 or 20mm, typical)",
                    any(self.thick == t * mm for t in (6, 8, 10, 12, 15, 20)))
        yield check("Arca-Swiss: the dovetail is 38mm across its widest (typical; the bevels' 45deg is measured)",
                    self.width == ARCA_WIDTH)
        yield check("the bevels are held by the jaws: at least 6mm of bevel on the face, the land 3mm or more",
                    (self.thick - self.land) * math.sqrt(2) >= 6 * mm and self.land >= 3 * mm)
        yield check("slot corners: at least 1.3 times the cutter's radius and a third of the cut depth (typical)",
                    slot_w / 2 >= 1.3 * self.cutter / 2 and slot_w / 2 >= (self.thick - self.cbore_depth()) / 3)
        yield check("counterbore corners: at least 1.3 times the cutter's radius and a third of its depth (typical)",
                    self.cbore_d / 2 >= 1.3 * self.cutter / 2 and self.cbore_d / 2 >= self.cbore_depth() / 3)
        yield check("pad pocket corners: at least 1.3 times the cutter's radius and a third of its depth (typical)",
                    self.pad_corner >= 1.3 * self.cutter / 2 and self.pad_corner >= self.pad_depth / 3)
        yield check("pockets no deeper than 4 times their width; the slot's cut no deeper than 4 times its width (typical)",
                    self.cbore_depth() <= 4 * self.cbore_d and self.pad_depth <= 4 * self.pad_w
                    and self.thick - self.cbore_depth() <= 4 * slot_w)
        yield check("the counterbore takes the cap screw's head below the bottom, 0.2 to 0.5mm deeper than it (DIN 974-1, typical)",
                    self.cbore_d == 11 * mm and self.cbore_d > self.screw.head_d
                    and 0.2 * mm <= self.cbore_depth() - self.screw.head_h <= 0.5 * mm)
        yield check("3mm or more of plate under the counterbore, and beside it at the bottom face (typical)",
                    self.thick - self.cbore_depth() >= 3 * mm
                    and (self.width - 2 * (self.thick - self.land) - self.cbore_d) / 2 >= 3 * mm)
        yield check("the slot is the screw's ISO 273 clearance (medium, 6.6mm for a 6mm screw)",
                    slot_w == 6.6 * mm and slot_w > self.screw.d)
        yield check("the slot's travel keeps the counterbore's end 5mm or more from the plate's ends",
                    (self.length - (self.slot_l + self.cbore_d - slot_w)) / 2 >= 5 * mm)
        yield check("the cork pocket leaves a rim of 3mm or more round it on the top (typical)",
                    (self.width - self.pad_w) / 2 >= 3 * mm and (self.length - self.pad_l) / 2 >= 3 * mm)
        yield check("edge break 0.2 to 0.5mm on every outside edge (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)


class Pad(Part):
    """The cork pad: a sheet, bonded in the plate's pocket, its slot round the screw."""
    process = "none"
    material = "cork"
    length: Length = 83.6 * mm  # the pocket's less 0.2mm a side (a knife-cut sheet)
    width: Length = 29.6 * mm
    thick: Length = 1.5 * mm
    corner: Length = 3.8 * mm
    slot_l: Length = 31 * mm
    slot_w: Length = 7 * mm

    def build(self):
        self.body = Extrude(rounded_rect(self.length, self.width, self.corner), self.thick)
        self.slot = Extrude(Sketch.slot(self.slot_l, self.slot_w, along="u").on(self.body.end), self.thick, cut=True)
        self.port("seat", self.body.start)
        self.port("top", self.body.end, load="down")  # the camera's base presses down on the pad
        self.port("side", self.body.side[2])  # the +v flat
        self.port("end", self.body.side[1])  # the +u flat
        self.port("slot_wall", self.slot.side["+v"])


class Screw(Part):
    """The tripod screw, bought in: head and shank (a custom 1/4-20 UNC Bolt)."""
    process = "none"
    material = "steel"
    bolt: Bolt = UNC_1_4
    length: Length = 12.7 * mm  # under the head, 1/2in

    def build(self):
        self.head = Cylinder(self.bolt.head_d / 2, self.bolt.head_h)
        self.shank = Cylinder(self.bolt.d / 2, self.length).on(self.head.end)
        # the head's seat, with the shank standing in it: a frame, since a face port would read the shank as in the way
        self.under_head = Datum.frame(at=(0 * mm, 0 * mm, self.bolt.head_h), normal="+z")
        self.port("seat", self.under_head)
        self.port("shank_wall", self.shank.side)
        self.port("head_wall", self.head.side)


class CameraPlate(Assembly):
    camera_mass: float = 1.5  # kg, camera and lens (assumed)
    cog_offset: Length = 50 * mm  # from the screw to the camera's centre of mass (assumed)
    tighten: float = 4.0  # N.m, a hand-tight 1/4-20 with a hex key (typical)
    nut_factor: float = 0.2  # the torque-tension factor K, dry steel on aluminium (typical)
    mu: float = 0.4  # cork against a smooth camera base (typical, not measured)
    socket_depth: Length = 8 * mm  # the camera's tripod socket (assumed: 5 to 8mm is common)

    def build(self):
        self.plate = Plate()
        self.pad = Pad()
        self.screw = Screw()
        joint(self.plate.camera, self.pad.seat)
        joint(self.plate.screw_seat, self.screw.seat)

    def checks(self):
        rest = self.plate.thick + (self.pad.thick - self.plate.pad_depth) - self.plate.cbore_depth()
        engage = self.screw.length - rest  # the screw's thread in the camera: seat to the camera's face is `rest`
        yield no_interference(self.screw, self.plate)
        yield no_interference(self.pad, self.plate)
        yield no_interference(self.screw, self.pad)
        yield gap(self.screw.shank_wall, self.plate.slot_wall, at_least=0.1 * mm, at_most=0.3 * mm)
        yield gap(self.screw.head_wall, self.plate.cbore_wall, at_least=0.5 * mm)
        yield gap(self.pad.side, self.plate.pocket_wall, at_least=0.1 * mm, at_most=0.3 * mm)
        yield gap(self.pad.end, self.plate.pocket_end, at_least=0.1 * mm, at_most=0.3 * mm)
        yield gap(self.screw.shank_wall, self.pad.slot_wall, at_least=0.3 * mm)
        yield check("the screw reaches the camera: its thread engages 1 to 1.3 times its diameter and fits the socket",
                    self.screw.bolt.d <= engage <= self.socket_depth and engage <= 1.3 * self.screw.bolt.d)
        yield check("the pad stands 0.2 to 1mm proud of the plate's top, so the camera rests on it",
                    0.2 * mm <= self.pad.thick - self.plate.pad_depth <= 1 * mm)
        torque_needed = self.camera_mass * 9.81 * (self.cog_offset / mm / 1000)  # N.m about the screw
        clamp = self.tighten / (self.nut_factor * self.screw.bolt.d / mm / 1000)  # N, T = K d F
        holds = self.mu * clamp * (self.pad.width / 2 / mm / 1000)  # N.m, friction at half the pad's width
        yield check("anti-twist: the pad's friction torque is at least 3 times the camera's twist torque "
                    "(1.5kg at 50mm, 4N.m screw, mu 0.4: assumed, typical)", holds >= 3 * torque_needed)


__main_part__ = CameraPlate
