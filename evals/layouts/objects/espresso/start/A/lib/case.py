"""The case: stainless sheet metal, the chassis, the side panels, the top cover, the fascia, the back panel, four feet,
the drip tray and its grate. Parts are placed in the machine's axes.

The machine's axes: x across (+x to the right), y from the front (-y) to the back (+y), z up; the origin is the
middle of the case on the floor. Every sub-assembly is placed at that origin and puts its parts in these axes. The
dimensions the case is cut for (the openings and the fittings' places) are here too, imported by the sub-assemblies that
fill them.

Dimensions that more than one sub-assembly reads (mm). Dimensions shared by the case's parts (mm)."""
from aicad import Assembly, Box, Cylinder, Extrude, Holes, Part, Sketch, mm, xyz
from aicad.kits import mech, sheet
from aicad.kits.devices import inlet

# --- the case -----------------------------------------------------------------------------------------------------
W = 280.0            # the case's outside width (the brief: at most 300mm for the whole machine)
D = 260.0            # the case's outside depth; the portafilter and its handle stand out in front of it
HALF_W = W / 2
HALF_D = D / 2
FOOT_H = 10.0        # the feet's height: the chassis's underside
SHEET = 1.2          # stainless sheet thickness (assumed: the usual 1.2mm for a domestic machine's case)
BASE_TOP = FOOT_H + SHEET    # the chassis base's top face: what the tray and the pump stand on
TOP_Z = 340.0        # the top cover's top face
SIDE_LIP = 20.0      # the chassis side lips' outside height above the base's underside (the side panels start there)

TRAY_H = 30.0        # the drip tray's height
GRATE_T = 3.0        # the drip grate's thickness
GRATE_TOP = BASE_TOP + TRAY_H + GRATE_T     # what a cup stands on

FOOT_X = 112.0      # the feet's places, from the middle
FOOT_Y = 92.0
FOOT_D = 24.0       # a foot's diameter
BEND_R = 1.2        # the sheet's inside bend radius ([sheet] radius in project.toml)
FASCIA_W = 2 * HALF_W - 2 * SHEET   # the fascia and the back panel, between the side panels
TRAY_W = 150.0                      # the drip tray's outside width
SLOT_W = TRAY_W + 4.0               # its opening in the fascia
TRAY_LEN = 190.0                    # the drip tray's outside length
TRAY_FRONT = -245.0                 # its front edge (the case's front is at -130; the handle stands out to -288)
TRAY_PULL = 160.0                  # how far the tray is pulled out to empty it

# --- what the case, the hydraulics, the group and the electrics each reach by ------------------------------------------------
PIPE_OD = 8.0        # the tube between the parts: 8mm outside, 6mm inside
GROUP_ARM_D = 40.0   # the group's arm, through the fascia
FASCIA_Y = -HALF_D   # the fascia's outside face
SWITCH_X, SWITCH_Z = -90.0, 300.0     # the power switch, a 22mm panel hole
SWITCH_HOLE = 22.0
GAUGE_X, GAUGE_Z = 0.0, 300.0         # the pressure gauge, a 52mm panel hole
GAUGE_HOLE = 52.0
MAINS_INLET_X, MAINS_INLET_Z = 90.0, 70.0   # the mains inlet in the back panel
STUD_X, STUD_Y = 100.0, 96.0          # the earth stud on the chassis base

# --- the group, on the front ---------------------------------------------------------------------------------------
GROUP_X = 0.0

# --- the boiler's axis, where the group's feed passes the fascia; the steam wand's valve and height, the tank's opening ----
BOILER_Z = 215.0
STEAM_X = 90.0       # the steam wand's valve on top; the wand goes straight forward from it
WAND_Z = 285.0       # the wand's height where it passes the fascia
GROUP_FEED_Z = BOILER_Z      # the group's feed leaves the front of the shell at the boiler's axis
TANK_W, TANK_D = 196.0, 112.0    # the tank's outside; 2.1 litres inside at 2mm walls
TANK_Y = 66.0        # the tank's middle, at the back, clear of the boiler (y -103 to -17)

IEC = inlet("SCHURTER_KD")


