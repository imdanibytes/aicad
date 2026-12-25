"""The router in its cabinet (spec `2026-11-16-aicad-router-enclosure-design.md` §4 to §6): the integration proof of the
cabinet kit (`aicad.kits.cabinet`), the brand kit (`aicad.kits.brand`) and the router's enclosure redesign
(lib/enclosure.py), in aicad Works' Graphite look.

    aicad build parts/enclosed.py                         the door shut
    aicad build parts/enclosed.py -o door_angle=100deg    the door at its stop
    aicad render parts/enclosed.py -o door_angle=100deg

Intake.
- Purpose: close the desktop router (parts/router.py, redesigned: lib/enclosure.py) against chips and dust in a cabinet
  a customer would buy, every check the open machine has still green (given: Daniel, 2026-11-15).
- The machine: `CabinetRouter`, the router configured, not copied (`controls_at = "remote"`, `inlet_at = "remote"`,
  `bays = "covered"`); this assembly places its control station and its inlet plate and owns their cables, so it
  yields the router's `mains_checks`.
- The look: `brand.GRAPHITE` (spec §2), held by `brand.style_ok`.

Sizes (mm, measured on the redesigned router at its travel's corners, 2026-11-16: x -295 to 373, y -320 to 320 (the
table at y_pos ±150), z -37.4 (its feet) to 547.5 (Z's motor)):
- The cabinet: 720 wide, 700 deep, 640 high outside (`SIZE`), 1.5mm DC01, every outer bend 3mm inside (2t: the brand's
  radius). The router 40mm left of its middle (`ROUTER_X`): 23.5mm from its left side (the base and the left bay's
  cover) to the left wall, 25.5mm from the mains box to the right wall, 33.5mm from the base's right edge to the
  filter fan's housing (75mm deep inside the right wall). Front: 20.75mm from the table at y -150 to the door frame;
  back 28.5mm. Roof: 52mm over Z's motor (it rides X, not Z), 238mm over the spindle's top (read hot,
  variants/thermal_enclosed.py). The router stands on the cabinet's floor on its six Newport feet, each over a rail
  of the floor's support (`FloorRail`). The body's one blank (the kit bends it from one) unfolds to 2156 x 2076mm,
  over a 1250 x 2500mm stock sheet: `sheet-size`, allowed on the kit's body from here with that reason (a body this
  size is made of several blanks welded: the kit's carry-over).
- The door: on the front, hinged on the left (the controls are on the right, so it swings away from them), 20mm lips
  all round, a 3mm reveal (the brand's), 665 x 585mm; a 540 x 420mm window of 6mm smoked polycarbonate (EN 12417's
  guard glazing; its pane 558 x 438mm, clamped behind the opening: the glass seen, 540 x 420, is 58% of the door: the
  brand asks half). Its EPDM sponge gasket on a frame set
  6.25mm behind it (the middle of the gasket's 25 to 50%). Its stop: 100deg (`DOOR_STOP`), past which its hinges
  are not checked.
- The plinth (`Plinth`): the cabinet stands on a 180mm bent graphite box (1.5mm DC01, its corners welded) on four RS PRO
  stud mounts (RS 1264314, 54.6kg each), on its side walls' 25mm top returns, fixed by six M6 weld studs (ISO 13918
  PT) on the floor's underside down through the returns, a nyloc nut on each from inside the plinth (fitted before
  the fascia): no head on any face. Under the floor, three rails (`FloorRail`, RHS 40 x 30 x 2, each on two posts
  to the plinth's bottom by its side walls) carry the router's feet: the floor (1.5mm, about 717 x 700mm between its
  edges) is not a plate the feet bend. Its front is the chalk fascia (`Fascia`): the controls lower right of the
  front, below the door's swing (the brand's place for them), the stop on a yellow legend disc over a start in black;
  the fascia is their panel (1.5mm, in the XB5's 1 to 6mm), each clamped by its own ring, so no screw shows. Its back
  carries the mains inlet's plate (lib/remote.py's), on the service face, four M4 from outside into PEM CLS-M4-1
  clinch nuts pressed in from inside.
  Why a plinth, not the cabinet's own front: the kit's front is all door and lips, with the door frame behind them,
  so a station there would need a cut through the lip and the frame both, behind the gasket line (an opening the
  seal does not close); in the plinth the controls are outside the sealed box and their cores enter it as any cable
  does, through an entry `entries_ok` reads.

Openings, each where it is for a reason:
- `ctl`: an M16 gland in the floor, front right, in front of the router's base, on a sleeved bundle
  (`cabinet.SLEEVE_PET_10`, five lanes): the four control cores between the station in the plinth and the cabinet
  (the feed to the stop, the stop's output to the door's interlock, the interlock's output to the start, the start's
  output to the coil) and the cabinet's bond, in a braided sleeve the gland clamps (its strain relief and its seal;
  the sleeve bought, `buy`), 9.4mm over the sleeve in the gland's 4 to 10mm.
- `cord`: an M16 gland in the floor behind the mains box: the inlet's H05VV-F 3G1 cord from the box's rear gland
  down into the plinth and to the inlet on its back.
- `data`: an M16 gland in the back panel by the controller, plugged (assumed: the DLC32 is run over WiFi; a USB cable
  takes the plug's place, 4 to 10mm).
- `fan`: a 120mm filter fan low in the right wall, blowing in at the height of the driver lid's +x vent field (z 48 on
  the router), in front of the mains box: the drivers' and the LRS-350's air.
- `outlet`: a 120mm outlet filter in the roof over the left bay's 40mm fan, which blows up through its cover's top.
  No duct joins the two: the fan's air rises into the cabinet's one air space (the chip chamber is that space too),
  and the outlet, the nearest way out, takes the cabinet's air as a whole (the filter fan's flow). A duct from the
  bay's cover to the outlet's housing, clear of the gantry's travel, is a carry-over (the spec §8).

The earth (IEC 60204-1 8.2): the plinth's M5 stud on its bottom by the station (`pe_stud`, welded on) is the main
earth terminal. The inlet's PE tab to it (a 2.5mm² green-yellow lead), the cord's green-yellow core from it to the
mains box's stud (whose four lugs are the three supplies' and the cord's), the cabinet's bond to it (the kit's body
stud on the floor, `cabinet.shell(earth=)`, out through the control gland's fifth lane) and the fascia's stud to it:
four lugs. The door is strapped to the body's stud across its hinge (the kit's). electrics_ok's earthed walks each
stud to the inlet's PE. Not bonded by a conductor: the door frame (welded to the body), the hinges and the vents
(through their fixings), the inlet plate (on its four M4 into the plinth's clinch nuts, the paint kept off their
seats: assumed), the interlock's block. A contract gap: a stud is a part placed against a panel, and nothing in the
vocabulary says the panel is bonded through it (no "this sheet part's earth is that stud"), so a conductive part with
no stud is not flagged: the parts above are listed here by hand.

The door's interlock (spec §4 item 3): a tongue-actuated safety switch (ISO 14119 type 2; `INTERLOCK`, one NC opening
positively) on a block on the floor behind the door frame, front right, its tongue on the door's inside face. It is in
series with the stop in the hold-in circuit: the stop's output runs to the switch, the switch's output to the start
and the contactor's hold-in pole. Opening the door drops the contactor, and closing it does not restart the machine
(the start is momentary): `estop_ok` reads it as a second stop (the vocabulary already holds one: a `MainsButton` on
a `ButtonSpec` of its own, not momentary, positive opening). Its fixings and its tongue's guard are not modelled.

Assumed: the filter fan's 24V feed (the kit's vents have no electrical ports: not wired, not counted in electrics_ok);
the plinth's and the fascia's fixings (welded corners, the fascia on four PEM studs from inside, not modelled); the
interlock block's two M4 up through the floor (a drill() into the kit's body from here is refused: the body is not a
child of this assembly: so the floor's fixings are weld studs, which need no hole). The bought vents and glands take
the shell's graphite (the kit gives an opening no colour of its own: they are bought black or grey).

The look: `brand.style_ok` with the door shut (opened, the inside is on show, which the palette does not govern). The
brand kit's sight lines stop at the window's pane, so the router behind it is the inside, as a part behind a panel is:
the brand's rule exempts what is inside the shell, and the glass is part of the shell. Painted: the body, its door
frame, hinges, vents and glands, the plinth and the inlet plate graphite; the door and the fascia chalk; the handle
signal orange; the pane smoke; the gaskets and the feet black; the stop safety red on its yellow disc, the two
declared the safety devices (`safety=`: the brand's safety colours are theirs only).

Checks: the cabinet kit's three; the brand's; the router's own (its checks, and its mains side here: electrics_ok,
wiring_ok, estop_ok on the stop and on the interlock); the router clear of the cabinet as posed (`no_interference`;
the tests build it at its travel's eight corners and read its bounding box inside `interior()`, its feet each over a
rail: a `turns_ok` from here sweeps every pair of the router's again, its own switch strikers among them, which only
its own checks own); the door and its tongue clear of the router, the plinth, the station and the interlock at its
pose (shut, and at `DOOR_STOP` in the tests); the rails clear of the shell, the plinth, the station and the inlet
plate; the feet; the inlet plate's screws. Not checked: the floor studs' nuts (a stud has no hole for screw_fits, as
the router's feet)."""
from lib.remote import (
    CORD,
    CORE,
    PLATE_SCREWS,
    PLATE_T,
    START_Y,
    STOP_Y,
    TAB,
    ControlStation,
    InletPlate,
    rounded,
)
from parts.router import Router
from aicad import *
from aicad import hole
from aicad.cards import Source
from aicad.kits import brand, cabinet, sheet, structure
from aicad.kits.devices import (
    ButtonHead,
    ButtonSpec,
    EarthStud,
    MainsButton,
    button,
)
from aicad.parts import (
    ClinchNut,
    Foot,
    Nut,
)
from aicad.kits.wiring import Cable, estop_ok

