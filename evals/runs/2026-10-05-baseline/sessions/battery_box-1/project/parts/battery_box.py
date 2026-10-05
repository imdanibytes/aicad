"""A printed box for four AA cells in series (about 6V), with a snap-on lid.

Intake (each line marked given, from the user, or assumed, by the designer):
- purpose: hold four AA cells wired in series, 4 x 1.5V = 6V nominal, for a
  little project; two wires leave the box (given);
- what it holds: four AA cells, 14.5 x 50.5mm each (the IEC maximum), about 23g
  each, so about 0.1kg in all, resting on the floor (assumed: alkaline AA);
- how it closes: the lid snaps on and off by hand, no tools, so the cells can
  be changed (given);
- the wires: one hole in an end wall for the two leads (given); 22 AWG
  silicone wire, about 2mm over its insulation (assumed);
- where it lives: tucked inside something else, so nothing may rattle (given);
  it is not seen, not handled, not fixed down in use (assumed: no mounting tabs);
- plain or fancy: plain, no label, no polarity marks (assumed);
- how it is made: FDM printed in PETG (given: the task says fdm, PETG), a
  0.4mm nozzle and 0.3mm allowance on printed holes (assumed).

Bill of materials (bought in, named and not checked):
- 4 x AA alkaline cells, 14.5 x 50.5mm, positive nub 5.5mm across and 1mm high;
- 4 x flat nickel-plated contact tabs, 0.4mm thick, 6mm wide, one in each contact
  pocket where a positive nub lands (the pockets are 1.2mm deep);
- 4 x spring contacts on 0.4mm tabs, about 9mm free and 4mm solid, one in each
  contact pocket where a negative end lands: each presses its cell onto the
  flat tab at the other end, so the cell cannot slide or rattle along;
- 3 x short nickel strips, the series links, laid across the 6.5mm open space
  at the cells' ends (the ribs stop short of it): at the -x end negative of
  cell 1 to positive of cell 2 and negative of cell 3 to positive of cell 4,
  at the +x end negative of cell 2 to positive of cell 3;
- 1 red and 1 black 22 AWG silicone wire, soldered to the two free tabs (cell
  1's positive and cell 4's negative, both at the +x end) and leaving through the
  one hole in the +x end wall.

Options considered:
1. four cells side by side in channels, a snap lid (chosen): one flat floor,
   three 1.2mm ribs between the cells, springs at alternate ends; the two free
   terminals come out at the same end, next to the wire hole;
2. a 2 x 2 pack, not modelled: shorter and wider, but the springs then sit in
   the middle of the box and the series links cross between the rows: more
   metal to hold, more to go wrong, and the same snap lid;
3. the same box with a friction lid (a plate and a lip, no beams, no grooves),
   modelled in options/friction_box.py. `aicad compare parts/battery_box.py
   --option "friction options/friction_box.py"`: both 61.5 x 67.6 x 20mm, 6 parts,
   no lints; snap 128.26g with 39/39 checks, friction 128.81g with 38/38 (the
   only check it lacks is the lid's lift stop); the differences are the case's
   4 grooves and the lid's 4 beams and hooks (8 more Extrudes in the lid, 4
   more in the case). The friction lid is a lighter print, but nothing holds
   it down: it stays on by friction only, which printed tolerances turn from
   loose to jammed, and a lid that can lift is a rattle. So it is not a snap;
4. the lid screwed to heat-set inserts: not what the user asked for (no tools),
   so not modelled.
Chosen: 1, because the user asked for a lid that snaps on and off without
tools, and only the beams give a lid that is held with a stop and not rattled.

Pieces (one Part each, as a maker's parts list has them):
- Case (fdm, PETG): the open box; ribs between the cells; a pointed contact
  pocket in each end wall for every channel; the wire hole in the +x end wall,
  at floor level under the contacts; four snap grooves in the long walls
  just under the rim; a finger notch in the +y wall's rim. The lid rests on
  its rim (the port `rim`); it needs no load.
- Lid (fdm, PETG): a plate over the rim; a lip along the long walls only (the
  cells' ends stand up to the end walls, an end lip would meet them);
  four pads on its underside that stop 0.1mm over the tallest cell; four snap
  beams, two on each long wall, each with a hook.
- Cell x 4 (none, alkaline_cell): bought in, one per channel; the assembly
  turns cells 2 and 4 round, so the polarity alternates: in series.

How the lid snaps: each beam is a strip of the plate and the lip wall on it,
16mm long along x, freed from the plate by a U-shaped slit 1.2mm wide, 2.0mm
thick at its root and tapering to 1.4mm at the tip, with a 1.0mm fillet in each
root corner (half the root's thickness) and a hook 0.6mm proud at the tip. The
hook has a 45deg flank on each side and sits in a groove cut to its own outline
in the case's long wall. The beam bends in y, in the plate's plane (the bed's
plane), with its strain along x, in the layers. The groove's flank nearest the
rim is offset 0.1mm from the hook's (lift_play), so the lid can lift at most
0.1mm before the hooks catch; the other flank is 0.3mm clear, so the beam
returns freely. The lid's lip is 0.2mm inside the wall in y and the hook
and groove ends hold it in x: no rattle there either.

No rattle, everywhere: across, each cell has 0.15mm each side in its channel
(0.3mm play); along, a spring contact presses each cell onto its flat tab (the
6.6mm room at a cell's negative end holds a spring of 9mm free, 4mm solid,
compressed 2.4mm); up, the lid's pads stop 0.1mm over the tallest cell (a 14.0mm
cell has 0.6mm: the spring's friction and its own weight hold it).

The design for FDM, rule by rule (designing-for-fdm):
- orientation: the case prints floor down and the lid plate down (+z the
  print direction, the default): a box and a plate print on their largest
  flat face. Everything stands up from them; the lid's lip, pads and hooks are
  its upward features in the print;
- layers: nothing is loaded across its layers; the one flexing part, the snap
  beam, lies in the bed's plane, bending in y with its strain along x;
- no face faces down more than 45deg from vertical: each hook's flanks are
  exactly 45deg, each groove's flanks too, the contact pockets and the wire hole
  have pointed or round tops, and the finger notch is cut down from the rim, so
  its floor faces up. The wire hole is 4.3mm across (under the 5mm round-top
  limit) and each pocket is 6mm wide with a 45deg point (a 6mm flat roof would be
  a bridge);
- every wall is 1.2mm or more: the ribs 1.2mm, the beam tip 1.4mm, the
  long walls 2.4mm (0.8mm of it is the groove), the end walls 3mm (1.2mm
  of it is the pockets), the floor 2mm;
- the case's cavity is one pocket cut down from the top, over a floor like its
  walls; no Shell (a floor 2mm thick, ribs standing on it);
- 0.5mm chamfers round both bed faces against elephant's foot.

Departures from a skill's convention, and why:
- designing-for-fdm "walls": the ribs between the cells are 1.2mm, the minimum:
  a thicker rib would take width from the 62.8mm the four cells need;
- designing-for-fdm "corners": no inside corner is on a load path, the box
  carries 0.1kg on its floor; the snap beam's root has its 1.0mm fillet;
- designing-for-fdm "flex": the beam's root fillet is half the root's
  thickness, not the 1.0mm "or more" of the corners item, and the beam is
  tapered from 2.0mm to 1.4mm, in PETG;
- the loads item: the box is free-standing and carries only cells resting on
  its floor, so no load is stated. Stating `load="up"` on its underside was
  tried and the build warned `load-across-layers` for it, although the box
  stands on the bed it printed on, so it is not stated;
- housing-electronics and fitting-parts are not listed: there is no board and
  no screw; the wire hole is sized from the wires with fit().
"""
from aicad import (
    Assembly, Box, Chamfer, Datum, Extrude, Length, Part, Sketch, check, deg, fit, gap, joint,
    min_wall, mm, no_interference,
)