class BackPanel(Part):
    """The back panel: a stainless sheet between the side panels; it holds the mains inlet."""
    process = "sheet"
    material = "stainless_316"

    def build(self):
        height = TOP_Z - SHEET - BASE_TOP
        self.plate = Box(FASCIA_W * mm, SHEET * mm, height * mm).at(0 * mm, (HALF_D - SHEET / 2) * mm, BASE_TOP * mm)
        cw, ch = IEC.cutout
        # the inlet's cut-out (its long side across) and its two M3 screws, from the part's catalogue row
        self.inlet_cut = Extrude(Sketch.rect(ch * mm, cw * mm).on(
            self.plate.back, offset=xyz(x=MAINS_INLET_X * mm, z=MAINS_INLET_Z * mm)), SHEET * mm, cut=True)
        self.inlet_screws = Holes(3.2 * mm, SHEET * mm, at=[xyz(x=MAINS_INLET_X * mm, z=(MAINS_INLET_Z + u * IEC.screws / 2) * mm)
                                                            for u in (-1, 1)]).through(self.plate.back)
        self.port("outer", self.plate.back)


class Chassis(Part):
    """The chassis: the case's base pan, one stainless blank with two side lips bent up (the side panels stand on them)."""
    process = "sheet"
    material = "stainless_316"

    def build(self):
        self.base = Extrude(Sketch.rect(W * mm, D * mm), SHEET * mm)
        self.left = sheet.Flange(self.base.side["-u"], height=SIDE_LIP * mm, toward=self.base.end)
        self.right = sheet.Flange(self.base.side["+u"], height=SIDE_LIP * mm, toward=self.base.end)
        feet = [xyz(x=x * mm, y=y * mm) for x in (-FOOT_X, FOOT_X) for y in (-FOOT_Y, FOOT_Y)]
        self.feet = Holes(5.5 * mm, SHEET * mm, at=feet).through(self.base.end)
        self.stud = Holes(5.5 * mm, SHEET * mm, at=[xyz(x=STUD_X * mm, y=STUD_Y * mm)]).through(self.base.end)
        self.port("left_outer", self.left.outer)
        self.port("right_outer", self.right.outer)


class DripGrate(Part):
    """The drip grate: a perforated stainless plate lying on the drip tray's rim; the cup stands on it."""
    process = "sheet"
    material = "stainless_316"

    def build(self):
        inside = 2 * (SHEET + BEND_R + 2)     # the tray's walls and a clearance each side
        self.plate = Extrude(Sketch.rect((TRAY_W - inside) * mm, (TRAY_LEN - inside) * mm), GRATE_T * mm)
        self.slots = sheet.Perforation(self.plate.end, 4 * mm, 8 * mm, size=((TRAY_W - inside - 16) * mm,
                                                                              (TRAY_LEN - inside - 16) * mm))
        self.port("top", self.plate.end)


class DripTray(Part):
    """The drip tray: a stainless sheet tray, one blank bent up on four sides; it slides out of the front on the chassis."""
    process = "sheet"
    material = "stainless_316"

    def build(self):
        out = 2 * (BEND_R + SHEET)    # the bends and legs stand outside the blank's edge
        self.base = Extrude(Sketch.rect((TRAY_W - out) * mm, (TRAY_LEN - out) * mm), SHEET * mm)
        self.front = sheet.Flange(self.base.side["-v"], height=TRAY_H * mm, toward=self.base.end)
        self.back = sheet.Flange(self.base.side["+v"], height=TRAY_H * mm, toward=self.base.end)
        self.left = sheet.Flange(self.base.side["-u"], height=TRAY_H * mm, toward=self.base.end)
        self.right = sheet.Flange(self.base.side["+u"], height=TRAY_H * mm, toward=self.base.end)


class Foot(Part):
    """A rubber foot, pressed into the chassis; the same part at each corner."""
    process = "none"      # bought: a moulded rubber foot with a screw
    material = "rubber"

    def build(self):
        self.pad = Cylinder(FOOT_D / 2 * mm, FOOT_H * mm)