GRAPHITE, CHALK, ORANGE, SMOKE, BLACK = "graphite #2E3135", "chalk #E8E6E1", "signal orange #F05A1A", "smoke #6B7682", \
    "black #111111"
SAFETY_RED, SAFETY_YELLOW = "safety red #C8102E", "safety yellow #FFD100"

SIZE = (720.0, 700.0, 640.0)         # the cabinet outside (w, d, h)
W, D, H = SIZE
T = 1.5                              # its sheet
PH = 180.0                           # the plinth's height: the cabinet's floor on it
ROUTER_X = -40.0                     # the router's origin from the cabinet's middle
ROUTER_FOOT = 37.4                   # the router's origin over its feet's bottoms (its feet 25.4, its base 12)
DOOR_STOP = 100 * deg

PE_CORE, LUG = "H07V_K_25_GNYE", "RING_M5"  # the bonds: 2.5mm² green-yellow single cores on M5 ring lugs
SPEC = cabinet.shell(
    (W * mm, D * mm, H * mm),
    door=cabinet.door(hinge="left", window=cabinet.window((540 * mm, 420 * mm), colour=SMOKE), colour=CHALK,
                      handle_colour=ORANGE),
    openings=[
        # the floor (u runs -x, v +y): the control cores' gland in front of the base (the four cores and the
        # cabinet's bond in a braided sleeve, the gland clamping the sleeve), the cord's gland behind the mains box
        cabinet.entry("bottom", (-230 * mm, -288 * mm), cabinet.GLAND_M16, name="ctl", sleeve=cabinet.SLEEVE_PET_10,
                      lanes=5),
        cabinet.entry("bottom", (-300 * mm, 100 * mm), cabinet.GLAND_M16, name="cord"),
        # the back (u runs -x seen from behind): the controller's data entry, plugged
        cabinet.entry("back", (275 * mm, -200 * mm), cabinet.GLAND_M16, name="data", plugged=True),
        # the right wall (u runs +y): the fan at the driver lid's vent field; the roof (u +x, v +y): the outlet over the
        # left bay's fan
        cabinet.vent("right", (-235 * mm, -233 * mm), cabinet.FAN_120, name="fan"),
        cabinet.vent("top", (-275 * mm, -112 * mm), cabinet.GRILLE_120, name="outlet"),
    ],
    colour=GRAPHITE,
    # the body's earth stud on the floor, front left, by the hinge (the door's strap to it across the hinge: the kit's)
    earth=(300 * mm, -300 * mm))

