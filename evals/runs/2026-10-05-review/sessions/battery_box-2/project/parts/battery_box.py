"""A printed box for four AA cells in series (about 6V), with a snap-on lid and a hole for the two wires.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hold four AA cells wired in series, so the pack gives about 6V, for a small project (given);
- what it holds: four alkaline AA cells, 14.5mm across and 50.5mm long with the nub, about 23g each, 90g in all, lying
  side by side (assumed: the AA standard, IEC 60086; a flat row, as a bought 4 x AA holder has it);
- how it opens: the lid snaps on and off by hand, no tools, to change the cells (given); the cells' contacts are the
  bought-in kind, a spring at each cell's - end and a flat plate at its + end (assumed: the conventional holder);
- the wire hole: one hole for the two wires, in an end wall (given: the hole; assumed: where it is); two 22 AWG hook-up
  wires, 1.8mm across with their insulation (assumed);
- nothing rattles: it is tucked inside something else (given); read as: a cell has no room to move in its cradle, along
  or across it, and the lid does not move on the case (assumed reading);
- plain or fancy: plain, a box (assumed); no size was given, so it is as small as four cells and their contacts allow
  (assumed);
- process, material: FDM on a 0.4mm nozzle, PETG, three perimeters (1.2mm) the thinnest wall (given: fdm, PETG;
  assumed: the nozzle).

Bill of materials (bought in, named not checked):
- 4 x AA alkaline cells;
- 4 x flat battery contacts and 4 x spring battery contacts, nickel-plated steel, plates 8 x 8 x 0.4mm, the spring
  8mm across and 4mm long compressed (modelled as parts, pressed into the pockets in the bulkheads);
- 3 x jumper wires, 22 AWG, soldered between the contacts through the bulkheads' wire holes (the series links: the left
  contacts of cells 1 and 2, the right contacts of 0 and 1, and of 2 and 3);
- 2 x lead wires, 22 AWG, about 150mm, soldered to the left contacts of cells 0 (+) and 3 (-), out through the hole in the
  left end wall; tie a knot in them inside the left bay as strain relief.

Options considered:
1. one case, four cradles in a row, a lid with a lip that snaps on by two detents along the long walls (chosen);
2. the same case with a lid held by two cantilever hooks at the end, catching in grooves in the end wall
   (options/battery_box_hooks.py, modelled and compared: `aicad compare parts/battery_box.py --option "hooks
   options/battery_box_hooks.py"`). The compare sheet has the numbers: both are 83.3 x 67.8 x 20mm with the same 14 parts, 155.69g
   against 155.90g, no lints either way; the hook lid's beams stand upright on the lid's inside face, so they flex
   across the layers, and its check for the beam's strain fails (1.2% against the 0.4% a beam flexing across the layers
   is allowed, PLA's 0.8% halved: 38 of 39 checks pass, the chosen one 41 of 41), where the detent's lip walls flex
   along the layers at 0.14%. Chosen: the detent, the only one of the two whose snap lies in the bed's plane;
3. a 2 x 2 block of cells, a smaller footprint: not modelled, because printed open side up the upper pair of cradles
   would be a roof of about 30mm between the walls, three times the 10mm bridge designing-for-fdm allows, and
   printed with supports it is not a tool-free box; the flat row prints with no support;
4. a lid on screws into heat-set inserts: a durable box, but it needs a screwdriver and the user asked for none.

The load: free-standing. The case stands on the floor of whatever it is tucked into, and nothing hangs from it or bears
on it but its own contents: the cells, 90g, rest in the cradles. No port states a load (aicad reads a cradle's curved face
as loaded across the layers, a false alarm for a box standing on its bed). The springs push the cells along their length,
against the bulkheads, and the lid's pads rest on the cells' tops: nothing is carried across a joint.

The design for FDM, rule by rule (designing-for-fdm):
- orientation: the case prints open side up, its floor flat on the bed, every wall upright; the lid prints plate down,
  its outside face on the bed, lip and pads standing up. The box is modelled as it prints, +z up, print_direction +z. The
  snap flexes along the layers: the lid's long lip walls (1.6mm, four lines) are beams of about 70mm fixed at the lip's
  corners; they bend about a vertical axis, so the strain lies in the layer plane;
- no wall is thinner than 1.6mm and the walls are uniform (2.4mm sides and ends, 2mm floor, 3mm bulkheads, 1.2mm land
  between the cradles at the top of their edge);
- no overhang: the cradles are cut down from the top, the contact pockets and wire holes are cut into the bulkheads' upright
  faces (the pockets run up through the top of the bulkheads, so there is no roof; the holes are 2.1mm, under the 5mm round-top limit,
  and the wire exit hole is 3.9mm), the detent grooves and bumps have 45deg sides;
- hollow: the case is a block with pockets cut down from the top (bays 2mm above the bed, cradles), not a Shell;
- bed edges: a 0.5mm chamfer round the case's bottom and the lid's outside face.

Departures from a skill's convention, and why:
- designing-for-fdm, flex: the snap is not a tapered cantilever with a root fillet half its thickness: it is the lip's long
  walls flexing as beams fixed at their ends, with an 0.8mm fillet in the lip's inside root, half its 1.6mm thickness; the
  snap has no free end to taper. The strain is in the check below;
- designing-for-fdm, walls: the web of the case's side wall above the detent groove is 1.25mm, the lid's lip is 1.6mm: all
  at least the 1.2mm min_wall; none of them carries a screw, insert or clamp, so the 2mm rule for those does not apply;
- designing-an-object, loads: none stated, free-standing (see above), as its decisions rule for a free-standing object allows;
- the lid's pads touch the cells (0 gap), not crush them: a printed pad cannot be sized to 0.2mm of interference and
  still be a part aicad can check does not collide, so the pad is exactly the cell's top and any play there is the
  printer's tolerance (the cell's radial play in its cradle, 0.15mm, is the larger).
"""
from aicad import Assembly, Box, Chamfer, Datum, Extrude, Fillet, Length, Part, Sketch, check, deg, fit, gap, joint, min_wall, mm, no_interference

