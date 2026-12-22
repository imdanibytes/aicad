"""A mini-ITX desktop (HTPC) case in 1mm galvanised steel sheet: aicad's sheet-metal example.

Intake:
- Purpose: house a mini-ITX board (170 x 170mm) with a low-profile cooler and an SFX supply, lying flat under a TV
  (given: "a sheet-metal PC case"; the size and the layout assumed). Outside 323 x 240 x 79mm, about 6 litres.
- Process: the chassis and the cover are sheet metal (`process = "sheet"`): cut flat by laser, bent on a press brake,
  the louvres pressed with a turret punch's forming tool. 1mm DX51D+Z galvanised steel (assumed: the usual sheet for
  a PC case is 0.8 to 1.0mm SGCC or SECC). The board and the supply are bought.
- Bending: every bend has an inside radius of 1mm (the sheet's thickness, `[sheet] radius`), K by DIN 6935 (0.325).
- Plain, not fancy: no front door, no drive bay, no expansion slot (assumed).
- Fixings: four M3 screws through the cover's sides into PEM CLS-M3-1 self-clinching nuts pressed into the chassis's
  side lips (PEM's 4.22mm hole, a 1.0mm sheet at least, 4.8mm from an edge: `hole.clinch`, read by the
  `sheet-clinch` lint); the board on four PEM TSO-M3-8 standoffs (8mm: ATX 2.2 asks at least 0.250in, 6.35mm, under
  the board, and at 6.35 the I/O aperture's bottom edge falls 3.1mm from the rear panel's bend, inside the 3.5mm a
  hole keeps from a bend) in the base, screwed with four M3 screws through the board. PEM's SO standoff wants a
  1.02mm sheet, so on this 1mm sheet the TSO (for sheets from 0.63mm) is the one. The fab pack finds all eight screws
  (into the nuts' and the standoffs' threads, as into a tap) and lists them with the nuts and standoffs; the supply by its three #6-32 screws through the
  rear panel, standing on two 2mm self-adhesive rubber strips (assumed, not modelled, as the standoffs are not): on
  the base, its lower screws would sit 3.2mm from the rear bend; four feet through the base.

Options considered:
1. A chassis bent from one blank (the base, the front and rear panels bent up with return lips at their tops, and
   short side lips) and a U-shaped cover (the top and both sides bent down) that drops over it. Two blanks, nine
   bends, no welding: the common way a small case is made. Chosen.
2. A tray with all four sides bent up and a flat lid. The four corners need closing (welded, or tabs bent round the
   corners): Flange refuses a corner tab that runs into the next side, and a flat lid needs screws on top.
3. A tube case (a wrap of one sheet round the four long faces, end panels screwed in). A wrap needs a seam and a
   bend sequence a brake cannot make on a closed section.

Layout (x across, y front to back, z up; the base's underside at z 0): the board at the rear left, its I/O through
the rear panel; the supply at the rear right, its fan on top under the cover's louvres; the front panel carries the
power button, a USB-C port and nine intake louvres opening down; the cover's top has louvres over the cooler and the
supply, its sides a row each.

Read from the standards (2026-10-27, fetched on a host that could open them; first written from memory, and three of
the figures were wrong):
- the board's holes: Intel's Mini-ITX Addendum v2.0 to the microATX specification v1.2, Table 3 and Figure 3: holes
  C, F, H and J; C 0.25in (6.35mm) from the left edge and 0.40in (10.16mm) from the rear, F at (6.20, 0.90)in, H at
  (0, 6.10)in and J at (6.20, 6.10)in from C. As written.
- the I/O aperture: ATX 2.2, Figure 4 and section 3.3.5: 6.250 x 1.750in (158.75 x 44.45mm), its near edge 5.196in from
  the datum (0.296in, 7.52mm, past hole C toward F), its bottom 0.150in under the top of a 0.062in board, so 0.088in
  (2.24mm) under the board's underside (the standoffs' top). Was 5.6mm from the board's edge (now 13.87mm) and 2.24mm
  under the board's top (now under its underside).
- the supply: Intel's ATX 3 power supply design guide (doc 336521 rev 2.1a), chapter 14 (SFX12V 4.1), Figure 14-8,
  the standard SFX package: 100 wide x 63.5 high at the rear, 125 deep; three No. 6-32 UNC-2B holes in the rear face,
  at (6, 6), (6, 57.5) and (94, 31.8)mm from its bottom left corner as drawn (taken as seen from behind). Was a 125mm
  wide face and four holes 113 x 50 apart, outside the supply.

    uv run aicad build parts/pc_case.py --root examples/pc_case
    uv run aicad export parts/pc_case.py --root examples/pc_case --format flat
"""
from aicad import M3, Assembly, Box, Extrude, Holes, Part, SignedLength, Sketch, gap, hole, mm, no_interference, xyz
from aicad.kits import sheet
from aicad.parts import ClinchNut, Standoff

