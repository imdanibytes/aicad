"""A box for four AA cells in series (6V), with a snap-on lid and a hole for the two wires.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hold four AA cells wired in series, for about 6V, in a little project (given);
- what it carries: four alkaline AA cells, about 23g each, lying in a row; nothing structural, the
  box rests wherever it is tucked (assumed);
- the lid: snaps on by hand, no tools, so the cells can be changed (given); it comes off again by
  hand, a nail in the finger notch at one end (assumed);
- wires: one hole for the two lead wires, 22 AWG silicone, 2.0mm across each (assumed);
- nothing should rattle: the box is tucked inside something else (given);
- plain or fancy: plain, a printed tray and a lid, no screws (assumed);
- process and material: FDM, PETG (given); 0.4mm nozzle, the project's 0.3mm hole clearance (assumed);
- sizes: only "four AA" and "about 6 volts" were given. The AA's size is the R6 maximum of IEC 60086-2,
  14.5mm across and 50.5mm long, taken from the standard and not from the aicad catalog (it has no
  AA, so this is a fact from memory of the standard: check it against a cell's datasheet); an
  alkaline cell is 1.5V nominal, so four in series are 6.0V.

Bill of materials (bought in, named; only their envelopes are modelled):
- 4 x AA alkaline cell, at most 14.5 x 50.5mm;
- 5 x nickel-plated steel contact plate, 0.3mm thick, 6.5mm tall: 3 double plates (13mm wide at
  each cell, joining two neighbouring cells: two at end B, one at end A) and 2 single plates
  (13mm wide, the free terminals, at end A);
- 4 x coil spring, 8mm across, 5.5mm long compressed (about 8mm free), spot-welded to the plates on
  the cells' negative ends (typical values, assumed): they press every cell against its plate;
- 2 x 22 AWG silicone wire, about 150mm, soldered to the two single plates' top edges.

Options considered:
1. a row of four cradles, the cells lying side by side under a lid (chosen): the way a 4 x AA
   holder is made; the cells alternate ends, so each neighbouring pair meets at one double plate
   and the two free terminals both end up at end A, where the wires leave;
2. a 2 x 2 block: shorter, but two cells would lie under the other two and could not be dropped
   in from the open top;
3. four cells end to end in a tube: 202mm long, a stick, not a box.
Lid, two plausible structures, both modelled (options/battery_box_lip.py is the second) and
compared with `aicad compare parts/battery_box.py --option "lip options/battery_box_lip.py"`:
(a) snap tongues on the lid, outside the long walls (chosen): 64 x 73.5mm, 153.373g, 13 parts,
48 checks passing; (b) a friction lip, two strips a side inside the walls: 64 x 68.5mm, 152.992g,
13 parts, 43 checks passing. The compare sheet has no retention number: a lip holds by friction alone and loosens
with use (fitting-parts: a lip alone holds by friction only), a snap has a barb in a pocket, so
(a) costs 5mm of width (the tongues stand 2.5mm outside each wall) for a lid that stays on
when the box is knocked about inside something else. Screws would need a tool: not an option.

Series wiring (cells numbered 1 to 4 across, the spring end is -): cell 1 has its - at end A and its
+ at B; cell 2 the reverse, and so on. The links: cell 1 + to cell 2 - at B (a double plate), cell 2 +
to cell 3 - at A (a double plate), cell 3 + to cell 4 - at B (a double plate); the free terminals
are cell 1's - and cell 4's +, both at A, on the two single plates. The wires: a gutter runs along
the inside of end wall A above the plates, so both wires reach one hole, 4.3mm (two 2.0mm wires with
the project's clearance), through the 1.5mm of wall left outside the gutter.

For FDM (designing-for-fdm):
- orientation: the case's floor is on the bed (a box prints on its largest flat face, nothing is
  loaded across its layers); the lid's outside face is on the bed, its rib and lugs pointing up
  (modelled so: each part is in its print pose, the assembly turns the lid over);
- every face stays within 45deg of vertical: the cradles are cut down from the top, the plate slots
  and the wire gutter are open at the top, the finger notch too, the wire hole is 4.3mm across
  (under the 5mm round-top limit), the snap barbs and their pockets have 45deg catch faces;
- walls: sides 2.4mm, ends 4.0mm, dividers 1.5mm, floor 2.0mm, lid 2.5mm, all over min_wall 1.2mm;
- the snap tongues lie in the lid's plane: they flex sideways, along the layers, taper from 2.2mm
  at the root to 1.6mm, have a 1.1mm root fillet, in PETG; the barb engages 0.7mm;
- a 0.5mm chamfer round each bed face against the first layer's flare (the lid's tongues' own
  bottom edges, 2.2mm thick, are left sharp).

Nothing rattles: a cell lies in a cradle 14.8mm across (14.5mm and the 0.3mm clearance), 0.15mm
a side at the largest cell; a spring on the cell's negative end holds it against its plate; the
lid's rib stands 0.35mm over the cells. A smaller cell (down to 13.5mm) has up to 0.65mm a side: it is
held lengthwise by its spring, which is what stops it rattling.

Departures from a skill's convention, and why: housing-electronics expects a circuit board and a
screwed lid; this box carries cells and the user wants a lid with no tools, so it snaps with no
screws, inserts or standoffs. The cells are modelled in the middle of their cradles, not resting
on the bottom, so the clearance can be measured. The skills' snap rules (flex in the bed's plane,
taper, root fillet) are followed by putting the tongues in the lid's plate, outside the walls, so
they bend along the layers; the lug that hangs from each tongue is pulled across the layers when
the lid is lifted, a small load on a 5 x 1.6mm lug."""
from aicad import (
    Assembly, Box, Chamfer, Datum, Extrude, Length, Part, Sketch, check, deg, fit, gap, joint, min_wall, mm,
    no_interference,
)