# The AA cell, IEC 60086-2 (maximum sizes): 14.5mm across, 50.5mm long over the + nub; the nub's 5.5mm across and
# 1mm tall is typical (not from the standard).
CELL_D = 14.5 * mm
CELL_L = 50.5 * mm
NUB_D = 5.5 * mm
NUB_L = 1.0 * mm
SPRING_L = 4.0 * mm  # a bought-in spring contact compressed by a cell (typical)
COIL_D = 8 * mm
LAND = 1.2 * mm
PLATE_T = 0.4 * mm
PLATE_W = 8 * mm
PLATE_H = 8 * mm
WIRE_D = 1.8 * mm
WALL = 2.4 * mm
FLOOR = 2 * mm
BULK = 3 * mm
BAY = 5 * mm
H = 18 * mm
SHELF = 14.5 * mm  # the bulkheads' top, below the lid's lip
LID_T = 2 * mm
LIP_H = 3 * mm
LIP_W = 1.6 * mm
GROOVE_Z = H - LIP_H / 2  # the groove's centre, and (turned over) the bump's
BUMP = 0.6 * mm
GROOVE_D = 0.45 * mm
GROOVE_HALF = 0.45 * mm
WIRE_Z = 12 * mm


def sizes(cradle):
    lc = CELL_L + SPRING_L  # between the bulkheads' faces
    wi = 3 * (cradle + LAND) + cradle + 0.2 * mm
    length = lc + 2 * (BULK + BAY + WALL)
    width = wi + 2 * WALL
    return lc, wi, length, width


def tri(pts):
    p = Sketch.path(start=pts[0])
    for q in pts[1:]:
        p = p.line_to(q)
    return p.close()


