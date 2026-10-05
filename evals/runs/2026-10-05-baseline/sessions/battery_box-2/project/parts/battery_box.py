"""A printed box for four AA cells in series (about 6V), with a snap-in lid and a hole for the two wires.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hold four AA cells wired in series, for about 6V (1.5V x 4), tucked inside another project (given);
- what it carries: four alkaline AA cells, 14.5mm across and 50.5mm long over the button (IEC R6 maxima,
  assumed), about 23g each; nothing hangs on it, nothing stands on it (assumed);
- plain or fancy: plain, one box and one lid, no label, no mounting ears (assumed: it is held by what it is
  tucked in);
- constraints: FDM in PETG (given); the lid snaps on and off by hand, no tools, to change the cells (given); a
  hole for the two wires (given); nothing rattles (given); the cells lie side by side in a row, axes along x
  (assumed: the flat, conventional holder); two 22AWG wires of about 1.8mm over the insulation (assumed); a
  0.4mm nozzle and the project's 0.3mm hole allowance (assumed).

Bill of materials (bought in, named not checked):
- 4 x AA alkaline cells, 14.5 x 50.5mm (modelled as AaCell, process none, so the fit and the mass are real);
- 4 x flat contact plates (the + ends) and 4 x spring contacts (the - ends), nickel-plated steel, pressed into
  the 3.5mm bays at the ends of the cells: a 0.5mm plate and a spring compressed to 3mm; 3 x link strips
  (cells 1 to 2 and 3 to 4 at end B, 2 to 3 at end A). The springs preload every cell against its plate, so a
  cell cannot slide along x or knock in its bay;
- 2 x 22AWG stranded wires, red and black, soldered to the two free contacts (cell 1's - and cell 4's +, both
  at end A) and led out through the wire hole; a knot inside is the strain relief.

Series wiring: the cells alternate (the button at +x, -x, +x, -x: `turn=180deg`), so each link joins unlike ends:
1+ to 2- at B, 2+ to 3- at A, 3+ to 4- at B. The free ends, 1- and 4+, are both at end A (-x), where the wires leave.

No rattle, by part: the cells sit in half-round troughs 0.15mm wider than they are (fit(14.5mm, "clearance")),
0.2mm under the lid, and are preloaded along x by the springs; the lid's two barbs sit in two grooves cut just
0.2mm longer than they are, with 45deg flanks that touch, so the lid cannot move along x, along y or up.

Options considered:
1. a lid that drops into a pocket in the rim, flush with the box, held by two snap tongues cut into the lid's
   own plate, lying in its plane, each with a barb that clicks into a groove in the pocket wall (chosen).
   The tongues flex in the bed's plane, so they bend along the layers; nothing overhangs; the lid is one
   flat plate and the box a plain tub;
2. the same box with a plain drop-in lid, no tongues and no groove, held by friction alone
   (parts/battery_box_friction.py). Modelled and compared: `aicad compare parts/battery_box.py --option
   "friction parts/battery_box_friction.py"` gives 38/38 checks, 140.147g, no lints for the snap lid and 32/32,
   140.324g, no lints for the friction lid: the snap costs 0.18g (the slots) and, in features, 2 grooves in the
   case (Extrude 6 vs 4) and 2 slots, 2 barbs and 4 ramps on the lid (Extrude 5 vs 1, Chamfer 5 vs 1); the
   friction lid retains nothing: with 0.25mm all round it falls off when the box is turned, and the user
   asked for a lid that snaps;
3. a snap hook standing up from the lid and hooking under the rim: it would flex across the layers (a beam
   standing upright in the print), where a print splits; not built;
4. a sliding lid in dovetail rails: tool-free, but the rails' undercuts overhang and the lid needs a stop.
Chosen: 1, for a snap that flexes along the layers, no support, and a flush outline that tucks in anywhere.

Design for FDM (designing-for-fdm), the box and the lid each modelled in the pose they print in (default +z):
- the box: its flat floor on the bed, open side up; the lid: its flat outside face on the bed, so the tongues
  lie in the layers; both have a 0.5mm / 0.4mm chamfer round the bed face (elephant's foot);
- the troughs are the bottom halves of cylinders (they face up); the lid pocket's ledge faces up; the grooves'
  flanks are 45deg, so no flat roof and no allow(); the wire hole is 3.9mm, under the 5mm round-top limit;
- the cells' pocket is one cut from the top that stops 2mm above the bed (a solid floor), not a Shell;
- walls: 2.4mm at the rim, 3.6mm below the ledge, a 2mm floor, ridges between the cells 1.2mm (min_wall);
- the snap, PETG: each tongue is 18mm long, 1.6mm thick at its root and 1.3mm at its tip, its root rounded by
  the slot's 1mm end (over half its thickness, and the 1mm inside fillet of designing-for-fdm `corners`); the
  barb stands 0.6mm out of the edge and the groove takes it; the tongue's strain is checked in Lid.checks(); the lid comes out with a fingernail in the scallop and the notch
  in the rim (both at end B, +x).

Departures from a skill's convention, and why:
- designing-for-fdm `layers`: there is no bend to put in the layers' plane except the snap's, and that lies in
  the plane (the tongues are in the lid's plate); the box carries no load, so there is no load= on any port: it
  is free-standing and the lid is a closure resting on its ledge (designing-an-object `loads`);
- the snap's flanks are 45deg, so it is a detent rather than a hook: it holds by the flanks and the groove's
  length and lifts out by hand; a square catch would need a flat roof in the groove (a bridge) and an allow();
- housing-electronics' lid-on-bosses is not used: the box has no board, and the lid snaps, as the user asked."""
from aicad import (
    Assembly, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, deg, fit, gap, joint, min_wall, mm,
    no_interference,
)