# AA (R6) at its largest, IEC 60086-2; the catalog has no AA
CELL_D = 14.5 * mm
CELL_L = 50.5 * mm
CELL_V = 1.5  # volts, an alkaline cell, nominal
SPRING_L = 5.5 * mm  # a contact spring compressed by the longest cell
PLATE_T = 0.3 * mm
PLATE_H = 6.5 * mm
WIRE_OD = 2.0 * mm  # 22 AWG silicone, assumed
HEIGHT = 19 * mm  # the case's height: the cells' tops, a 2.35mm lid rib and the wires' gutter
ROOF = 15 * mm  # where each snap pocket's roof meets the wall's outside face, above the bed
SNAP_GAP = 0.3 * mm  # the lid's lug to the wall's outside face
BARB = 1.0 * mm  # the barb's height from the lug, and its pocket's depth
LUG_BOTTOM = 2.5 * mm  # the lid's plate thickness: where its lugs start


def layout(divider=1.5 * mm, floor=2 * mm, end_wall=4 * mm, side_wall=2.4 * mm):
    """The case's sizes from the cell: the cradle's width (the cell and the project's clearance),
    the pitch between cradles, the length and width inside, the cradles' axis above the bed."""
    d = fit(CELL_D, "clearance")
    return {
        "d": d, "pitch": d + divider, "l_in": CELL_L + SPRING_L, "w_in": 4 * d + 3 * divider,
        "axis": floor + d / 2, "gutter_floor": floor + d / 2 + PLATE_H / 2 + 0.15 * mm,
        "l_out": CELL_L + SPRING_L + 2 * end_wall, "w_out": 4 * d + 3 * divider + 2 * side_wall,
    }


class Cell(Part):
    """An AA cell lying along x, its negative end at x = 0 (the start), its positive at x = 50.5mm."""

    process = "none"
    material = "alkaline_aa"
    diameter: Length = CELL_D
    length: Length = CELL_L

    def build(self):
        self.axis = Datum.frame(normal="+x")
        self.body = Extrude(Sketch.circle(self.diameter / 2).on(self.axis), self.length)
        self.port("start", self.body.start)
        self.port("end", self.body.end)
        self.port("side", self.body.side)


