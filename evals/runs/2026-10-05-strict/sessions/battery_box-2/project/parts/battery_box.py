"""A printed box for four AA cells wired in series (about 6V), with a snap-on lid and a hole for the two wires.

Intake:
- purpose: hold four AA cells in series, 4 x 1.5V = about 6V, for a small project (given);
- what it holds: four alkaline AA cells, each at most 14.5mm across and 50.5mm long (IEC 60086-2), about 23g each,
  about 0.1kg in all, lying side by side in one row, the common 4xAA holder layout (assumed);
- the lid: snaps on, so the cells change without tools (given); it is held by two snap tongues and keeps the
  cells from lifting (assumed);
- the wires: one hole in an end wall for the two wires (given); two 22 AWG hook-up wires, 1.6mm each with
  insulation, soldered to the two end terminals (assumed);
- nothing rattles: it is tucked inside something else (given), so the cells, their springs and strips, and the
  lid are all held with no loose play, see "No rattle" below;
- plain or fancy: plain, a square-cornered box, no labels (assumed);
- process and material: FDM, PETG (given); a 0.4mm nozzle, 1.2mm minimum wall, a 220mm bed (assumed);
- fixings: none; the box sits in whatever it is tucked in (assumed);
- bought in (bill of materials, assumed): 4 alkaline AA cells; 4 coil springs, 8mm across, 6mm free, 3mm
  compressed, at the cells' negative ends; 5 nickel-plated steel contact strips 0.4mm thick, 8mm high: three 24mm
  links joining neighbouring cells, two 8mm terminals for the wires; two 22 AWG wires. They are modelled as
  Parts (process "none") so the stack along the cells is measured; the solder joints, the cells' 1mm button nub
  (inside the 50.5mm) and the wires inside the box are not modelled.

Options considered:
1. A lid with two snap tongues (chosen): each tongue is a tapered cantilever cut into the lid's plate, in the
   plate's own plane, so it flexes along the layers; a short leg at its tip carries a 45deg bump that clicks into a
   groove in the box's side wall. Tool-free, PETG, no screws.
2. A lid with a continuous skirt ring and the same bumps (parts/battery_box_ring.py, built and compared with
   `aicad compare parts/battery_box.py --option "ring parts/battery_box_ring.py"`): the whole skirt wall flexes, a
   beam held at both ends, across the layers. The comparison: both are 66.8 x 57.5 x 21.9mm; 134.57g against
   136.482g (the ring's skirt is 1.8mm thick against the tongues' 1.2mm tips); 49 of 49 checks against 46 of 46; the
   ring has 2 allowed port-obstructed warnings (its measuring ports, where its skirt ends butt) and so lists
   mounting-and-bracing too; its skirt flexes across the layers (its strain check, 12 t y / L^2, is held to half the
   tongue's limit). The tongues win on the layers: their flex lies in the bed's plane, and the lid has no extra
   warnings.
3. A sliding lid in grooves (the usual AA holder): not a snap, and it takes a lid taller than the box's wall plus a
   stop; the user asked for a lid that snaps on.
4. A hinged lid: a printed hinge needs a pin or a thin living hinge (PETG fatigue); more parts for nothing.
5. Screws into heat-set inserts: durable but needs a screwdriver; the user asked for no tools.
The cells' layout: one row of four (chosen) against two by two: a 2 x 2 block is smaller in plan but the upper pair
rests on the lower and the series wiring crosses; a flat row is the common holder and prints without support.

How it prints (designing-for-fdm):
- the Case prints open side up, its floor on the bed (the largest flat face, print_direction +z): the walls rise
  along the layers and the cells' weight (about 0.1kg) presses the floor flat; the ribs and walls are 1.2 to 2mm,
  about uniform;
- the Lid prints plate down, its outside face on the bed, the pads and legs standing up from the plate;
  the tongues lie in the plate's plane, so they flex along the layers (the flex is in the bed's plane, with a
  root fillet of 1mm, PETG); a 0.5mm chamfer round each bed face against the first layer's flare;
- no allow() anywhere in the main part: the pockets are tapered 50deg so their roofs slope (40deg from vertical),
  the groove and the bump have 45deg-or-steeper flanks, the wire hole is 3.5mm across (a round top up to 5mm
  prints).

No rattle (all measured by gap() or no_interference() in the assembly's checks):
- across: each cell is in a trough 14.8mm wide (fit(14.5mm, "clearance")), 0.15mm to the wall or rib on each side;
- up and down: the lid's four pads, 3mm tall, stand on the cells' tops (0 gap at the largest AA);
- along: each cell has a spring at its negative end, 3mm compressed from 6mm free, pressing it against the strip at
  its positive end; a cell as short as 48.0mm (ANSI C18.1M) is still held, the spring extends to 5.5mm;
- the strips lie flush in pockets in the end walls; the lid's snap legs are 0.3mm clear of the walls with their
  bumps in grooves 0.4mm longer than the bump.
A cell at the low end of IEC's 13.5mm to 14.5mm diameter has up to 1.3mm of side play in its trough: the spring's
friction holds it. Foam or a rubber band round the row would close that; the user may add it.

Departures from a skill's convention, and why:
- designing-for-fdm, hollow: not applicable, the box is a Shell whose floor is a wall like the others;
- designing-for-fdm, flex: the tongue's root is 1.6mm thick and tapers to 1.2mm at the tip (min_wall); its root
  strain, 1.5 t y / L^2, is held to 0.8%, the top of PLA's allowance (the skill gives no PETG number; PETG takes
  more), so the check holds with margin for PETG;
- the lid has no skirt at the box's end walls: the cells' ends reach them and the lid's tongues, bumps and the
  groove's 0.2mm each end locate it along y;
- the wire hole is round, not a teardrop: 3.5mm across is under the 5mm a round top prints at.

The sizes follow from the cell: change Case (cells, cell_d, cell_len, spring) and the lid and the stack follow.
"""
import math