CELLS = 4  # AA cells in a row
CELL_D = 14.5 * mm  # IEC R6 maximum diameter
CELL_L = 50.5 * mm  # over the button
BUTTON_D = 5.5 * mm
BUTTON_H = 1.0 * mm
WIRE_D = 1.8 * mm  # one 22AWG wire over the insulation; two lie side by side in the hole
TONGUE_L = 18 * mm  # the lid's snap tongues, root to tip
BARB_L = 6 * mm  # the barb at each tongue's tip, along x; the groove it clicks into is 0.2mm longer, so it also locates the lid


def poly(points):
    """A closed polygon through the (u, v) points, in order."""
    path = Sketch.path(start=points[0])
    for p in points[1:]:
        path = path.line_to(p)
    return path.close()


class AaCell(Part):
    """An alkaline AA cell, bought in: its axis along x through the origin, the button at +x."""

    process = "none"
    material = "aa_cell"
    d: Length = CELL_D
    body_l: Length = CELL_L - BUTTON_H

    def build(self):
        self.axis = Datum.frame(at=(-CELL_L / 2, 0 * mm, 0 * mm), normal="+x")  # u +y, v +z
        self.body = Extrude(Sketch.circle(self.d / 2).on(self.axis), self.body_l)
        self.button = Extrude(Sketch.circle(BUTTON_D / 2).on(self.body.end), BUTTON_H)
        self.port("neg_end", self.body.start)  # the flat - end, n -x
        self.port("pos_end", self.button.end)  # the button's tip, n +x
        self.port("side", self.body.side)


