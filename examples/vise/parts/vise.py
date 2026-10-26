"""A 100mm machinist's bench vise with a sand-cast grey-iron body and moving jaw: aicad's casting example.

Intake:
- Purpose: hold work on a bench for filing, sawing and drilling. The jaws are 110mm wide (given: "a 100mm
  machinist's vise", read as 100mm of opening and jaws a little wider) and open from 0 to 100mm (given).
- Process: the body and the moving jaw are sand cast in grey iron, EN-GJL-250 (given: "cast iron"), then machined
  on the ways, the slot, the jaw seats and the base, with their holes drilled and tapped. The rest is steel, turned
  or milled (assumed): the Tr16x4 screw, the jaw plates, the keeper, the collar and the handle.
- Casting rules: `[cast]`'s defaults (min wall 4mm, draft 1deg, inside fillet 3mm, allowance 3mm, pulled along +z;
  assumed: typical grey-iron figures, sources in `aicad.cast_rules`). Every cast wall here is drafted 1.5deg.
- Plain, not fancy: no swivel base and no anvil (assumed).
- Fixings: four M10 bench bolts through the base flange; M6 countersunk screws hold the jaw plates; M6 cap screws hold
  the keeper.

Options considered:
1. The body cast in one piece with an open bottom between the feet, the moving jaw's tongue guided in a machined slot
   between two lips, and a keeper plate under the lips that holds the jaw down. This is the usual machinist's vise,
   and it is the one chosen: each cast part is a two-part mould with no core.
2. A closed box body with the screw inside a cored tunnel. It is stiffer, but it needs a core (cast-undercut would
   name it) and the screw can't be reached for cleaning.
3. A fabricated steel body, plates welded together. That is not a casting, which is what the user asked about.

The base is a full-length flange 166mm wide (28mm proud of each side), not four bolt lugs: OCCT can't fillet the
parting line where it meets a lug's sharp inside corner (OCCT-140), and a flange casts as well.

Pieces (process, material): the body and the moving jaw (cast, grey iron); two jaw plates, the keeper, the screw,
the collar, the handle bar and two knobs (cnc, steel); the collar's spring pin (bought, ISO 8752 4x28).

How it is made:
- The body is parted at the lips' underside (z 14): the flange and the lips' undersides in the drag, the rails and
  the fixed jaw in the cope. It is machined in two setups: first the base (`drag.start`, the datum), clamped on the
  rails' sides; then, clamped on the base, the ways' top, the slot, the fixed jaw's seat and the end block's thrust
  face, with the screw bore and the taps drilled in the same setup. The bench holes are drilled from the base.
- The moving jaw is parted at the block's underside (z 42). It is machined on the block's underside, the tongue's
  sides and underside, and the plate's seat. The Tr16x4 nut is bored and tapped square to the screw, not to the
  tongue's drafted end.
- The screw is turned from 30mm bar. Its thread is single-point cut, which the milling lints can't read, so they are
  allowed on it. The castings' as-cast shapes (each machined face 3mm proud, the drilled holes solid) are in the fab
  pack's `castings/`.

What aicad checks: the slide (`mech.turns`, 1 to 100mm), the jaw clear of the body, each screw's fit and engagement,
the plates' screws reached with the short arm of a hex key, and the build order with the jaw open 100mm, where the
screw unscrews from the jaw's nut. What it does not check: the jaw's clamping force and its lift under load, the
thread's class (7e/7H), and the pattern's shrinkage (castings.md says so).
"""
import math

from aicad import (M6, M6_FLAT, M10, Assembly, Box, Cylinder, Datum, Extrude, Fillet, Holes, Length, Part, Sketch,
                   Thread, build_order, deg, hex_key, hole, mm, no_interference, reach, screw_fits, thread)
from aicad.kits import mech

TR16 = thread.trapezoidal("Tr16x4")
DRAFT = 1.5 * deg  # the pattern's draft on every cast wall
W = 110  # the jaws' width (y), mm
JAW_TOP = 85  # the jaws' top
WAYS = 42  # the ways' top: the moving jaw slides on it
LIP = 14  # the lips' underside, the body's parting line: the keeper plates slide under it
SLOT = 24  # half the slot's width between the lips
FOOT = 40  # half the opening between the rails' feet, under the lips
SCREW_Z = 28  # the screw's axis
PLATE_Z = 66  # the jaw plates' middle: they run from 47 to 85
OPEN = 100  # the widest opening, mm
SEAT = -10  # the fixed jaw's seat face (x): its plate's back
SEAT_J = 10  # the moving jaw's seat face, in its own axes (its plate's gripping face at x 0)
PIN = 27  # the collar's pin: its distance in from the end block's outer face (along the screw)
BAR = 18  # the handle bar's: its distance out from the face
END = 170  # the end block's inner face (x): the screw's thrust face
BACK, FRONT = -45, 195  # the body's ends (x)
LUG = 28  # the base flange's reach past the body's sides