from aicad import (Angle, Assembly, Box, Chamfer, Cylinder, Datum, Extrude, Holes, Length, Part, Shell, Sketch, check, deg,
                   fit, gap, joint, min_wall, mm, no_interference)

AA_D = 14.5 * mm  # an AA cell's largest diameter (IEC 60086-2)
AA_L = 50.5 * mm  # and its largest length, button to base
AA_L_MIN = 48.0 * mm  # the shortest a cell may be (ANSI C18.1M): the spring takes up the difference
SPRING_FREE = 6 * mm  # the coil spring's free length (typical for an AA holder; bought in)
WIRE_D = 1.6 * mm  # two hook-up wires, 22 AWG with insulation (assumed)
MAX_STRAIN = 0.8 / 100  # a snap's root strain: the top of PLA's 0.5 to 0.8%, so PETG has margin (typical)


class Cell(Part):
    """One AA cell, bought in, lying along y (its axis through the part's origin)."""
    process = "none"
    material = "alkaline"
    d: Length = AA_D
    length: Length = AA_L

    def build(self):
        self.axis = Datum.frame(normal="+y")
        self.body = Extrude(Sketch.circle(self.d / 2).on(self.axis), self.length)
        self.port("side", self.body.side)
        self.port("front_end", self.body.start)  # its end at the lower y
        self.port("back_end", self.body.end)


class Spring(Part):
    """The coil spring at a cell's negative end, compressed, lying along y."""
    process = "none"
    material = "steel"
    d: Length = 8 * mm
    length: Length = 3 * mm

    def build(self):
        self.axis = Datum.frame(normal="+y")
        self.coil = Extrude(Sketch.circle(self.d / 2).on(self.axis), self.length)
        self.port("root", self.coil.start)  # the end at the lower y
        self.port("tip", self.coil.end)


class Strip(Part):
    """A nickel-plated steel contact strip, thin along y."""
    process = "none"
    material = "steel"
    length: Length = 24 * mm
    thickness: Length = 0.4 * mm
    height: Length = 8 * mm

    def build(self):
        self.plate = Box(self.length, self.thickness, self.height)
        self.port("inner", self.plate.back if self.at_front else self.plate.front)  # the face toward the cells

    at_front = True  # on the front wall: its inner face is the +y one


class BackStrip(Strip):
    """A strip on the back wall."""
    at_front = False