# the cell (IEC 60086-2 R6 maximums); the boxes are sized from these
CELL_D = 14.5 * mm
CELL_L = 50.5 * mm  # over the positive nub
NUB_D = 5.5 * mm
NUB_H = 1.0 * mm
N_CELLS = 4
CELL_V = 1.5  # volts, nominal, alkaline
TAB_T = 0.4 * mm  # a contact tab's thickness (bought in)
SPRING_FREE = 9 * mm  # a spring contact's free length and its solid length (bought in, assumed)
SPRING_SOLID = 4 * mm
# the case's cavity and the lid's hooks share these (the groove is cut to the hook's outline)
SLACK = 5 * mm  # the cavity beyond the cells' length: the spring contacts' room
FLOOR = 2 * mm
HEADROOM = 1.5 * mm  # above the cells, under the lid's plate
PLAY = 0.3 * mm  # a cell's room across its channel (0.15mm each side)
RIB = 1.2 * mm  # between cells: three lines of 0.4mm
INNER_L = CELL_L + SLACK
INNER_W = N_CELLS * (CELL_D + PLAY) + (N_CELLS - 1) * RIB
CASE_H = FLOOR + CELL_D + HEADROOM
LIP_GAP = 0.2 * mm  # the lid's lip to the case's wall, each side (0.2 to 0.3mm typical)
HOOK_P = 0.6 * mm  # how far a hook stands proud of the lip: the beam's travel
HOOK_S1 = 1.0 * mm  # the hook's span, measured down from the plate's underside once the lid is on
HOOK_S2 = 3.2 * mm
HOOK_LEN = 8 * mm  # along x
BEAM_TIP = 10.3 * mm  # |x| of a snap beam's free end


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top, which prints without
    support in an upright wall (a flat top would be a bridge)."""
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


class Cell(Part):
    """An AA cell lying along x, its axis through the origin, positive nub at +x. Bought in."""

    process = "none"
    material = "alkaline_cell"  # defined in project.toml

    def build(self):
        body_l = CELL_L - NUB_H
        plane = Datum.frame(at=(-CELL_L / 2, 0 * mm, 0 * mm), normal="+x")  # n +x, u +y, v +z
        self.plane = plane
        self.body = Extrude(Sketch.circle(CELL_D / 2).on(self.plane), body_l)
        self.nub = Extrude(Sketch.circle(NUB_D / 2).on(self.body.end), NUB_H)
        self.port("side", self.body.side)  # the round face, for gap() to the ribs and walls


class Case(Part):
    """The open box: floor on the bed, one pocket cut down from the top."""

    cell_d: Length = CELL_D
    cell_l: Length = CELL_L
    play: Length = PLAY  # a cell's room in its channel, across (0.15mm each side), typical
    rib: Length = RIB  # between cells: three lines of 0.4mm, the project's min_wall
    wall: Length = 2.4 * mm  # the long walls: 0.8mm is cut into them for the snap grooves
    end_wall: Length = 3 * mm  # the end walls: the contact pockets and the wire hole are cut into them
    floor: Length = FLOOR
    slack: Length = SLACK
    headroom: Length = HEADROOM
    pocket_w: Length = 6 * mm  # a contact tab's seat: 6mm wide, 6mm straight (the cell's 5.5mm nub), a 45deg point
    pocket_h: Length = 6 * mm
    pocket_d: Length = 1.2 * mm
    wire_d: Length = 2 * mm  # one wire over its insulation (assumed 22 AWG silicone)
    notch_r: Length = 6 * mm  # the finger notch in the rim
    # the snap grooves, 45deg flanks, 0.8mm deep: where the lid's hooks sit (the lid's own numbers)
    groove_depth: Length = 0.8 * mm
    groove_z1: Length = 14.6 * mm
    groove_z2: Length = 17.2 * mm
    snaps = True  # the grooves for the lid's hooks; a subclass with snaps = False is the friction-lid option
    groove_x0: Length = 9.9 * mm  # |x| of the groove's ends
    groove_x1: Length = 18.7 * mm

    @property
    def channel(self):
        return self.cell_d + self.play

    @property
    def pitch(self):
        return self.channel + self.rib

    @property
    def inner_w(self):
        return N_CELLS * self.channel + (N_CELLS - 1) * self.rib

    @property
    def inner_l(self):
        return self.cell_l + self.slack

    @property
    def depth(self):  # the cavity's depth over the floor
        return self.cell_d + self.headroom

    @property
    def height(self):
        return self.floor + self.depth

    @property
    def axis_z(self):  # a cell's axis above the bed
        return self.floor + self.cell_d / 2

    def channel_y(self, i):
        return (i - (N_CELLS - 1) / 2) * self.pitch

    def build(self):
        L, W = self.inner_l + 2 * self.end_wall, self.inner_w + 2 * self.wall
        self.body = Box(L, W, self.height)
        self.pocket = Extrude(Sketch.rect(self.inner_l, self.inner_w).on(self.body.end), self.depth, cut=True)
        # three ribs between the four channels, shorter than the cells so the ends stay open for the contacts
        rib_h = self.cell_d / 2 + 4 * mm
        rib_l = self.cell_l - 8 * mm
        self.ribs = Box(rib_l, self.rib, rib_h).on(self.pocket.end).at_each(
            [(0 * mm, (i - 1) * self.pitch) for i in range(N_CELLS - 1)])
        # the contact pockets: one per channel in each end wall, 6mm wide, pointed, 1.2mm deep. Each end wall's inner
        # face is a datum frame at known coordinates (a face's frame is at its centroid, which every pocket cut
        # shifts): n out of the wall's inside (-x on the +x wall, whose u is -y), centred on the cells' axes.
        xw = self.inner_l / 2
        self.plus_wall = Datum.frame(at=(xw, 0 * mm, self.axis_z), normal="-x")  # u -y, v +z; cuts towards +x
        self.minus_wall = Datum.frame(at=(-xw, 0 * mm, self.axis_z), normal="+x")  # u +y, v +z; cuts towards -x
        for name, frame in (("plus_x", self.plus_wall), ("minus_x", self.minus_wall)):
            for i in range(N_CELLS):
                self.add(f"pocket_{name}_{i}",
                         Extrude(pointed(self.pocket_w, self.pocket_h).on(frame, offset=(self.channel_y(i), 0 * mm)),
                                 self.pocket_d, cut=True))
        # the wire hole: both wires through one hole in the +x end wall, at floor level under the contacts
        self.wire_hole_d = fit(2 * self.wire_d, "clearance")
        hole_z = self.floor + self.wire_hole_d / 2 + 0.2 * mm
        self.wire_hole = Extrude(Sketch.circle(self.wire_hole_d / 2).on(self.plus_wall, offset=(0 * mm, hole_z - self.axis_z)),
                                 self.end_wall, cut=True)
        # the snap grooves in each long wall, two in each, one under each lid hook
        yw = self.inner_w / 2
        d = self.groove_depth
        for sc in (1, -1) if self.snaps else ():
            for sa in (1, -1):
                # a frame of normal +x has u = +y and cuts towards -x; one of normal -x has u = -y, cuts towards +x
                k = sa
                y0, y1 = sc * (yw - 0.2 * mm) * k, sc * (yw + d) * k
                z1, z2 = self.groove_z1, self.groove_z2
                profile = (Sketch.path(start=(y0, z1 - 0.2 * mm)).line_to((y1, z1 + d)).line_to((y1, z2 - d))
                           .line_to((y0, z2 + 0.2 * mm)).close())
                tag = ("p" if sc == 1 else "m") + ("p" if sa == 1 else "m")
                frame = self.add(f"groove_frame_{tag}", Datum.frame(
                    at=(sa * self.groove_x1, 0 * mm, 0 * mm), normal="+x" if sa == 1 else "-x"))
                self.add(f"groove_{tag}", Extrude(profile.on(frame), self.groove_x1 - self.groove_x0, cut=True))
        # a finger notch in the +y long wall's rim, to lift the lid's edge with a nail
        self.notch = Extrude(Sketch.circle(self.notch_r).on(self.body.end, offset=(0 * mm, W / 2 - 0.8 * mm)),
                             3 * mm, cut=True)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.bottom)  # against elephant's foot
        if self.snaps:
            self.port("groove_up", self.groove_pm.side[2])  # a groove's ceiling (its flank nearest the rim), for gap()
        self.port("rim", self.body.end)  # the lid rests on it
        self.port("rib_fronts", self.ribs.front)  # the ribs' -y faces and +y faces, for the cells' side gaps
        self.port("rib_backs", self.ribs.back)
        self.port("wall_front", self.pocket.side["-v"])  # the inside of the -y wall (n +y)
        self.port("wall_back", self.pocket.side["+v"])  # the inside of the +y wall (n -y)

    def checks(self):
        yield min_wall()
        yield check("the wire hole is round and up to 5mm across, so it prints without a teardrop (max_round_top)",
                    self.wire_hole_d <= 5 * mm)
        yield check("the wire hole takes two wires side by side (2 x 2mm over insulation, assumed)",
                    self.wire_hole_d >= 2 * self.wire_d)
        yield check("a cell has 0.1 to 0.2mm of room each side in its channel: it does not rattle across (typical)",
                    0.1 * mm <= self.play / 2 <= 0.2 * mm)
        yield check("a contact pocket takes the cell's 5.5mm nub: 6mm wide and tall, with the tab on its floor",
                    self.pocket_w >= NUB_D and self.pocket_h >= NUB_D and self.pocket_d >= TAB_T + 0.5 * mm)
        yield check("the walls behind the grooves and the pockets keep the project's min_wall (1.2mm)",
                    self.wall - self.groove_depth >= 1.2 * mm and self.end_wall - self.pocket_d >= 1.2 * mm)
        yield check("the channel width and the cells' length: AA 14.5 x 50.5mm (IEC maximums, given by the cell)",
                    self.channel >= self.cell_d and self.inner_l >= self.cell_l)


class Lid(Part):
    """A plate that rests on the rim, with a lip that drops inside the case and four snap beams on the lip's
    long walls. Modelled and printed plate down: the plate's underside on the bed, the lip and hooks up."""

    outer_l: Length = INNER_L + 6 * mm  # the case's outside, x
    outer_w: Length = INNER_W + 4.8 * mm  # y
    inner_l: Length = INNER_L  # the case's cavity
    inner_w: Length = INNER_W
    thickness: Length = 2 * mm  # the plate
    gap: Length = LIP_GAP  # lip to wall, each side
    lip_t: Length = 1.4 * mm  # the lip's wall: also the beam's tip thickness
    lip_h: Length = 3.5 * mm  # the lip's height under the plate
    # the snap beams: along x, a pair on each long wall, root at the lip's ends, free ends towards the middle
    beam_root: Length = 26.3 * mm  # |x| of the root
    beam_tip: Length = BEAM_TIP  # |x| of the free end
    beam_t: Length = 2.0 * mm  # the root's thickness in y (the strip under the lip wall)
    slit: Length = 1.2 * mm  # the U-slit's width: room for the beam's travel and for a 1mm root fillet
    root_fillet: Length = 1.0 * mm  # half the root's thickness
    hook_p: Length = HOOK_P
    hook_len: Length = HOOK_LEN  # along x
    hook_s1: Length = HOOK_S1
    hook_s2: Length = HOOK_S2
    pad_h: Length = HEADROOM - 0.1 * mm  # the pads over the cells stop 0.1mm short of the tallest cell
    pad_w: Length = 3 * mm
    pad_l: Length = 8 * mm
    snaps = True  # the beams and hooks; a subclass with snaps = False is the friction-lid option

    @property
    def lip_l(self):  # the lip's outside, x
        return self.inner_l - 2 * self.gap

    @property
    def lip_w(self):  # and y
        return self.inner_w - 2 * self.gap

    def build(self):
        t, lt = self.thickness, self.lip_t
        self.plate = Box(self.outer_l, self.outer_w, t)
        self.seat_plane = Datum.offset(self.origin, t)  # the plate's top, where it rests on the rim
        # the lip: on each long side a middle piece and, past a slit at each beam's tip, the wall that rides the
        # beam out to the lip's end; no end walls, since the cells' ends stand up to the end walls and would meet them
        yo = self.lip_w / 2  # the lip's outside face
        sl = self.slit
        for sc in (1, -1):
            c = "p" if sc == 1 else "m"
            self.add(f"mid_{c}", Box(2 * (self.beam_tip - sl), lt, self.lip_h).on(
                self.plate.top, offset=(0 * mm, sc * (yo - lt / 2))))
            for sa in (1, -1):
                run = self.lip_l / 2 - self.beam_tip  # from the tip to the lip's end
                self.add(f"wall_{c}{'p' if sa == 1 else 'm'}", Box(run, lt, self.lip_h).on(
                    self.plate.top, offset=(sa * (self.beam_tip + run / 2), sc * (yo - lt / 2))))
        # four pads on the plate's top, one over each cell's axis: they hold the cells down once the lid is on
        self.pads = Box(self.pad_l, self.pad_w, self.pad_h).on(self.plate.top).at_each(
            [(0 * mm, (i - (N_CELLS - 1) / 2) * (CELL_D + PLAY + RIB)) for i in range(N_CELLS)])
        # each beam: a U-slit through the plate frees a tapered strip (beam_t at the root, lip_t at the tip) with
        # the lip wall on it, and a lip-level slit frees the wall's end; the slit's root corners are filleted
        yi_root = yo - self.beam_t  # the strip's inner edge at the root
        yi_tip = yo - lt  # and at the tip
        ar, at = self.beam_root, self.beam_tip
        for sc in (1, -1) if self.snaps else ():
            for sa in (1, -1):
                tag = ("p" if sc == 1 else "m") + ("p" if sa == 1 else "m")

                def pt(c, a):  # c across (y), a along (x) of this beam's side
                    return (sa * a, sc * c)

                u = (Sketch.path(start=pt(yo + sl, ar)).line_to(pt(yo + sl, at - sl))
                     .line_to(pt(yi_root - sl, at - sl)).line_to(pt(yi_root - sl, ar))
                     .line_to(pt(yi_root, ar)).fillet(self.root_fillet)
                     .line_to(pt(yi_tip, at)).line_to(pt(yo, at))
                     .line_to(pt(yo, ar)).fillet(self.root_fillet).close())
                self.add(f"slit_{tag}", Extrude(u.on(self.plate.top), t, cut=True))
                # the hook: a trapezoid with 45deg flanks on the beam's outer face, over its tip, extruded along x
                z1, z2 = t + self.hook_s1, t + self.hook_s2
                p = self.hook_p
                k = sa  # a frame of normal +x has u = +y, one of normal -x has u = -y
                prof = (Sketch.path(start=(k * sc * (yo - 0.2 * mm), z1 - 0.2 * mm))
                        .line_to((k * sc * (yo + p), z1 + p)).line_to((k * sc * (yo + p), z2 - p))
                        .line_to((k * sc * (yo - 0.2 * mm), z2 + 0.2 * mm)).close())
                frame = self.add(f"hook_frame_{tag}", Datum.frame(
                    at=(sa * at, 0 * mm, 0 * mm), normal="+x" if sa == 1 else "-x"))
                self.add(f"hook_{tag}", Extrude(prof.on(frame), self.hook_len))
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)  # against elephant's foot
        self.port("seat", self.seat_plane)
        self.port("pad_tops", self.pads.top)  # what the cells would touch: modelled lip-up, so the pads' tops face up
        # a hook's flank towards the plate: modelled plate down it faces up in the lid's own axes (side[0]), for gap()
        if self.snaps:
            self.port("hook_up", self.hook_pp.side[0])
        self.port("lip_back", self.mid_p.back)  # the lip's outside face on the +y side, between the hooks

    def checks(self):
        yield min_wall()
        length = self.beam_root - self.beam_tip
        strain = 1.5 * (self.beam_t / length) * (self.hook_p / length)  # tip deflection y, root strain 1.5*t*y/L^2
        yield check(f"snap beam root strain 1.5*t*y/L^2 under 0.8%, the top of PLA's range (PETG takes more): "
                    f"{strain * 100:.2f}%", strain < 0.008)
        yield check("snap beam at least 5 times as long as its root is thick (typical)", length >= 5 * self.beam_t)
        yield check("snap beam tapers: tip thinner than the root", self.lip_t < self.beam_t)
        yield check("snap beam root fillet is half its root thickness or more (typical)",
                    self.root_fillet >= self.beam_t / 2)