T = 1.0  # the sheet, mm
R = 1.0  # every bend's inside radius, mm
BASE_W, BASE_D = 316.0, 236.0  # the chassis's base, mm: its outside is 2(r + t) more each way
PANEL_H = 76.0  # the front and rear panels' outside height from the base's underside, mm
LIP_IN = 10.0  # the return lips at the panels' tops, mm
SIDE_LIP = 15.0  # the side lips' outside height, mm
TOP_Z = PANEL_H + R + T  # the lips' top: the cover's top sits on it (78mm)
GAP = 0.5  # the cover's side to the chassis's side lip, mm
COVER_W = BASE_W + 2 * (R + T) + 2 * GAP - 2 * R  # the cover's top: its sides' inner faces GAP off the side lips
COVER_D = BASE_D + 2 * (R + T)  # flush with the front and rear panels' outsides (240mm)
CLINCH = 4.22  # mm: the feet's holes (as a PEM M3 clinch nut's: the feet are not modelled)
NUT = "CLS-M3-1"  # the side lips' clinch nuts (PEM)
STANDOFF_PART = "TSO-M3-8"  # the board's standoffs (PEM, for sheets from 0.63mm)
SCREW_Y = (-80.0, 80.0)  # the cover screws along y, mm
SCREW_Z = 9.0  # and their height, in the side lips, mm

# the board: 170 x 170mm at the rear left, its rear edge 12mm in from the rear panel; holes C, F, H, J (assumed)
BOARD_X0, BOARD_Y1 = -150.0, BASE_D / 2 + R + T - T - 12.0  # its left edge, its rear edge (107mm)
STANDOFF = 8.0  # mm: over ATX 2.2's 0.250in least, see the docstring
BOARD_HOLES = ((6.35, 10.16), (163.83, 33.02), (6.35, 165.10), (163.83, 165.10))  # from its rear-left corner, mm
BOARD_Z = T + STANDOFF  # its underside
# the supply: SFX, 100 wide x 125 deep x 63.5mm high, at the rear right, 0.5mm off the rear panel, on 2mm strips
PSU = (100.0, 125.0, 63.5)
PSU_X = 92.5  # its centre across, mm
PSU_Y1 = BASE_D / 2 - 0.5  # its rear face (just inside the rear panel's inner face, 117.5mm)
PSU_Z0 = T + 2.0  # its underside: on two 2mm rubber strips on the base (assumed)
# its rear face's three #6-32 holes, (from its left edge seen from behind, from its bottom), mm: SFX12V 4.1 Fig 14-8
PSU_SCREWS = ((6.0, 6.0), (6.0, 57.5), (94.0, 31.8))
IO_IN = 6.35 + 7.52  # the I/O aperture's near edge from the board's left edge, mm (ATX 2.2 Figure 4)
IO_DROP = 2.24  # its bottom under the board's underside, mm (ATX 2.2 Figure 4: 0.088in)


def board_holes():
    """The board's four holes as (x, y) in the case's axes."""
    return [(BOARD_X0 + dx, BOARD_Y1 - dy) for dx, dy in BOARD_HOLES]