class Case(Part):
    """The tub, printed open side up: a floor, four troughs split by ribs, two contact pockets in each end wall,
    a hole for the wires and a groove in each side wall for the lid's snaps."""
    process = "fdm"
    material = "petg"
    cells: int = 4
    cell_d: Length = AA_D
    cell_len: Length = AA_L
    spring: Length = 3 * mm  # a cell's spring, compressed
    rib: Length = 1.2 * mm  # between two troughs: the project's min_wall
    wall: Length = 2 * mm
    floor: Length = 2 * mm
    headroom: Length = 3 * mm  # above the cells' tops: the lid's pads and snap legs stand in it
    rib_h: Length = 10 * mm  # the ribs rise a little past the cells' axes, so a cell drops in between two
    strip_t: Length = 0.4 * mm
    strip_w: Length = 8 * mm  # a contact strip's width, across one cell's end
    strip_h: Length = 8 * mm
    wire_d: Length = 1.6 * mm  # one hook-up wire, with its insulation
    wire_z: Length = 16 * mm  # the wire hole's centre above the bed
    snap_depth: Length = 0.6 * mm  # a groove in a side wall
    snap_base: Length = 1.4 * mm  # across the groove's mouth: 45deg-ish flanks
    snap_taper: Angle = 50 * deg  # the strip pockets' walls, from the depth direction
    snap_len: Length = 6.4 * mm  # along y: the bump's length and 0.2mm each end

    def trough(self):
        return fit(self.cell_d, "clearance")

    def pitch(self):
        return self.trough() + self.rib

    def inner_w(self):
        return self.cells * self.trough() + (self.cells - 1) * self.rib

    def inner_d(self):
        return self.cell_len + self.spring

    def height(self):
        return self.floor + self.cell_d + self.headroom

    def build(self):
        h = self.height()
        self.body = Box(self.inner_w() + 2 * self.wall, self.inner_d() + 2 * self.wall, h)
        self.cavity = Shell(self.body.top, self.wall)
        floor = self.cavity.inner(self.body.bottom)  # n +z, u +x, v +y, at the floor's centre
        n = self.cells
        xs = [(i - (n - 2) / 2) * self.pitch() for i in range(n - 1)]
        self.ribs = Box(self.rib, self.inner_d(), self.rib_h).on(floor).at_each([(x, 0 * mm) for x in xs])
        # the contact strips sit flush in pockets in the end walls: a cell's end touches the strip, not the wall.
        # Two datums on the end walls' inner faces (a face's own origin moves as pockets are cut from it): the
        # front one n +y, u -x, v +z; the back one n -y, u +x, v +z; a cut runs against n, into the wall.
        d2 = self.inner_d() / 2
        self.front_plane = Datum.frame(at=(0 * mm, -d2, 0 * mm), normal="+y")
        self.back_plane = Datum.frame(at=(0 * mm, d2, 0 * mm), normal="-y")
        zc = self.floor + self.cell_d / 2  # the cells' axes
        w, p = self.strip_w, self.pitch()
        span = p + w  # a link between two neighbouring cells
        # tapered 50deg, so the pocket's roof slopes (40deg from vertical) and prints without support: drawn at the
        # mouth, `inset` larger each side than the strip it shrinks to at its floor
        inset = self.strip_t * math.tan(math.radians(self.snap_taper / deg))
        pocket = lambda plane, u, width: Extrude(
            Sketch.rect(width + 2 * inset, self.strip_h + 2 * inset).on(plane, offset=(u, zc)),
            self.strip_t, taper=self.snap_taper, cut=True)
        self.pocket_f_a = pocket(self.front_plane, 1.5 * p, w)  # the terminal at cell 0 (x = -1.5p; u = -x)
        self.pocket_f_b = pocket(self.front_plane, 0 * mm, span)  # the link between cells 1 and 2
        self.pocket_f_c = pocket(self.front_plane, -1.5 * p, w)  # the terminal at cell 3
        self.pocket_b_a = pocket(self.back_plane, -p, span)  # the link between cells 0 and 1 (x = -p)
        self.pocket_b_b = pocket(self.back_plane, p, span)  # the link between cells 2 and 3
        # one hole for the two wires through the front wall, above the ribs
        self.wires = Extrude(Sketch.circle(fit(2 * self.wire_d, "clearance") / 2).on(self.front_plane, offset=(0 * mm, self.wire_z)),
                             self.wall + 1 * mm, cut=True)
        # a groove in each side wall for the lid's snap bumps: a 45deg-ish triangle across x and z, along y.
        # Datum.frame(normal="+y"): n +y, u -x, v +z; the left wall's inner face is at u = +inner_w/2.
        zg = h - self.headroom / 2  # the snap legs' middle
        w2 = self.inner_w() / 2
        self.groove_plane = Datum.frame(at=(0 * mm, self.snap_len / 2, 0 * mm), normal="+y")  # a cut runs against n
        for s, name in ((1, "left"), (-1, "right")):
            tri = (Sketch.path(start=(s * w2, zg - self.snap_base / 2))
                   .line_to((s * (w2 + self.snap_depth), zg)).line_to((s * w2, zg + self.snap_base / 2)).close())
            self.add(f"groove_{name}", Extrude(tri.on(self.groove_plane), self.snap_len, cut=True))
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.bottom)  # the face on the bed: against elephant's foot
        self.port("rib_0_left", self.ribs[0].left)  # the face that guides the first cell
        self.port("rim", self.cavity.rim)
        self.port("inside_left", self.cavity.inner(self.body.left))
        self.port("inside_right", self.cavity.inner(self.body.right))
        self.port("cells_rest", floor, load="down")  # the cells rest on it

    def checks(self):
        yield min_wall()
        play = self.trough() - AA_D
        yield check("each trough is 0.2mm or more wider than the largest AA, 14.5mm (typical printer allowance)",
                    play >= 0.2 * mm)
        yield check("and 0.5mm or less wider, so a cell cannot rattle sideways (typical)", play <= 0.5 * mm)
        yield check("the spring still has 0.4mm of compression left when the cell is the shortest AA, 48.0mm (typical)",
                    SPRING_FREE - (self.spring + (AA_L - AA_L_MIN)) >= 0.4 * mm)
        yield check("the wire hole takes two 1.6mm wires side by side (22 AWG, assumed)",
                    fit(2 * self.wire_d, "clearance") >= 2 * WIRE_D)
        yield check("and is round up to 5mm across, which prints without a teardrop",
                    fit(2 * self.wire_d, "clearance") <= 5 * mm)
        yield check("the wire hole clears the ribs' tops: the ribs are no taller than its lower edge",
                    self.wire_z - fit(2 * self.wire_d, "clearance") / 2 >= self.floor + self.rib_h)
        yield check("the ribs reach 2.5mm past the cells' axes so a cell cannot climb out sideways (assumed), and stop "
                    "below the cells' tops so the lid's pads reach them",
                    self.cell_d / 2 + 2.5 * mm <= self.rib_h < self.cell_d)


