"""A printed pegboard holder for six screwdrivers, handles up, shafts down through it.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hold six screwdrivers on a workshop pegboard, each handle resting
  on the holder with its shaft passing down through a hole in it (given);
- what it carries: six screwdrivers, about 0.15kg each, so about 1kg pressing
  down on the shelf's top (assumed: hand screwdrivers with 30mm handles);
- pegboard: 1/4in (6.35mm) holes on a 1in (25.4mm) grid (given); the board
  1/4in (6.35mm) thick tempered hardboard (assumed; the usual board for
  1/4in holes), standing off its wall far enough for a hook to hang behind it
  (assumed);
- the screwdrivers: the biggest shaft 8mm, the handles about 30mm across
  (given); a handle wider than its hole rests on the shelf (given by "handles
  up, shafts down through it");
- it must not come off the board when a screwdriver is pulled out (given);
- plain or fancy: plain, one printed part, no tools to fit it (assumed);
- process and material: FDM, PETG on a 0.4mm printer (given: the brief's
  fdm, PETG).

Bill of materials: none bought in. The pegboard and the six screwdrivers are
modelled in the assembly only to check the holder against them (`Mounted`).

Options considered (modelled, and compared with `aicad compare`):
1. the screwdrivers in two rows of three on a 106 x 71mm shelf, hung on two
   hooks and held by two lower pegs (chosen): 270g, 89 x 106 x 98mm;
2. one row of six on a long shelf (options/single_row.py:SingleRow): 211mm
   wide and 36mm deep, so the lever on the hooks is shorter, but it is 428g
   (58% more plastic), twice as wide, and needs its hooks 7in apart to hang
   level; the compact two rows win on mass and on the 3in hook span;
3. hooks only, no lower pegs (options/hooks_only.py:HooksOnly): 269g, the same
   holder without the two pegs, so it can be lifted straight off its hooks by a
   screwdriver pulled out; its 9 checks lose the pegs' lift and swing numbers.
   The user's rule (it must not come off the board when a screwdriver is
   pulled out) decides it: the pegs stop that lift.
Chosen: 1 with the pegs. The sheet is `aicad compare parts/pegboard_holder.py:Holder
--option "single_row options/single_row.py:SingleRow" --option "hooks_only
options/hooks_only.py:HooksOnly"`, written to out/compare/compare.md.

How it hangs and stays on (the user's rule, in aicad's terms):
- two L hooks, 3in apart (three holes: the pegboard's grid) in one row of
  holes: a stem through the board's hole, then a downturn behind the board, so
  the holder cannot be pulled straight out;
- two straight pegs, a hole in each of the hooks' columns two rows (2in) below,
  3.5mm long, as thick as the hooks' stems: they fill the hole's height but
  for about 1.2mm (1.25mm by the numbers, the 1.35mm left by a 5mm peg in a
  6.35mm hole less the 0.1mm a peg sits above its hole's bottom edge; 1.19mm
  measured, distance(peg_0.side[1], board.holes.side)). Pulling a screwdriver straight up
  lifts the holder at most that before the pegs meet their holes' top edges,
  and the hooks' downturns need 10mm of lift to clear the board's hole, so a
  straight pull cannot unhook it;
- the holder comes off deliberately by swinging its bottom out, hinged on the
  plate's top edge, where it lies against the board: the pegs, 63mm below that
  edge, leave their holes after 3.5mm, about 3.2deg, while the downturns, 25mm
  below it, move 1.4mm toward the board's back, under their 2mm of room.
  checks() computes both numbers (the lift against the downturn, the swing
  against the room). What aicad cannot model: how hard a pull on a jammed
  screwdriver must be to do that swing (the holder's and the other screwdrivers'
  weight resists it, nothing else does); there is no strength or motion check,
  and nobody has printed it. A thicker board than 1/4in leaves the downturns
  short of the board's back, so the holder would not hang: measure the board.

Pieces: Holder, one printed part (fdm, PETG); `rest`, the shelf's flat top, is a
port with its load (`load="down"`: the screwdrivers' handles press down on it),
and `wall`, the plate's back, the port the board holds it by (`load="up"`: the
hooks and pegs, in the board's holes, hold it up along the board's face).
Pegboard (process none, hardboard) and Screwdriver (process none, abs, a
stand-in) are the context the assembly checks the holder against.

Printing (designing-for-fdm): printed lying on its side, the plate's side face
(y = -53mm, the whole profile of plate, shelf and brace) on the bed, so every
layer holds the profile and the screwdrivers' weight bends the shelf and the
plate's root along the layers; [fdm] print_direction = [0, 1, 0] in
project.toml says so. The shaft holes are teardrops (45deg sides) pointing
up the print (+y), the hooks and pegs have sections with 45deg points, not
round ones (a round peg's underside sags): nothing overhangs, no allow().
The bed face has a 0.5mm chamfer against the first layer's flare. The shelf
is 12mm thick so a shaft is guided 12mm deep and stands upright; the plate and
the brace are solid, their walls 5mm or more.

Departures from a skill's convention, and why:
- mounting-and-bracing's arm-length (2/3 to 3/4 of a shelf's depth) is for a
  shelf resting on a bracket; the arm here is the shelf itself, as deep as two
  rows of 30mm handles;
- its wall-fixing (two screws into studs or anchors, the top within 15mm of
  the arm's top) is for a screwed bracket; this hangs on a pegboard's hooks,
  and its hooks are at the top of the plate, as high as the plate goes, the
  arm being at the bottom;
- designing-for-fdm's hollow does not apply: the shelf is a solid plate with
  through holes;
- designing-for-fdm's corners: the shelf's root has its 3mm fillet, but the
  hooks' inside elbow (stem to downturn) is left sharp: the hook's section is
  mostly 45deg points, 1mm of flat on each side, so a `Fillet` there only
  reaches the flats (1.3mm2 of face, and it eats 0.3mm of the 2mm room behind
  the board); the downturn is 5mm thick, PETG, loaded along the layers.
"""
import math