class Contact(Part):
    """A contact plate against an end wall: its front face at x = 0 (the plate at x from -0.3 to 0),
    and, for a SpringContact, a spring from the front out to x = 5.5mm at `spring_y` across."""

    process = "none"
    material = "steel"
    width: Length = 13 * mm
    spring_y: Length = 0 * mm
    spring = False

    def build(self):
        self.plate = Box(PLATE_T, self.width, PLATE_H).at(-PLATE_T / 2, 0 * mm, 0 * mm)
        self.port("foot", self.plate.bottom)  # rests on the slot's floor
        self.port("back", self.plate.left)  # the face nothing stands on: the cell is 0.3mm (a plate) in front of it
        if self.spring:
            self.coil_frame = Datum.frame(at=(0 * mm, self.spring_y, PLATE_H / 2), normal="+x")
            self.coil = Extrude(Sketch.circle(4 * mm).on(self.coil_frame), SPRING_L)
            self.port("tip", self.coil.end)


class SpringContact(Contact):
    spring = True


class Wire(Part):
    """A lead wire's length through the case's wall, lying along x from x = 0."""

    process = "none"
    material = "wire"
    od: Length = WIRE_OD
    length: Length = 11 * mm

    def build(self):
        self.axis = Datum.frame(normal="+x")
        self.core = Extrude(Sketch.circle(self.od / 2).on(self.axis), self.length)


