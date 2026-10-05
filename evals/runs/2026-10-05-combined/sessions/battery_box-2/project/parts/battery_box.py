"""A printed box for four AA cells in series (6V), with a snap-on lid.

Intake (given = from the user's words, assumed = the designer's):
- purpose: hold four AA cells wired in series, about 6V, for a little project (given);
- what it holds: four alkaline AA cells (given: "four AA"), 14.5 x 50.5mm at their
  largest and 49.2mm at their shortest (assumed: IEC 60086-2 / ANSI C18.1M size LR6; the
  aicad catalog has no AA entry, so the size is the standard's, not the catalog's); a cell
  weighs 23g (assumed), so the box carries about 92g;
- how it opens: the lid snaps on and comes off by hand, no tools (given);
- the wires: two leads, positive and negative, leave through one hole (given);
- no rattle: it sits tucked inside something else (given), so every cell is held on all
  sides: cradled in a trough 0.15mm clear all round, pressed along its length by a spring
  contact, held down by a pad 0.2mm over it on the lid (assumed: that is what "nothing
  rattles" means for a battery box); the box itself is held by whatever it is tucked into
  (assumed: no mounting holes were asked for);
- plain or fancy: plain (assumed); four cells in a row, the conventional AA holder;
- process, material: FDM, PETG, a 0.4mm nozzle (given by the task's header: fdm, PETG);
- the leads: two 22 AWG wires, 1.6mm over the insulation each (assumed);
- the contacts: spring contacts and flat contacts as sold for AA holders, a spring 7mm
  free and 2.5mm with the coil closed (assumed: no datasheet; a typical battery-holder
  spring).

Bill of materials (bought in, named not checked):
- 4 x AA cells (the user's);
- 4 x spring contacts (negative ends) and 4 x flat contacts (positive ends) for AA holders,
  each in its pocket in an end wall, soldered to its lead or jumper;
- 3 x tinned jumper wires or straps between neighbours: they lie in the three shallow
  jumper channels in the end walls;
- 2 x 22 AWG leads, red and black, about 150mm, out through the hole.

Series wiring: the cells lie side by side and alternate polarity. Left end (-x) holds
spring, plate, spring, plate for cells 1 to 4; the right end (+x) holds plate, spring,
plate, spring. Jumpers join cell 2's + to cell 3's - on the left, and cell 1 to 2 and 3 to
4 on the right; cell 1's - and cell 4's + (both left) are the leads, so the leads and the
hole are on the -x end wall, and a lead channel along that wall carries them to the hole.
Four cells in series give 4 x 1.5V = 6V.

Options considered:
1. a snap-on lid with two cantilever arms hanging outside the short end walls, each
   catching a V groove in the wall, plus two lip rails inside the long walls and a pad over
   each cell: it opens by hand, holds without screws, and the arms outside the case take no
   room from the cells;
2. a friction lid (the same rails 0.1mm clear, no arms, no grooves: it holds by the rails
   alone), modelled in parts/battery_box_friction.py. `aicad compare parts/battery_box.py
   --option "friction parts/battery_box_friction.py"` gives: snap 65 x 67.2 x 20.15mm,
   139.0g with the cells, 34 checks; friction 61.2 x 67.2 x 20.15mm, 137.7g, 30 checks. The
   snap lid costs 3.8mm of length and 1.3g and holds positively; the friction lid's 0.1mm is below what a printer
   holds, so it either falls off or jams;
3. a screwed lid into heat-set inserts (rejected: the user asked for no tools);
4. a 2 x 2 block of cells (rejected: it needs a second layer of troughs, and the leads then
   cross the stack).
Chosen: 1, because only the arms hold the lid positively and the user asked for a lid
that snaps.

Print orientation: the case stands on its floor, its largest flat face (open side up; the
troughs are cut down into it, so no trough has a roof); the lid prints plate down, with the
rails, pads and arms standing up. The arms flex sideways in the bed's plane, but they stand
upright, so their bending runs across the layers: the strain allowed is halved (1% against
PETG's typical 2%, assumed) and the arm is 12mm long on a 1.6mm root (7.5 times, over the
typical 5), tapered to 1.2mm and filleted 1.25mm at its root (half the root thickness is 0.8mm; 1.25mm keeps the fillet itself over
min_wall).

Departures from a skill's convention, and why:
- designing-for-fdm, flex: the arms print standing, so they bend across the layers (a lid
  printed on its side would flex along them, at the cost of the plate's flat face on the
  bed, and the project's print_direction is one for all parts); the strain is halved for it;
- housing-electronics: not listed for this build, since there is no board; the cells replace
  the board, the troughs the standoffs, and spring contacts the connector;
- mounting-and-bracing: listed because each cell states its weight on its trough
  (`load="up"`, the trough pushes up on it), but this is no bracket: its items are not
  applicable;
- the lid's rails run along the long walls only, not all round: the cells' flat ends press
  the end walls, so there is no room for a lip there; the arms locate the lid along x.
"""
from aicad import (Assembly, Box, Chamfer, Datum, Extrude, Fillet, Length, Part, Sketch, check, deg, fit, gap, joint, min_wall,
                   mm, no_interference)