class FrontFascia(Part):
    """The front fascia: a stainless sheet between the side panels; it holds the power switch and the pressure gauge and
    lets the group's arm, the steam wand and the drip tray through."""
    process = "sheet"
    material = "stainless_316"

    def build(self):
        height = TOP_Z - SHEET - BASE_TOP
        self.plate = Box(FASCIA_W * mm, SHEET * mm, height * mm).at(0 * mm, (FASCIA_Y + SHEET / 2) * mm, BASE_TOP * mm)
        self.switch = Holes(SWITCH_HOLE * mm, SHEET * mm, at=[xyz(x=SWITCH_X * mm, z=SWITCH_Z * mm)]).through(self.plate.front)
        self.gauge = Holes(GAUGE_HOLE * mm, SHEET * mm, at=[xyz(x=GAUGE_X * mm, z=GAUGE_Z * mm)]).through(self.plate.front)
        self.arm = Holes((GROUP_ARM_D + 4) * mm, SHEET * mm, at=[xyz(x=GROUP_X * mm, z=GROUP_FEED_Z * mm)]).through(self.plate.front)
        self.wand = Holes((PIPE_OD + 4) * mm, SHEET * mm, at=[xyz(x=STEAM_X * mm, z=WAND_Z * mm)]).through(self.plate.front)
        # the drip tray's slot, open at the bottom edge: a notch the tray and its slides go through
        notch_h = TRAY_H + GRATE_T + 1 + 4    # the tray and its grate, a millimetre over, and 4mm under the edge
        self.slot = Extrude(Sketch.rect(SLOT_W * mm, notch_h * mm).on(
            self.plate.front, offset=xyz(x=0 * mm, z=(BASE_TOP - 4 + notch_h / 2) * mm)), SHEET * mm, cut=True)


class SidePanel(Part):
    """A side panel: a flat stainless sheet, the case's wall; the same part on both sides."""
    process = "sheet"
    material = "stainless_316"

    def build(self):
        height = TOP_Z - SHEET - FOOT_H - SIDE_LIP   # from the chassis lip's top to the top cover's underside
        self.sheet = Extrude(Sketch.rect(SHEET * mm, D * mm), height * mm)


class TopCover(Part):
    """The top cover: a stainless sheet with the opening the tank lifts out through."""
    process = "sheet"
    material = "stainless_316"

    def build(self):
        self.sheet = Extrude(Sketch.rect(W * mm, D * mm), SHEET * mm)
        # the tank's opening: the tank's outside and a millimetre each side
        self.opening = Extrude(Sketch.rect((TANK_W + 2) * mm, (TANK_D + 2) * mm).on(
            self.sheet.end, offset=xyz(x=0 * mm, y=TANK_Y * mm)), SHEET * mm, cut=True)


class Case(Assembly):
    """The case: stainless sheet metal, the chassis, the side panels, the top cover, the fascia, the back panel, four feet,
    the drip tray and its grate. Parts are placed in the machine's axes."""
    def build(self):
        self.chassis = Chassis().at(0 * mm, 0 * mm, FOOT_H * mm)
        self.side_left = SidePanel().at((-HALF_W + SHEET / 2) * mm, 0 * mm, (FOOT_H + SIDE_LIP) * mm)
        self.side_right = SidePanel().at((HALF_W - SHEET / 2) * mm, 0 * mm, (FOOT_H + SIDE_LIP) * mm)
        self.top_cover = TopCover().at(0 * mm, 0 * mm, (TOP_Z - SHEET) * mm)
        self.front_fascia = FrontFascia()
        self.back_panel = BackPanel()
        self.feet = [Foot().at(x * mm, y * mm, 0 * mm) for x in (-FOOT_X, FOOT_X) for y in (-FOOT_Y, FOOT_Y)]
        self.drip_tray = DripTray().at(0 * mm, (TRAY_FRONT + TRAY_LEN / 2) * mm, BASE_TOP * mm)
        self.drip_grate = DripGrate().at(0 * mm, (TRAY_FRONT + TRAY_LEN / 2) * mm, (BASE_TOP + TRAY_H) * mm)
        self.port("left_outer", self.chassis.left_outer)
        self.port("right_outer", self.chassis.right_outer)
        self.port("back_outer", self.back_panel.outer)
        self.port("grate_top", self.drip_grate.top)
        # the drip tray slides out of the front on the chassis, its grate on it
        self.tray_slide = mech.Slide(self.drip_tray, along="-y", range=(0 * mm, TRAY_PULL * mm), carried=[self.drip_grate],
                                     rides=[self.chassis])
        self.port("tray_travel", self.tray_slide)