from aicad import (Assembly, Chamfer, Datum, Extrude, Length, Part, Sketch, check, fit, gap, inch, min_wall, mm,
                   no_interference)

HANDLE = 30 * mm  # across (given)
SHAFT = 8 * mm  # the biggest shaft (given)
HOLE = 0.25 * inch  # the pegboard's hole (given)
PITCH = 1 * inch  # the pegboard's grid (given)


def teardrop(d):
    """A round hole d across with a 45deg pointed top along +v: it prints in an upright wall without support."""
    r = d / 2
    c = r * math.sqrt(0.5)  # where the 45deg sides touch the circle
    return (Sketch.path(start=(-c, c)).arc_to((c, c), through=(0 * mm, -r))
            .line_to((0 * mm, r * math.sqrt(2))).close())


def pointed(w, along):
    """A section w across (its sides vertical in the print) whose two ends along the print direction are
    45deg points, 1mm of flat on each side between: a round peg's top and underside sag when printed on its
    side, this prints clean. along="u" has the points on +-u, along="v" on +-v."""
    a, s = w / 2, 0.5 * mm  # half the width; half the flat run of each side
    tip = a + s
    pts = [(tip, 0 * mm), (s, a), (-s, a), (-tip, 0 * mm), (-s, -a), (s, -a)]
    if along == "v":
        pts = [(v, u) for u, v in reversed(pts)]  # swapping u and v mirrors it: reverse to stay counterclockwise
    return Sketch.polygon(points=pts)


