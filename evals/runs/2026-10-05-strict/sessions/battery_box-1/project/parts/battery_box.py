"""A printed box for four AA cells wired in series (about 6V), with a snap-on lid and a hole for the two wires.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: hold four AA cells for a little project, wired in series so the two wires give about 6V (4 x 1.5V)
  (given);
- what it holds: four AA alkaline cells, each 14.5mm across and 50.5mm long over the + button (assumed: the largest
  IEC R6 size), about 23g each, so about 0.1kg resting on the floor (assumed);
- the lid: snaps on, and comes off by hand to change the cells, no tools (given); a thumb tab on the lid is the
  handle (assumed: the conventional way to lift a snap lid);
- the wires: two, 22 AWG, about 1.6mm across each, leave through one round hole in the end wall (given: "a hole for
  the two wires"; the size assumed);
- nothing rattles, because it is tucked inside something else (given): see "No rattle" below;
- where it goes: tucked inside something else, nothing said about fixing it (given); so it has no fixings and no feet,
  and sits loose or is held by what surrounds it (assumed);
- plain or fancy: plain, one case and one lid (assumed);
- process and material: FDM printed in PETG (given), on a 0.4mm nozzle printer (assumed); PETG is the tougher
  plastic for snaps.

Bought in, not modelled (the bill of materials): four AA cells (the `Cell` part, for the gaps), and a set of
battery contacts: a flat plate at each cell's + end and a spring at its - end, joined in pairs by three link
strips, with a plate and a spring carrying the two wires' solder lugs. aicad's catalog has no battery contact
(`aicad catalog battery` finds nothing), so the model reserves their room (a 0.4mm plate at a cell's + end, a 3.6mm
compressed spring at its - end) and not their shape; the slits that would hold them in the walls are not modelled
either. The cells alternate end for end, so the contacts link each cell's - end to the next one's + end, and the two
free terminals (cell 0's + and cell 3's -) both come to the +x end wall, by the wire hole.

Options considered (aicad compare parts/battery_box.py parts/battery_box_2x2.py):
1. four cells side by side in one row, between 1.2mm dividers (chosen): 64.5 x 67.2 x 23mm with the lid's tab,
   125.8g with the cells, 43 of 43 checks;
2. two rows of two, end to end (parts/battery_box_2x2.py, the same case, lid and snap): 120.2 x 35 x 23mm, 128.4g,
   43 of 43 checks, 2.6g more plastic (a partition and longer walls) for a 120mm long box that no longer fits a
   squarish space, and the series chain's free terminals fall in the middle of the box, so the one wire hole at an
   end (modelled there for comparison only) would not be where the wires are;
3. a lid held by two screws into heat-set inserts: stronger, but it needs a screwdriver (the user asked for none);
   a sliding lid on rails: no snap to flex, but rails to print and a lid with play along them; neither modelled.
Chosen: 1, the conventional 4 x AA holder: the footprint of option 2 within 3% (4334 against 4207mm2), one end
for the wires, no partition, and the same checks.

The snap: each long wall of the lid's lip has a cantilever beam, 24mm long, 1.6mm thick at its root and 1.2mm at
its tip (tapered), with a V tooth 0.7mm proud of the lip near its free end; the box has a V groove along each long
wall's inside, 0.15mm bigger all round than the tooth. The beam lies along x, stands from the bed and bends in the
bed's plane (across y), so its stress runs along the layers. Its root is filleted 0.8mm (half its thickness); the
plate has a slot each side of it and a slit at its tip (the beams are 180deg apart, one rooted at each end). The tooth's
sloping faces are about 35deg from the lip, so both ramps are gentle: it clicks on and lifts off by hand at the tab.
Root strain 1.5 t y / L2 with t 1.6mm, y 0.5mm (the tooth's crest past the box's inner wall) and L 24mm is 0.2%, under
the 0.8% of PLA, the lowest allowance in the skill's numbers (PETG is tougher; a check() states it).

No rattle (given), each said in a check():
- sideways: each cell has 0.2mm a side to its slot's dividers (a gap() of 0.2 to 0.3mm: it drops in, it cannot knock);
- along: the cell's + nub sits 0.4mm from the wall (the contact plate) and its - end 3.6mm (a compressed contact
  spring, 3 to 4mm typical): the spring holds it against the plate;
- up: the cell rests on the floor and two ribs on the lid touch the top of each cell, so the lid holds them down.
  aicad cannot express a crush rib (an interference on purpose fails no_interference), so the ribs just touch;
  printed 0.2 to 0.3mm longer they would press on the cells, which also pulls the tooth tight in its groove.

Printing, rule by rule (designing-for-fdm):
- the case prints open side up on its floor, the 58.5 x 67.2mm bottom face flat on the bed with a 0.5mm chamfer round
  it; the walls and dividers stand up, nothing hangs below the floor, no face overhangs. The cells' 0.1kg
  loads the floor in compression; nothing bends;
- the lid prints plate down, the outside face (the smoothest) flat on the bed with a 0.5mm chamfer round its edge; the
  lip, the ribs and the beams stand up from it: the beams stand on the bed, which makes their bending a bend along
  the layers, in the bed's plane. The slots and slit are vertical cuts, not bridged. The tab and the slot edges
  are not chamfered at the bed (the slot is only 0.8mm wide);
- the case is a solid floor with a pocket cut from the top, not a Shell; walls 2mm, dividers 1.2mm, the beam's
  tip 1.2mm (min_wall); the wire hole is 3.5mm, under the 5mm a round top prints;
- the lip's tip is 4mm long: a longer one meets the cells' rounded shoulders at the end walls.

Departures from a skill's convention, and why: designing-for-fdm asks every bed-face edge chamfered; the slot, slit
and tab edges are not (above). aicad has no battery contact, so those are named, not modelled. The lid is slotted
right through its plate beside each beam, which leaves two 0.8mm slots open into the box (dust is no concern for a
battery box tucked away)."""
from aicad import (
    Assembly, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, deg, fit, gap, joint, min_wall, mm,
    no_interference,
)


