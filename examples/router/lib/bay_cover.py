"""The left bay's cover (sheet metal, round two): a 1mm DX51D steel cover bent from one blank over the controller on
its tray, the LRS-50-24 and the governor, standing on four 6061 posts from the base; the 40mm fan in its top; the
posts. World coordinates (the cover is placed at the origin, as the base is)."""
from aicad import *
from aicad import hole
from aicad.cards import Source
from aicad.core.pins import Pin
from aicad.core.units import Quantity
from aicad.kits import sheet
from lib.stage import tap

# the cover's outside: its walls' outer faces and its top's (world x, y, z). Its right wall 4mm short of the table's
# plate (x -170, the table's sweep), its left 1.5mm in from the base's edge, its back 0.5mm short of the left
# upright's front face (y 100) and clear of the governor's end (y 98), its front 4mm in from the base's front edge
COVER_X = (-293.5 * mm, -174 * mm)
COVER_Y = (-268 * mm, 99.5 * mm)
COVER_TOP = 80 * mm             # over every cable in the bay (X's limit cable's highest, 65.6mm, by its back wall)
COVER_FOOT = 51 * mm            # its walls' feet: over the cables that leave the bay under them (all under 50mm but
                                # the two by the back wall, through its notch)
COVER_T = 1 * mm
# the four posts (world x, y): each in a gap the bay's parts and cables leave, a Ø10 column 1.5mm clear of all of
# them from the base to the cover (read off the bay with every part and cable placed: the gaps by the base's left
# edge between the tray and strap_a and behind strap_b, and by the right wall on either side of the board's feeds)
POSTS = ((-285 * mm, -43.5 * mm), (-285 * mm, 88 * mm), (-182 * mm, -253 * mm), (-182 * mm, -162 * mm))
POST_D = 10 * mm
# the cable notches at the walls' feet (world x span, the top of the cables through it): read off the cables' solved
# paths where they cross the walls' planes over the feet: the back wall's, X's limit cable (x -206.7 to -201.5, up to
# 65.6mm) and the Z sheath over lane_b (x -203.9 to -191.9, up to 58.9mm), 2mm round them for the edge grommet
NOTCHES = {"back": ((-208.7 * mm, -189.9 * mm), 67.6 * mm)}
FAN = (-235 * mm, -112 * mm)    # the fan's middle, over the controller on its tray, blowing out through the top
FAN_SIZE, FAN_HOLES, FAN_T = 40 * mm, 32 * mm, 10 * mm   # a 4010 fan: 40mm square, its holes 32mm apart, 10 thick
FAN_BORE = 38 * mm
# the vents: perforated fields over the governor and over the LRS-50-24 (each centre, size)
VENTS = {"gov_vent": ((-232 * mm, 30 * mm), (60 * mm, 100 * mm)),
         "psu_vent": ((-240 * mm, -223 * mm), (80 * mm, 60 * mm))}
VENT_D, VENT_PITCH = 4 * mm, 7 * mm
COLLAR_D, COLLAR_H = 2.5 * mm, 0.7 * mm   # the fan's M3 thread-forming screws' collars: d0/D 0.74, over 0.65

FAN_SOURCE = Source("a 4010 24V DC axial fan", "40 x 40 x 10mm, holes 32mm apart for M3 (or #4) screws, about 15g",
                    "typical", note="the common 4010 size (Sunon MF40102V1, Delta EFB0424, and others): any of them")