class Case(Part):
    """The tub: four troughs side by side in one pocket from the top, a ledge for the lid, a groove for its snaps."""

    process = "fdm"
    material = "petg"
    snaps = True  # the lid snaps in: the pocket wall has the groove (the friction option has none)
    wall: Length = 2.4 * mm  # the walls above the ledge
    ledge: Length = 1.2 * mm  # the lid pocket's shelf beyond the cells' pocket, all round
    floor: Length = 2.0 * mm  # solid under the troughs
    ridge: Length = 1.2 * mm  # between two troughs, at the cells' axes: the project's min_wall
    bay: Length = 3.5 * mm  # at each end of the cells: contact plate or spring, and the wires
    hold: Length = 0.2 * mm  # the lid's underside over the cells' tops: a stop, not a gap to rattle in
    lid_t: Length = 2.0 * mm  # the lid's thickness, the pocket's depth
    groove_depth: Length = 0.6 * mm  # the snap groove into the pocket wall
    groove_flat: Length = 0.4 * mm  # its floor's height; its flanks are 45deg
    groove_x: Length = -(TONGUE_L / 2 - BARB_L / 2)  # its centre along x: where the barbs land (the lid turns over)
    groove_len: Length = BARB_L + 0.2 * mm  # a pocket just longer than the barb, so the barbs also hold the lid in x
    notch_w: Length = 14 * mm  # the finger notch in the rim at end B

    def build(self):
        d_t = fit(CELL_D, "clearance")  # the trough: the cell plus the project's allowance
        r_t = d_t / 2
        zc = self.floor + r_t  # the troughs' axes
        pitch = d_t + self.ridge
        W = CELLS * d_t + (CELLS - 1) * self.ridge  # the cells' pocket, across (y)
        Li = CELL_L + 2 * self.bay  # and along (x)
        z_ledge = self.floor + CELL_D + self.hold
        H = z_ledge + self.lid_t
        Wp, Lp = W + 2 * self.ledge, Li + 2 * self.ledge  # the lid pocket
        self.pocket_w, self.pocket_l = Wp, Lp  # (plain numbers for the lid and the assembly)
        self.body = Extrude(Sketch.rect(Lp + 2 * self.wall, Wp + 2 * self.wall), H)

        # the cells' pocket: four half-round troughs, ridges between, cut once from the top, drawn on a plane
        # square to x (n +x, u +y, v +z) at the troughs' axes height
        self.row = Datum.frame(at=(Li / 2, 0 * mm, zc), normal="+x")  # a cut runs against n: back along -x
        top = H - zc + 1 * mm  # overshoot above the rim
        prof = Sketch.path(start=(-W / 2, top)).line_to((-W / 2, 0 * mm), key="wall_left")
        for i in range(CELLS):
            left = -W / 2 + i * pitch
            if i:
                prof = prof.line_to((left, 0 * mm), key=f"ridge_{i}")
            prof = prof.arc_to((left + d_t, 0 * mm), center=(left + r_t, 0 * mm), key=f"trough_{i}")
        prof = prof.line_to((W / 2, top), key="wall_right").close(key="above")
        self.cells = Extrude(prof.on(self.row), Li, cut=True)

        # the lid's pocket in the rim, down to the ledge
        self.lid_pocket = Extrude(Sketch.rect(Lp, Wp).on(self.body.end), self.lid_t, cut=True)

        # the snap groove in each long wall, one pocket for each barb: a trapezoid with 45deg flanks, so no flat roof; the tool starts inside
        # the pocket (air) so it opens cleanly; centred on the lid's mid-thickness
        self.groove_plane = Datum.frame(at=(self.groove_x + self.groove_len / 2, 0 * mm, 0 * mm), normal="+x")
        zg = z_ledge + self.lid_t / 2
        gd, gf = self.groove_depth, self.groove_flat
        mh = gf + 2 * gd  # the groove's mouth height
        for name, s in (("groove_left", -1), ("groove_right", 1)) if self.snaps else ():
            pts = [(s * (Wp / 2 - 0.3 * mm), zg - mh / 2), (s * Wp / 2, zg - mh / 2),
                   (s * (Wp / 2 + gd), zg - gf / 2), (s * (Wp / 2 + gd), zg + gf / 2),
                   (s * Wp / 2, zg + mh / 2), (s * (Wp / 2 - 0.3 * mm), zg + mh / 2)]
            self.add(name, Extrude(poly(pts).on(self.groove_plane), self.groove_len, cut=True))

        # the wire hole through the end wall at end A (-x), at the cells' axes height, sized from two wires side by side
        d_w = fit(2 * WIRE_D, "clearance")
        wall_low = self.wall + self.ledge
        self.wire_hole = Holes(d_w, depth=wall_low + 1 * mm, at=[(0 * mm, zc - H / 2)]).through(self.body.side["-u"])

        # the finger notch in the rim at end B (+x): through the wall, down 1.5mm, so a nail gets under the lid
        self.notch = Extrude(
            Sketch.rect(self.wall + 0.8 * mm, self.notch_w).on(
                self.body.end, offset=(Lp / 2 + (self.wall - 0.5 * mm) / 2 + 0.15 * mm, 0 * mm)),
            1.5 * mm, cut=True)

        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.start)  # elephant's foot
        self.ledge_plane = Datum.offset(self.origin, z_ledge)  # the lid's seat: n +z, at the case's centre
        self.port("lid_seat", self.ledge_plane)
        self.port("bay_a", self.cells.end)  # the inside of the end wall at A (-x): the cut runs from +x back to -x
        self.port("bay_b", self.cells.start)  # and at B (+x)
        self.port("pocket_end", self.lid_pocket.side["+u"])  # the lid pocket's wall at B
        self.port("pocket_end_a", self.lid_pocket.side["-u"])  # and at A

    def checks(self):
        yield min_wall()
        yield check("the troughs hold a cell within 0.2mm each side (no rattle across)",
                    (fit(CELL_D, "clearance") - CELL_D) / 2 <= 0.2 * mm)
        yield check("the ridge between two cells is at least min_wall (1.2mm)", self.ridge >= 1.2 * mm)
        yield check("the contact bay takes a 0.5mm plate and a spring compressed to 3mm (typical)",
                    self.bay >= 3.5 * mm)
        yield check("the floor under the troughs is solid, 2mm or more (typical)", self.floor >= 2 * mm)
        yield check("the wire hole passes two 22AWG wires and stays under the 5mm round-top limit",
                    2 * WIRE_D < fit(2 * WIRE_D, "clearance") <= 5 * mm)