class Lid(Part):
    """A plate with two snap tongues cut into it, printed plate down (its outside face on the bed). Each tongue is a
    tapered cantilever in the plate's own plane, so it flexes along the layers; a short leg at its tip stands up
    from the plate (down into the box, in use) and carries a 45deg bump that clicks into the box's groove."""
    process = "fdm"
    material = "petg"
    width: Length = 66.8 * mm
    depth: Length = 57.5 * mm
    inner_w: Length = 62.8 * mm  # the box's cavity: the legs stand inside it
    thickness: Length = 2.4 * mm
    zone: Length = 3 * mm  # the legs' and the pads' height: the box's headroom above the cells
    gap: Length = 0.3 * mm  # leg to wall
    cells: int = 4
    pitch: Length = 16 * mm  # between two cells' axes
    pad_w: Length = 6 * mm
    pad_l: Length = 20 * mm
    root_t: Length = 1.6 * mm  # the tongue's thickness at its root and at its tip: tapered
    tip_t: Length = 1.2 * mm
    tongue_l: Length = 13 * mm
    slot_w: Length = 2 * mm
    root_r: Length = 1.0 * mm  # the root fillet: over half the root's thickness, and the 1mm of an inside corner
    leg_l: Length = 6 * mm
    bump: Length = 0.8 * mm
    bump_base: Length = 1.7 * mm

    def build(self):
        t = self.thickness
        x_leg = self.inner_w / 2 - self.gap  # the legs' outer faces
        self.plate = Box(self.width, self.depth, t)
        xs = [(i - (self.cells - 1) / 2) * self.pitch for i in range(self.cells)]
        self.pads = Box(self.pad_w, self.pad_l, self.zone).on(self.plate.top).at_each([(x, 0 * mm) for x in xs])
        yt = self.leg_l / 2  # the leg, at the tongue's tip, is centred on y = 0, over the box's groove
        y0 = yt - self.tongue_l
        zc = t + self.zone / 2
        xe = self.width / 2 + 1 * mm  # the cut runs out past the plate's edge
        for s, name in ((1, "a"), (-1, "b")):
            self.add(f"leg_{name}", Box(self.tip_t, self.leg_l, self.zone).on(
                self.plate.top, offset=(s * (x_leg - self.tip_t / 2), yt - self.leg_l / 2)))
            plane = self.add(f"bump_plane_{name}", Datum.frame(at=(0 * mm, yt - self.leg_l, 0 * mm), normal="+y"))
            tri = (Sketch.path(start=(-s * x_leg, zc - self.bump_base / 2))
                   .line_to((-s * (x_leg + self.bump), zc)).line_to((-s * x_leg, zc + self.bump_base / 2)).close())
            self.add(f"bump_{name}", Extrude(tri.on(plane), self.leg_l))
        for s, name in ((1, "a"), (-1, "b")):
            r_in = x_leg - self.root_t - self.slot_w
            cut = (Sketch.path(start=(s * xe, y0)).line_to((s * xe, yt + self.slot_w))
                   .line_to((s * r_in, yt + self.slot_w)).line_to((s * r_in, y0))
                   .line_to((s * (x_leg - self.root_t), y0)).fillet(self.root_r)
                   .line_to((s * (x_leg - self.tip_t), yt)).line_to((s * x_leg, yt))
                   .line_to((s * x_leg, y0)).fillet(self.root_r).close())
            self.add(f"tongue_{name}", Extrude(cut.on(self.plate.top), t, cut=True))
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)  # the face on the bed: against elephant's foot
        self.port("seat", self.plate.top)  # the face that rests on the box's rim
        self.port("pad_tops", self.pads.top)  # the pads' faces that press on the cells
        # each leg's inner face (its outer face carries the bump): the leg clears the wall by `gap` beyond its thickness
        self.port("leg_a_in", self.leg_a.left)
        self.port("leg_b_in", self.leg_b.right)

    def checks(self):
        yield min_wall()
        y = self.bump - self.gap  # how far a bump must flex its tongue to pass the wall
        yield check("a tongue's root strain, 1.5 t y / L^2, stays within 0.8% (PLA's top; PETG has more)",
                    1.5 * (self.root_t / self.tongue_l) * (y / self.tongue_l) <= MAX_STRAIN)
        yield check("a tongue's root fillet is 1mm or more and half its root thickness or more (typical)",
                    self.root_r >= max(1 * mm, self.root_t / 2) - 1e-6 * mm)
        yield check("a tongue tapers: thinner at its tip than at its root, and not under min_wall (1.2mm)",
                    1.2 * mm <= self.tip_t < self.root_t)
        yield check("a bump flank is 45deg or steeper from the plate's plane, so it prints without support",
                    self.bump_base / 2 >= self.bump - 1e-6 * mm)