class Case(Part):
    detent = True
    cradle: Length = 14.8 * mm
    exit_d: Length = 3.9 * mm
    wire_hole: Length = 2.1 * mm
    groove_len: Length = 44 * mm
    pocket_w: Length = 8.3 * mm
    pocket_h: Length = 8.3 * mm

    def build(self):
        lc, wi, length, width = sizes(self.cradle)
        pitch = self.cradle + LAND
        zc = FLOOR + self.cradle / 2
        ys = [(i - 1.5) * pitch for i in range(4)]
        self.body = Box(length, width, H)
        self.upper = Extrude(Sketch.rect(length - 2 * WALL, wi).on(self.body.top), H - SHELF, cut=True)
        self.bay = Extrude(Sketch.rect(lc, wi).on(self.body.top), H - zc, cut=True)
        for s, name in ((-1, "bay_l"), (1, "bay_r")):
            self.add(name, Extrude(Sketch.rect(BAY, wi).on(self.body.top, offset=(s * (lc / 2 + BULK + BAY / 2), 0 * mm)),
                                   H - FLOOR, cut=True))
        # a cut goes against its plane's n: the cradles from the left face, +x
        self.cradle_plane = Datum.frame(at=(-lc / 2, 0 * mm, zc), normal="-x")
        for i, y in enumerate(ys):
            self.add(f"cradle_{i}", Extrude(Sketch.circle(self.cradle / 2).on(self.cradle_plane, offset=(y, 0 * mm)), lc, cut=True))
        # the contacts' pockets and the wires' holes, into each bulkhead (n out of the cavity face: the cut goes into it)
        self.left_face = Datum.frame(at=(-lc / 2, 0 * mm, zc), normal="+x")
        self.right_face = Datum.frame(at=(lc / 2, 0 * mm, zc), normal="-x")
        for side, plane in (("l", self.left_face), ("r", self.right_face)):
            for i, y in enumerate(ys):
                self.add(f"pocket_{side}{i}", Extrude(Sketch.rect(self.pocket_w, self.pocket_h + 8 * mm).on(plane, offset=(y, 4 * mm)), PLATE_T, cut=True))
                self.add(f"wire_{side}{i}", Extrude(Sketch.circle(self.wire_hole / 2).on(plane, offset=(y, WIRE_Z - zc)), BULK + 0.5 * mm, cut=True))
        # the wires out: through the left end wall, from the outside
        self.exit_plane = Datum.frame(at=(-length / 2, 0 * mm, 8 * mm), normal="-x")
        self.exit = Extrude(Sketch.circle(self.exit_d / 2).on(self.exit_plane), WALL + 0.5 * mm, cut=True)
        if self.detent:
            # the detent grooves in the side walls, 45deg sides, along x about the middle (the plane's u is -y)
            self.groove_plane = Datum.frame(at=(-self.groove_len / 2, 0 * mm, 0 * mm), normal="-x")
            zg = GROOVE_Z
            for s, name in ((-1, "groove_f"), (1, "groove_b")):
                u0, u1 = s * (wi / 2 - 0.2 * mm), s * (wi / 2 + GROOVE_D)
                self.add(name, Extrude(tri([(u0, zg - GROOVE_HALF - 0.2 * mm), (u1, zg), (u0, zg + GROOVE_HALF + 0.2 * mm)])
                                       .on(self.groove_plane), self.groove_len, cut=True))
        self.chamfer = Chamfer(0.5 * mm, edges_of=self.body.bottom)
        self.rim = Datum.offset(self.origin, H)
        self.port("rimport", self.rim)
        self.port("inside_front", self.upper.side["-v"])  # the wall the lid's lip clears
        self.port("inside_back", self.upper.side["+v"])

    def checks(self):
        yield min_wall()