# The AA cell, from the standard (the aicad catalog has no AA): the sizes every holder is made to.
AA_D = 14.5 * mm  # IEC 60086-2 / ANSI C18.1M, size AA (LR6): the largest diameter
AA_L = 50.5 * mm  # the same: the largest length
AA_L_MIN = 49.2 * mm  # the same: the shortest length


def polygon(points):
    """Sketch.polygon wants its points counterclockwise: a mirrored list is turned round."""
    area = sum((x1 / mm) * (y2 / mm) - (x2 / mm) * (y1 / mm)
               for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]))
    return Sketch.polygon(points=points if area > 0 else points[::-1])


def pointed(width, height):
    """A width x height rectangle about the origin with a 45deg pointed top (no flat roof when it prints)."""
    w, h = width / 2, height / 2
    return polygon([(-w, -h), (w, -h), (w, h), (0 * mm, h + w), (-w, h)])


class AACell(Part):
    """A bought-in AA cell, its axis along x, centred on its origin. +x is its positive end."""

    process = "none"
    material = "aa_cell"
    diameter: Length = AA_D
    length: Length = AA_L

    def build(self):
        self.axis_plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")  # u +y, v +z
        self.body = Extrude(Sketch.circle(self.diameter / 2).on(self.axis_plane), self.length)
        # its curved side, what the trough and the lid's pad touch: the trough pushes up on it
        self.port("shell", self.body.side, load="up")