class BatteryBox(Assembly):
    lid_class = Lid  # an option swaps the lid (parts/battery_box_ring.py)

    def build(self):
        self.case = Case()
        c = self.case
        p = c.pitch()
        yf = -c.inner_d() / 2  # the front wall's inner face
        zc = c.floor + AA_D / 2
        for k in range(4):
            x = (k - 1.5) * p
            odd = k % 2
            self.add(f"cell_{k}", Cell().at(x, yf + (c.spring if odd else 0 * mm), zc))
            self.add(f"spring_{k}", Spring().at(x, yf if odd else yf + AA_L, zc))
        t = c.strip_t
        zb = zc - c.strip_h / 2
        span = p + c.strip_w
        yb = -yf
        for name, kind, x, y, length in (
                ("front_0", Strip, -1.5 * p, yf - t / 2, c.strip_w), ("front_link", Strip, 0 * mm, yf - t / 2, span),
                ("front_3", Strip, 1.5 * p, yf - t / 2, c.strip_w), ("back_01", BackStrip, -p, yb + t / 2, span),
                ("back_23", BackStrip, p, yb + t / 2, span)):
            self.add(f"strip_{name}", kind(length=length, thickness=t, height=c.strip_h).at(x, y, zb))
        self.lid = self.lid_class(width=c.inner_w() + 2 * c.wall, depth=c.inner_d() + 2 * c.wall, inner_w=c.inner_w(),
                       zone=c.headroom, pitch=p)
        joint(c.rim, self.lid.seat)

    def checks(self):
        c, lid = self.case, self.lid
        cells = [getattr(self, f"cell_{k}") for k in range(4)]
        springs = [getattr(self, f"spring_{k}") for k in range(4)]
        for k, cell in enumerate(cells):
            yield no_interference(c, cell, name=f"cell {k} sits in its trough, clear of the case")
            yield no_interference(lid, cell, name=f"cell {k} clears the lid")
        yield no_interference(lid, c)
        # nothing rattles sideways: each cell has 0.15mm to the wall or rib on each side (0.3mm in all)
        yield gap(cells[0].side, c.inside_left, at_least=0.1 * mm, at_most=0.2 * mm,
                  name="cell 0 to the side wall: 0.1 to 0.2mm, so it cannot shuttle")
        yield gap(cells[0].side, c.rib_0_left, at_least=0.1 * mm, at_most=0.2 * mm,
                  name="cell 0 to the first rib: 0.1 to 0.2mm")
        # nothing rattles up and down: the lid's pads rest on the cells' tops
        for k, cell in enumerate(cells):
            yield gap(lid.pad_tops, cell.side, at_most=0.2 * mm,
                      name=f"the lid's pad holds cell {k} down: at most 0.2mm from its top")
        # nothing rattles along its length: each cell and its spring are held between two strips
        ends = {0: ("front_0", "back_01"), 1: ("front_link", "back_01"), 2: ("front_link", "back_23"),
                3: ("front_3", "back_23")}
        for k, (cell, spring) in enumerate(zip(cells, springs)):
            f, b = (getattr(self, f"strip_{n}") for n in ends[k])
            if k % 2:  # negative end at the front: spring in front
                yield gap(spring.root, f.inner, at_most=0.05 * mm, name=f"cell {k}'s spring rests on its strip")
                yield gap(spring.tip, cell.front_end, at_most=0.05 * mm, name=f"cell {k}'s spring presses its end")
                yield gap(cell.back_end, b.inner, at_most=0.05 * mm, name=f"cell {k}'s button touches its strip")
            else:
                yield gap(cell.front_end, f.inner, at_most=0.05 * mm, name=f"cell {k}'s button touches its strip")
                yield gap(cell.back_end, spring.root, at_most=0.05 * mm, name=f"cell {k}'s spring presses its end")
                yield gap(spring.tip, b.inner, at_most=0.05 * mm, name=f"cell {k}'s spring rests on its strip")
        thick = lid.tip_t  # a leg's inner face to the wall is its thickness plus the clearance of its outer face
        yield gap(lid.leg_a_in, c.inside_left, at_least=thick + 0.2 * mm, at_most=thick + 0.3 * mm,
                  name="a snap leg is 0.2 to 0.3mm clear of the side wall (read from its inner face)")
        yield gap(lid.leg_b_in, c.inside_right, at_least=thick + 0.2 * mm, at_most=thick + 0.3 * mm,
                  name="the other snap leg is 0.2 to 0.3mm clear of its wall")
        for name in ("front_0", "front_link", "front_3", "back_01", "back_23"):
            yield no_interference(getattr(self, f"strip_{name}"), c, name=f"strip {name} lies flush in its pocket")
        links = [n for n in ("front_0", "front_link", "front_3", "back_01", "back_23")
                 if getattr(self, f"strip_{n}").length > c.strip_w]
        yield check("four cells in series: three link strips between neighbours, so 4 x 1.5V = 6V (given: about 6V)",
                    len(cells) == 4 and len(links) == len(cells) - 1)
        yield check("the groove is deeper than the bump reaches past the wall, so it seats",
                    c.snap_depth >= lid.bump - lid.gap)


__main_part__ = BatteryBox