def room(cell_l, play, cell_d, div_t, plate_t, spring_len, rows, across):
    """The cavity's inside length (x) and width (y): the cells' slots between dividers, each cell's length with
    its contact plate at one end and its spring at the other."""
    slot = cell_d + 2 * play
    zone = cell_l + plate_t + spring_len
    return rows * zone + (rows - 1) * div_t, across * slot + (across - 1) * div_t


class Cell(Part):
    """An AA cell lying along x, its axis on the part's origin: a body and a button nub on its + end."""

    process = "none"  # bought in
    material = "alkaline_aa"  # defined in project.toml
    diameter: Length = 14.5 * mm  # the largest an AA is (IEC R6: 13.5 to 14.5)
    length: Length = 50.5 * mm  # over the nub (IEC R6: up to 50.5)
    nub_d: Length = 5.5 * mm
    nub_h: Length = 1.0 * mm

    def build(self):
        self.axis = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(Sketch.circle(self.diameter / 2).on(self.axis), self.length - self.nub_h)
        self.nub = Extrude(Sketch.circle(self.nub_d / 2).on(self.body.end), self.nub_h)
        self.port("side", self.body.side)
        self.port("flat_end", self.body.start)
        self.port("nub_end", self.nub.end)


class Case(Part):
    """An open box, floor on the bed: cells in a row of slots between low dividers."""

    process = "fdm"
    material = "petg"
    cell_d: Length = 14.5 * mm
    cell_l: Length = 50.5 * mm
    play: Length = 0.2 * mm  # a cell's room each side in its slot
    div_t: Length = 1.2 * mm
    wall: Length = 2 * mm
    floor: Length = 2 * mm
    plate_t: Length = 0.4 * mm  # the contact plate at a cell's + end
    spring_len: Length = 3.6 * mm  # the contact spring at its - end, compressed
    headroom: Length = 4.5 * mm  # the rim above the cells: the lid's lip and ribs go down into it
    wire_d: Length = 1.6 * mm
    bed_chamfer: Length = 0.5 * mm
    # the lid's tooth and the groove it clicks into
    lip_gap: Length = 0.2 * mm
    tooth_z: Length = 2 * mm  # the tooth's crest below the rim
    tooth_h: Length = 2.4 * mm  # its base
    tooth_p: Length = 0.7 * mm  # how far it stands out of the lip
    slack: Length = 0.15 * mm
    rows = 1  # cells end to end
    across = 4  # cells side by side

    def build(self):
        slot = self.cell_d + 2 * self.play
        inner_l, inner_w = room(self.cell_l, self.play, self.cell_d, self.div_t, self.plate_t, self.spring_len,
                                self.rows, self.across)
        zone = self.cell_l + self.plate_t + self.spring_len
        height = self.floor + self.cell_d + self.headroom
        self.body = Box(inner_l + 2 * self.wall, inner_w + 2 * self.wall, height)
        self.bed_edge = Chamfer(self.bed_chamfer, edges_of=self.body.bottom)  # against the first layer's flare
        self.pocket = Extrude(Sketch.rect(inner_l, inner_w).on(self.body.top), height - self.floor, cut=True)
        # the grooves for the lid's teeth: V channels along x in the long walls' inner faces. The plane is the -x
        # end wall's inside, n -x (u = -y, v = z), and a cut runs against n, along +x
        self.groove_plane = Datum.frame(at=(-inner_l / 2, 0 * mm, 0 * mm), normal="-x")
        zg = height - self.tooth_z
        hb = self.tooth_h / 2 + self.slack
        w = inner_w / 2
        gd = self.tooth_p - self.lip_gap + self.slack
        for name, s in (("groove_p", 1), ("groove_n", -1)):
            self.add(name, Extrude(
                Sketch.path(start=(-s * (w - 0.2 * mm), zg - hb)).line_to((-s * (w + gd), zg), key="lower")
                .line_to((-s * (w - 0.2 * mm), zg + hb), key="upper").close().on(self.groove_plane), inner_l, cut=True))
        self.port("groove_p_catch", self.groove_p.side["upper"])
        self.port("groove_n_catch", self.groove_n.side["upper"])
        # dividers between the slots (up to the cells' axes), and a partition between rows
        pitch = slot + self.div_t
        div_len = self.cell_l - 12 * mm
        poses = []
        for r in range(self.rows):
            xc = -inner_l / 2 + r * (zone + self.div_t) + zone / 2
            poses += [(xc, (k - (self.across - 2) / 2) * pitch) for k in range(self.across - 1)]
        self.dividers = Box(div_len, self.div_t, self.cell_d / 2).on(self.pocket.end).at_each(poses)
        if self.rows > 1:
            self.partitions = Box(self.div_t, inner_w, self.cell_d / 2).on(self.pocket.end).at_each(
                [(-inner_l / 2 + (r + 1) * zone + r * self.div_t + self.div_t / 2, 0 * mm)
                 for r in range(self.rows - 1)])
        # the faces that bound each slot (across) and each row (along), for the gaps the cells keep to them
        n = self.across - 1
        for r in range(self.rows):
            for c in range(self.across):
                lo = self.pocket.side["-v"] if c == 0 else self.dividers[r * n + c - 1].side["+v"]
                hi = self.pocket.side["+v"] if c == n else self.dividers[r * n + c].side["-v"]
                self.port(f"slot_{r}_{c}_lo", lo)
                self.port(f"slot_{r}_{c}_hi", hi)
            self.port(f"row_{r}_lo", self.pocket.side["-u"] if r == 0 else self.partitions[r - 1].side["+u"])
            self.port(f"row_{r}_hi", self.pocket.side["+u"] if r == self.rows - 1 else self.partitions[r].side["-u"])
        # the wires leave through the +x end wall, level with the cells' axes
        hole_d = fit(2 * self.wire_d, "clearance")
        self.wire_hole = Holes(hole_d, depth=self.wall + 1 * mm,
                               at=[(0 * mm, self.floor + self.cell_d / 2 - height / 2)]).through(self.body.right)
        self.port("rim", self.body.top)
        self.port("cradle", self.pocket.end, load="down")  # the cells' weight
        if self.rows > 1:  # a partition stands on the floor and meets the long walls: a datum for gap(), not a seat
            why = "the partition between the rows stands here; the port only measures the cells' gaps (and load)"
            for name in ["cradle"] + [f"slot_{r}_{c}_{side}" for r in range(self.rows)
                                      for c, side in ((0, "lo"), (n, "hi"))]:
                self.allow("port-obstructed", on=getattr(self, name), reason=why)

    def checks(self):
        yield min_wall()
        groove = self.tooth_p - self.lip_gap + self.slack
        yield check("the groove leaves the wall at least min_wall (1.2mm) thick", self.wall - groove >= 1.2 * mm)
        yield check("the wire hole takes two 1.6mm wires side by side (22 AWG, assumed)",
                    fit(2 * self.wire_d, "clearance") >= 2 * 1.6 * mm)
        yield check("the wire hole is under 5mm across (max_round_top), so its round top prints",
                    fit(2 * self.wire_d, "clearance") <= 5 * mm)