# the control station on the fascia (world: the fascia's front at y -D/2)
FASCIA_T = 1.5
LEGEND_T = 1.0                       # the stop's yellow legend disc under its head (ISO 13850 4.3.6)
STATION_AT = (280.0, 95.0)           # the station's middle (x, z) on the fascia
# the inlet plate on the plinth's back (x, z)
INLET_AT = (250.0, 90.0)
FEET = [(sx * (W / 2 - 40), sy * (D / 2 - 40)) for sx in (-1, 1) for sy in (-1, 1)]

# the door's interlock (cabinet axes = world x, y; z over the cabinet's floor's underside)
ILK_X, ILK_Z = 265.0, 70.0           # the switch's middle
ILK_FRONT = -344.0                   # its origin plane (its body starts 6mm behind it, clear of the door frame)
ILK_BODY = (94.0, 31.0, 36.0)        # its envelope: along x, along z, its depth along y with the 6mm in front
KEY_X = 300.0                        # the tongue on the door, by the switch's head end

INTERLOCK_SOURCE = Source("a tongue-actuated safety switch, ISO 14119 type 2 (the class of Schneider's XCS-PA and "
                          "Pizzato's FS: 1 NC opening positively, IEC 60947-5-1 Annex K)", "AC-15 3A at 240V; Ith 10A; "
                          "body about 94 x 31 x 30mm", "typical",
                          note="assumed: the class's figures, no maker's sheet read; buy one whose NC opens "
                               "positively (every ISO 14119 interlock does)")
INTERLOCK = ButtonSpec("DOOR_INTERLOCK", ("NC",), ((6.0, 120.0), (3.0, 240.0)), 10.0, estop=False,
                       positive_opening=True, momentary=False, hole=22.3, head=(31.0, 0.0), depth=ILK_BODY[2],
                       body=ILK_BODY[:2], what="door interlock: a tongue-actuated safety switch, 1 NC, positive opening",
                       origin=INTERLOCK_SOURCE)