def lid_pocket(case):
    """The lid pocket's (length, width) from a Case's own numbers: the cells' pocket plus the ledge all round."""
    d_t = fit(CELL_D, "clearance")
    return (CELL_L + 2 * case.bay + 2 * case.ledge,
            CELLS * d_t + (CELLS - 1) * case.ridge + 2 * case.ledge)


class Lid(Part):
    """A flat plate that drops into the lid pocket, flush with the rim, printed outside face down. Two snap tongues
    are cut into its own plate, lying in its plane, each with a 45deg barb that clicks into the pocket's groove."""

    process = "fdm"
    material = "petg"  # tough enough to snap: PLA's strain allowance is the lower one
    snaps = True  # two snap tongues (the friction option has none)
    pocket_l: Length = 59.9 * mm  # the pocket it drops into
    pocket_w: Length = 65.2 * mm
    thickness: Length = 2.0 * mm
    gap: Length = 0.25 * mm  # plate edge to pocket wall, each side (0.2 to 0.3mm typical)
    tongue_l: Length = TONGUE_L
    root_t: Length = 1.6 * mm  # the tongue's thickness at its root
    tip_t: Length = 1.3 * mm  # and at its tip: tapered, never under min_wall
    slot_w: Length = 2.0 * mm  # the slot beside the tongue at its root; its round end is the root fillet, r = slot_w/2
    barb: Length = 0.6 * mm  # how far the barb stands out of the plate's edge (the groove's depth)
    tip_gap: Length = 1.0 * mm  # the slot across the tongue's tip
    scallop_r: Length = 5 * mm  # the finger scallop in the edge that lands at end B

    def build(self):
        t = self.thickness
        L, W = self.pocket_l - 2 * self.gap, self.pocket_w - 2 * self.gap
        self.plate = Box(L, W, t)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.plate.bottom)  # elephant's foot, round the outline
        self.floor_plane = Datum.offset(self.origin, 0 * mm)  # the bed face, for the barbs
        self.top_plane = Datum.offset(self.origin, t)  # the face that sits on the ledge, for the cuts
        xr, xt = -self.tongue_l / 2, self.tongue_l / 2
        for name, s in (("tongue_right", 1), ("tongue_left", -1)) if self.snaps else ():
            ye = s * W / 2  # the plate's edge on this side
            # the slot beside the tongue and across its tip, one cut, drawn in (x, y) on the face: its inner edge
            # is straight, its outer edge (the tongue's) slants so the tongue tapers to the tip, its root end is round
            lo = ye - s * (self.root_t + self.slot_w)
            slot = (Sketch.path(start=(xr, lo)).line_to((xt + self.tip_gap, lo))
                    .line_to((xt + self.tip_gap, ye + s * 1 * mm)).line_to((xt, ye + s * 1 * mm))
                    .line_to((xt, ye - s * self.tip_t)).line_to((xr, ye - s * self.root_t))
                    .arc_to((xr, lo), center=(xr, lo + s * self.slot_w / 2), ccw=(s > 0)).close())
            self.add(name, Extrude(slot.on(self.top_plane), t + 0.5 * mm, cut=True))
            # the barb at the tongue's tip: a bar standing out of the edge, chamfered 45deg on both faces
            # so no face overhangs in the print and it rides into the groove
            bar = Extrude(Sketch.rect(BARB_L, self.barb + 0.2 * mm).on(
                self.floor_plane, offset=(xt - BARB_L / 2, ye + s * (self.barb - 0.2 * mm) / 2)), t)
            self.add(name.replace("tongue", "barb"), bar)
            outer = bar.side["+v"] if s > 0 else bar.side["-v"]
            self.add(name.replace("tongue", "ramp_top"), Chamfer(self.barb, edges_between=(bar.end, outer)))
            self.add(name.replace("tongue", "ramp_bed"), Chamfer(self.barb, edges_between=(bar.start, outer)))
        self.scallop = Extrude(
            Sketch.circle(self.scallop_r).on(self.top_plane, offset=(-L / 2, 0 * mm)), t + 0.5 * mm, cut=True)
        self.port("seat", self.plate.top)  # the face that rests on the ledge: a closure, no load
        self.port("end_b", self.plate.left)  # the edge that lands at end B (the lid turns over)
        self.port("end_a", self.plate.right)  # and the one that lands at end A

    def checks(self):
        yield min_wall()
        if not self.snaps:
            return
        y = self.barb  # the deflection to clear the groove, taken as the whole barb (conservative)
        strain = 1.5 * (self.root_t * (y / self.tongue_l)) / self.tongue_l
        yield check("snap tongue: root strain 1.5 t y / L^2 under 0.5% (PLA's lower typical allowance; PETG takes more)",
                    strain < 0.005)
        yield check("snap tongue: length at least 5 times its root thickness (typical)",
                    self.tongue_l >= 5 * self.root_t)
        yield check("snap tongue: tapers, root thicker than tip, the tip not under min_wall (1.2mm)",
                    self.root_t > self.tip_t >= 1.2 * mm)
        yield check("snap tongue: root fillet (slot end radius) at least half its root thickness, and 1mm or more (typical)",
                    self.slot_w / 2 >= self.root_t / 2 and self.slot_w / 2 >= 1 * mm)
        yield check("the barb's height leaves its flat tip at least 0.5mm (two 45deg ramps of the barb's height)",
                    self.thickness - 2 * self.barb >= 0.5 * mm)