class Case(Part):
    """A tray: four half-round cradles side by side, slots in the end walls for the contact plates,
    a wire gutter and hole in end wall A (at -x), and a pocket in each long wall for each snap barb."""

    divider: Length = 1.5 * mm
    floor: Length = 2 * mm
    end_wall: Length = 4 * mm
    side_wall: Length = 2.4 * mm
    plate_w: Length = 13 * mm
    gutter: Length = 2.5 * mm  # how far the gutter goes into end wall A
    wire_od: Length = WIRE_OD  # each of the two wires
    snap_x: Length = 20.5 * mm  # the middle of each snap pocket, along x

    def build(self):
        g = layout(self.divider, self.floor, self.end_wall, self.side_wall)
        d, pitch, l_in, w_in, axis = g["d"], g["pitch"], g["l_in"], g["w_in"], g["axis"]
        h = HEIGHT
        top = h + 1 * mm  # cuts start 1mm over the top
        self.body = Box(g["l_out"], g["w_out"], h)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.bottom)
        # one pocket down from the top to the cradles' axes, then the cradles
        self.cavity = Extrude(Sketch.rect(l_in, w_in).on(self.body.end), h - axis, cut=True)
        for i in range(4):
            self.add(f"axis_{i}", Datum.frame(at=(l_in / 2, (i - 1.5) * pitch, axis), normal="+x"))  # a cut runs against n
            self.add(f"cradle_{i}", Extrude(Sketch.circle(d / 2).on(getattr(self, f"axis_{i}")), l_in, cut=True))
            self.port(f"seat_{i}", getattr(self, f"cradle_{i}").side)
        # a slot 0.3mm deep for each contact plate in the end walls' inner faces, open at the top:
        # (end, middle across in pitches, cradles it spans)
        for k, (end, mid, n) in enumerate([(-1, -1.5, 1), (-1, 0, 2), (-1, 1.5, 1), (1, -1, 2), (1, 1, 2)]):
            self.add(f"slot_axis_{k}", Datum.frame(at=(end * (l_in / 2 + PLATE_T / 2), mid * pitch, top), normal="+z"))
            self.add(f"slot_{k}", Extrude(Sketch.rect(PLATE_T, self.plate_w + (n - 1) * pitch + 0.4 * mm)
                                          .on(getattr(self, f"slot_axis_{k}")), top - (axis - PLATE_H / 2), cut=True))
            slot = getattr(self, f"slot_{k}")
            self.port(f"slot_wall_{k}", slot.side["-u" if end < 0 else "+u"])  # the slot's back, the plate's seat
            self.port(f"slot_floor_{k}", slot.end)  # and its floor, the plate's foot
        # end wall A: the wire gutter above the plates, then the hole through what is left of the wall
        hole = fit(2 * self.wire_od, "clearance")
        gutter_floor = g["gutter_floor"]
        self.gutter_axis = Datum.frame(at=(-l_in / 2 - self.gutter / 2 + 0.05 * mm, 0 * mm, top), normal="+z")
        self.wire_gutter = Extrude(Sketch.rect(self.gutter + 0.1 * mm, w_in).on(self.gutter_axis), top - gutter_floor,
                                   cut=True)
        self.hole_axis = Datum.frame(
            at=(-l_in / 2 - self.end_wall - 0.5 * mm, 0 * mm, gutter_floor + 0.05 * mm + hole / 2), normal="-x")
        self.wire_hole = Extrude(Sketch.circle(hole / 2).on(self.hole_axis),
                                 self.end_wall - self.gutter + 1 * mm, cut=True)
        # a pocket for each snap barb in each long wall's outside face, its roof at 45deg
        y_out = w_in / 2 + self.side_wall
        for sx in (-1, 1):
            tx = "p" if sx > 0 else "n"
            self.add(f"pocket_axis_{tx}", Datum.frame(at=(sx * self.snap_x - 3 * mm, 0 * mm, 0 * mm), normal="-x"))
            for sy in (-1, 1):
                ty = "p" if sy > 0 else "n"
                u = lambda depth: -sy * (y_out - depth)  # this datum's u is -y
                pocket = (Sketch.path(start=(u(-0.3 * mm), ROOF + 0.3 * mm))
                          .line_to((u(BARB), ROOF - BARB))
                          .line_to((u(BARB), ROOF - 3 * mm))
                          .line_to((u(-0.3 * mm), ROOF - 4.3 * mm)).close())
                self.add(f"pocket_{tx}{ty}", Extrude(pocket.on(getattr(self, f"pocket_axis_{tx}")), 6 * mm, cut=True))
        # a finger notch in end wall B's top edge, under the lid's edge: a nail gets under the lid to lift it
        self.notch_axis = Datum.frame(at=(l_in / 2 + 3.25 * mm, 0 * mm, top), normal="+z")
        self.finger_notch = Extrude(Sketch.rect(2.5 * mm, 12 * mm).on(self.notch_axis), top - (h - 3 * mm), cut=True)
        self.add("rim_plane", Datum.offset(self.origin, h))
        self.port("rim", self.rim_plane)  # the lid rests on the walls' top edges
        self.port("outside_back", self.body.back)

    def checks(self):
        yield min_wall()