# the router's travel (its own axes, mm): the tests build it at the corners of this box and read its bounding box
# inside `interior()`
TRAVEL = {"x_pos": (-150.0, 150.0), "y_pos": (-150.0, 150.0), "z_pos": (-40.0, 40.0)}
# the router's six feet (its own axes: parts/router.py's FEET) over the floor frame's three rails
RAIL_Y = (-240.0, 40.0, 251.5)       # each rail's middle (y), under the feet at y -240, at y 40, and at y 250 and 253
RAIL = (30.0, 40.0, 2.0)             # each rail an RHS 30 wide, 40 deep, 2 wall (EN 10219 S235)
RAIL_X = 329.0                       # each rail runs x -329 to 329, 1.5mm clear of the plinth's top returns
POST = (30.0, 2.0)                   # a post under each rail's end, RHS 30 x 30 x 2, from the plinth's bottom up
RETURN = 25.0                        # the plinth's side walls returned inward at the top: the cabinet stands on them
FIX_X = W / 2 - 15.0                 # the cabinet's M6 weld studs through the returns (x ±345), at these y
FIX_Y = (-250.0, 0.0, 250.0)
PE_AT = (200.0, -250.0)              # the plinth's earth stud on its bottom (x, y): the cabinet's main earth terminal
FASCIA_PE = (150.0, 60.0)            # the fascia's earth stud on its back (x, z)


def interior() -> tuple:
    """The cabinet's inside as a box ((x0, y0, z0), (x1, y1, z1)), mm, its axes: inside its walls, behind the door
    frame (its plate's back face) and under its roof."""
    return ((-W / 2 + T, SPEC.frame_y() + T, T), (W / 2 - T, D / 2 - T, H - T))


START_BLACK = Source("Schneider Harmony XB5AA21, black flush pushbutton, 1 NO", "as the XB5AA31 (green) but black",
                     "typical", note="assumed: the XB5AA31's sibling in black (IEC 60204-1 10.2.1 allows white, grey, "
                                     "black or green for a start; the brand's palette has black); not read")


class CabinetRouter(Router):
    """The router configured for its cabinet (lib/enclosure.py): its stop and start and its inlet remote, its bays
    covered, and no `remote_parts()` of its own: `EnclosedRouter` places them and yields its mains checks. It exports
    the mains box's parts the enclosure's cables land on or pass (`lbar`, `nbar`, `stud`, `k`, `ctl_gland`,
    `cord_gland`): the box's `mains` port alone does not reach into it; and its spindle (`spindle`)."""

    controls_at = "remote"
    inlet_at = "remote"
    bays = "covered"

    def build(self):
        super().build()
        # the mains box's parts the enclosure's cables land on or pass (its owner declares them: lib/remote.py's
        # control_cores and inlet_cord name them through the box)
        for name in ("lbar", "nbar", "stud", "k", "ctl_gland", "cord_gland"):
            self.port(name, getattr(self.mains, name))
        # the spindle, for the enclosure's hot clearance from its top to the roof (variants/thermal_enclosed.py)
        self.port("spindle", self.x.spindle)


class Fascia(Part):
    """The plinth's front: a chalk plate of 1.5mm DC01 between its walls, the stop's and the start's 22.3mm holes
    through it (the XB5's panel is 1 to 6mm: the buttons clamp the fascia by their own rings, so no screw shows)."""

    process = "sheet"
    material = "steel"
    designation = "plinth fascia"

    def build(self):
        w, h = W - 2 * 4.5 - 2.0, PH - 4.0  # clear of the plinth's bends (4.5mm outside) and its top returns
        self.back_plane = Datum.frame(at=(0 * mm, (-D / 2 + FASCIA_T) * mm, 0 * mm), normal="-y")
        self.plate = Extrude(Sketch.rect(w * mm, h * mm).on(self.back_plane, offset=xyz(x=0 * mm, z=(2.0 + h / 2) * mm)),
                             FASCIA_T * mm)
        self.front = Datum.frame(at=(0 * mm, -D / 2 * mm, 0 * mm), normal="-y")
        sx, sz = STATION_AT
        self.stop_hole = Holes(hole.panel(button("XB5AS8444").panel_part), at=[xyz(x=sx * mm, z=sz * mm + STOP_Y)]
                               ).through(self.front)
        self.start_hole = Holes(hole.panel(button("XB5AA31").panel_part), at=[xyz(x=sx * mm, z=sz * mm + START_Y)]
                                ).through(self.front)