class Case(Part):
    """An open box printed floor down: four troughs along x, contact pockets in the end walls, a hole for the leads."""

    cells = 4  # four cells in a row (a plain attribute: the layout, not a size)
    cell_d: Length = AA_D
    cell_l: Length = AA_L
    rib: Length = 1.2 * mm  # the web between two troughs: min_wall
    floor: Length = 2 * mm  # under the troughs' lowest line
    wall: Length = 2 * mm  # the long walls
    end_wall: Length = 4 * mm  # the short walls carry the contact pockets, the channels and the snap groove
    spring_bay: Length = 2.7 * mm  # the compressed spring's room at one end of each cell: 0.2mm over its closed coil
    headroom: Length = 1.5 * mm  # the rim above the cells' tops
    side_clear: Length = 0.2 * mm  # the outer troughs to the long walls
    wire_d: Length = 1.6 * mm  # one 22 AWG lead over its insulation
    channel: Length = 1.8 * mm  # the contact pockets', the lead and the jumper channels' depth into the end wall: one depth, no steps
    groove_depth: Length = 0.8 * mm  # the snap groove's V, 45deg each side
    arm_drop: Length = 11.4 * mm  # the lid's barb below the rim: from the lid
    finger_notch: Length = 14 * mm  # the lid's pry notch, wide
    pocket_h: Length = 4 * mm  # a contact pocket's height before its 45deg point: a spring is about 8mm across
    lead_drop: Length = 5.2 * mm  # the lead channel and hole below the cells' axes, under the contact pockets
    lead_y: Length = -14 * mm  # the hole's place along the end wall: clear of the snap groove (y within 10mm)
    notch_h: Length = 3.2 * mm  # and tall: a fingernail goes under the lid's edge
    grooves = True  # the snap grooves in the end faces (a plain attribute: the structure)

    @property
    def trough_d(self):
        return fit(self.cell_d, "clearance")

    @property
    def pitch(self):
        return self.trough_d + self.rib

    @property
    def cavity_w(self):
        return (self.cells - 1) * self.pitch + self.trough_d + 2 * self.side_clear

    @property
    def cavity_l(self):
        return self.cell_l + self.spring_bay

    @property
    def axis_z(self):
        return self.floor + self.trough_d / 2

    @property
    def rim_z(self):
        return self.axis_z + self.cell_d / 2 + self.headroom

    def cell_y(self, i):
        return (i - (self.cells - 1) / 2) * self.pitch

    def channel_profile(self, s):
        """A shallow groove into an end wall: flat floor, a 45deg roof so it prints (s = +1 right wall, -1 left)."""
        d = self.channel
        return polygon([(0 * mm, -1 * mm), (s * d, -1 * mm), (s * d, 0 * mm), (0 * mm, d)])

    def build(self):
        L, W = self.cavity_l, self.cavity_w
        case_l, case_w = L + 2 * self.end_wall, W + 2 * self.wall
        z0, rim = self.axis_z, self.rim_z
        self.body = Box(case_l, case_w, rim)
        self.pocket = Extrude(Sketch.rect(L, W).on(self.body.end), rim - z0, cut=True)  # open above the troughs
        # four troughs along x: cylinders on the cell axes, cut from the right wall toward the left
        self.axes_right = Datum.frame(at=(L / 2, 0 * mm, z0), normal="+x")  # u +y, v +z; the cut runs to -x
        self.troughs = Extrude(Sketch.circle(self.trough_d / 2).on(self.axes_right).at_each(
            [(self.cell_y(i), 0 * mm) for i in range(self.cells)]), L, cut=True)
        # contact pockets in the end walls: plates (shallow) and springs (deeper), pointed so they print.
        # left wall: n +x, u +y; right wall: n -x, u -y. Left: spring, plate, spring, plate; right: the reverse.
        self.left_face = Datum.frame(at=(-L / 2, 0 * mm, z0), normal="+x")
        self.right_face = Datum.frame(at=(L / 2, 0 * mm, z0), normal="-x")
        ys = [self.cell_y(i) for i in range(self.cells)]
        left_spring = [(ys[i], 0 * mm) for i in range(self.cells) if i % 2 == 0]
        left_plate = [(ys[i], 0 * mm) for i in range(self.cells) if i % 2 == 1]
        right_spring = [(-ys[i], 0 * mm) for i in range(self.cells) if i % 2 == 1]
        right_plate = [(-ys[i], 0 * mm) for i in range(self.cells) if i % 2 == 0]
        self.springs_left = Extrude(pointed(8 * mm, self.pocket_h).on(self.left_face).at_each(left_spring), self.channel,
                                    cut=True)
        self.plates_left = Extrude(pointed(7 * mm, self.pocket_h).on(self.left_face).at_each(left_plate), self.channel,
                                   cut=True)
        self.springs_right = Extrude(pointed(8 * mm, self.pocket_h).on(self.right_face).at_each(right_spring),
                                     self.channel, cut=True)
        self.plates_right = Extrude(pointed(7 * mm, self.pocket_h).on(self.right_face).at_each(right_plate),
                                    self.channel, cut=True)
        # jumper channels at the cells' axis height: left joins cells 2-3, right joins 1-2 and 3-4
        self.jump_left = Datum.frame(at=(-L / 2, ys[1], z0), normal="-y")  # the cut runs +y; u +x
        self.jumper_a = Extrude(self.channel_profile(-1).on(self.jump_left), ys[2] - ys[1], cut=True)
        self.jump_right1 = Datum.frame(at=(L / 2, ys[0], z0), normal="-y")
        self.jumper_b = Extrude(self.channel_profile(1).on(self.jump_right1), ys[1] - ys[0], cut=True)
        self.jump_right2 = Datum.frame(at=(L / 2, ys[2], z0), normal="-y")
        self.jumper_c = Extrude(self.channel_profile(1).on(self.jump_right2), ys[3] - ys[2], cut=True)
        # the leads: a channel along the -x wall above the contacts, and a hole through it at the middle
        lead_z = z0 - self.lead_drop
        self.lead_plane = Datum.frame(at=(-L / 2, ys[0], lead_z), normal="-y")
        self.lead_channel = Extrude(self.channel_profile(-1).on(self.lead_plane), ys[3] - ys[0], cut=True)
        self.lead_axis = Datum.frame(at=(-L / 2, self.lead_y, lead_z), normal="+x")  # the hole runs to -x through the wall
        self.lead_hole = Extrude(Sketch.circle(fit(2 * self.wire_d, "clearance") / 2).on(self.lead_axis),
                                 self.end_wall + 0.5 * mm, cut=True)
        # the snap grooves in both outer end faces: a V, 45deg each side, at the barb's height
        groove_z = rim - self.arm_drop
        for name, s, x in (("groove_left", -1, -case_l / 2), ("groove_right", 1, case_l / 2)) if self.grooves else ():
            plane = self.add(name + "_plane", Datum.frame(at=(x, -10 * mm, groove_z), normal="-y"))  # cut +y; u +x
            g, o = self.groove_depth, 0.3 * mm
            v = polygon([(s * o, -(g + o)), (-s * g, 0 * mm), (s * o, g + o)])
            self.add(name, Extrude(v.on(plane), 20 * mm, cut=True))
        # a notch in the front wall's top for a fingernail under the lid's edge
        self.notch = Extrude(Sketch.rect(self.finger_notch, self.notch_h + 0.5 * mm).on(self.body.front, offset=(
            0 * mm, rim / 2 - self.notch_h / 2 + 0.25 * mm)), self.wall + 0.5 * mm, cut=True)
        self.bed_chamfer = Chamfer(0.4 * mm, edges_of=self.body.bottom)
        if self.grooves:  # the arms' root fillets (1.25mm) stand 0.95mm into the wall's top edge: a 1.6mm chamfer clears them
            self.end_chamfer = Chamfer(1.6 * mm, edges_between=(self.body.left, self.body.end))
            self.end_chamfer_right = Chamfer(1.6 * mm, edges_between=(self.body.right, self.body.end))
        self.rim_plane = Datum.offset(self.origin, rim)  # the walls' top: the lid's seat lands here
        self.port("rim", self.rim_plane)
        self.port("cradle", self.troughs.side)  # the troughs' curved floor, which each cell clears by a hair
        self.port("inside_front", self.pocket.side["-v"])  # the inner face of the front wall, which the lid's rail clears
        if self.grooves:
            self.port("end_left", self.body.left)  # the outer end faces, which the lid's arms clear
            self.port("end_right", self.body.right)

    def checks(self):
        yield min_wall()
        yield check("the ribs between troughs are min_wall or more (1.2mm, typical)", self.rib >= 1.2 * mm)
        yield check("the end wall keeps min_wall behind the deepest channel plus the snap groove",
                    self.end_wall - self.channel - self.groove_depth >= 1.2 * mm)
        hole_r = fit(2 * self.wire_d, "clearance") / 2
        yield check("the lead hole's top is 1.2mm or more under the contact pockets' bottom (a web of min_wall)",
                    (self.axis_z - self.pocket_h / 2) - (self.axis_z - self.lead_drop + hole_r) >= 1.2 * mm)
        yield check("the lead hole's bottom is as far over the bed as the floor is thick or more (a uniform 2mm)",
                    self.axis_z - self.lead_drop - hole_r >= self.floor)
        yield check("the channel holds a lead (the wire's diameter) with room to spare",
                    self.channel >= self.wire_d + 0.2 * mm)
        yield check("the finger notch is 3mm or more tall: a fingernail goes under the lid (assumed)",
                    self.notch_h >= 3 * mm)