class Lid(Part):
    """A plate with a lip that drops into the box and two snap beams, printed plate down."""

    process = "fdm"
    material = "petg"
    inner_x: Length = 54.5 * mm  # the case's cavity
    inner_y: Length = 63.2 * mm
    wall: Length = 2 * mm
    thickness: Length = 2 * mm
    lip_gap: Length = 0.2 * mm
    lip_h: Length = 4 * mm
    lip_t: Length = 1.6 * mm
    tip_t: Length = 1.2 * mm
    root_r: Length = 0.8 * mm  # half the beam's root thickness
    slit: Length = 1 * mm
    side_gap: Length = 0.8 * mm  # the slot each side of a beam, through the plate
    beam: Length = 24 * mm
    tooth_z: Length = 2 * mm  # from the lip's root
    tooth_h: Length = 2.4 * mm
    tooth_p: Length = 0.7 * mm
    tooth_l: Length = 6 * mm
    rib_h: Length = 4.5 * mm
    rib_t: Length = 1.2 * mm
    rib_x: Length = 10 * mm
    rib_y: Length = 52 * mm  # across the cells' crests, short of the beams
    row_pitch: Length = 0 * mm  # between row centres, when the cells lie in several rows end to end
    rows = 1
    tab_w: Length = 14 * mm  # the thumb tab that lifts the lid
    tab_l: Length = 6 * mm
    bed_chamfer: Length = 0.5 * mm

    def build(self):
        t, lt, d, sw, gb = self.thickness, self.lip_t, self.lip_t - self.tip_t, self.slit, self.side_gap
        lx, ly = self.inner_x - 2 * self.lip_gap, self.inner_y - 2 * self.lip_gap  # the lip's outside
        xi, yi = lx / 2 - lt, ly / 2 - lt  # its inside
        xs = -xi + self.beam  # where the +y beam ends (and the -y beam begins), before its slit
        top = t + self.lip_h
        self.seat_plane = Datum.offset(self.origin, t)
        self.lip_top = Datum.offset(self.origin, top)
        self.plate = Box(self.inner_x + 2 * self.wall, self.inner_y + 2 * self.wall, t)
        self.bed_edge = Chamfer(self.bed_chamfer, edges_of=self.plate.bottom)
        # a tab past the +x end (the end opposite the wires, once the lid is turned over), to lift the lid by
        self.tab = Box(self.tab_l + 1 * mm, self.tab_w, t).at(
            (self.inner_x + 2 * self.wall) / 2 + self.tab_l / 2 - 0.5 * mm, 0 * mm)
        # the lip: a block from the bed up, hollowed above the plate; the inside is drawn with a tapered beam on each
        # long side (the +y one rooted at -x, the -y one at +x), each root filleted
        r = self.root_r
        self.lip = Extrude(Sketch.rect(lx, ly).on(self.origin), top)
        self.hollow = Extrude(
            Sketch.path(start=(-xi, -yi))
            .line_to((-xs - sw, -yi)).line_to((-xs - sw, -yi - d)).line_to((-xs, -yi - d))
            .line_to((xi, -yi)).fillet(r)
            .line_to((xi, yi)).fillet(r)
            .line_to((xs + sw, yi)).line_to((xs + sw, yi + d)).line_to((xs, yi + d))
            .line_to((-xi, yi)).fillet(r)
            .close(fillet=r).on(self.lip_top), self.lip_h, cut=True)
        # each beam's free end: a slit through the lip and the plate beside it
        cy = (yi + ly / 2) / 2
        for name, s in (("slit_p", 1), ("slit_n", -1)):
            self.add(name, Extrude(Sketch.rect(sw, lt + 2 * gb).on(self.lip_top, offset=(s * (xs + sw / 2), s * cy)),
                                   top, cut=True))
        # a slot each side of each beam, through the plate, so the beam is free of it: it stands from the bed
        for name, s in (("slot_in_p", 1), ("slot_in_n", -1)):
            self.add(name, Extrude(Sketch.rect(xs + xi - r, gb).on(
                self.seat_plane, offset=(s * (xs - xi + r) / 2, s * (yi - gb / 2))), t, cut=True))
        for name, s in (("slot_out_p", 1), ("slot_out_n", -1)):
            self.add(name, Extrude(Sketch.rect(xs + xi - r, gb).on(
                self.seat_plane, offset=(s * (xs - xi + r) / 2, s * (ly / 2 + gb / 2))), t, cut=True))
        # the teeth: a V ridge on each beam's outside, near its free end; u = y, v = z
        zc = t + self.tooth_z
        for name, s, x0 in (("ridge_p", 1, xs - self.tooth_l - 0.5 * mm), ("ridge_n", -1, -xs + 0.5 * mm)):
            plane = Datum.frame(at=(x0, 0 * mm, 0 * mm), normal="+x")
            setattr(self, f"{name}_plane", plane)
            self.add(name, Extrude(
                Sketch.path(start=(s * (ly / 2 - 0.2 * mm), zc - self.tooth_h / 2))
                .line_to((s * (ly / 2 + self.tooth_p), zc), key="catch")
                .line_to((s * (ly / 2 - 0.2 * mm), zc + self.tooth_h / 2), key="lead").close().on(plane), self.tooth_l))
        self.port("tooth_p_catch", self.ridge_p.side["catch"])
        self.port("tooth_n_catch", self.ridge_n.side["catch"])
        # two crush ribs across each row of cells, standing from the plate to the cells' tops
        centres = [(r - (self.rows - 1) / 2) * self.row_pitch for r in range(self.rows)]
        self.ribs = Box(self.rib_t, self.rib_y, self.rib_h).on(self.seat_plane).at_each(
            [(xc + s * self.rib_x, 0 * mm) for xc in centres for s in (1, -1)])
        self.port("rib_tips", self.ribs.top)
        self.port("seat", self.seat_plane)

    def checks(self):
        yield min_wall()
        deflect = self.tooth_p - self.lip_gap  # the tooth's crest past the case's inner wall: what the beam must give
        strain = 1.5 * (self.lip_t / self.beam) * (deflect / self.beam)  # root strain of a cantilever, 1.5 t y / L^2
        yield check("snap beam root strain 1.5 t y / L^2 under 0.8% (PLA's, the lowest of the skill's allowances)",
                    strain < 0.008)
        yield check("snap beam root fillet at least half its thickness (typical)", self.root_r >= self.lip_t / 2)