class Plinth(Part):
    """The cabinet's stand: one blank of 1.5mm DC01, its bottom with the left, right and back walls bent up (3mm inside,
    the brand's radius), the side walls returned inward 25mm at the top for the cabinet's floor to stand on (`RETURN`),
    the back corners closed and welded; open at the front for the fascia. The inlet plate's cut-out in its back, its M4
    clinch nuts; the clearance holes in the returns for the cabinet's six M6 weld studs (`FIX_X`, `FIX_Y`); the feet's
    holes drilled by `EnclosedRouter`. World axes."""

    process = "sheet"
    material = "steel"
    designation = "cabinet plinth"

    def build(self):
        b = 3.0 + T  # the bends' outside radius
        self.floor_plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.bottom = Extrude(Sketch.rect((W - 2 * b) * mm, (D - b) * mm).on(self.floor_plane,
                                                                            offset=xyz(x=0 * mm, y=-b / 2 * mm)), T * mm)
        wall = (PH - b) * mm
        self.left = sheet.Flange(self.bottom.side["-u"], height=wall, toward=self.bottom.end, radius=3 * mm)
        self.right = sheet.Flange(self.bottom.side["+u"], height=wall, toward=self.bottom.end, radius=3 * mm)
        self.back = sheet.Flange(self.bottom.side["+v"], height=wall, toward=self.bottom.end, radius=3 * mm)
        self.corner_l = sheet.Corner(self.back, self.left)
        self.corner_r = sheet.Corner(self.back, self.right)
        self.top_l = sheet.Flange(self.left.end, RETURN * mm, toward=self.left.inner, radius=3 * mm)
        self.top_r = sheet.Flange(self.right.end, RETURN * mm, toward=self.right.inner, radius=3 * mm)
        # the cabinet's six M6 weld studs down through the returns, a nyloc nut on each from inside the plinth
        self.top_face = Datum.frame(at=(0 * mm, 0 * mm, PH * mm), normal="+z")
        self.fix_holes = Holes(hole.clearance(M6), T * mm, at=[xyz(x=sx * FIX_X * mm, y=y * mm) for sx in (-1, 1)
                                                              for y in FIX_Y]).through(self.top_face)
        self.back_face = Datum.frame(at=(0 * mm, D / 2 * mm, 0 * mm), normal="+y")
        cw, ch = (70 * mm, 31 * mm)  # the Schurter KD's cut-out (lib/remote.py's InletPlateBody's)
        self.inlet_cut = Extrude(rounded(cw, ch, 2 * mm).on(self.back_face, offset=xyz(x=INLET_AT[0] * mm,
                                                                                     z=INLET_AT[1] * mm)),
                                 T * mm, cut=True)
        # the inlet plate's four clinch nuts (PEM CLS-M4-1, pressed from inside), on lib/remote.py's PLATE_SCREWS
        self.inlet_nuts = Holes(hole.clinch("CLS-M4-1"), T * mm, at=[xyz(x=INLET_AT[0] * mm + u, z=INLET_AT[1] * mm + v)
                                                                    for u, v in PLATE_SCREWS]).through(self.back_face)
        self.allow("sheet-bend-order", reason="a plinth: its walls bent on a panel bender and the corners welded, not "
                                              "on a press brake's straight punch")


class FloorRail(Part):
    """One of the cabinet floor's three supports under the router's feet (each foot over one, `RAIL_Y`): a rail of
    steel RHS 40 x 30 x 2 (EN 10219, S235) across the plinth under the floor, x -329 to 329 (`RAIL_X`, clear of the
    plinth's top returns), its top against the floor's underside; each end on a post of RHS 30 x 30 x 2 standing on
    the plinth's bottom, 30mm in from its side walls, over the line of the plinth's feet. Welded, then welded into
    the plinth before it is coated. Built at y 0 (placed at its line), world axes otherwise.

    The load: the router's 55kg on its six feet, each over a rail; the rails to the posts, the posts to the plinth's
    bottom beside its side walls, the walls (each a 1.5 x 180mm web) to the four mounts. Not checked: the floor's own
    stiffness between the rails (1.5mm DC01 spanning about 280mm between them, under no load of the router's: a
    carry-over), the rails' bending (a 666mm span under two feet's 20kg at most, an RHS 40 x 30 x 2: under 0.1mm,
    estimated by hand, not by the structure kit), and the bottom's local bending under each post."""

    process = "none"
    material = "steel"
    designation = "cabinet floor rail: RHS 40 x 30 x 2 on 2 posts RHS 30 x 30 x 2, S235, welded"

    def build(self):
        w, h, t = RAIL
        pw, pt = POST
        end = Datum.frame(at=(-RAIL_X * mm, 0 * mm, (PH - h / 2) * mm), normal="+x")
        far = Datum.frame(at=(RAIL_X * mm, 0 * mm, (PH - h / 2) * mm), normal="+x")
        self.rail_at, self.rail_end = end, far
        self.rail = Extrude(Sketch.rect(w * mm, h * mm).on(end), 2 * RAIL_X * mm)
        self.rail_bore = Extrude(Sketch.rect((w - 2 * t) * mm, (h - 2 * t) * mm).on(far), 2 * RAIL_X * mm, cut=True)
        for sx, side in ((-1, "l"), (1, "r")):
            x = sx * (RAIL_X - pw / 2)
            foot = Datum.frame(at=(x * mm, 0 * mm, T * mm), normal="+z")
            top = Datum.frame(at=(x * mm, 0 * mm, (PH - h) * mm), normal="+z")
            setattr(self, f"post_{side}_at", foot)
            setattr(self, f"post_{side}_top", top)
            setattr(self, f"post_{side}", Extrude(Sketch.rect(pw * mm, pw * mm).on(foot), (PH - h - T) * mm))
            setattr(self, f"post_{side}_bore", Extrude(Sketch.rect((pw - 2 * pt) * mm, (pw - 2 * pt) * mm).on(top),
                                                       (PH - h - T) * mm, cut=True))