class Lid(Part):
    cradle: Length = 14.8 * mm
    lip_gap: Length = 0.25 * mm
    bump_len: Length = 40 * mm
    detent = True

    def build(self):
        lc, wi, length, width = sizes(self.cradle)
        pitch = self.cradle + LAND
        lx = length - 2 * WALL - 2 * self.lip_gap
        ly = wi - 2 * self.lip_gap
        self.plate = Box(length, width, LID_T)
        self.tab = Box(24 * mm, LID_T, 8 * mm).on(self.plate.left)
        self.lip = Box(lx, ly, LIP_H).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(lx - 2 * LIP_W, ly - 2 * LIP_W).on(self.lip.top), LIP_H, cut=True)
        self.root = Fillet(0.8 * mm, edges_of=self.lip_pocket.end)  # the lip's inside root: half its thickness
        if self.detent:
            self.bump_plane = Datum.frame(at=(-self.bump_len / 2, 0 * mm, 0 * mm), normal="+x")
            zb = LID_T + LIP_H / 2
            for s, name in ((-1, "bump_f"), (1, "bump_b")):
                y0 = s * ly / 2
                self.add(name, Extrude(tri([(y0, zb - BUMP), (y0 + s * BUMP, zb), (y0, zb + BUMP)]).on(self.bump_plane),
                                       self.bump_len))
        for i in range(4):
            self.add(f"pad_{i}", Box(8 * mm, 8 * mm, H - FLOOR - CELL_D).on(self.plate.top, offset=(0 * mm, (i - 1.5) * pitch)))
        self.chamfer = Chamfer(0.5 * mm, edges_of=self.plate.bottom)
        self.port("seat", self.plate.top)
        self.port("lip_front", self.lip.front)
        self.port("lip_back", self.lip.back)
        for i in range(4):
            self.port(f"pad_{i}_face", getattr(self, f"pad_{i}").top)

    def checks(self):
        yield min_wall()


class Cell(Part):
    process = "none"
    material = "alkaline_aa"

    def build(self):
        self.axis = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(Sketch.circle(CELL_D / 2).on(self.axis), CELL_L - NUB_L)
        self.nub_plane = Datum.frame(at=(CELL_L - NUB_L, 0 * mm, 0 * mm), normal="+x")
        self.nub = Extrude(Sketch.circle(NUB_D / 2).on(self.nub_plane), NUB_L)
        self.port("negative", self.body.start)
        self.port("positive", self.nub.end)
        self.port("top", self.body.side)


class Contact(Part):
    process = "none"
    material = "steel"
    spring = False

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.plate = Extrude(Sketch.rect(PLATE_W, PLATE_H).on(self.plane), PLATE_T)
        if self.spring:
            self.coil_plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-x")
            self.coil = Extrude(Sketch.circle(COIL_D / 2).on(self.coil_plane), SPRING_L)
            self.port("tip", self.coil.end)
        else:
            self.port("face", self.plate.start)


class SpringContact(Contact):
    spring = True


N_CELLS = 4
VOLTS = 1.5  # an alkaline AA, nominal
# the jumper wires, each between two contacts at one bulkhead: (side, cell) pairs
LINKS = [(("left", 1), ("left", 2)), (("right", 0), ("right", 1)), (("right", 2), ("right", 3))]
ENDS = (("left", 0), ("left", 3))  # the two wires out


def is_spring(side, i):
    """Cell i has its + at the left when i is even: a flat plate takes the nub there, a spring the flat - end."""
    return (side == "right") == (i % 2 == 0)