class BatteryBox(Assembly):
    cell_d: Length = 14.5 * mm
    cell_l: Length = 50.5 * mm
    play: Length = 0.2 * mm
    div_t: Length = 1.2 * mm
    wall: Length = 2 * mm
    plate_t: Length = 0.4 * mm
    spring_len: Length = 3.6 * mm
    lip_gap: Length = 0.2 * mm
    rows = 1
    across = 4
    case_cls = Case
    lid_cls = Lid

    def build(self):
        inner_l, inner_w = room(self.cell_l, self.play, self.cell_d, self.div_t, self.plate_t, self.spring_len,
                                self.rows, self.across)
        self.case = self.case_cls(cell_d=self.cell_d, cell_l=self.cell_l, play=self.play, div_t=self.div_t, wall=self.wall,
                         plate_t=self.plate_t, spring_len=self.spring_len, lip_gap=self.lip_gap)
        self.lid = self.lid_cls(inner_x=inner_l, inner_y=inner_w, wall=self.wall, lip_gap=self.lip_gap,
                                rib_y=(self.across - 1) * (self.cell_d + 2 * self.play + self.div_t) + 4 * mm,
                                row_pitch=self.cell_l + self.plate_t + self.spring_len + self.div_t)
        joint(self.case.rim, self.lid.seat)
        zone = self.cell_l + self.plate_t + self.spring_len
        pitch = self.cell_d + 2 * self.play + self.div_t
        z = self.case.floor + self.cell_d / 2
        self.cell_list = []
        for r in range(self.rows):
            x0 = -inner_l / 2 + r * (zone + self.div_t)
            for c in range(self.across):
                nub_plus = (r + c) % 2 == 0  # the cells alternate, so the contacts link them in series
                x = x0 + zone - self.plate_t - self.cell_l / 2 if nub_plus else x0 + self.plate_t + self.cell_l / 2
                y = (c - (self.across - 1) / 2) * pitch
                cell = Cell(diameter=self.cell_d, length=self.cell_l)
                self.cell_list.append(self.add(f"cell_{r}_{c}", cell.at(x, y, z, turn=0 * deg if nub_plus else 180 * deg)))

    def checks(self):
        yield no_interference(self.lid, self.case)
        yield check("the box holds four cells in series, 4 x 1.5V = 6V (given)", len(self.cell_list) == 4)
        for i, cell in enumerate(self.cell_list):
            r, c = divmod(i, self.across)
            nub_plus = (r + c) % 2 == 0
            yield no_interference(cell, self.case)
            yield no_interference(cell, self.lid)
            for side in ("lo", "hi"):
                yield gap(cell.side, getattr(self.case, f"slot_{r}_{c}_{side}"), at_least=0.2 * mm, at_most=0.3 * mm,
                          name=f"cell {i} keeps 0.2 to 0.3mm from its slot's {side} wall: it drops in, and cannot rattle")
            yield gap(cell.side, self.case.cradle, at_most=0.05 * mm, name=f"cell {i} rests on the floor")
            yield gap(self.lid.rib_tips, cell.side, at_most=0.05 * mm,
                      name=f"the lid's ribs touch cell {i}'s top: the lid holds it down")
            plus_wall = getattr(self.case, f"row_{r}_{'hi' if nub_plus else 'lo'}")
            minus_wall = getattr(self.case, f"row_{r}_{'lo' if nub_plus else 'hi'}")
            yield gap(cell.nub_end, plus_wall, at_most=0.42 * mm,
                      name=f"cell {i}'s + end has no room beyond its 0.4mm contact plate")
            yield gap(cell.flat_end, minus_wall, at_least=3 * mm, at_most=4 * mm,
                      name=f"cell {i}'s - end has the 3 to 4mm a compressed contact spring takes (typical)")
        for s in ("p", "n"):
            yield gap(getattr(self.lid, f"tooth_{s}_catch"), getattr(self.case, f"groove_{s}_catch"),
                      at_least=0.05 * mm, at_most=0.3 * mm,
                      name=f"the lid's {s} tooth sits in its groove, 0.05 to 0.3mm from the catch face")


__main_part__ = BatteryBox