class FloorStud(Part):
    """An M6 x 16 weld stud (ISO 13918 type PT, drawn arc stud welding) on the cabinet floor's underside, down through
    the plinth's top return; nothing shows inside or out. Its origin at the floor's underside, its stud along +z."""

    process = "none"
    material = "steel"
    designation = "M6 x 16 weld stud, ISO 13918 PT, steel"

    def build(self):
        self.body = Cylinder(3 * mm, 16 * mm)


class Legend(Part):
    """The emergency stop's yellow legend disc (ISO 13850 4.3.6: a yellow background behind the red actuator), 60mm
    across, under its head on the fascia. Bought, self-adhesive."""

    process = "none"
    material = "abs"
    designation = "emergency stop legend disc, yellow, 60mm"

    def build(self):
        self.disc = Cylinder(30 * mm, LEGEND_T * mm)
        self.hole = Extrude(Sketch.circle(11.25 * mm).on(self.disc.top), LEGEND_T * mm, cut=True)


class FasciaStation(ControlStation):
    """The control station in the fascia (lib/remote.py's, without its plate): the stop over the start, each head from
    the front (the stop's on its yellow disc) and its blocks clipped on behind, the fascia the panel they clamp. No
    link from the stop to the start: the door's interlock is between them, wired by `EnclosedRouter`. Origin at the
    fascia's front face on the station's middle, +z out of it, as `ControlStation`'s."""

    def build(self):
        self.stop = MainsButton("XB5AS8444", mains=self.mains).at(0 * mm, STOP_Y, 0 * mm)
        self.start = MainsButton("XB5AA31", mains=self.mains).at(0 * mm, START_Y, 0 * mm)
        self.legend = Legend(colour=SAFETY_YELLOW).at(0 * mm, STOP_Y, 0 * mm)
        self.stop_head = ButtonHead("XB5AS8444", colour=SAFETY_RED).at(0 * mm, STOP_Y, LEGEND_T * mm)
        self.start_head = ButtonHead("XB5AA31", colour=BLACK, bought_source=START_BLACK).at(0 * mm, START_Y, 0 * mm)
        for name in ("stop", "start"):
            self.port(name, getattr(self, name))


class InterlockBlock(Part):
    """The interlock's block: 6061, standing on the cabinet's floor behind the door frame's bottom flange, the switch
    on its top (its two M4 up through the floor and the switch's two into it: not modelled)."""

    process = "cnc"
    material = "aluminium_6061"
    designation = "door interlock block"

    def build(self):
        top = PH + ILK_Z - ILK_BODY[1] / 2
        self.body = Box(ILK_BODY[0] * mm, 16 * mm, (top - PH - T) * mm).at(ILK_X * mm, -316 * mm, (PH + T) * mm)


class InterlockKey(Part):
    """The interlock's tongue on the door's inside face, in the door's axes (its origin on the hinge axis, so it is
    placed as the door is and turns with it): 8 x 10 x 20mm, from the door's inside face to 0.5mm short of the
    switch's body (its slot not drawn)."""

    process = "none"
    material = "steel"
    designation = "door interlock tongue"

    def build(self):
        hx, hy = SPEC.hinge_axis()
        inner = -D / 2 + T
        self.body = Box(8 * mm, (ILK_FRONT + 6.0 - 0.5 - inner) * mm, 20 * mm).at(
            (KEY_X - hx) * mm, (inner - hy + (ILK_FRONT + 6.0 - 0.5 - inner) / 2) * mm, (PH + ILK_Z - 10) * mm)