class BayCover(Part):
    """The bay's cover, 1mm DX51D steel, bent from one blank: its top, its four walls bent down 29mm with closed
    (overlap) corners, the front and back walls over the sides. In the top: a clearance hole over each post (an
    M4x10 into it), the fan's Ø38 bore and its four collars (extruded holes the fan's M3 thread-forming screws cut
    their thread in, standing 0.7mm out of the top), and perforated vents over the governor and the LRS-50-24. In the back wall's foot, the notch
    the two cables over its foot pass through (an edge grommet on it, bought)."""

    process = "sheet"
    material = "steel"
    designation = "bay cover"

    def build(self):
        (x0, x1), (y0, y1) = COVER_X, COVER_Y
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        # the walls' outer faces lie the bends' outside radius (r + t: 1t inside, steel's least) past the top's edges
        bend = 2 * COVER_T
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, COVER_TOP - COVER_T), normal="+z")
        self.top = Extrude(Sketch.rect(x1 - x0 - 2 * bend, y1 - y0 - 2 * bend).on(self.plane, offset=xyz(x=cx, y=cy)),
                           COVER_T)
        h = COVER_TOP - COVER_FOOT
        self.left_wall = sheet.Flange(self.top.side["-u"], height=h, toward=self.top.start)
        self.right_wall = sheet.Flange(self.top.side["+u"], height=h, toward=self.top.start)
        self.front_wall = sheet.Flange(self.top.side["-v"], height=h, toward=self.top.start)
        self.back_wall = sheet.Flange(self.top.side["+v"], height=h, toward=self.top.start)
        self.corner_fl = sheet.Corner(self.front_wall, self.left_wall)
        self.corner_fr = sheet.Corner(self.front_wall, self.right_wall)
        self.corner_bl = sheet.Corner(self.back_wall, self.left_wall)
        self.corner_br = sheet.Corner(self.back_wall, self.right_wall)

        def on_top(x, y):
            return (x - cx, y - cy)

        self.posts = Holes(hole.clearance(M4), at=[on_top(x, y) for x, y in POSTS]).through(self.top.end)
        fx, fy = FAN
        self.fan_bore = Holes(FAN_BORE, at=[on_top(fx, fy)]).through(self.top.end)
        self.fan_collars = sheet.ExtrudedHoles(self.top.end, COLLAR_D, COLLAR_H,
                                         at=[on_top(fx + sx * FAN_HOLES / 2, fy + sy * FAN_HOLES / 2)
                                             for sx in (-1, 1) for sy in (-1, 1)])
        for name, ((vx, vy), size) in VENTS.items():
            setattr(self, name, sheet.Perforation(self.top.end, VENT_D, VENT_PITCH, size=size, at=on_top(vx, vy)))
        self.back_face = Datum.frame(at=(0 * mm, y1, 0 * mm), normal="+y")
        for name, ((n0, n1), z) in NOTCHES.items():
            setattr(self, f"{name}_notch", Extrude(Sketch.rect(n1 - n0, z - COVER_FOOT + 1 * mm).on(
                self.back_face, offset=xyz(x=(n0 + n1) / 2, z=(z + COVER_FOOT - 1 * mm) / 2)), 3 * COVER_T, cut=True))


class BayPost(Part):
    """One of the cover's four posts, 6061 round bar Ø10, from the base to the cover's top: an M4 tapped 10mm into
    each end (the cover's M4x10 down into its top, an M4x16 up through the base into its foot)."""

    process = "cnc"
    material = "aluminium_6061"
    designation = "bay cover post"

    def build(self):
        length = COVER_TOP - COVER_T
        self.body = Extrude(Sketch.circle(POST_D / 2), length)
        self.top_face = Datum.frame(at=(0 * mm, 0 * mm, length), normal="+z")
        self.foot_face = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.top_tap = Holes(*tap(M4, 10 * mm), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.top_face)
        self.foot_tap = Holes(*tap(M4, 10 * mm), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.foot_face)


# fab gaps 2026-11-07: the fan's own leads and draw (typical: no one fan's sheet read)
FAN_LEAD_SOURCE = Source("a 4010 24V fan's leads", "red + and black -, about 300mm; 0.05 to 0.1A at 24V", "typical",
                         note="the common 4010's (Sunon MF40102V1 and its like): any of them")


class BayFan(Part):
    """The cover's fan, a 4010 24V DC axial fan (bought: `FAN_SOURCE`), under the top over the controller, its four
    M3 thread-forming screws up through its corners into the top's collars. Its outline box with its bore and corner
    holes; fab gaps 2026-11-07: its `lead` (red +, black -) draws 0.1A at 24V (typical), its leads cut short and
    soldered to its feed's cores under heat-shrink at its edge."""

    process = "none"
    material = "fan_4010"
    heat_share = 1.0  # every watt it draws ends as heat (the electrics kit's loss figure; mostly into the air it moves)
    bought_source = FAN_SOURCE
    designation = "4010 24V fan"
    not_checked = ("its four screws into the cover's collars: a thread formed in a 1mm extruded hole is not one "
                   "screw_fits reads, so their engagement is not checked",)

    def own_density(self, name):
        if name != "fan_4010":
            return None
        return Quantity(15.0 / (40 * 40 * 10 / 1000), "density")

    def build(self):
        self.body = Box(FAN_SIZE, FAN_SIZE, FAN_T).at(0 * mm, 0 * mm, -FAN_T)
        self.face = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.bore = Holes(FAN_BORE - 1 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.face)
        self.holes = Holes(3.4 * mm, at=[xyz(x=sx * FAN_HOLES / 2, y=sy * FAN_HOLES / 2)
                                         for sx in (-1, 1) for sy in (-1, 1)]).through(self.face)
        # its leads leave its frame's corner by the bore's edge, toward -y (assumed: the common 4010's)
        self.lead_frame = Datum.frame(at=(0 * mm, -FAN_SIZE / 2, -FAN_T / 2), normal="-y")
        self.port("lead", self.lead_frame, power=Power.into((20 * V, 28 * V), amps=0.1 * A, basis="typical",
                                                           source=FAN_LEAD_SOURCE.title),
                  pins=(Pin("RD", "+", source=FAN_LEAD_SOURCE.title), Pin("BK", "-", source=FAN_LEAD_SOURCE.title)))