class Lid(Part):
    """A plate with a hold-down rib and four snap tongues; printed outside face down, rib and lugs up."""

    width: Length = 64 * mm
    depth: Length = 68.5 * mm
    inner_w: Length = 63.7 * mm  # between the long walls: the rib is a little narrower
    thickness: Length = LUG_BOTTOM
    rib_h: Length = 2 * mm
    rib_t: Length = 3 * mm
    root_t: Length = 2.2 * mm  # the tongue's thickness at its root, tapering to tip_t
    tip_t: Length = 1.6 * mm
    flex_l: Length = 12 * mm  # the free beam, root to the lug
    lug_l: Length = 5 * mm
    root_x: Length = 6 * mm  # where the beam starts along x
    block_l: Length = 4 * mm
    root_fillet: Length = 1.1 * mm

    def build(self):
        t = self.thickness
        self.plate = Box(self.width, self.depth, t)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)
        self.port("seat", self.plate.top)  # the face that rests on the case's rim
        self.rib = Box(self.rib_t, self.inner_w - 0.6 * mm, self.rib_h).on(self.plate.top)
        self.port("rib_face", self.rib.top)
        # four tongues, in the plate's plane, each with a lug and a barb at its tip; the two on the +y side
        # first. The lug stands outside the case wall, SNAP_GAP from it, the barb reaches into the pocket.
        y0 = self.depth / 2
        yi = y0 + SNAP_GAP  # the lug's inner face
        xr, xt = self.root_x, self.root_x + self.flex_l + self.lug_l
        z_catch = LUG_BOTTOM + (HEIGHT - (ROOF + SNAP_GAP))  # the barb's catch face's root: ROOF + gap below the rim
        z_top = z_catch + 2.6 * mm  # the lug's top
        for sx in (-1, 1):
            for sy in (-1, 1):
                name = f"{'p' if sx > 0 else 'n'}{'p' if sy > 0 else 'n'}"
                s = lambda x, y: (sx * x, sy * y)
                plan = (Sketch.path(start=s(xr - self.block_l, y0 - 1.5 * mm))
                        .line_to(s(xr - self.block_l, yi + self.root_t))
                        .line_to(s(xr, yi + self.root_t))
                        .line_to(s(xt, yi + self.tip_t))
                        .line_to(s(xt, yi))
                        .line_to(s(xr, yi), key="inner").fillet(self.root_fillet)
                        .line_to(s(xr, y0 - 1.5 * mm)).close())
                self.add(f"tongue_{name}", Extrude(plan.on(self.origin), t))
                self.add(f"lug_{name}", Box(self.lug_l, self.tip_t, z_top - t).at(
                    sx * (xt - self.lug_l / 2), sy * (yi + self.tip_t / 2), t))
                self.add(f"barb_axis_{name}", Datum.frame(at=(min(sx * xt, sx * (xt - self.lug_l)), 0 * mm, 0 * mm), normal="+x"))
                barb = (Sketch.path(start=(sy * (yi + 0.3 * mm), z_catch))
                        .line_to((sy * yi, z_catch))
                        .line_to((sy * (yi - BARB), z_catch + BARB))
                        .line_to((sy * (yi - BARB), z_top - BARB))
                        .line_to((sy * yi, z_top))
                        .line_to((sy * (yi + 0.3 * mm), z_top)).close())
                self.add(f"barb_{name}", Extrude(barb.on(getattr(self, f"barb_axis_{name}")), self.lug_l))
        self.port("beam_inner", self.tongue_pp.side["inner"])  # the +y, +x tongue's face toward the wall

    def checks(self):
        yield min_wall()
        engage = BARB - SNAP_GAP  # how far a tongue must flex out to pass the wall's edge
        strain = 1.5 * (self.root_t / self.flex_l) * (engage / self.flex_l)  # a beam's root strain, 1.5 t y / L^2 (tapering lowers it)
        yield check("the snap tongues' root strain stays under 2% (PETG, typical; 1.5 t y / L^2)", strain < 0.02)
        yield check("each tongue's free beam is at least 5 times its root thickness (typical)",
                    self.flex_l >= 5 * self.root_t)
        yield check("each tongue tapers from its root to its tip", self.tip_t < self.root_t)
        yield check("each tongue's root fillet is half its root thickness or more (typical)",
                    self.root_fillet >= self.root_t / 2)


