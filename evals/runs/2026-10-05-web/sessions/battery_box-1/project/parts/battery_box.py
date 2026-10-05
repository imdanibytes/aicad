"""A printed battery box for four AA cells in series, with a snap-on lid.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hold four AA cells wired in series, about 6V, for a small project;
  the lid snaps on, so the cells change without tools; a hole lets the two
  wires out; nothing rattles, since it is tucked inside something else (given);
- what it holds: four AA cells, 23g each, 92g in all (assumed: alkaline or
  NiMH, IEC R6 / ANSI 15, up to 14.5 x 50.5mm; four in one row is the
  conventional 4 x AA holder, and its two wires leave together at one end);
- 6V (given): 4 x 1.5V alkaline = 6.0V, 4.8V from NiMH (assumed alkaline);
- lid: opens by hand now and then, a PETG snap (assumed: opened often enough
  that the snap strain must stay low);
- no rattle (given), taken as: each cell is held across by webs (0.15mm
  each side), along by a spring contact, and down by a foam pad under the lid
  (assumed: the usual three ways);
- plain or fancy: plain, one case and one lid, no logo, no vents, no mounting
  ears (assumed: it sits loose inside the other box);
- how it is made: fdm, PETG, 0.4mm nozzle, no supports (assumed: the common
  process for a box; PETG because the snaps flex);
- sizes: none given beyond four AA cells; the outside (66.3 x 72 x 21.7mm) follows
  from the cell.

Bill of materials (bought in; named, and modelled only where said):
- 4 x AA cells, 14.5 x 50.5mm largest (modelled: `Cell`, process none);
- 5 x battery contact strips, 0.25mm nickel-plated spring steel (modelled:
  `Contact`, process none): 3 bridges that join two neighbouring cells (a flat
  plate for the + button of one, a coil spring for the flat - end of the other),
  and 2 singles that carry the wires (one spring, - end of cell 1; one plate,
  + end of cell 4). Each stands in a slit in the floor, 1mm deep, and is
  pressed to the wall by its cell. A coil spring is modelled as its compressed
  envelope, 3.5mm long and 8mm across;
- 1 x 4.5mm closed-cell foam sheet, 58 x 50mm, stuck under the lid (not
  modelled; the foam check in `checks()` computes its squeeze);
- 2 x 22 AWG hook-up wire, 1.7mm over the insulation, soldered to the two
  wired strips' legs in the wire bay and led out through the wire hole;
- a drop of cyanoacrylate on each strip's slit if the strips work loose.

Where the numbers come from (public sources):
- CELL_D, CELL_L: an AA cell is up to 14.5mm across and 50.5mm long, 13.7 and
  49.5mm at the least (IEC 60086-2 R6 / ANSI C18 "15";
  https://en.wikipedia.org/wiki/AA_battery); the box is sized for the largest
  and the foam takes up the smallest;
- STRIP_T: battery contacts are 0.010in (0.25mm) nickel-plated spring steel
  (Keystone Electronics, via
  https://www.digikey.com/en/product-highlight/k/keystone/snap-on-aa-and-aaa-battery-contacts);
- WIRE_OD: 22 AWG PVC hook-up wire is 1.7mm over the insulation
  (https://www.lowes.com/pd/Etokfoks-22-awg-electrical-hookup-wire-kit-tinned-copper-pvc-insulated-stranded-6-colors-30-ft-each-od-1-7-mm-for-diy-projects/105639303);
- the snap: a cantilever's root strain is 1.5 * h * Y / L^2 (h the beam's
  thickness at the root, Y its deflection, L its length); PETG allows 3 to 5%
  at the limit and 1.5 to 2% is recommended for a snap used often (PETG_STRAIN
  = 1.5%); the lead-in and return faces 30 to 45deg; the beam bends in the
  XY plane of the print, not across the layers
  (https://filamentfeed.com/article/snap-fit-design-3d-printing-guide-june-2026,
  https://www.fictiv.com/articles/how-to-design-snap-fit-components);
- series wiring: the + of one cell joins the - of the next; four cells in a
  row, turned alternately, are joined by strips at alternate ends, and the two
  free terminals (cell 1 -, cell 4 +) come out at the same end. A commercial
  4 x AA holder is built this way;
- SPRING_C, SPRING_D, SPRING_FREE, FOAM, the walls and webs: assumed, typical
  (no public datasheet gives them for a printed box); each is a named constant
  or a param, and a `check()` or `aicad measure` below shows what it does.

Options considered:
1. a friction lid: two straight lip walls on the plate, each with a bead that
   clicks into the same groove (options/battery_box_bead.py, kept out of
   parts/ so `aicad test` does not build it). `aicad compare parts/battery_box.py
   --option "bead options/battery_box_bead.py"` gives: both 66.3 x 72 x 21.7mm,
   mass 148.2g and 148.7g, 11 parts each, 62/62 checks against 58/59: the bead
   lid fails its strain check, 5.6% against PETG's 1.5%, because a 4mm wall
   standing on the plate is a beam 4mm long (the cells leave no more room), and
   it bends about its root, across the layers;
2. a lid with four snap tongues (chosen): each tongue is a strip of the lid
   plate cut free by slits, 17mm long, lying in the plane of the layers, so
   it flexes along them: root strain 0.47% (the tongue-strain check); the same
   groove;
3. a lid held by screws into inserts: durable, but it needs a screwdriver, which
   the user ruled out ("without tools"); not modelled;
4. the cells in a 2 x 2 block: the two wires leave side by side from one corner
   with no long wire run, but the block is 29.6mm tall, the stack needs a
   divider and contacts between its rows, and a printed 2 x 2 holder is
   less usual than a row; not modelled.
Chosen: 2, a row of four, for the reasons above: no tool, the tongue flexes
where a print is strong, the lid stays a flat plate. The tongues are on the
long sides, over the cells' narrowing tops, so they have room to flex; the
ends of the box have none (the cells reach the end walls).

How the box holds the cells still (nothing rattles):
- across: each cell lies in a lane 14.8mm wide between 1.6mm webs, 0.15mm of
  play each side (measured: `distance(cell_0.side, case.lane0_a)` = 0.15mm);
- along: a spring contact at one end of each cell presses it to a flat plate
  at the other; the zone between the plates is the cell, the spring compressed
  to 3.5mm and the two sheets (54.5mm); a cell 1mm shorter lets the spring out
  1mm of its 4.5mm travel, and still presses it (spring check);
- down: the foam under the lid is squeezed 20% (a 13.7mm cell) to 38% (14.5mm);
- the lid: the foam lifts it until the bumps' upper flanks meet the groove's
  (the groove is 0.3mm lower than the bump, leaving 0.04mm); its bumps' 28mm
  span in a 28.6mm groove stops it sliding along x by more than 0.3mm.

The design for FDM, rule by rule (designing-for-fdm):
- the case prints open side up on its floor face (z = 0), the lid plate down
  with its tongues standing up from the plate; both are modelled as they print
  and [fdm] print_direction is +z; the cells' weight (0.09kg) presses along the
  layers' stacking (compression), so no bending load decides the orientation;
  the box is free-standing and states no load;
- walls: the case 2.4mm all round, the webs 1.6mm, the bulkhead 2mm, the lid
  plate 2mm, tongues 1.2 to 1.8mm: all at or over the project's 1.2mm min_wall;
- the wire hole is 4mm across, under max_round_top (5mm): no teardrop;
- the groove and the bumps have 44deg faces (under 45deg), the strip slits are
  open at the top, the webs stand on the floor: no overhang, no support;
- the bed faces, the case's floor and the lid's plate, have a 0.5mm chamfer
  against the first layer's flare;
- the tongues taper 1.8mm at the root to 1.2mm at the tip, with a 0.9mm fillet
  at the root, in PETG.

Departures from a skill's convention, and why:
- designing-for-fdm / hollow: the case is a `Shell` (floor and walls alike
  2.4mm), not a pocket in a thick base, because its floor is a wall like the
  others;
- designing-an-object / loads: nothing is carried on a port. The box is
  free-standing and its cells ride inside it; a load on the underside is read
  by the load-across-layers lint as pulling the layers apart (it points +z along
  the print), and a load on the cavity floor (a datum, since the bulkhead splits
  its face) lists mounting-and-bracing, which is about brackets, so none is
  stated;
- the lid's tongue clearance (0.3mm) is checked by a param check and
  `aicad measure`, not a `gap()`: the face ports it needs are obstructed by the
  parts that stand on them (the plate, the webs), which the port-obstructed lint
  reads as a misfire, and that lint lists mounting-and-bracing, which is about
  brackets;
- the contact strips stand in slits in the floor, not pockets in the wall, since
  a pocket's flat roof would be an overhang."""
