"""A printed PETG enclosure for a 50 x 70mm board: case, lid, a push-on knob, a panel-mount DC jack.

Intake (given = from the request, assumed = mine):
- purpose: house a 50 x 70 x 1.6mm board (given) with a 6mm D-shaft pot poking through the lid (given) and a panel
  DC barrel jack in one side wall with an M8 nut (given);
- board on four standoffs, M2.5 screws, 2.7mm holes 3.5mm in from each corner (given);
- lid held by four M3 screws into brass heat-set inserts in the base (given), heads flush with the lid (given);
- material PETG (given); FDM, 0.4mm nozzle, 0.3mm clearance on holes (assumed, project.toml);
- plain look, rectangular box (assumed); jack on a short end wall, at x = 0, 12mm up (assumed); the jack is wired to
  the board, not soldered on it (assumed); jack body 11 x 11 x 14mm, thread 8mm x 7.5mm, nut 13mm across flats x 4mm,
  barrel opening facing out, nut on the outside (assumed, typical panel jack);
- pot: 15mm from the board centre, 6.5mm body, 5mm bushing, 15mm D-shaft with a 4.5mm flat (assumed, see pcb.py);
- 8mm tall components elsewhere on the board (assumed); vents: a row of pointed slots in one long wall (assumed:
  the skill wants them, the user did not ask);
- lid screws: M3 countersunk (flat head, ISO 10642) x 8mm, head 6mm across, 90deg (assumed); inserts M3 heat-set
  (catalog M3_HEATSET, 4mm hole, 5.7mm deep); standoff screws M2.5 x 6mm self-tapping into the printed standoff, no
  insert (assumed: a board comes off rarely).

Options considered:
(a) counterbored socket-head screws: need a lid 4.5mm thick, and the counterbore's mouth is on the bed face, a
    5.9mm round roof (over max_round_top, so a bridge on every screw);
(b) countersunk flat-head screws, 90deg cone opening on the bed face (chosen): the cone widens toward the bed, a
    45deg wall that prints without support, and the lid stays 3mm thick.
(c) lid snaps: rejected, the user asked for screws.

Print orientation (each piece is modelled as it prints): case floor on the bed; lid outside face (the plate) on the
bed, lip up; knob bore mouth on the bed (a 6mm bridge roof, allowed on the bore alone); jack hole is a teardrop so it
prints in the upright wall."""
from aicad import (M2_5, M3, M3_HEATSET, Assembly, Box, Chamfer, Cylinder, Datum, Extrude, Holes, Insert, Length, Part,
                   Shell, Sketch, check, clearance, deg, fit, gap, grid, insert_hole, joint, min_wall, mm,
                   meeting, no_interference)
from parts.knob import Knob
from parts.pcb import Pcb, corners


def pointed(width, height):
    w, h = width / 2, height / 2
    return (Sketch.path(start=(-w, -h)).line_to((w, -h)).line_to((w, h)).line_to((0 * mm, h + w)).line_to((-w, h))
            .close())


def teardrop(d):
    """A round hole d across with a 45deg pointed top: prints in an upright wall."""
    r = d / 2
    c = r * 0.70710678
    return (Sketch.path(start=(c, c)).line_to((0 * mm, r * 1.41421356)).line_to((-c, c))
            .arc_to((c, c), through=(0 * mm, -r)).close())


class Jack(Part):
    """A panel-mount DC barrel jack with its M8 nut, bought in. Axis +z: the shoulder on z=0 (it sits on the inside of
    the wall), the body behind it (z < 0), the threaded barrel in front, the nut on the barrel at the wall's outside."""

    process = "none"
    material = "brass"
    body_w: Length = 11 * mm  # assumed
    body_len: Length = 14 * mm  # assumed
    thread_d: Length = 8 * mm  # M8 (given by the nut)
    thread_len: Length = 7.5 * mm  # assumed
    nut_af: Length = 13 * mm  # assumed: across flats of an M8 panel nut
    nut_h: Length = 4 * mm  # assumed
    nut_at: Length = 2 * mm  # the wall's thickness: where the nut starts

    def build(self):
        self.behind = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.body = Box(self.body_w, self.body_w, self.body_len).on(self.behind)
        self.thread = Cylinder(self.thread_d / 2, self.thread_len)
        self.nut_plane = Datum.offset(self.origin, self.nut_at)
        self.nut = Extrude(Sketch.polygon(6, across_flats=self.nut_af).on(self.nut_plane), self.nut_h)
        self.port("shoulder", self.origin)


