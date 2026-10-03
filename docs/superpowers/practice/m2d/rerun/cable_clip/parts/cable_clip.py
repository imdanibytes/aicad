"""A printed cable clip for a desk edge: a C-shaped clamp that grips the desk's
edge, and on its outside a round channel for one cable with a snap-in slot
narrower than the cable.

Intake (given = from the task, assumed = my choice):
- purpose: hold a cable (a phone charger or a monitor lead) along the edge of
  a desk, out of the way (given: "a cable clip for a desk edge");
- what it carries: the cable's own weight, a few tens of grams, and a light
  pull when it is tugged (assumed: one cable, not a bundle);
- plain or fancy: plain, one printed part, no screws, no glue (assumed);
- constraints: FDM, PETG, 0.4mm nozzle (given: fdm, PETG); the desk is 25mm
  thick (the task says "a given desk thickness" and gives none: assumed, the
  common 18 to 30mm of a desk top); one round cable 5mm across (assumed, a USB
  or charger lead); the clamp's jaws reach 20mm in under the desk (assumed).

Options considered:
1. a C clamp with a round snap-in channel on its outside, printed on its
   side (chosen): the jaws and the channel's two arms flex in the layers'
   plane, so they bend along the layers; the channel's hole is vertical in
   the print, so it needs no teardrop;
2. an adhesive-backed open cradle: no clamp, but it relies on glue and has
   nothing to hold the cable in;
3. the same C clamp printed standing on its back: the jaws would then flex
   across the layers and snap off at their root.
Chosen: 1, the conventional structure the task names.

Printing (designing-for-fdm): the face at y = -width/2 (`body.end`) lies on
the bed and the layers stack along +y, so the C and the channel are the
profile of every layer. One large flat face down, a 0.5mm chamfer round it. No
face looks down: the jaws' undersides are edges of the profile.

The jaws: parallel inside faces a gap `desk - grip` apart, the desk is 25mm
and the gap 24.5mm, so each jaw springs 0.25mm on the desk and grips it. The
jaws taper from a 4mm root to a 2.5mm tip (the outside slopes, so the grip
faces stay parallel), the root has a 2mm fillet (half the root), and the
mouth is rounded to lead the desk in. A check computes each jaw's root strain
(1.5 t y / L^2) against an allowance. numbers.md gives PLA 0.5 to 0.8% and
nylon 3 to 4.5% but not PETG's: I take 2% for PETG (assumed, between them).

The channel: a ring on the spine's outside, its hole `fit(cable, "clearance")`
(the cable plus the printer's allowance), with a slot 4.2mm wide through it,
narrower than the 5mm cable, so the cable snaps in sideways (the cable
squeezes too) and does not fall out. The ring's two arms are flexing beams in
the bed's plane: the hole is 0.4mm off the ring's centre toward the slot, so
each arm is 1.6mm thick at the slot (above min_wall) and 2.4mm at the spine
(2mm or more where a load goes through), tapering from root to tip, and its
root meets the spine in a 1.25mm fillet (over half the root's 2.4mm). The arm's
strain is checked the same way as the jaws'. The slot is cut after the bed
chamfer (the chamfer failed on the C-shaped ring in one pass), and its two
flanks then get their own 0.5mm chamfer on the bed face.

Mounting (mounting-and-bracing): the clip hangs on the desk's top. Its
`desk_top` port is the upper jaw's underside facing the desk (`load="up"`,
the desk holds it up); the cable's weight pulls down on the channel's wall
(the `cable_seat` port, `load="down"`)."""
import math

from aicad import Chamfer, Datum, Extrude, Length, Part, Sketch, check, fit, min_wall, mm