from aicad import (
    Assembly, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Shell, Sketch, check, deg, fit, gap, joint,
    min_wall, mm, no_interference,
)


# ---- numbers from the public sources above (each a named constant) ----------------------------------------
CELL_D = 14.5 * mm  # AA, largest: IEC R6 / ANSI 15 (en.wikipedia.org/wiki/AA_battery: 13.7 to 14.5mm)
CELL_L = 50.5 * mm  # AA with the + button, largest (same page: 49.5 to 50.5mm)
STRIP_T = 0.25 * mm  # battery contact sheet, 0.010in spring steel (Keystone, digikey.com product highlight)
WIRE_OD = 1.7 * mm  # 22 AWG PVC hook-up wire over the insulation (lowes.com listing: OD 1.7mm)
SPRING_C = 3.5 * mm  # a coil spring contact compressed against the - end (assumed: 8mm free, 3 to 4 left)
SPRING_D = 8.0 * mm  # the spring's coil (assumed), bigger than the 7mm minimum flat - terminal
FOAM = 4.5 * mm  # closed-cell foam sheet stuck under the lid (assumed): squeezed 20 to 38% by 13.7 to 14.5mm cells
CELL_D_MIN = 13.7 * mm  # AA, smallest (same page)
CELL_L_MIN = 49.5 * mm
SPRING_FREE = 8.0 * mm  # a coil spring contact's free length (assumed)
PETG_STRAIN = 1.5  # percent; PETG snap, recommended 1.5 to 2% (filamentfeed.com, fictiv.com)