class Case(Part):
    """An open box, floor on the bed: standoffs on the board's pattern, corner bosses for the lid, a teardrop hole for
    the jack in the +y end wall, vents in the -x wall."""

    width: Length = 56 * mm
    depth: Length = 98 * mm
    height: Length = 22.6 * mm
    wall: Length = 2 * mm
    standoff: Length = 6 * mm
    standoff_d: Length = 7 * mm  # a self-tap boss's wall is at least the hole's diameter: (7 - 2.25) / 2 = 2.4mm
    boss_d: Length = 8.5 * mm  # round an M3 heat-set insert: 8 to 9mm (about 2mm of wall)
    hole_dx: Length = 43 * mm
    hole_dy: Length = 63 * mm
    board_y: Length = -4 * mm  # the board's centre along y
    jack_z: Length = 12 * mm  # assumed: the jack's axis above the bed
    jack_thread: Length = 8 * mm
    insert: Insert = M3_HEATSET
    screw_length: Length = 6 * mm  # M2.5 x 6 into the standoff (assumed)

    def bosses_at(self):
        inset = self.wall + self.boss_d / 2 - 1.5 * mm  # 1.5mm into both walls: no crevice
        return corners(self.width - 2 * inset, self.depth - 2 * inset)

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.cavity = Shell(self.body.top, self.wall)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.bottom)
        floor = self.cavity.inner(self.body.bottom)
        self.standoffs = Cylinder(self.standoff_d / 2, self.standoff).on(floor).at_each(
            corners(self.hole_dx, self.hole_dy, self.board_y))
        self.tap_d = M2_5.d - 0.25 * mm  # self-tap pilot for an M2.5 screw in PETG
        self.tap_depth = self.screw_length - 1.6 * mm + 0.6 * mm  # the board, the thread's length, 0.6mm of slack
        self.board_screws = Holes(self.tap_d, self.tap_depth).through(self.standoffs.end)
        self.bosses = Cylinder(self.boss_d / 2, self.height - self.wall).on(floor).at_each(self.bosses_at())
        d, length = insert_hole(self.insert)
        self.insert_d, self.insert_len = d, length + 1 * mm
        self.lid_inserts = Holes(d, length + 1 * mm).through(self.bosses.end)
        # the jack's hole, a teardrop through the +y end wall (outer face: n +y, u -x, v +z); face centre at H/2
        self.jack_hole_d = fit(self.jack_thread, "clearance")
        self.jack_hole = Extrude(teardrop(self.jack_hole_d).on(self.body.back, offset=(0 * mm, self.jack_z - self.height / 2)),
                                 self.wall + 1 * mm, cut=True)
        # vents: pointed slots, 2mm on a 4mm pitch, in the -x wall above the board (n -x, u -y, v +z)
        self.vents = Extrude(pointed(2 * mm, 6 * mm).on(self.body.left, offset=(0 * mm, 15 * mm - self.height / 2))
                             .at_each(grid(9, 1, 4 * mm, 0 * mm)), self.wall + 1 * mm, cut=True)
        self.jack_frame = Datum.frame(at=(0 * mm, self.depth / 2 - self.wall, self.jack_z), normal="-y")
        self.port("board", self.board_screws, hardware=M2_5)
        self.port("rim", self.cavity.rim)
        self.port("jack_seat", self.jack_frame)
        self.port("inside_front", self.cavity.inner(self.body.front))

    def checks(self):
        yield min_wall()
        yield check("the board's screw holes stay blind over the 2mm floor",
                    self.standoff - self.tap_depth + 0 * mm >= 0 * mm)
        yield check("the insert holes stay blind: a wall-thick floor-to-rim boss is longer than the hole",
                    self.height - self.wall > self.insert_len)
        yield check("self-tap boss wall is at least the hole's diameter", (self.standoff_d - self.tap_d) / 2 >= self.tap_d)
        yield check("M3 insert boss wall about 2mm or more (typical)", (self.boss_d - self.insert_d) / 2 >= 2 * mm)