class BatteryBox(Assembly):
    """The case, its lid, and the four cells in it."""

    case_cls = Case  # the friction-lid option swaps these two (options/friction_box.py)
    lid_cls = Lid
    lift_play: Length = 0.1 * mm  # how far the lid can lift before its hooks meet the grooves' upper flanks
    entry_play: Length = 0.3 * mm  # the groove's room below the hook, so the beam returns freely

    @staticmethod
    def plus_end(i):
        """Which end of cell i (0 to 3) its positive nub is at: +1 for +x. Alternating: that is the series."""
        return 1 if i % 2 == 0 else -1

    def build(self):
        # the groove is the hook's own outline, 45deg flanks, offset so the lid cannot lift more than lift_play:
        # a 45deg flank is a line x + z = const (upper) or z - x = const (lower), measured in the case's axes
        xw = INNER_W / 2  # the groove's wall: a long wall's inside
        xo = xw - LIP_GAP
        z_hi = CASE_H - HOOK_S1  # the hook's top, in the case (the lid hangs from the rim)
        z_lo = CASE_H - HOOK_S2
        groove_z2 = (xo + z_hi + self.lift_play) - xw
        groove_z1 = (z_lo - xo - self.entry_play) + xw
        self.case = self.case_cls(groove_z1=groove_z1, groove_z2=groove_z2, groove_x0=BEAM_TIP - 0.4 * mm,
                         groove_x1=BEAM_TIP + HOOK_LEN + 0.4 * mm, groove_depth=HOOK_P + 0.2 * mm)
        self.lid = self.lid_cls(outer_l=self.case.inner_l + 2 * self.case.end_wall,
                       outer_w=self.case.inner_w + 2 * self.case.wall, inner_l=self.case.inner_l,
                       inner_w=self.case.inner_w)  # sized from the case: change the case and the lid follows
        joint(self.case.rim, self.lid.seat)
        x_nub = self.case.inner_l / 2 + self.case.pocket_d - TAB_T  # a +x nub's tip: on its tab in the pocket
        for i in range(N_CELLS):
            s = self.plus_end(i)
            self.add(f"cell_{i + 1}", Cell().at(
                s * (x_nub - CELL_L / 2), self.case.channel_y(i), self.case.axis_z,
                turn=0 * deg if s == 1 else 180 * deg))

    def checks(self):
        case, lid = self.case, self.lid
        cells = [getattr(self, f"cell_{i + 1}") for i in range(N_CELLS)]
        yield no_interference(lid, case)
        for cell in cells:
            yield no_interference(cell, case)
            yield no_interference(cell, lid)
        # no rattle, across: each cell has 0.15mm each side of it in its channel
        sides = [(case.wall_front, case.rib_fronts), (case.rib_backs, case.rib_fronts),
                 (case.rib_backs, case.rib_fronts), (case.rib_backs, case.wall_back)]
        for n, (cell, (a, b)) in enumerate(zip(cells, sides)):
            for face in (a, b):
                yield gap(cell.side, face, at_least=0.1 * mm, at_most=0.2 * mm,
                          name=f"cell {n + 1} has 0.1 to 0.2mm either side of it (no rattle across)")
        # no rattle, up and down: the lid's pads stop 0.1mm over the tallest cell
        for n, cell in enumerate(cells):
            yield gap(cell.side, lid.pad_tops, at_most=0.15 * mm,
                      name=f"cell {n + 1} has under 0.15mm between it and the lid's pad (no rattle up)")
        # no rattle, along: a spring contact presses each cell onto its flat contact tab
        x_tab = case.inner_l / 2 + case.pocket_d - TAB_T  # the tab's face in the pocket, from the middle
        zone = 2 * x_tab - CELL_L  # the room between the cell's negative end and the spring's tab
        yield check(f"the spring contact is compressed between its free ({SPRING_FREE / mm:g}mm) and solid "
                    f"({SPRING_SOLID / mm:g}mm) lengths by the {zone / mm:.1f}mm room at the cell's negative end: "
                    "it presses the cell onto its flat contact, so the cell cannot move along", SPRING_SOLID < zone < SPRING_FREE)
        # no rattle, up: the lid's hooks meet the grooves' upper flanks within lift_play
        if case.snaps:
            yield gap(lid.hook_up, case.groove_up, at_most=self.lift_play,
                      name="the lid lifts less than lift_play (0.1mm) before its hooks meet the grooves (no rattle up)")
        yield gap(lid.lip_back, case.wall_back, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip is 0.2 to 0.3mm inside the wall (typical)")
        # the series, from the cells' turns: each cell's nub at its own end, links at the ends where neighbours differ
        links = [-self.plus_end(i) for i in range(N_CELLS - 1)]  # each link at the negative end of its first cell
        free = [self.plus_end(0), -self.plus_end(N_CELLS - 1)]  # cell 1's positive end, cell 4's negative end
        yield check("the cells alternate: a link joins the + of one to the - of the next, so 4 cells are in series",
                    all(self.plus_end(i) == -self.plus_end(i + 1) for i in range(N_CELLS - 1)))
        yield check(f"4 cells x {CELL_V}V = {N_CELLS * CELL_V:g}V, about 6V (given)", abs(N_CELLS * CELL_V - 6.0) < 0.5)
        yield check("the links are at -x, +x, -x, so the two free terminals are both at the +x end, where the wire hole is",
                    links == [-1, 1, -1] and all(f == 1 for f in free))


__main_part__ = BatteryBox