def shrink(h):
    """How far a wall drafted at DRAFT moves in over a height h (mm)."""
    return h * math.tan(math.radians(DRAFT.value))


def rect(x0, x1, y0, y1, z):
    """A rectangle from (x0, y0) to (x1, y1) at height z, mm."""
    return Sketch.rect((x1 - x0) * mm, (y1 - y0) * mm).at((x0 + x1) / 2 * mm, (y0 + y1) / 2 * mm, z * mm)


def outline(points, r, z):
    """A closed outline through (x, y) points at height z (mm), each corner rounded r (r a list: one per corner, 0
    leaves it sharp)."""
    radii = r if isinstance(r, list) else [r] * len(points)
    path = Sketch.path(start=(points[0][0] * mm, points[0][1] * mm))
    for (x, y), k in zip(points[1:], radii[1:]):
        path = path.line_to((x * mm, y * mm))
        if k:
            path = path.fillet(k * mm)
    return path.close(fillet=radii[0] * mm if radii[0] else None).at(0 * mm, 0 * mm, z * mm)


class Body(Part):
    """The fixed jaw, two rails with inner lips, and the end block that carries the screw; bolted down through its
    base flange.

    Cast in a two-part mould parted at the lips' underside (z 14): the flange in the drag, the rails and the
    jaw in the cope, every cast wall drafted 1.5deg away from the parting line. Machined: the base, the ways' top, the
    slot's walls (the jaw's guide), the fixed jaw's seat and the end block's thrust face; drilled: the screw's bore,
    the plate's taps and the bench holes."""

    def build(self):
        s = shrink(LIP)
        e = 3  # the flange's corners, the cast fillets
        foot = [(BACK + s, -W / 2 - LUG + s), (FRONT - s, -W / 2 - LUG + s), (FRONT - s, W / 2 + LUG - s),
                (BACK + s, W / 2 + LUG - s)]
        self.drag = Extrude(outline(foot, 2 * e, 0), LIP * mm, taper=-DRAFT)  # the flange, widening to the parting line
        self.cope = Extrude(rect(BACK, FRONT, -W / 2, W / 2, LIP), (WAYS - LIP) * mm, taper=DRAFT)
        t = shrink(WAYS - LIP)
        self.jaw = Extrude(rect(BACK + t, SEAT + 3, -W / 2 + t, W / 2 - t, WAYS), (JAW_TOP - WAYS) * mm, taper=DRAFT)
        # the open bottom between the feet, under the lips: cast, drafted from the parting line down
        self.under = Extrude(outline([(SEAT + e, -FOOT), (END - e, -FOOT), (END - e, FOOT), (SEAT + e, FOOT)], e, LIP),
                             LIP * mm, cut=True, taper=-DRAFT)
        self.lips = Fillet(e * mm, edges_between=(self.under.side, self.under.start))
        self.parting = Fillet(e * mm, edges_between=(self.cope.side, self.drag.end))
        # machined: the slot between the lips (and the seat and thrust faces at its ends), the seat above the ways
        self.slot = Extrude(rect(SEAT, END, -SLOT, SLOT, WAYS), WAYS * mm, cut=True)
        self.seat = Extrude(rect(SEAT, SEAT + 10, -W / 2, W / 2, JAW_TOP), (JAW_TOP - WAYS) * mm, cut=True)
        self.face = Extrude(rect(FRONT - 1, FRONT, -W / 2 - LUG, W / 2 + LUG, WAYS), WAYS * mm, cut=True)
        self.machined(self.drag.start, self.cope.end, self.slot, self.seat, self.face)
        self.bore_at = Datum.frame(at=((FRONT - 1) * mm, 0 * mm, SCREW_Z * mm), normal="+x")
        self.bore = Holes(hole.bore(16 * mm, fit="slide"), depth=(FRONT - 1 - END) * mm).through(self.bore_at)
        self.plate_taps = Holes(hole.tapped(M6, thread_length=12 * mm), depth=16 * mm,
                                at=[(x * mm, (PLATE_Z - (JAW_TOP + WAYS) / 2) * mm) for x in (-35, 35)]
                                ).through(self.seat.side["-u"])
        self.bench = Holes(hole.clearance(M10), depth=LIP * mm,
                           at=[(x * mm, y * mm) for x in (-(BACK + 17), -(FRONT - 17)) for y in (-W / 2 - 14, W / 2 + 14)]
                           ).through(self.drag.start)