class Lid(Part):
    """A plate printed outside face down, with a ring lip inside the case wall notched round the bosses; countersunk
    M3 holes over the bosses; a hole for the pot's shaft."""

    width: Length = 56 * mm
    depth: Length = 98 * mm
    thickness: Length = 3 * mm
    wall: Length = 2 * mm
    gap: Length = 0.3 * mm  # lip to wall, each side
    lip_depth: Length = 3 * mm
    lip_wall: Length = 1.6 * mm
    boss_d: Length = 8.5 * mm
    head_d: Length = 6 * mm  # M3 flat head (ISO 10642), 90deg
    shaft_hole_d: Length = 7 * mm  # 6mm D-shaft with a 0.5mm running clearance each side (assumed)
    shaft_y: Length = 11 * mm  # the pot's shaft along y

    def build(self):
        w, d = self.width - 2 * (self.wall + self.gap), self.depth - 2 * (self.wall + self.gap)
        inset = self.wall + self.boss_d / 2 - 1.5 * mm
        at = corners(self.width - 2 * inset, self.depth - 2 * inset)
        self.plate = Box(self.width, self.depth, self.thickness)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)
        self.lip = Box(w, d, self.lip_depth).on(self.plate.top)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_wall, d - 2 * self.lip_wall).on(self.lip.top),
                                  self.lip_depth, cut=True)
        self.notches = Extrude(Sketch.circle(self.boss_d / 2 + self.gap).on(self.lip.top).at_each(at),
                               self.lip_depth, cut=True)
        # M3 flat-head screws: a through hole, and a 90deg cone from the outside face (the bed) whose mouth is the
        # head's diameter plus 0.2mm, so the head sits at or just under the surface
        self.hole_d = clearance(M3)
        self.cone_r = self.head_d / 2 + 0.1 * mm
        self.cone_depth = self.cone_r - self.hole_d / 2
        self.screws = Holes(self.hole_d, at=at).through(self.plate.bottom)
        self.countersinks = Extrude(Sketch.circle(self.cone_r).on(self.plate.bottom).at_each(at), self.cone_depth,
                                    taper=45 * deg, cut=True)
        self.shaft_hole = Holes(self.shaft_hole_d, at=[(0 * mm, self.shaft_y)]).through(self.plate.bottom)
        self.top_plane = Datum.offset(self.origin, self.thickness)
        self.port("seat", self.top_plane)
        self.port("lip_front", self.lip.front)

    def checks(self):
        yield min_wall()
        yield check("the plate under a countersink stays 1.2mm or more (min_wall)",
                    self.thickness - self.cone_depth >= 1.2 * mm)


class Enclosure(Assembly):
    wall: Length = 2 * mm
    side_gap: Length = 1 * mm  # the board's long sides to the inner walls
    front_gap: Length = 8 * mm  # the board's -y end to the inner wall: room for the corner bosses
    back_gap: Length = 16 * mm  # the board's +y end to the inner wall: the jack's 14mm body
    standoff: Length = 6 * mm
    headroom: Length = 13 * mm  # above the board: the pot's bushing is 11.5mm tall

    def build(self):
        self.pcb = Pcb()
        width = self.pcb.width + 2 * (self.side_gap + self.wall)
        depth = self.pcb.depth + self.front_gap + self.back_gap + 2 * self.wall
        board_y = (self.front_gap - self.back_gap) / 2
        board_top = self.wall + self.standoff + self.pcb.thickness
        self.case = Case(width=width, depth=depth, height=board_top + self.headroom, wall=self.wall,
                         standoff=self.standoff, hole_dx=self.pcb.hole_dx, hole_dy=self.pcb.hole_dy, board_y=board_y)
        self.lid = Lid(width=width, depth=depth, wall=self.wall, shaft_y=board_y + self.pcb.pot_y)
        self.jack = Jack(nut_at=self.wall)
        self.knob = Knob(bore_depth=9 * mm)
        joint(self.case.board, self.pcb.mount, turn=0 * deg)
        joint(self.case.rim, self.lid.seat)
        joint(self.case.jack_seat, self.jack.shoulder)
        joint(self.pcb.shaft_tip, self.knob.bore_floor)
        self.press = meeting(self.knob, self.pcb)

    def checks(self):
        yield no_interference(self.pcb, self.case)
        yield no_interference(self.lid, self.case)
        yield no_interference(self.lid, self.pcb)
        yield no_interference(self.jack, self.case)
        yield no_interference(self.jack, self.pcb)
        # the knob's D bore is 0.1mm smaller than the shaft (fit press): the overlap is the push-on interference,
        # intended, so no_interference would fail; state it instead: about 0.05mm a side over the 9mm engaged
        yield check("press fit: the knob's bore is 0.05 to 0.15mm a side under the shaft (measured: enclosure.press.volume)",
                    0.04 * mm <= (self.pcb.shaft_d - fit(self.pcb.shaft_d, "press")) / 2 <= 0.15 * mm)
        yield no_interference(self.knob, self.lid)
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case wall (typical): the lid drops in")
        yield check("the board is 0.5mm or more from every inner wall (typical)",
                    min(self.side_gap, self.front_gap, self.back_gap) >= 0.5 * mm)
        yield check("the corner bosses clear the board's ends by 0.5mm or more",
                    self.front_gap - (self.case.boss_d - 3 * mm) >= 0.5 * mm)


__main_part__ = Enclosure