class Holder(Part):
    rows = 2  # screwdrivers front to back
    cols = 3  # screwdrivers across
    pegs = True  # the two lower pegs that stop a straight lift

    plate: Length = 5 * mm  # the plate's thickness, along x
    top: Length = 12 * mm  # the plate's top above the hooks' hole row
    seat_z: Length = -36 * mm  # the shelf's top, below the hooks' row
    thick: Length = 12 * mm  # the shelf: a shaft guided this deep
    drop: Length = 38 * mm  # the brace: down the plate and along the shelf's underside
    corner: Length = 3 * mm  # the inside corner of plate and shelf (typical: 2mm or more)
    pitch: Length = 35 * mm  # between screwdrivers: a 30mm handle and 5mm
    margin: Length = 18 * mm  # the shelf's edge to the nearest hole's centre
    shaft: Length = SHAFT  # the biggest shaft (given)
    handle: Length = HANDLE  # the handles' width (given)
    hole_d: Length = HOLE  # the pegboard's holes (given)
    board_t: Length = 0.25 * inch  # the pegboard's thickness (assumed)
    hook_span: Length = 3 * inch  # between the two hooks, a whole number of the board's holes
    stem: Length = 5 * mm  # a hook's and a peg's width across: 1.35mm under the hole
    gap: Length = 2 * mm  # a downturn's room behind the board's back
    hook_drop: Length = 10 * mm  # a downturn's length below its stem
    peg_len: Length = 3.5 * mm  # a lower peg's length into its hole
    peg_row: Length = 2 * inch  # the pegs' row below the hooks' (a whole number of holes)
    seat_clear: Length = 0.1 * mm  # a stem's and a peg's flat above its hole's bottom edge: they do not touch

    @property
    def width(self):
        return (self.cols - 1) * self.pitch + 2 * self.margin

    @property
    def depth(self):
        return (self.rows - 1) * self.pitch + 2 * self.margin

    def build(self):
        P = self.plate
        zu = self.seat_z - self.thick  # the shelf's underside
        zbot = zu - self.drop  # the plate's foot
        X = P + self.depth  # the shelf's tip
        # drawn on a plane square to y (n -y, u +x, v +z: `aicad help frames`) through the middle of the width,
        # moved half the width to +y, so the extrude along -y is centred; its end, at y = -width/2, is the bed
        self.side_plane = Datum.frame(at=(0 * mm, self.width / 2, 0 * mm), normal="-y")
        self.body = Extrude(
            Sketch.path(start=(0 * mm, zbot))
            .line_to((P, zbot), key="foot")
            .line_to((P + self.drop, zu), key="brace")  # the gusset, 45deg, under the shelf
            .line_to((X, zu), key="underside")
            .line_to((X, self.seat_z), key="tip")
            .line_to((P, self.seat_z), key="seat").fillet(self.corner)
            .line_to((P, self.top), key="front")
            .line_to((0 * mm, self.top), key="head")
            .close(key="back")
            .on(self.side_plane),
            self.width)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.end)  # the face on the bed: against elephant's foot

        # the shaft holes: teardrops, drawn on a datum just above the seat (n +z, so u +x, v +y, and a cut runs
        # against n, down through the shelf), measured from the part's axis, not from the seat's centroid
        self.hole_plane = Datum.frame(at=(0 * mm, 0 * mm, self.seat_z + 1 * mm), normal="+z")
        d = self.hole_d_shaft()
        for r in range(self.rows):
            for c in range(self.cols):
                k = r * self.cols + c
                u = P + self.margin + r * self.pitch
                v = (c - (self.cols - 1) / 2) * self.pitch
                hole = self.add(f"hole_{k}", Extrude(teardrop(d).on(self.hole_plane, offset=(u, v)),
                                                     1 * mm + self.thick + self.drop + 1 * mm, cut=True))
                self.port(f"shaft_{k}", hole.side)  # the wall each shaft stands in: the assembly measures it

        # the hooks and pegs: x is out of the board, so they run along -x, into it. Each section is a
        # `stem`-wide hexagon with 45deg points up and down the print (+-y): see pointed().
        r = self.stem / 2
        reach = self.board_t + self.gap + r  # a downturn's axis, behind the board's back
        z_hook = self.z_hook()
        for i, y in enumerate((-self.hook_span / 2, self.hook_span / 2)):
            # the stem's plane at x=1mm, inside the plate so the two fuse; n -x: (u, v) = (-y, +z)
            setattr(self, f"stem_plane_{i}", Datum.frame(at=(1 * mm, y, z_hook), normal="-x"))
            self.add(f"stem_{i}", Extrude(pointed(self.stem, "u").on(getattr(self, f"stem_plane_{i}")),
                                          1 * mm + reach))
            # the downturn's plane at the stem's top; n -z: (u, v) = (-x, +y), the points already along v
            setattr(self, f"down_plane_{i}", Datum.frame(at=(-reach, y, z_hook + r), normal="-z"))
            down = self.add(f"down_{i}", Extrude(pointed(self.stem, "v").on(getattr(self, f"down_plane_{i}")),
                                                 self.hook_drop + 2 * r))
            self.port(f"outer_{i}", down.side[3])  # its flat facing away from the board (-x): nothing stands on it
            if self.pegs:
                setattr(self, f"peg_plane_{i}", Datum.frame(at=(1 * mm, y, z_hook - self.peg_row), normal="-x"))
                self.add(f"peg_{i}", Extrude(pointed(self.stem, "u").on(getattr(self, f"peg_plane_{i}")),
                                             1 * mm + self.peg_len))
        self.port("rest", self.body.side["seat"], load="down")  # the handles press down on the shelf's flat top
        self.port("wall", self.body.side["back"], load="up")  # the board holds it up, through the hooks and pegs

    def hole_d_shaft(self):
        """The shaft holes' diameter: the biggest shaft and the printer's clearance."""
        return fit(self.shaft, "clearance")

    def z_hook(self):
        """A stem's axis: it rests, a seat_clear above the bottom of its hole."""
        return -self.hole_d / 2 + self.stem / 2 + self.seat_clear

    def lift(self):
        """How far the holder lifts before a peg meets its hole's top edge."""
        return self.hole_d - self.stem - self.seat_clear

    def swing(self):
        """The swing (radians) that frees the pegs: the holder hinges on the plate's top edge, where it lies
        against the board, and a peg `lever` below that moves out by lever x swing."""
        lever = self.top - (self.z_hook() - self.peg_row)
        return math.atan(self.peg_len / lever)

    def foot_lever(self):
        """A downturn's foot below the plate's top edge: the swing moves it toward the board's back this far
        per radian."""
        return self.top - (self.z_hook() - self.stem / 2 - self.hook_drop)

    def stem_tilt(self):
        """How far a stem can tilt in its hole (radians): the room across the board's thickness."""
        return math.atan((self.hole_d - self.stem) / self.board_t)

    def checks(self):
        yield min_wall()
        d = self.hole_d_shaft()
        yield check("neighbouring screwdrivers' handles (30mm across, given) clear each other by 3mm or more (assumed)",
                    self.pitch - self.handle >= 3 * mm)
        yield check("each shaft hole takes the 8mm shaft (given) with the printer's clearance, 0.3mm or more",
                    d - self.shaft >= 0.3 * mm)
        yield check("a handle rests on 5mm or more of shelf all round its shaft hole (the teardrop's point reaches "
                    "1.41 x its radius)", self.handle / 2 - d / 2 * math.sqrt(2) >= 5 * mm)
        yield check("the shelf guides a shaft 10mm deep or more, so it stands upright (assumed)",
                    self.thick >= 10 * mm)
        yield check("the brace meets the shelf's underside half the arm's length or more from the plate "
                    "(mounting-and-bracing, typical)", self.drop >= self.depth / 2)
        # the hooks and pegs, against the board's 1/4in holes
        tip = self.stem / 2 + 0.5 * mm  # the section's farthest point from its axis: the point on +-y
        yield check("a hook's section (farthest point 3.0mm off its axis) goes through a 1/4in hole",
                    tip <= self.hole_d / 2 - 0.1 * mm)
        yield check("the hooks are a whole number of the board's 1in holes apart",
                    abs(self.hook_span / PITCH - round(self.hook_span / PITCH)) < 1e-9 and self.hook_span >= PITCH)
        yield check("a downturn is 6mm or more long: it catches behind the board (typical wire hook is 6 to 12mm)",
                    self.hook_drop >= 6 * mm)
        if self.pegs:
            yield check("the pegs stop a lift (%.2fmm) well short of what unhooks a downturn (its %gmm)"
                        % (self.lift() / mm, self.hook_drop / mm), self.lift() <= self.hook_drop / 3)
            yield check("the pegs are a whole number of the board's holes below the hooks",
                        abs(self.peg_row / PITCH - round(self.peg_row / PITCH)) < 1e-9)
            swing, travel = self.swing(), self.swing() * self.foot_lever()
            yield check("the holder swings off its hooks, hinged on the plate's top edge: the %.1fdeg that frees "
                        "the pegs moves a downturn's foot %.1fmm, under its %gmm of room behind the board"
                        % (math.degrees(swing), travel / mm, self.gap / mm), travel < self.gap)
            yield check("that swing (%.1fdeg) stays inside the tilt a hook's stem has in its hole (%.0fdeg: 1.35mm "
                        "over the board's 6.35mm)" % (math.degrees(swing), math.degrees(self.stem_tilt())),
                        swing < self.stem_tilt())