class BatteryBox(Assembly):
    case_cls = Case
    lid_cls = Lid

    def build(self):
        cradle = fit(CELL_D, "clearance")
        lc, wi, length, width = sizes(cradle)
        pitch = cradle + LAND
        self.case = self.case_cls(cradle=cradle, wire_hole=fit(WIRE_D, "clearance"), exit_d=fit(2 * WIRE_D, "clearance"),
                         pocket_w=fit(PLATE_W, "clearance"), pocket_h=fit(PLATE_H, "clearance"))
        self.lid = self.lid_cls(cradle=cradle)
        joint(self.case.rimport, self.lid.seat)
        zcell = FLOOR + CELL_D / 2
        for i in range(N_CELLS):
            y = (i - 1.5) * pitch
            if i % 2 == 0:  # + at the left: the nub on the flat plate there, the spring at the right
                self.add(f"cell_{i}", Cell().at(lc / 2 - SPRING_L, y, zcell, turn=180 * deg))
            else:
                self.add(f"cell_{i}", Cell().at(-lc / 2 + SPRING_L, y, zcell))
            for side, x, turn in (("left", -lc / 2, 180 * deg), ("right", lc / 2, 0 * deg)):
                kind = SpringContact if is_spring(side, i) else Contact
                self.add(f"{side}_{i}", kind().at(x, y, zcell, turn=turn))

    def snap_checks(self):
        lc, wi, length, width = sizes(self.case.cradle)
        deflection = BUMP - self.lid.lip_gap  # how far the lip's wall bends in to pass the wall's edge
        span = length - 2 * WALL - 2 * self.lid.lip_gap  # the lip's long wall, between its corners
        strain = 12 * (LIP_W / span) * (deflection / span)  # a beam fixed at both ends, bent at its middle: 12 t d / L^2
        yield check("the bump rides 0.2 to 0.5mm into the groove (typical): it holds, and the lid still comes off by hand",
                    0.2 * mm <= deflection <= 0.5 * mm)
        yield check("the bump's tip clears the groove's bottom: the lid seats on the rim",
                    deflection < GROOVE_D)
        yield check("the lip wall's snap strain, 12 t d / L^2, is under 0.5%, the low end of PLA's 0.5 to 0.8% (typical): "
                    "PETG is tougher, the beam bends along the layers",
                    strain < 0.005)

    def checks(self):
        cells = [getattr(self, f"cell_{i}") for i in range(N_CELLS)]
        yield check(f"{N_CELLS} cells in series give {N_CELLS * VOLTS:.1f}V, about 6V (given)",
                    abs(N_CELLS * VOLTS - 6.0) <= 0.5)
        yield check("every jumper joins a spring contact (-) to a flat one (+): the cells are in series",
                    all(is_spring(*a) != is_spring(*b) for a, b in LINKS))
        yield check("the two wires out are one + and one -",
                    is_spring(*ENDS[0]) != is_spring(*ENDS[1]))
        yield check("each cell has 0.2mm or less of play in its cradle (typical): nothing rattles sideways",
                    (self.case.cradle - CELL_D) / 2 <= 0.2 * mm)
        yield check("the wire hole passes two 1.8mm wires side by side (assumed)",
                    self.case.exit_d >= 2 * WIRE_D)
        yield from self.snap_checks()
        for i, cell in enumerate(cells):
            flat_side = "left" if i % 2 == 0 else "right"
            spring_side = "right" if i % 2 == 0 else "left"
            flat = getattr(self, f"{flat_side}_{i}")
            spring = getattr(self, f"{spring_side}_{i}")
            yield no_interference(self.case, cell)
            yield no_interference(self.lid, cell)
            yield no_interference(self.case, flat)
            yield no_interference(self.case, spring)
            yield gap(cell.positive, flat.face, at_most=0.05 * mm,
                      name=f"cell {i}: its + nub sits on the flat contact: no axial play")
            yield gap(cell.negative, spring.tip, at_most=0.05 * mm,
                      name=f"cell {i}: its - end rests on the compressed spring: held, nothing rattles lengthwise")
            yield gap(getattr(self.lid, f"pad_{i}_face"), cell.top, at_most=0.05 * mm,
                      name=f"cell {i}: the lid's pad rests on it: held down")
        yield no_interference(self.lid, self.case)
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the front wall (typical): it drops in")
        yield gap(self.lid.lip_back, self.case.inside_back, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the back wall (typical): it drops in")


__main_part__ = BatteryBox