class EnclosedRouter(Assembly):
    """The router in its cabinet (see the module): `door_angle` swings the door (0 shut, `DOOR_STOP` its stop);
    `x_pos`, `y_pos`, `z_pos` pose the router's axes."""

    door_angle: Angle = 0 * deg
    x_pos: Length = 0 * mm
    y_pos: Length = 0 * mm
    z_pos: Length = 0 * mm
    spec = SPEC  # the cabinet (plain, not a param: a variant gives its own)

    def build(self):
        self.feet = Foot("RS_PRO_1264314", colour=BLACK).at_each([Pose(x * mm, y * mm, 0 * mm) for x, y in FEET])
        self.plinth = Plinth(colour=GRAPHITE)
        drill(self.plinth, "foot_holes", hole.clearance(M8), under=[f.base for f in self.feet])
        self.fascia = Fascia(colour=CHALK)
        self.shell = cabinet.Cabinet(spec=self.spec, door_angle=self.door_angle, colour=GRAPHITE).at(0 * mm, 0 * mm,
                                                                                                  PH * mm)
        # the body's one blank over a stock sheet: the kit bends it from one (its carry-over)
        self.allow("sheet-size", on=self.shell.body,
                   reason="the kit bends the cabinet's body from one blank, 2156 x 2076mm, over a 1250 x 2500mm "
                          "stock sheet: a body this size is made of several blanks welded (the cabinet kit's "
                          "carry-over)")
        # the floor's support under the router's feet, and the cabinet fixed to the plinth: six M6 weld studs on the
        # floor's underside down through the returns, a nyloc nut on each from inside the plinth (nothing shows)
        self.rails = []
        for i, y in enumerate(RAIL_Y):
            rail = FloorRail().at(0 * mm, y * mm, 0 * mm)
            setattr(self, f"rail_{i}", rail)
            self.ride(rail, on=self.plinth)
            self.rails.append(rail)
        self.floor_studs, self.floor_nuts = [], []
        for i, (x, y) in enumerate((sx * FIX_X, y) for sx in (-1, 1) for y in FIX_Y):
            stud = FloorStud().at(x * mm, y * mm, PH * mm, axis="-z")
            nut = Nut("ISO 7040 M6").at(x * mm, y * mm, (PH - T) * mm, axis="-z")
            setattr(self, f"floor_stud_{i}", stud)
            setattr(self, f"floor_nut_{i}", nut)
            self.floor_studs.append(stud)
            self.floor_nuts.append(nut)
        self.router = CabinetRouter(x_pos=self.x_pos, y_pos=self.y_pos, z_pos=self.z_pos).at(
            ROUTER_X * mm, 0 * mm, (PH + T + ROUTER_FOOT) * mm)
        # the station in the fascia; the inlet plate on the plinth's back (the service face), its four M4 from outside
        # into clinch nuts pressed into the back from inside
        sx, sz = STATION_AT
        self.station = FasciaStation().at(sx * mm, -D / 2 * mm, sz * mm, axis="-y")
        ix, iz = INLET_AT
        self.inlet_plate = InletPlate(colour=GRAPHITE).at(ix * mm, D / 2 * mm + PLATE_T, iz * mm, axis="+y")
        self.inlet_nuts = []
        for i, (u, v) in enumerate(PLATE_SCREWS):  # symmetric about the plate's middle: either hand of x is one set
            nut = ClinchNut("CLS-M4-1").at((ix * mm + u), (D / 2 - T) * mm, (iz * mm + v), axis="-y")
            setattr(self, f"inlet_nut_{i}", nut)
            self.ride(nut, on=self.plinth)
            self.inlet_nuts.append(nut)
        # the door's interlock: the switch on its block behind the door frame, the tongue on the door
        self.ilk_block = InterlockBlock()
        self.interlock = MainsButton(spec=INTERLOCK, mains=230 * V, bought_source=INTERLOCK_SOURCE,
                                     designation="door interlock switch").at(
            ILK_X * mm, ILK_FRONT * mm, (PH + ILK_Z) * mm, axis="-y")
        hx, hy = SPEC.hinge_axis()
        self.key = InterlockKey().at(hx * mm, hy * mm, 0 * mm, turn=-SPEC.door.hand * self.door_angle)
        # the earth: the plinth's stud the main earth terminal (the inlet's PE to it, the cord's green-yellow from it to
        # the mains box's stud), the cabinet's body (the kit's stud, its door strapped to it) and the fascia bonded to
        # it; each stud welded on (ISO 13918), so no hole and nothing shows
        px, py = PE_AT
        self.pe_stud = EarthStud(designation="M5 earth stud, welded (the main earth terminal)").at(
            px * mm, py * mm, T * mm, axis="+z")
        fx, fz = FASCIA_PE
        self.fascia_stud = EarthStud(designation="M5 earth stud, welded (the fascia's bond)").at(
            fx * mm, (-D / 2 + FASCIA_T) * mm, fz * mm, axis="+y")
        # the cables: the inlet's cord down through the floor's gland; the control cores through the floor's gland,
        # in their sleeve with the cabinet's bond
        box, st, s = self.router.mains, self.station, self.shell
        plate = self.inlet_plate
        self.c_inlet = Cable(CORD, ends=(box.lbar.n, plate.inlet.line),
                             via=[box.cord_gland.cable, box.cord_gland.out, *self.cord_way()], terminals=(None, TAB),
                             pe=(box.stud.pe, self.pe_stud.pe), neutral=(box.nbar.n, plate.inlet.line))
        self.e_inlet = Cable(PE_CORE, ends=(plate.inlet.pe, self.pe_stud.pe), terminals=(TAB, LUG))
        self.e_cabinet = Cable(PE_CORE, ends=(s.earth, self.pe_stud.pe), via=[s.ctl_in_4, s.ctl_out_4],
                               terminals=(LUG, LUG))
        self.e_fascia = Cable(PE_CORE, ends=(self.fascia_stud.pe, self.pe_stud.pe), terminals=(LUG, LUG))
        g = box.ctl_gland
        self.ctl_feed = Cable(CORE, ends=(box.feed(), st.stop.line), via=[g.cable1, g.out1, s.ctl_in_0, s.ctl_out_0])
        self.ctl_stop = Cable(CORE, ends=(st.stop.load, self.interlock.line), via=[s.ctl_out_1, s.ctl_in_1])
        self.ctl_door = Cable(CORE, ends=(self.interlock.load, st.start.line), via=[s.ctl_in_2, s.ctl_out_2])
        self.ctl_coil = Cable(CORE, ends=(box.k.a1, st.start.load), via=[g.cable3, g.out3, s.ctl_in_3, s.ctl_out_3])
        self.ctl_hold = Cable(CORE, ends=(box.k.l3, self.hold_at()), via=[g.cable2, g.out2])

    def hold_at(self):
        """Where the contactor's hold-in pole (5/L3) lands: the interlock's output, so the door opens the hold-in
        circuit as the stop does (a seeded fault lands it on the stop's output, skipping the interlock)."""
        return self.interlock.load

    def cord_way(self) -> list:
        """The inlet cord's way out of the cabinet: in and out through the floor's gland."""
        return [self.shell.cord_in, self.shell.cord_out]

    def checks(self):
        r, s = self.router, self.shell
        yield cabinet.sealed_ok(s)
        yield cabinet.entries_ok(s)
        yield cabinet.vents_ok(s)
        # the look is judged shut, as the product stands (the window's pane stops the sight lines: what is behind it
        # is the inside, as a part inside the shell is); opened, its inside is on show, which the palette does not
        # govern
        if self.door_angle.value == 0:
            yield brand.style_ok(self, brand.GRAPHITE, reveals=[brand.reveal(s.door.leaf, s.body)],
                                 windows=[brand.window(s.door.window.pane, s.door.leaf)],
                                 safety=[self.station.stop_head, self.station.legend])
        # the router's mains side, here (it owns neither its station nor its inlet): and the door's interlock, a
        # second stop on the same supplies
        yield from r.mains_checks(self)
        yield estop_ok(self, self.interlock, cuts=r.supplies())
        # the router clear of the cabinet as posed (the tests build it at its travel's eight corners and read its
        # bounding box inside `interior()`)
        yield no_interference(s, r)
        for part in (r, self.plinth, self.station, self.interlock, self.ilk_block):
            yield no_interference(s.door, part)
            yield no_interference(self.key, part)
        yield no_interference(s, self.plinth)
        yield no_interference(self.plinth, self.station)
        yield no_interference(self.fascia, self.plinth)
        yield no_interference(s, self.interlock)
        yield no_interference(s, self.ilk_block)
        yield no_interference(self.interlock, r)
        yield no_interference(self.ilk_block, r)
        # the floor's rails under the floor, in the plinth, clear of the station and the inlet plate
        for rail in self.rails:
            for part in (s, self.plinth, self.station, self.inlet_plate):
                yield no_interference(rail, part)
        yield structure.feet_ok(self)
        yield screw_fits(M4, 10 * mm, through=self.inlet_plate.plate.screws, into=[n.thread for n in self.inlet_nuts])
        yield screw_fits(M3, 10 * mm, through=self.inlet_plate.inlet.mount_holes,
                         into=self.inlet_plate.plate.inlet_taps)
        yield buy("braided PET sleeve, 6 to 10mm (cabinet.SLEEVE_PET_10), round the four control cores and the "
                  "cabinet's bond from the floor's gland to the station", 0.3, unit="m",
                  why="the gland clamps the sleeved bundle (its strain relief and its seal): one circuit a cable")


__main_part__ = EnclosedRouter