class Lid(Part):
    """A plate over the case, printed plate down: two lip rails inside the long walls, a pad over each cell,
    and a snap arm outside each short end wall (modelled as it prints: the arms stand up)."""

    case_l: Length = 62 * mm
    case_w: Length = 67.2 * mm
    cavity_w: Length = 63.2 * mm
    cavity_l: Length = 54 * mm
    thickness: Length = 2 * mm
    gap: Length = 0.3 * mm  # a rail to the wall, and an arm to the end wall
    rail_wall: Length = 1.6 * mm  # four lines at 0.4mm
    rail_depth: Length = 3 * mm
    pad_gap: Length = 0.2 * mm  # a pad to the cell's top
    pad_h: Length = 1.3 * mm
    arm_len: Length = 12 * mm  # root to tip; 5 x its root thickness or more
    arm_t_root: Length = 1.6 * mm
    arm_t_tip: Length = 1.2 * mm
    arm_w: Length = 20 * mm
    barb: Length = 0.6 * mm  # how far the barb stands out, 45deg both sides
    fillet: Length = 1.25 * mm  # the arm's root fillet: over half the root thickness, and over min_wall
    pitch: Length = 16 * mm  # the cells' axes, 4 of them, along y
    cells = 4
    arms = True  # the snap arms (a plain attribute: the structure, not a size)

    def build(self):
        t = self.thickness
        # the plate's half length: the arms' outer faces, or the case's own end without arms
        reach = self.case_l / 2 + (self.gap + self.arm_t_root if self.arms else 0 * mm)
        self.plate = Box(2 * reach, self.case_w, t)
        self.top_plane = Datum.offset(self.origin, t)  # the rails, pads and arms split plate.top: seat on a datum
        rail_y = self.cavity_w / 2 - self.gap - self.rail_wall / 2
        rail_len = self.cavity_l - 2 * mm
        self.rail_front = Box(rail_len, self.rail_wall, self.rail_depth).on(self.top_plane, offset=(0 * mm, -rail_y))
        self.rail_back = Box(rail_len, self.rail_wall, self.rail_depth).on(self.top_plane, offset=(0 * mm, rail_y))
        self.pads = Box(10 * mm, 6 * mm, self.pad_h).on(self.top_plane).at_each(
            [(0 * mm, (i - (self.cells - 1) / 2) * self.pitch) for i in range(self.cells)])
        self.arm_plane = Datum.frame(at=(0 * mm, self.arm_w / 2, 0 * mm), normal="-y")  # u +x, v +z; extrudes -y
        for name, s in (("arm_right", 1), ("arm_left", -1)) if self.arms else ():
            xi = s * (self.case_l / 2 + self.gap)  # the arm's inner face, toward the case
            b = self.barb
            top = t + self.arm_len
            pts = [(xi, t - 0.2 * mm), (xi + s * self.arm_t_root, t - 0.2 * mm), (xi + s * self.arm_t_tip, top),
                   (xi, top), (xi - s * b, top - b), (xi, top - 2 * b)]
            self.add(name, Extrude(polygon(pts).on(self.arm_plane), self.arm_w))
        if self.arms:  # the root's fillet, half the arm's root thickness or more (snap rule)
            self.root_fillet = Fillet(self.fillet, edges_between=(self.arm_right.side[5], self.plate.top))
            self.root_fillet_left = Fillet(self.fillet, edges_between=(self.arm_left.side[5], self.plate.top))
        self.bed_chamfer = Chamfer(0.4 * mm, edges_of=self.plate.bottom)
        self.port("seat", self.top_plane)  # a closure: it needs no load=
        self.port("lip_front", self.rail_front.front)  # the rail's outer face against the case's front wall
        self.port("pad_face", self.pads.top)  # the pads' faces that land on the cells (turned over by the joint)
        if self.arms:
            self.port("arm_in_right", self.arm_right.side[5])  # the arms' inner faces, which clear the end walls
            self.port("arm_in_left", self.arm_left.side[5])

    def checks(self):
        yield min_wall()
        if self.arms:
            yield check("the arm's root strain, 1.5 t y / L^2, is under 1% (PETG's 2% halved: it bends across "
                        "the layers); y is the barb's height less the arm's gap, plus 0.1mm; the arm is 7.5 times its root "
                        "thickness long, over the typical 5",
                        1.5 * (self.arm_t_root / self.arm_len) * ((self.barb - self.gap + 0.1 * mm) / self.arm_len)
                        <= 0.01)
            yield check("the arm tapers: its tip is 80% of its root thickness or less (a taper the snap rule asks for)",
                        self.arm_t_tip <= 0.8 * self.arm_t_root)