BULK_H = 12.0 * mm  # the bulkhead's height above the floor; the wired strips' flaps lie on its top
PAD = 5.0 * mm  # a contact plate reaches this far past the axis of each cell it serves


def strip_layout(lane_y):
    """The five contact strips of four cells in series, cells 0..3 across y, turned alternately: cell 0 has its
    - at the left end, cell 1 its + there, and so on. Each strip: (end, [lanes it serves], wire?). At the left end:
    cell 0 - (a spring, wired), cells 1 + and 2 - joined, cell 3 + (a plate, wired). At the right end: cells 0 + and
    1 - joined, cells 2 + and 3 - joined."""
    return [("L", [0], True), ("L", [1, 2], False), ("L", [3], True), ("R", [0, 1], False), ("R", [2, 3], False)]


class Cell(Part):
    """One AA cell at its largest, lying along x, its axis through the origin. Bought in."""

    process = "none"
    material = "alkaline_aa"
    d: Length = CELL_D
    length: Length = CELL_L

    def build(self):
        self.axis = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")  # the - end's plane, n +x
        self.body = Extrude(Sketch.circle(self.d / 2).on(self.axis), self.length)
        self.port("side", self.body.side)


class Contact(Part):
    """A battery contact strip standing in a floor slit, cell side +x: a flat plate, one coil spring (optionally),
    and (optionally) a flap over the bulkhead and a leg in the wire bay for a wire. Bought in."""

    process = "none"
    material = "steel"
    width: Length = 26.4 * mm  # across the cells it joins, along y
    height: Length = 13.0 * mm  # from the bottom of its slit to the top of the plate
    sunk: Length = 1.0 * mm  # how far the plate stands in the floor slit
    spring_y: Length = 0 * mm  # the coil spring's centre along y (a 0 spring_d means no spring)
    spring_z: Length = 8.2 * mm  # its axis above the plate's bottom: the cell's axis
    spring_d: Length = 0 * mm
    spring_len: Length = SPRING_C
    tab: Length = 0 * mm  # width of the wire tab (0 = none)
    tab_y: Length = 0 * mm
    bulkhead: Length = 2.0 * mm  # what the flap crosses, from the plate's back
    bay_gap: Length = 0.3 * mm
    leg: Length = 8.0 * mm

    def build(self):
        t = STRIP_T
        self.plate = Box(t, self.width, self.height)
        if self.spring_d > 0 * mm:
            self.spring_at = Datum.frame(at=(t / 2, self.spring_y, self.spring_z), normal="+x")
            self.spring = Extrude(Sketch.circle(self.spring_d / 2).on(self.spring_at), self.spring_len)
        if self.tab > 0 * mm:
            # a flap over the bulkhead's top, from the plate's front face to the leg, and a leg hanging in the bay
            total = t + self.bulkhead + self.bay_gap + t
            self.flap = Box(total, self.tab, t).at(t / 2 - total / 2, self.tab_y, self.height)
            self.leg_plate = Box(t, self.tab, self.leg).at(
                -t / 2 - self.bulkhead - self.bay_gap - t / 2, self.tab_y, self.height + t - self.leg)