class MovingJaw(Part):
    """The moving jaw, in its own axes with its plate's gripping face at x 0: a block on the ways and a tongue down the
    slot, tapped Tr16x4 for the screw (it is the screw's nut).

    Cast parted at the block's underside (z 42): the block in the cope, the tongue in the drag, drafted 1.5deg.
    Machined: the block's underside (on the ways), the plate's seat, the tongue's sides (between the lips) and its
    underside (the keeper plate's seat); drilled and tapped: the nut and the screw holes."""

    def build(self):
        self.block = Extrude(rect(SEAT_J - 3, 60, -W / 2, W / 2, WAYS), (JAW_TOP - WAYS) * mm, taper=DRAFT)
        self.tongue = Extrude(rect(15 + shrink(WAYS - 13), 55 - shrink(WAYS - 13), -SLOT - 2, SLOT + 2, 13),
                              (WAYS - 13) * mm, taper=-DRAFT)
        self.seat = Extrude(rect(0, SEAT_J, -W / 2, W / 2, JAW_TOP), (JAW_TOP - WAYS) * mm, cut=True)
        self.side_l = Extrude(rect(10, 60, -SLOT - 5, -SLOT + 1, WAYS), (WAYS - 13) * mm, cut=True)
        self.side_r = Extrude(rect(10, 60, SLOT - 1, SLOT + 5, WAYS), (WAYS - 13) * mm, cut=True)
        self.machined(self.block.start, self.seat, self.side_l, self.side_r, self.tongue.start)
        # drilled square to the screw, not to the tongue's drafted end
        self.nut_at = Datum.frame(at=(60 * mm, 0 * mm, SCREW_Z * mm), normal="+x")
        self.nut = Holes(hole.tapped(TR16), depth=50 * mm).through(self.nut_at)
        self.plate_taps = Holes(hole.tapped(M6, thread_length=12 * mm), depth=16 * mm,
                                at=[(x * mm, (PLATE_Z - (JAW_TOP + WAYS) / 2) * mm) for x in (-35, 35)]
                                ).through(self.seat.side["+u"])
        self.keeper_taps = Holes(hole.tapped(M6, thread_length=10 * mm), depth=13 * mm,
                                 at=[(0 * mm, y * mm) for y in (-15, 15)]).through(self.tongue.start)


class JawPlate(Part):
    """A hardened steel jaw plate, 110 x 38 x 10mm, ground flat, held by two M6 countersunk screws from its gripping
    face (its -x face, in its own axes)."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.plate = Box(10 * mm, W * mm, 38 * mm).at(5 * mm, 0 * mm, 0 * mm)
        self.screws = Holes(hole.clearance(M6_FLAT, seat="countersink"), at=[(x * mm, 0 * mm) for x in (-35, 35)]
                            ).through(self.plate.left)


class Keeper(Part):
    """The steel keeper plate under the moving jaw's tongue: it slides under the lips and holds the jaw down."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.plate = Box(40 * mm, 2 * (FOOT - 4) * mm, 8 * mm)
        self.screws = Holes(hole.clearance(M6, seat="counterbore"), at=[(0 * mm, y * mm) for y in (-15, 15)]
                            ).through(self.plate.bottom)