class BatteryBox(Assembly):
    process = "fdm"
    material = "petg"
    arm_len: Length = 12 * mm  # the snap arms, root to tip
    barb: Length = 0.6 * mm
    spring_free: Length = 7 * mm  # an AA spring contact's free length (assumed: a typical battery-holder spring)
    spring_solid: Length = 2.5 * mm  # and its length with the coil closed (assumed)
    cell_l_min: Length = AA_L_MIN  # the shortest AA (IEC LR6: 49.2 to 50.5mm)

    case_cls = Case
    lid_cls = Lid
    rail_gap = (0.2 * mm, 0.3 * mm)  # the lid's rails to the walls: a drop-in fit (a plain attribute)

    def build(self):
        self.case = self.case_cls(arm_drop=self.arm_len - self.barb) if self.case_cls.grooves else self.case_cls()
        c = self.case
        ys = [c.cell_y(i) for i in range(c.cells)]
        self.lid = self.lid_cls(case_l=c.cavity_l + 2 * c.end_wall, case_w=c.cavity_w + 2 * c.wall,
                                cavity_w=c.cavity_w, cavity_l=c.cavity_l, pitch=c.pitch, arm_len=self.arm_len,
                                barb=self.barb)
        # cell i lies on its axis; cells 1 and 3 have + at the right (they press on their plates at +x),
        # cells 2 and 4 are turned over, + at the left
        edge = c.cavity_l / 2 - c.cell_l / 2
        for i, y in enumerate(ys):
            right = i % 2 == 0
            self.add(f"cell_{i + 1}", AACell(diameter=c.cell_d, length=c.cell_l).at(
                edge if right else -edge, y, c.axis_z, turn=0 * deg if right else 180 * deg))
        joint(self.case.rim, self.lid.seat)

    def checks(self):
        c = self.case
        yield check("four cells in series give 4 x 1.5V = 6V (given: about 6 volts, four AA)", c.cells * 1.5 == 6.0)
        yield no_interference(self.lid, self.case)
        for i in range(1, c.cells + 1):
            cell = getattr(self, f"cell_{i}")
            yield no_interference(cell, self.case)
            yield no_interference(cell, self.lid)
            yield gap(cell.shell, self.case.cradle, at_least=0.1 * mm, at_most=0.2 * mm,
                      name=f"cell {i} sits 0.1 to 0.2mm clear of its trough all round: it drops in, it cannot rattle")
            yield gap(self.lid.pad_face, cell.shell, at_most=0.3 * mm,
                      name=f"cell {i}'s pad on the lid is 0.3mm or less above it: the cell cannot lift")
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=self.rail_gap[0], at_most=self.rail_gap[1],
                  name="the lid's rail 0.2 to 0.3mm clear of the case's inner wall (typical): the lid drops in")
        if self.lid_cls.arms:  # the joint turns the lid over about y: its right arm lands at the case's left end
            yield gap(self.lid.arm_in_right, self.case.end_left, at_least=0.2 * mm, at_most=0.4 * mm,
                      name="the lid's arm stands 0.2 to 0.4mm off the end wall (typical): the lid drops on")
            yield gap(self.lid.arm_in_left, self.case.end_right, at_least=0.2 * mm, at_most=0.4 * mm,
                      name="the lid's other arm stands 0.2 to 0.4mm off the other end wall")
        yield check("the springs always press: the bay plus the AA length tolerance leaves the spring compressed "
                    "by 1mm or more, so no cell slides (assumed spring, IEC LR6 length)",
                    self.spring_free - (c.spring_bay + c.cell_l - self.cell_l_min) >= 1 * mm)
        yield check("the bay is as long as the spring's closed coil, so a cell seats against its plate",
                    c.spring_bay >= self.spring_solid)
        yield check("the pitch of the troughs leaves a rib of min_wall between cells (1.2mm)",
                    c.pitch - c.cell_d >= 1.2 * mm)


__main_part__ = BatteryBox