class Pegboard(Part):
    """A patch of the board the holder hangs on: 8 x 6in of tempered hardboard with 1/4in holes on a 1in
    grid, its front face at x = 0 (the holder's `wall`), standing at the holder's hooks."""

    process = "none"  # bought in
    material = "hardboard"
    thick: Length = 0.25 * inch  # assumed
    hole_d: Length = HOLE

    def build(self):
        # the board's front face is on the plane x = 0, n -x (u, v) = (-y, +z), 6in tall, centred on z = -1.5in
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, -1.5 * inch), normal="-x")
        self.panel = Extrude(Sketch.rect(8 * inch, 6 * inch).on(self.plane), self.thick)
        # holes at the grid's crossings: columns half a pitch off the middle (the holder's hooks 3 pitches apart
        # sit symmetrically), rows from z = +1in down to z = -4in, so offsets from the board's centre (z = -1.5in)
        cols = [(c - 3.5) * PITCH for c in range(8)]
        rows = [(2.5 - r) * PITCH for r in range(6)]  # v = z + 1.5in
        self.holes = Extrude(Sketch.circle(self.hole_d / 2).on(self.panel.start).at_each([(u, v) for u in cols for v in rows]),
                             self.thick, cut=True)
        self.port("front", self.panel.start)
        self.port("back", self.panel.end)