class CableClip(Part):
    desk: Length = 25 * mm  # the desk's thickness (assumed)
    grip: Length = 0.5 * mm  # the interference on the desk: the gap is the desk less this
    width: Length = 16 * mm  # across the clip, along y: the height it prints
    spine: Length = 5 * mm  # the C's back, along x
    root: Length = 4 * mm  # each jaw's thickness at the spine
    tip: Length = 2.5 * mm  # and at its tip
    reach: Length = 25 * mm  # the spine's outside to the jaws' tips: the jaws reach 20mm under the desk
    root_round: Length = 2 * mm  # the jaws' root fillets: half the root
    mouth: Length = 1.5 * mm  # the lead-in round on each jaw's inside tip
    cable: Length = 5 * mm  # the cable's diameter (assumed)
    wall: Length = 1.6 * mm  # the channel's wall: 4 lines of 0.4mm
    slot: Length = 4.2 * mm  # the snap-in slot, narrower than the cable
    taper: Length = 0.4 * mm  # the hole sits this far toward the slot in the ring: the arms taper from root to tip
    arm_round: Length = 1.25 * mm  # the fillets where the ring's arms meet the spine: half the root's thickness or more

    def build(self):
        gap = self.desk - self.grip
        top = 2 * self.root + gap  # the clip's height
        lean = self.root - self.tip  # how far each jaw's outside slopes in over its length
        # the C's profile, drawn on a plane square to y (n -y, u +x, v +z), moved half the width to +y so the
        # extrude along -y is centred and `end` is the face at y = -width/2, on the bed
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        # the channel: a ring on the spine's outside, drawn in the same outline as the C (one extrude, one bed face);
        # its hole and its slot are cuts. Lengths are quantities (no ** on them): the ring's meeting point is worked
        # in plain mm.
        hole = fit(self.cable, "clearance")
        r_out = hole / 2 + self.wall + self.taper  # the ring's outside; the hole is off its centre toward the slot
        cx = -(r_out - 1.2 * mm)  # the ring overlaps the spine by 1.2mm, so it is one piece with it
        cz = top / 2
        h = math.sqrt((r_out / mm) ** 2 - (cx / mm) ** 2) * mm  # where the ring's outside meets the spine's outside
        self.clamp = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.reach, lean), key="lower_under")
            .line_to((self.reach, self.root), key="lower_tip").fillet(self.mouth)
            .line_to((self.spine, self.root), key="lower_in").fillet(self.root_round)
            .line_to((self.spine, self.root + gap), key="spine_in").fillet(self.root_round)
            .line_to((self.reach, self.root + gap), key="upper_in").fillet(self.mouth)
            .line_to((self.reach, top - lean), key="upper_tip")
            .line_to((0 * mm, top), key="upper_top")
            .line_to((0 * mm, cz + h), key="spine_out_top").fillet(self.arm_round)
            .arc_to((0 * mm, cz - h), center=(cx, cz), key="ring").fillet(self.arm_round)  # ccw round the ring's far side
            .close(key="spine_out_bottom")
            .on(self.side_plane),
            self.width)
        # the cuts run against their plane's n: a plane on the bed side, facing out (n -y), cuts up through the width
        self.cut_plane = Datum.frame(at=(0 * mm, -self.width / 2, 0 * mm), normal="-y")
        self.channel = Extrude(Sketch.circle(hole / 2).on(self.cut_plane, offset=(cx - self.taper, cz)), self.width, cut=True)
        # the bed face's edge: against the first layer's flare (the slot is cut after it: see the docstring)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.clamp.end)
        self.snap = Extrude(Sketch.rect(r_out + 1 * mm, self.slot).on(self.cut_plane,
                                                                       offset=(cx - (r_out + 1 * mm) / 2, cz)),
                            self.width, cut=True)
        self.slot_edges = Chamfer(0.5 * mm, edges_between=(self.clamp.end, self.snap.side["+v"]))
        self.slot_edges2 = Chamfer(0.5 * mm, edges_between=(self.clamp.end, self.snap.side["-v"]))
        self.port("desk_top", self.clamp.side["upper_in"], load="up")  # the desk holds the clip up, under its upper jaw
        self.port("cable_seat", self.channel.side, load="down")  # the cable's weight on the channel's wall

    def checks(self):
        gap = self.desk - self.grip
        hole = fit(self.cable, "clearance")
        jaw = self.reach - self.spine  # each jaw's length, from the spine's inside to its tip
        yield min_wall()
        yield check("the jaws' gap is under the desk's thickness: it grips (0.2 to 1mm of interference, typical)",
                    0.2 * mm <= self.desk - gap <= 1 * mm)
        yield check("each jaw reaches 15mm or more in under the desk (typical)", jaw >= 15 * mm)
        yield check("the jaws are 2mm or more thick all along (a clamp load goes through them, designing-for-fdm)",
                    self.tip >= 2 * mm)
        yield check("the jaws' root fillet is half their root thickness or more (designing-for-fdm, flex)",
                    self.root_round >= self.root / 2)
        yield check("each jaw's root strain, 1.5 t y / L^2 with y half the grip, is under PETG's 2% (assumed)",
                    1.5 * (self.root / jaw) * (self.grip / 2 / jaw) < 0.02)
        yield check("the jaws taper from root to tip", self.tip < self.root)
        yield check("the channel's hole takes the cable: at least the cable's diameter", hole >= self.cable)
        yield check("the snap-in slot is narrower than the cable, so it stays in", self.slot < self.cable)
        yield check("the slot is at least 3mm, so the cable can snap in (typical)", self.slot >= 3 * mm)
        # the ring's two arms: a beam from the slot's edge round to where the ring joins the spine
        root_wall = self.wall + 2 * self.taper  # the arm's thickness at the spine; self.wall at the slot
        r_mid = hole / 2 + self.wall / 2 + self.taper
        a = math.pi - math.asin((self.slot / hole))  # the arc from the slot's edge to the ring's far side
        arm = r_mid * a
        y = (self.cable - self.slot) / 2  # how far each arm opens for the cable
        yield check("each channel arm's root strain, 1.5 t y / L^2 with its root thickness, is under PETG's 2% (assumed)",
                    1.5 * (root_wall / arm) * (y / arm) < 0.02)
        yield check("the channel arm is 1.2mm or more at its tip (min_wall) and 2mm or more at its root, and tapers",
                    self.wall >= 1.2 * mm and root_wall >= 2 * mm and root_wall > self.wall)
        yield check("the arms' root fillet is half their root thickness or more (designing-for-fdm, flex)",
                    self.arm_round >= root_wall / 2)


__main_part__ = CableClip