class Case(Part):
    """An open box, floor on the bed: a Shell, webs between the cells, a bulkhead that makes the wire bay at the left
    end, slits for the contact strips, a groove in each long wall for the lid's bumps, the wire hole in the left wall."""

    length: Length = 66.3 * mm  # x, outside
    width: Length = 72.0 * mm  # y, outside
    height: Length = 19.7 * mm  # z, outside
    wall: Length = 2.4 * mm
    web: Length = 1.6 * mm  # between the cells, and between the outer cells and the walls
    web_h: Length = 8.0 * mm  # above the floor: past the cells' axis (7.25mm)
    web_gap: Length = 4.0 * mm  # the webs stop this short of the contacts at each end
    slot_d: Length = 14.8 * mm  # the cells' lane width
    bay: Length = 5.0 * mm  # the wire bay's depth, along x
    bulk_t: Length = 2.0 * mm
    bulk_h: Length = BULK_H
    zone: Length = 54.5 * mm  # between the contacts' back faces: a cell, its spring, and two sheets
    strip_slit: Length = 0.55 * mm  # across x: a sheet and 0.3mm
    sunk: Length = 1.0 * mm
    wire_hole_d: Length = 4.0 * mm
    wire_z: Length = 6.0 * mm  # the wire hole's centre above the floor
    groove_d: Length = 0.9 * mm
    groove_z: Length = 2.5 * mm  # the groove's centre below the rim: 0.3mm lower than the lid's bump, so the foam
    # lifts the lid only until the bump's upper flank bears on the groove's (about 0.07mm), and nothing rattles
    groove_len: Length = 28.6 * mm  # the two bumps' span (28mm) and 0.3mm each end
    cells = 4  # a plain attribute: four cells in series

    def build(self):
        w = self.wall
        cav_l, cav_w = self.length - 2 * w, self.width - 2 * w
        x_wall_l, x_wall_r = -cav_l / 2, cav_l / 2
        self.x_L = x_wall_l + self.bay + self.bulk_t  # the bulkhead's face on the cells' side
        self.x_R = x_wall_r  # the right wall's inner face
        self.body = Box(self.length, self.width, self.height)
        self.cavity = Shell(self.body.top, w)
        floor = self.floor_level = Datum.offset(self.origin, w)  # the floor's top, a datum: the bulkhead splits its face
        pitch = self.slot_d + self.web
        self.lane_y = [-cav_w / 2 + self.web + self.slot_d / 2 + k * pitch for k in range(self.cells)]
        # webs: one more than the cells, between and outside them, standing on the floor; they stop short of the contacts
        x_mid = (self.x_L + self.x_R) / 2
        web_len = self.zone - 2 * self.web_gap
        web_y = [-cav_w / 2 + self.web / 2 + k * pitch for k in range(self.cells + 1)]
        self.webs = Box(web_len, self.web, self.web_h).on(floor).at_each([(x_mid, y) for y in web_y])
        # the bulkhead across the cavity, up to bulk_h: the wire bay lies behind it (left)
        self.bulkhead = Box(self.bulk_t, cav_w, self.bulk_h).on(
            floor, offset=(x_wall_l + self.bay + self.bulk_t / 2, 0 * mm))
        # the contact strips stand in slits in the floor: one per strip, against the bulkhead (left) or the right wall
        self.slits = []
        for i, (end, lanes, _wired) in enumerate(strip_layout(self.lane_y)):
            ys = [self.lane_y[k] for k in lanes]
            y_c, wide = (min(ys) + max(ys)) / 2, max(ys) - min(ys) + 2 * PAD
            x_c = self.x_L + self.strip_slit / 2 if end == "L" else self.x_R - self.strip_slit / 2
            self.slits.append(self.add(f"slit_{i}", Extrude(
                Sketch.rect(self.strip_slit, wide + 0.3 * mm).on(floor, offset=(x_c, y_c)), self.sunk, cut=True)))
        # the wire hole through the left wall at y = 0, wire_z above the floor: the hole's v is measured from half the box's
        # height (9.85mm), not from the inner face's own centre (11.09mm): aicad measure of the hole says which
        left_in = self.cavity.inner(self.body.left)  # n +x, u +y, v +z
        self.wire_hole = Holes(self.wire_hole_d, at=[(0 * mm, w + self.wire_z - self.height / 2)]).through(left_in)
        # a groove across each long wall's inside, 44deg faces so it prints without support
        zc = self.height - self.groove_z
        dg = self.groove_d
        self.grooves = []
        for name, s in (("groove_back", 1), ("groove_front", -1)):
            frame = self.add(f"{name}_frame", Datum.frame(at=(self.groove_len / 2, 0 * mm, 0 * mm), normal="+x"))  # a cut runs against n: -x
            y0 = s * cav_w / 2
            pts = [(y0 - s * 0.2 * mm, zc - 1.2 * mm), (y0 + s * dg, zc - 0.05 * mm), (y0 + s * dg, zc + 0.05 * mm),
                   (y0 - s * 0.2 * mm, zc + 1.2 * mm)]
            pts = pts if s > 0 else pts[::-1]  # counterclockwise in (y, z)
            self.grooves.append(self.add(name, Extrude(Sketch.polygon(points=pts).on(frame), self.groove_len, cut=True)))
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.bottom)
        # the faces other parts meet or are measured to
        # the faces of the first lane's two webs, for the cell's side play (lane k lies between webs k and k + 1)
        for k in range(self.cells):
            self.port(f"lane{k}_a", self.webs[k].side["+v"])
            self.port(f"lane{k}_b", self.webs[k + 1].side["-v"])
        self.port("rim", self.cavity.rim)

    def checks(self):
        yield min_wall()