class BatteryBox(Assembly):
    """The case, four cells lying in its troughs, and the lid dropped into the rim."""

    case_kind, lid_kind = Case, Lid  # the friction option swaps both (parts/battery_box_friction.py)

    def build(self):
        self.case = self.case_kind()
        Lp, Wp = lid_pocket(self.case)
        d_t = fit(CELL_D, "clearance")
        pitch = d_t + self.case.ridge
        axis = self.case.floor + CELL_D / 2  # a cell rests on the trough's bottom
        for i in range(CELLS):
            # alternate the cells: the button (+) at +x, then -x, +x, -x, so each link joins unlike ends
            self.add(f"cell_{i}", AaCell().at(0 * mm, (i - (CELLS - 1) / 2) * pitch, axis,
                                              turn=(180 if i % 2 else 0) * deg))
        self.lid = self.lid_kind(pocket_l=Lp, pocket_w=Wp, thickness=self.case.lid_t, barb=self.case.groove_depth)
        joint(self.case.lid_seat, self.lid.seat)

    def cells(self):
        return [getattr(self, f"cell_{i}") for i in range(CELLS)]

    def checks(self):
        for i, cell in enumerate(self.cells()):
            yield no_interference(cell, self.case, name=f"cell {i + 1} clears the case")
            yield no_interference(cell, self.lid, name=f"cell {i + 1} clears the lid")
            # each cell's - end faces the wall it is nearest: the bay each end holds a plate or a spring
            neg_wall = self.case.bay_b if i % 2 else self.case.bay_a
            pos_wall = self.case.bay_a if i % 2 else self.case.bay_b
            yield gap(cell.neg_end, neg_wall, at_least=self.case.bay - 0.05 * mm, at_most=self.case.bay + 0.05 * mm,
                      name=f"cell {i + 1}: the - end's bay is 3.5mm (a spring compressed and a plate)")
            yield gap(cell.pos_end, pos_wall, at_least=self.case.bay - 0.05 * mm, at_most=self.case.bay + 0.05 * mm,
                      name=f"cell {i + 1}: the + end's bay is 3.5mm (a plate behind the button)")
            yield gap(cell.side, self.lid.seat, at_least=0.1 * mm, at_most=0.4 * mm,
                      name=f"cell {i + 1}: the lid's underside is 0.1 to 0.4mm over the cell, a stop that does not rattle")
        yield no_interference(self.lid, self.case, name="the lid clears the case")
        yield gap(self.lid.end_b, self.case.pocket_end, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="lid to pocket wall 0.2 to 0.3mm (typical) at end B")
        yield gap(self.lid.end_a, self.case.pocket_end_a, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="lid to pocket wall 0.2 to 0.3mm (typical) at end A")
        # across, each long edge carries a barb in the groove, so no face there can be ported for a gap():
        # the plate's width is the pocket's less the gap each side, from the same numbers
        yield check("lid plate to pocket wall 0.2 to 0.3mm (typical) each long side",
                    0.2 * mm <= self.lid.gap <= 0.3 * mm)
        if self.lid.snaps:
            yield check("the grooves are 0.2mm longer than the barbs and centred on them: the barbs also hold the lid in x",
                        abs(self.case.groove_len - BARB_L - 0.2 * mm) < 0.001 * mm
                        and abs(self.case.groove_x + (self.lid.tongue_l / 2 - BARB_L / 2)) < 0.001 * mm)
        yield check("four 1.5V cells in series give about 6V (given)", CELLS * 1.5 == 6.0)


__main_part__ = BatteryBox