class Chassis(Part):
    """The base with the front and rear panels bent up, return lips at their tops (the cover's top rests on them) and
    short side lips (the cover's sides screw to them): one blank, six bends."""

    def build(self):
        self.base = Extrude(Sketch.rect(BASE_W * mm, BASE_D * mm), T * mm)
        self.front = sheet.Flange(self.base.side["-v"], height=PANEL_H * mm, toward=self.base.end)
        self.rear = sheet.Flange(self.base.side["+v"], height=PANEL_H * mm, toward=self.base.end)
        self.front_lip = sheet.Flange(self.front.end, LIP_IN * mm, toward=self.front.inner)
        self.rear_lip = sheet.Flange(self.rear.end, LIP_IN * mm, toward=self.rear.inner)
        self.left = sheet.Flange(self.base.side["-u"], height=SIDE_LIP * mm, toward=self.base.end)
        self.right = sheet.Flange(self.base.side["+u"], height=SIDE_LIP * mm, toward=self.base.end)
        # every hole and cut is the sheet's thickness deep: a through one would go on through the far panel or lip
        # the base: the board's standoffs and four feet
        self.standoffs = Holes(hole.clinch(STANDOFF_PART), T * mm, at=[xyz(x=x * mm, y=y * mm)
                                                                       for x, y in board_holes()]).through(self.base.end)
        feet = [xyz(x=x * mm, y=y * mm) for x in (-150, 150) for y in (-108, 108)]
        self.feet = Holes(CLINCH * mm, T * mm, at=feet).through(self.base.end)
        # the side lips' clinch nuts, for the cover's screws
        self.left_nuts = Holes(hole.clinch(NUT), T * mm, at=[xyz(y=y * mm, z=SCREW_Z * mm) for y in SCREW_Y]).through(
            self.left.outer)
        self.right_nuts = Holes(hole.clinch(NUT), T * mm, at=[xyz(y=y * mm, z=SCREW_Z * mm) for y in SCREW_Y]).through(
            self.right.outer)
        # the rear panel: the board's I/O aperture and the supply's opening and screws
        io_x = BOARD_X0 + IO_IN + 158.75 / 2
        io_z = BOARD_Z - IO_DROP + 44.45 / 2
        self.io = Extrude(Sketch.rect(158.75 * mm, 44.45 * mm).on(self.rear.outer, offset=xyz(x=io_x * mm,
                                                                                               z=io_z * mm)),
                          T * mm, cut=True)
        psu_z = PSU_Z0 + PSU[2] / 2
        # its exhaust: 76 x 50mm, clear of the screws (assumed: the design guide gives no chassis cutout)
        self.psu_opening = Extrude(Sketch.rect(76 * mm, 50 * mm).on(self.rear.outer, offset=xyz(x=PSU_X * mm,
                                                                                                z=psu_z * mm)),
                                   T * mm, cut=True)
        # seen from behind, the supply's left edge is at +x
        self.psu_screws = Holes(3.6 * mm, T * mm, at=[xyz(x=(PSU_X + PSU[0] / 2 - u) * mm, z=(PSU_Z0 + w) * mm)
                                                      for u, w in PSU_SCREWS]).through(self.rear.outer)
        # the front panel: the power button (16mm), a USB-C port and nine intake louvres opening down
        self.button = Holes(16 * mm, T * mm, at=[xyz(x=125 * mm, z=39 * mm)]).through(self.front.outer)
        self.usb = Extrude(Sketch.rect(9.5 * mm, 4 * mm).on(self.front.outer, offset=xyz(x=100 * mm, z=39 * mm)),
                           T * mm, cut=True)
        self.intake = sheet.Louvres(self.front.outer, 30 * mm, 5 * mm, 2.5 * mm,
                              at=[(u * mm, v * mm) for u in (-120, -80, -40) for v in (-15, 0, 15)], opening="-v")
        self.port("lip_left", self.left.outer)
        self.port("lip_right", self.right.outer)


class Cover(Part):
    """The top with both sides bent down: a U dropped over the chassis, its top on the panels' lips, its sides
    outside the side lips and screwed to them. Louvres over the cooler and the supply's fan, and a row down each
    side. Modelled with its top's underside at z 0."""

    def build(self):
        self.top = Extrude(Sketch.rect(COVER_W * mm, COVER_D * mm), T * mm)
        self.left = sheet.Flange(self.top.side["-u"], height=TOP_Z * mm + T * mm, toward=self.top.start)
        self.right = sheet.Flange(self.top.side["+u"], height=TOP_Z * mm + T * mm, toward=self.top.start)
        z = SCREW_Z - TOP_Z  # the screws' height in the cover's axes
        self.left_screws = Holes(hole.clearance(M3), T * mm, at=[xyz(y=y * mm, z=z * mm) for y in SCREW_Y]).through(
            self.left.outer)
        self.right_screws = Holes(hole.clearance(M3), T * mm, at=[xyz(y=y * mm, z=z * mm) for y in SCREW_Y]).through(
            self.right.outer)
        cpu_x, cpu_y = BOARD_X0 + 85, BOARD_Y1 - 85  # the cooler, at the board's middle (assumed)
        self.cpu_vents = sheet.Louvres(self.top.end, 40 * mm, 6 * mm, 3 * mm,
                                 at=[((cpu_x + u) * mm, (cpu_y + v) * mm) for u in (-45, 0, 45)
                                     for v in (-36, -18, 0, 18, 36)])
        psu_y = PSU_Y1 - PSU[1] / 2
        self.psu_vents = sheet.Louvres(self.top.end, 40 * mm, 6 * mm, 3 * mm,
                                 at=[((PSU_X + u) * mm, (psu_y + v) * mm) for u in (-25, 25) for v in (-27, -9, 9, 27)])
        # a row down each side, 60mm up, opening down; a side's u runs +y on the right, -y on the left
        v = (60 - TOP_Z) - (-(TOP_Z + T) / 2 + T / 2 - (R + T) / 2)
        rows = [(u * mm, v * mm) for u in (-75, -25, 25, 75)]
        self.left_vents = sheet.Louvres(self.left.outer, 40 * mm, 6 * mm, 3 * mm, at=rows, opening="-v")
        self.right_vents = sheet.Louvres(self.right.outer, 40 * mm, 6 * mm, 3 * mm, at=rows, opening="-v")
        self.port("side_left", self.left.inner)
        self.port("side_right", self.right.inner)