class BatteryBox(Assembly):
    lid_class = Lid

    def build(self):
        g = layout()
        d, pitch, l_in, axis = g["d"], g["pitch"], g["l_in"], g["axis"]
        self.case = Case()
        self.lid = self.lid_class(width=g["l_out"], depth=g["w_out"], inner_w=g["w_in"])
        joint(self.case.rim, self.lid.seat)
        self.cells = [self.add(f"cell_{i}", Cell().at(
            -l_in / 2 + (SPRING_L if i % 2 == 0 else 0 * mm), (i - 1.5) * pitch, axis)) for i in range(4)]
        z0 = axis - PLATE_H / 2
        w1 = 13 * mm
        # end A (x = -l_in/2, the plates face +x): cell 1's spring, the 2-3 link (spring on cell 3's side), cell 4's flat
        self.a1 = SpringContact(width=w1, spring_y=0 * mm).at(-l_in / 2, -1.5 * pitch, z0)
        self.a23 = SpringContact(width=w1 + pitch, spring_y=pitch / 2).at(-l_in / 2, 0 * mm, z0)
        self.a4 = Contact(width=w1).at(-l_in / 2, 1.5 * pitch, z0)
        # end B (x = +l_in/2, turned half round: the plates face -x, and the part's y is the world's -y)
        self.b12 = SpringContact(width=w1 + pitch, spring_y=-pitch / 2).at(l_in / 2, -pitch, z0, turn=180 * deg)
        self.b34 = SpringContact(width=w1 + pitch, spring_y=-pitch / 2).at(l_in / 2, pitch, z0, turn=180 * deg)
        # the two lead wires side by side through the hole in end wall A, from the gutter to outside
        wire_z = g["gutter_floor"] + 0.05 * mm + fit(2 * WIRE_OD, "clearance") / 2
        self.wires = [self.add(f"wire_{k}", Wire().at(-l_in / 2 - 12 * mm, (k - 0.5) * WIRE_OD, wire_z - 0 * mm))
                      for k in range(2)]

    def lid_checks(self):
        yield no_interference(self.lid, self.case)
        yield gap(self.lid.beam_inner, self.case.outside_back, at_least=0.2 * mm, at_most=0.4 * mm,
                  name="the lid's snap tongue stands 0.2 to 0.4mm from the wall")

    def checks(self):
        for i, cell in enumerate(self.cells):
            yield no_interference(cell, self.case)
            yield no_interference(cell, self.lid)
            yield gap(cell.side, getattr(self.case, f"seat_{i}"), at_least=0.1 * mm, at_most=0.4 * mm,
                      name=f"cell {i + 1} lies in its cradle with 0.1 to 0.4mm a side, so it cannot rattle")
        yield from self.lid_checks()
        yield gap(self.lid.rib_face, self.cells[0].side, at_least=0.2 * mm, at_most=0.5 * mm,
                  name="the lid's rib stands 0.2 to 0.5mm over the cells")
        for k, wire in enumerate(self.wires):
            yield no_interference(wire, self.case)  # the wire passes the hole: nothing of the wall is in its way
        yield no_interference(self.wires[0], self.wires[1])
        # each plate sits in its slot, its back on the slot's back
        for contact, k in ((self.a1, 0), (self.a23, 1), (self.a4, 2), (self.b12, 3), (self.b34, 4)):
            yield gap(contact.back, getattr(self.case, f"slot_wall_{k}"), at_most=0.05 * mm,
                      name=f"contact plate {k + 1} sits in its slot, its back on the slot's back")
            yield gap(contact.foot, getattr(self.case, f"slot_floor_{k}"), at_most=0.05 * mm,
                      name=f"contact plate {k + 1} stands on its slot's floor")
            yield no_interference(contact, self.case)
        # the springs and plates: each cell end meets its plate (0.3mm from the plate's back) or its spring's tip
        c = self.cells
        for cell, tip in ((c[0].start, self.a1.tip), (c[2].start, self.a23.tip), (c[1].end, self.b12.tip),
                          (c[3].end, self.b34.tip)):
            yield gap(cell, tip, at_most=0.05 * mm, name="a cell's negative end meets its spring's tip")
        for cell, back in ((c[1].start, self.a23.back), (c[3].start, self.a4.back), (c[0].end, self.b12.back),
                           (c[2].end, self.b34.back)):
            yield gap(cell, back, at_least=PLATE_T - 0.05 * mm, at_most=PLATE_T + 0.05 * mm,
                      name="a cell's positive end rests on its plate (the plate is 0.3mm thick)")
        yield check("four cells in series give about 6V", abs(len(self.cells) * CELL_V - 6.0) < 0.5)


__main_part__ = BatteryBox