class Lid(Part):
    """A plate with four snap tongues, printed plate down. Each tongue is a strip of the plate and a lip standing on it,
    cut free by slits, lying in the layers' plane so it flexes along them, tapered from root to tip with a root fillet,
    and its bump clicks into the groove in the case's long wall."""

    length: Length = 66.3 * mm
    width: Length = 72.0 * mm
    wall: Length = 2.4 * mm  # the case's wall: the plate overlaps it
    plate: Length = 2.0 * mm
    lip: Length = 4.0 * mm  # the tongue's height above the plate (hangs into the case)
    gap: Length = 0.3 * mm  # the tongue's outer face to the case's inner wall
    t_root: Length = 1.8 * mm
    t_tip: Length = 1.2 * mm
    free: Length = 17.0 * mm  # the free length of a tongue, tip to root
    tip_x: Length = 0.6 * mm  # the tip's distance from the middle (a 1.2mm slit between the two tongues of a side)
    slit_in: Length = 1.2 * mm
    slit_out: Length = 0.8 * mm
    bump: Length = 0.8 * mm
    bump_len: Length = 13.0 * mm
    root_fillet: Length = 0.9 * mm
    groove_z: Length = 2.2 * mm  # the bump's centre below the rim, once the lid is on

    def build(self):
        yi = self.width / 2 - self.wall  # the case's inner wall
        lw = self.tip_x + self.free
        self.body = Box(self.length, self.width, self.plate)
        height = self.plate + self.lip
        zc = self.plate + self.groove_z
        self.tongues = {}
        for name, s in (("back", 1), ("front", -1)):
            y_in, y_out = s * (yi - self.gap - self.t_root - self.slit_in), s * (yi - self.gap + self.slit_out)
            self.add(f"window_{name}", Extrude(
                Sketch.rect(2 * lw, abs(y_out - y_in)).on(self.body.top, offset=(0 * mm, (y_in + y_out) / 2)),
                self.plate, cut=True))
            yo, yr, yt = s * (yi - self.gap), s * (yi - self.gap - self.t_root), s * (yi - self.gap - self.t_tip)
            for d in (1, -1):
                xs, xr, xf = d * self.tip_x, d * lw, d * (lw + 1.5 * mm)
                tongue = self.add(f"tongue_{name}_{'r' if d > 0 else 'l'}", Extrude(
                    Sketch.path(start=(xs, yo)).line_to((xf, yo), key="outer").line_to((xf, yr - s * 1.5 * mm))
                    .line_to((xr, yr - s * 1.5 * mm)).line_to((xr, yr)).fillet(self.root_fillet)
                    .line_to((xs, yt), key="inner").close(key="tip"), height))
                x0 = self.tip_x + 0.4 * mm if d > 0 else -(self.tip_x + 0.4 * mm + self.bump_len)
                frame = self.add(f"bump_frame_{name}_{'r' if d > 0 else 'l'}",
                                 Datum.frame(at=(x0, 0 * mm, 0 * mm), normal="+x"))  # n +x, u +y, v +z
                pts = [(yo - s * 0.2 * mm, zc - 1.2 * mm), (yo + s * self.bump, zc - 0.05 * mm),
                       (yo + s * self.bump, zc + 0.05 * mm), (yo - s * 0.2 * mm, zc + 1.2 * mm)]
                pts = pts if s > 0 else pts[::-1]  # counterclockwise in (y, z)
                self.add(f"bump_{name}_{'r' if d > 0 else 'l'}", Extrude(Sketch.polygon(points=pts).on(frame), self.bump_len))
        self.rim_level = Datum.offset(self.origin, self.plate)  # the plate's face that rests on the rim
        self.port("seat", self.rim_level)
        for face in ("left", "right", "front", "back"):
            self.add(f"bed_edge_{face}", Chamfer(0.5 * mm, edges_between=(self.body.bottom, getattr(self.body, face))))

    def checks(self):
        deflect = self.bump - self.gap  # how far the case's wall pushes a tongue in as the bump passes it
        strain = 1.5 * (self.t_root / self.free) * (deflect / self.free) * 100  # percent, at the root (constant-section formula)
        yield min_wall()
        yield check(f"snap tongue root strain 1.5*h*Y/L^2 = {strain:.2f}% is under PETG's 1.5% (recommended)",
                    strain <= PETG_STRAIN)
        yield check("snap tongue is at least 5 times as long as its root is thick (typical)",
                    self.free >= 5 * self.t_root)
        yield check("snap tongue root fillet is at least half the root thickness (typical)",
                    self.root_fillet >= self.t_root / 2)
        yield check("snap tongue tapers: thinner at the tip than at the root", self.t_tip < self.t_root)