class Board(Part):
    """The mini-ITX board (bought) as its envelope: the board, its rear I/O block and a low-profile cooler (95 x 95 x
    37mm, assumed), and its four mounting holes (C, F, H, J) for M3 screws."""

    process = "none"
    material = "itx_board"

    def build(self):
        self.pcb = Box(170 * mm, 170 * mm, 1.6 * mm).at(85 * mm, -85 * mm, 0 * mm)
        self.mounts = Holes(hole.clearance(M3), at=[xyz(x=dx * mm, y=-dy * mm) for dx, dy in BOARD_HOLES]).through(
            self.pcb.top)
        self.io_block = Box(158 * mm, 20 * mm, 40 * mm).at((IO_IN + 79.375) * mm, -10 * mm, 1.6 * mm)
        self.cooler = Box(95 * mm, 95 * mm, 37 * mm).at(85 * mm, -85 * mm, 1.6 * mm)


class Supply(Part):
    """The SFX supply (bought) as its 100 x 125 x 63.5mm box, its rear face at y 0."""

    process = "none"
    material = "sfx_supply"

    def build(self):
        self.box = Box(PSU[0] * mm, PSU[1] * mm, PSU[2] * mm).at(0 * mm, -PSU[1] / 2 * mm, 0 * mm)


class PcCase(Assembly):
    """The case: the chassis, the cover on it, the board on its standoffs and the supply on the base; the clinch nuts
    in the side lips (their heads inside) and the standoffs in the base."""

    gap: SignedLength = GAP * mm

    def build(self):
        self.chassis = Chassis()
        self.cover = Cover().at(0 * mm, 0 * mm, TOP_Z * mm)
        self.board = Board().at(BOARD_X0 * mm, BOARD_Y1 * mm, BOARD_Z * mm)
        self.supply = Supply().at(PSU_X * mm, PSU_Y1 * mm, PSU_Z0 * mm)
        # the PEM hardware, pressed into the chassis's holes before it is assembled: each rides on the chassis, so the
        # build order fits it with the chassis
        lip = BASE_W / 2 + R  # the side lips' inner faces, x
        for side, x, axis in (("left", -lip, "+x"), ("right", lip, "-x")):
            for i, y in enumerate(SCREW_Y, start=1):
                nut = ClinchNut(NUT).at(x * mm, y * mm, SCREW_Z * mm, axis=axis)  # its head inside the lip
                setattr(self, f"nut_{side}_{i}", nut)
                self.ride(nut, on=self.chassis)
        for i, (x, y) in enumerate(board_holes(), start=1):
            standoff = Standoff(STANDOFF_PART).at(x * mm, y * mm, T * mm)  # on the base's top face
            setattr(self, f"standoff_{i}", standoff)
            self.ride(standoff, on=self.chassis)

    def checks(self):
        for a, b in ((self.chassis, self.cover), (self.chassis, self.board), (self.chassis, self.supply),
                     (self.cover, self.board), (self.cover, self.supply), (self.board, self.supply)):
            yield no_interference(a, b)
        yield gap(self.chassis.lip_left, self.cover.side_left, at_least=0.3 * mm, at_most=1 * mm)
        yield gap(self.chassis.lip_right, self.cover.side_right, at_least=0.3 * mm, at_most=1 * mm)


__main_part__ = PcCase