class Screwdriver(Part):
    """One screwdriver, as a stand-in: a 30mm handle and an 8mm shaft (the biggest, given), the handle's
    underside at z = 0, the shaft below it."""

    process = "none"  # bought in
    material = "abs"  # a stand-in for the handle's plastic and the shaft's steel
    handle: Length = HANDLE
    shaft: Length = SHAFT

    def build(self):
        self.grip = Extrude(Sketch.circle(self.handle / 2), 90 * mm)
        self.blade = Extrude(Sketch.circle(self.shaft / 2).on(self.grip.start), 110 * mm)
        self.port("blade_side", self.blade.side)


class Mounted(Assembly):
    """The holder on the board, with six screwdrivers in it, to check that it hangs and fits."""

    def build(self):
        self.board = Pegboard()
        self.holder = Holder()
        h = self.holder
        k = 0
        for r in range(h.rows):
            for c in range(h.cols):
                x = h.plate + h.margin + r * h.pitch
                y = (c - (h.cols - 1) / 2) * h.pitch
                setattr(self, f"driver_{k}", Screwdriver().at(x, y, h.seat_z))
                k += 1

    def checks(self):
        yield no_interference(self.board, self.holder)
        for k in range(self.holder.rows * self.holder.cols):
            yield no_interference(getattr(self, f"driver_{k}"), self.holder)
            yield gap(getattr(self, f"driver_{k}").blade_side, getattr(self.holder, f"shaft_{k}"),
                      at_least=0.1 * mm, at_most=0.5 * mm)
        yield gap(self.holder.wall, self.board.front, at_most=0.01 * mm)  # the plate's back lies on the board
        room = self.holder.gap + self.holder.stem  # the room behind the board's back, and the downturn's width
        for i in range(2):  # a downturn's outer flat: the room behind the board (2mm) and the downturn's 5mm
            yield gap(getattr(self.holder, f"outer_{i}"), self.board.back, at_least=room - 0.1 * mm,
                      at_most=room + 0.1 * mm)


__main_part__ = Mounted