class Screw(Part):
    """The Tr16x4 screw, turned from 30mm steel bar, along its own +z from the end block's outer face (z 0): its head
    outside (z -30 to 0, bearing on the face, cross-drilled for the handle), the journal through the end block and on to
    the thrust collar (z 0 to 32), the thread on to z 186."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.head = Cylinder(15 * mm, 30 * mm).at(0 * mm, 0 * mm, -30 * mm)
        self.journal = Cylinder(8 * mm, 32 * mm)
        self.thread = Thread(TR16, 154 * mm).on(self.journal.top)
        self.bar_at = Datum.frame(at=(15 * mm, 0 * mm, -BAR * mm), normal="+x")
        self.bar_hole = Holes(12.5 * mm, depth=30 * mm).through(self.bar_at)
        self.pin_at = Datum.frame(at=(0 * mm, 8 * mm, PIN * mm), normal="+y")
        self.pin_hole = Holes(4 * mm, depth=16 * mm).through(self.pin_at)
        self.allow("cnc-undercut", on=self.thread, reason="single-point cut on a lathe, not milled")
        self.allow("cnc-inside-corner", on=self.thread, reason="single-point cut on a lathe, not milled")
        self.allow("cnc-undercut", on=self.journal.top, reason="the thread's run-out shoulder, turned on a lathe")
        self.allow("unlisted-hole", reason="the shop table reads the turned head's Ø30 outside as a hole")


class Collar(Part):
    """The thrust collar on the screw's journal inside the end block, pinned: it holds the screw in when the jaw opens."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(14 * mm, 6 * mm)
        self.bore = Holes(hole.bore(16 * mm, fit="slide")).through(self.body.bottom)
        self.pin_at = Datum.frame(at=(0 * mm, 14 * mm, 3 * mm), normal="+y")
        self.pin_hole = Holes(4 * mm, depth=28 * mm).through(self.pin_at)
        self.allow("hole-edge", on=self.bore, reason="the pin's cross hole meets the bore by design")
        self.allow("unlisted-hole", reason="the pin hole's far side, past the bore, is pin_hole's own")


class Pin(Part):
    """An ISO 8752 spring pin, 4 x 28mm, bought."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Cylinder(2 * mm, 28 * mm).at(0 * mm, 0 * mm, -14 * mm)


class Bar(Part):
    """The handle: a 12mm steel bar, 180mm long, along its own z."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.bar = Cylinder(6 * mm, 180 * mm).at(0 * mm, 0 * mm, -90 * mm)


class Knob(Part):
    """A steel ball-end knob pressed on each end of the handle."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(10 * mm, 14 * mm)
        self.bore = Holes(hole.bore(12 * mm, fit="press"), depth=8 * mm).through(self.body.bottom)


class Vise(Assembly):
    """The vise, its moving jaw `opening` from the fixed jaw (0 to 100mm)."""

    opening: Length = 40 * mm

    def build(self):
        self.body = Body()
        self.jaw = MovingJaw().at(self.opening, 0 * mm, 0 * mm)
        self.fixed_plate = JawPlate().at(0 * mm, 0 * mm, (PLATE_Z - 19) * mm, turn=180 * deg)
        self.moving_plate = JawPlate().at(self.opening, 0 * mm, (PLATE_Z - 19) * mm)
        self.keeper = Keeper().at(self.opening + 35 * mm, 0 * mm, 5 * mm)
        self.screw = Screw().at((FRONT - 1) * mm, 0 * mm, SCREW_Z * mm, axis="-x")
        self.collar = Collar().at((END - 6) * mm, 0 * mm, SCREW_Z * mm, axis="+x")
        self.pin = Pin().at((FRONT - 1 - PIN) * mm, 0 * mm, SCREW_Z * mm)
        self.bar = Bar().at((FRONT - 1 + BAR) * mm, 0 * mm, SCREW_Z * mm, axis="+y")
        self.knob_a = Knob().at((FRONT - 1 + BAR) * mm, 82 * mm, SCREW_Z * mm, axis="+y")
        self.knob_b = Knob().at((FRONT - 1 + BAR) * mm, -82 * mm, SCREW_Z * mm, axis="-y")
        self.allow("parts-overlap", on=self.screw, reason="its thread in the jaw's Tr16x4 nut, tapped cosmetic: a "
                   "machined thread is toleranced by class (7e/7H), so threads_mate cannot read it")

    def checks(self):
        slide = self.slide()
        yield mech.turns(self, slide)
        yield no_interference(self.body, self.jaw)
        yield screw_fits(M6_FLAT, 20 * mm, through=self.fixed_plate.screws, into=self.body.plate_taps)
        yield screw_fits(M6_FLAT, 20 * mm, through=self.moving_plate.screws, into=self.jaw.plate_taps)
        yield screw_fits(M6, 10 * mm, through=self.keeper.screws, into=self.jaw.keeper_taps)
        # the plates' screws face each other across the open jaw: driven with the key's short arm (DIN 911 l2)
        yield reach([self.fixed_plate.screws, self.moving_plate.screws], hex_key(room=25 * mm), at=slide.to(OPEN * mm))
        yield build_order(self, at=slide.to(OPEN * mm))

    def slide(self):
        return mech.Slide(self.jaw, along="+x", range=(1 * mm, OPEN * mm), at=self.opening,
                          carried=[self.moving_plate, self.keeper], rides=[self.screw, self.body])


__main_part__ = Vise