class BatteryBox(Assembly):
    """Everything is sized from the cell: change CELL_D or CELL_L and the case and lid follow."""

    wall: Length = 2.4 * mm
    web: Length = 1.6 * mm
    headroom: Length = 2.5 * mm  # above the cells' lane, to the rim: the lid's foam sits here
    bay: Length = 5.0 * mm
    bulk_t: Length = 2.0 * mm
    cells = 4  # a plain attribute: four cells in series
    lid_class = Lid  # a subclass swaps the lid (options/battery_box_bead.py)

    def build(self):
        slot = self.slot = fit(CELL_D, "clearance")  # the lane: a cell and the project's clearance
        zone = CELL_L + SPRING_C + 2 * STRIP_T  # a cell, its spring at one end, and the two sheets
        cav_l = self.bay + self.bulk_t + zone
        cav_w = self.cells * slot + (self.cells + 1) * self.web
        length, width = cav_l + 2 * self.wall, cav_w + 2 * self.wall
        height = self.wall + slot + self.headroom
        self.case = Case(length=length, width=width, height=height, wall=self.wall, web=self.web, slot_d=slot,
                         bay=self.bay, bulk_t=self.bulk_t, zone=zone)
        self.lid = self.lid_class(length=length, width=width, wall=self.wall)
        joint(self.case.rim, self.lid.seat)
        x_l, x_r = -cav_l / 2 + self.bay + self.bulk_t, cav_l / 2  # the cells' zone, wall to wall
        lanes = [-cav_w / 2 + self.web + slot / 2 + k * (slot + self.web) for k in range(self.cells)]
        z = self.wall + CELL_D / 2
        self.cell = []
        for k, y in enumerate(lanes):  # lane 0, 2: + at the right; lane 1, 3: + at the left
            x = x_r - STRIP_T - CELL_L / 2 if k % 2 == 0 else x_l + STRIP_T + CELL_L / 2
            self.cell.append(self.add(f"cell_{k}", Cell().at(x, y, z)))
        self.contact = []
        for i, (end, ls, wired) in enumerate(strip_layout(lanes)):
            ys = [lanes[k] for k in ls]
            y_c, wide = (min(ys) + max(ys)) / 2, max(ys) - min(ys) + 2 * PAD
            spring_lane = [k for k in ls if (k % 2 == 0) == (end == "L")]  # a - end takes the spring
            sy = ((lanes[spring_lane[0]] - y_c) * (1 if end == "L" else -1)) if spring_lane else 0 * mm
            c = Contact(width=wide, height=BULK_H + 1 * mm,
                        sunk=1 * mm, spring_y=sy, spring_z=1 * mm + CELL_D / 2,
                        spring_d=SPRING_D if spring_lane else 0 * mm, tab=4 * mm if wired else 0 * mm,
                        bulkhead=self.bulk_t)
            if end == "L":
                placed = c.at(x_l + STRIP_T / 2, y_c, self.wall - 1 * mm)
            else:
                placed = c.at(x_r - STRIP_T / 2, y_c, self.wall - 1 * mm, turn=180 * deg)
            self.contact.append(self.add(f"contact_{i}", placed))

    def checks(self):
        yield no_interference(self.lid, self.case)
        for k, cell in enumerate(self.cell):
            yield no_interference(cell, self.case)
            yield no_interference(cell, self.lid)
        for c in self.contact:
            yield no_interference(c, self.case)
            yield no_interference(c, self.lid)
        for i, cell in enumerate(self.cell):
            for j, c in enumerate(self.contact):
                yield no_interference(cell, c)
        # no rattle across: each cell has 0.15mm to each of its two webs
        for k, cell in enumerate(self.cell):
            yield gap(cell.side, getattr(self.case, f"lane{k}_a"), at_least=0.05 * mm, at_most=0.2 * mm)
            yield gap(cell.side, getattr(self.case, f"lane{k}_b"), at_least=0.05 * mm, at_most=0.2 * mm)
        # the lid's tongues clear the case's wall by the lid's gap param (0.2 to 0.3mm is the drop-in rule)
        yield check("the lid's tongues clear the case's wall by 0.2 to 0.3mm (lid.gap, measured in the report)",
                    0.2 * mm <= self.lid.gap <= 0.3 * mm)
        span = 2 * (self.lid.tip_x + 0.4 * mm + self.lid.bump_len)  # the two bumps of a side, end to end
        yield check("the lid cannot slide along x by more than 0.7mm: the groove is the bumps' span plus 0.3mm each end",
                    self.case.groove_len - span <= 0.7 * mm)
        yield check("a bump enters the groove by 0.3 to 0.9mm (bump less the lid's gap, under the groove's depth)",
                    0.3 * mm <= self.lid.bump - self.lid.gap and self.lid.bump - self.lid.gap < self.case.groove_d)
        # six volts: follow the current through the strips from the wired - to the wired +
        chain, lane, end = [], 0, "L"  # lane 0's - is at the left end, on a wired strip
        layout = strip_layout(range(self.cells))
        wired = [(e, ls) for e, ls, w in layout if w]
        assert ("L", [0]) in wired and ("L", [self.cells - 1]) in wired
        for _ in range(self.cells):
            chain.append(lane)
            plus_end = "R" if lane % 2 == 0 else "L"  # even lanes: + at the right
            strip = [ls for e, ls, w in layout if e == plus_end and lane in ls][0]
            nxt = [k for k in strip if k != lane]
            if not nxt:
                break
            lane = nxt[0]
        yield check(f"four cells in series (4 x 1.5V = 6V, 4.8V NiMH): the strips join lanes {chain} in one chain "
                    f"from the left - wire to the left + wire", chain == [0, 1, 2, 3] and lane == 3)
        # the wire hole takes two 22 AWG wires side by side and stays under the round-top limit
        yield check("the wire hole passes two 1.7mm wires side by side with 0.6mm to spare",
                    self.case.wire_hole_d >= 2 * WIRE_OD + 0.6 * mm - 0.001 * mm)
        yield check("the wire hole is round and 5mm or less across, so it needs no teardrop (max_round_top)",
                    self.case.wire_hole_d <= 5 * mm)
        # the spring keeps every cell against its plate: free length minus compressed length is the slack it takes up
        yield check("the springs take up the cells' length tolerance (49.5 to 50.5mm) and stay in preload",
                    SPRING_FREE - SPRING_C > CELL_L - CELL_L_MIN + 1.0 * mm)
        # no rattle up: the foam is squeezed by the largest and the smallest cell
        room_min = self.case.height - self.wall - CELL_D  # rim to the top of the largest cell
        room_max = self.case.height - self.wall - CELL_D_MIN
        squeeze_min, squeeze_max = 1 - room_max / FOAM, 1 - room_min / FOAM
        yield check(f"the {FOAM / mm:.1f}mm foam under the lid is squeezed {squeeze_min * 100:.0f}% (13.7mm cell) to "
                    f"{squeeze_max * 100:.0f}% (14.5mm cell): between 15 and 50%", 0.15 <= squeeze_min and squeeze_max <= 0.5)
        # the lane is the cell plus the project's clearance
        yield check("a lane is the cell plus 0.3mm, so a cell has 0.15mm each side (0.1 to 0.2mm)",
                    abs(self.slot - CELL_D - 0.3 * mm) < 0.001 * mm)


__main_part__ = BatteryBox
