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
  variants/thermal_enclosed.py). The router stands on the cabinet's floor on its six Newport feet. The body's one
  blank (the kit bends it from one) unfolds to 2156 x 2076mm, over a 1250 x 2500mm stock sheet: the build's one
  warning, `sheet-size`, kept (a body this size is made of several blanks welded: the kit's carry-over).
- The door: on the front, hinged on the left (the controls are on the right, so it swings away from them), 20mm lips
  all round, a 3mm reveal (the brand's), 665 x 585mm; a 540 x 420mm window of 6mm smoked polycarbonate (EN 12417's
  guard glazing; its pane 558 x 438mm, 63% of the door: the brand asks half). Its EPDM sponge gasket on a frame set
  6.25mm behind it (the middle of the gasket's 25 to 50%). Its stop: 100deg (`DOOR_STOP`), past which its hinges
  are not checked.
- The plinth (`Plinth`): the cabinet stands on a 180mm bent graphite box (1.5mm DC01, its corners welded) on four RS PRO
  stud mounts (RS 1264314, 54.6kg each). Its front is the chalk fascia (`Fascia`): the controls lower right of the
  front, below the door's swing (the brand's place for them), the stop on a yellow legend disc over a start in black;
  the fascia is their panel (1.5mm, in the XB5's 1 to 6mm), each clamped by its own ring, so no screw shows. Its back
  carries the mains inlet's plate (lib/remote.py's), on the service face, four M4 from outside into PEM CLS-M4-1
  clinch nuts pressed in from inside.
  Why a plinth, not the cabinet's own front: the kit's front is all door and lips, with the door frame behind them,
  so a station there would need a cut through the lip and the frame both, behind the gasket line (an opening the
  seal does not close); in the plinth the controls are outside the sealed box and their cores enter it as any cable
  does, through an entry `entries_ok` reads.

Openings, each where it is for a reason:
- `ctl`: a brush plate (BRUSH_100, four lanes) in the floor, front right, in front of the router's base (16mm): the
  four control cores between the station in the plinth and the cabinet (the feed to the stop, the stop's output to
  the door's interlock, the interlock's output to the start, the start's output to the coil).
- `cord`: an M16 gland in the floor behind the mains box: the inlet's H05VV-F 3G1 cord from the box's rear gland
  down into the plinth and to the inlet on its back.
- `data`: an M16 gland in the back panel by the controller, plugged (assumed: the DLC32 is run over WiFi; a USB cable
  takes the plug's place, 4 to 10mm).
- `fan`: a 120mm filter fan low in the right wall, blowing in at the height of the driver lid's +x vent field (z 48 on
  the router), in front of the mains box: the drivers' and the LRS-350's air.
- `outlet`: a 120mm outlet filter in the roof over the left bay's 40mm fan, which blows up through its cover's top:
  that air leaves the cabinet, not the chip chamber.

The door's interlock (spec §4 item 3): a tongue-actuated safety switch (ISO 14119 type 2; `INTERLOCK`, one NC opening
positively) on a block on the floor behind the door frame, front right, its tongue on the door's inside face. It is in
series with the stop in the hold-in circuit: the stop's output runs to the switch, the switch's output to the start
and the contactor's hold-in pole. Opening the door drops the contactor, and closing it does not restart the machine
(the start is momentary): `estop_ok` reads it as a second stop (the vocabulary already holds one: a `MainsButton` on
a `ButtonSpec` of its own, not momentary, positive opening). Its fixings and its tongue's guard are not modelled.

Assumed: the filter fan's 24V feed (the kit's vents have no electrical ports: not wired, not counted in electrics_ok);
the plinth's and the fascia's fixings (welded corners, the fascia on four PEM studs from inside, not modelled); the
interlock block's two M4 up through the floor (a drill() into the kit's body from here is refused: the body is not a
child of this assembly). The bought vents and glands take the shell's graphite (the kit gives an opening no colour of
its own: they are bought black or grey).

The look: `brand.style_ok` with the door shut (opened, the inside is on show, which the palette does not govern). The
brand kit's sight lines stop at the window's pane, so the router behind it is the inside, as a part behind a panel is:
the brand's rule exempts what is inside the shell, and the glass is part of the shell. Painted: the body, its door
frame, hinges, vents and glands, the plinth and the inlet plate graphite; the door and the fascia chalk; the handle
signal orange; the pane smoke; the gaskets and the feet black; the stop safety red on its yellow disc.

Checks: the cabinet kit's three; the brand's; the router's own (its checks, and its mains side here: electrics_ok,
wiring_ok, estop_ok on the stop and on the interlock); the router clear of the cabinet as posed (`no_interference`;
the tests build it at its travel's corners, and hold `envelope` inside `interior` at any pose: a `turns_ok` from here
sweeps every pair of the router's again, its own switch strikers among them, which only its own checks own); the door
and its tongue clear of the router, the plinth, the station and the interlock at its pose (shut, and at `DOOR_STOP`
in the tests); the feet; the inlet plate's screws."""
from aicad import *
from aicad import hole
from aicad.cards import Source
from aicad.kits import brand, cabinet
from aicad.parts import ButtonHead, ButtonSpec, Cable, ClinchNut, Foot, MainsButton, button, estop_ok

from lib.remote import CORE, PLATE_SCREWS, PLATE_T, START_Y, STOP_Y, ControlStation, InletPlate, inlet_cord, rounded
from parts.router import Router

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

SPEC = cabinet.shell(
    (W * mm, D * mm, H * mm),
    door=cabinet.door(hinge="left", window=cabinet.window((540 * mm, 420 * mm), colour=SMOKE), colour=CHALK,
                      handle_colour=ORANGE),
    openings=[
        # the floor (u runs -x, v +y): the control cores' brush plate in front of the base, the cord's gland behind
        # the mains box
        cabinet.entry("bottom", (-230 * mm, -288 * mm), cabinet.BRUSH_100, name="ctl", lanes=4),
        cabinet.entry("bottom", (-300 * mm, 100 * mm), cabinet.GLAND_M16, name="cord"),
        # the back (u runs -x seen from behind): the controller's data entry, plugged
        cabinet.entry("back", (275 * mm, -200 * mm), cabinet.GLAND_M16, name="data", plugged=True),
        # the right wall (u runs +y): the fan at the driver lid's vent field; the roof (u +x, v +y): the outlet over the
        # left bay's fan
        cabinet.vent("right", (-235 * mm, -233 * mm), cabinet.FAN_120, name="fan"),
        cabinet.vent("top", (-275 * mm, -112 * mm), cabinet.GRILLE_120, name="outlet"),
    ],
    colour=GRAPHITE)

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
# the redesigned router's box (its own axes, mm) over its travel, measured with aicad measure at the travel's corners
# (x_pos, y_pos, z_pos) = (150, 150, 40) and (-150, -150, -40), 2026-11-16: everything but the table is still or stays
# inside the still parts' box along x and z; the table (Y's 340mm plate) runs y_pos ± 170
TRAVEL = {"x_pos": (-150.0, 150.0), "y_pos": (-150.0, 150.0), "z_pos": (-40.0, 40.0)}
STILL = ((-295.0, -284.0, -ROUTER_FOOT), (373.0, 318.2, 547.5))
TABLE_HALF = 170.0


def envelope(x_pos=0.0, y_pos=0.0, z_pos=0.0) -> tuple:
    """The redesigned router's box ((x0, y0, z0), (x1, y1, z1)) at a pose (mm), in the cabinet's axes as placed."""
    (x0, y0, z0), (x1, y1, z1) = STILL
    y0, y1 = min(y0, y_pos - TABLE_HALF), max(y1, y_pos + TABLE_HALF)
    dz = T + ROUTER_FOOT
    return (x0 + ROUTER_X, y0, z0 + dz), (x1 + ROUTER_X, y1, z1 + dz)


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
    the brand's radius), the side walls returned inward 20mm at the top for the cabinet's floor to stand on, the back corners
    closed and welded; open at the front for the fascia. The inlet plate's cut-out in its back, its M4 clinch nuts
    and the feet's holes drilled by `EnclosedRouter`. World axes."""

    process = "sheet"
    material = "steel"
    designation = "cabinet plinth"

    def build(self):
        b = 3.0 + T  # the bends' outside radius
        self.floor_plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.bottom = Extrude(Sketch.rect((W - 2 * b) * mm, (D - b) * mm).on(self.floor_plane,
                                                                            offset=xyz(x=0 * mm, y=-b / 2 * mm)), T * mm)
        wall = (PH - b) * mm
        self.left = Flange(self.bottom.side["-u"], height=wall, toward=self.bottom.end, radius=3 * mm)
        self.right = Flange(self.bottom.side["+u"], height=wall, toward=self.bottom.end, radius=3 * mm)
        self.back = Flange(self.bottom.side["+v"], height=wall, toward=self.bottom.end, radius=3 * mm)
        self.corner_l = Corner(self.back, self.left)
        self.corner_r = Corner(self.back, self.right)
        self.top_l = Flange(self.left.end, 20 * mm, toward=self.left.inner, radius=3 * mm)
        self.top_r = Flange(self.right.end, 20 * mm, toward=self.right.inner, radius=3 * mm)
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
        # the cables: the inlet's cord down through the floor's gland; the control cores through the floor's brush
        box, st, s = self.router.mains, self.station, self.shell
        inlet_cord(self, box, self.inlet_plate, via=self.cord_way())
        g = box.ctl_gland
        self.ctl_feed = Cable(CORE, ends=(box.feed(), st.stop.line), via=[g.cable1, g.out1, s.ctl_in_0, s.ctl_out_0])
        self.ctl_stop = Cable(CORE, ends=(st.stop.load, self.interlock.line), via=[s.ctl_out_1, s.ctl_in_1])
        self.ctl_door = Cable(CORE, ends=(self.interlock.load, st.start.line), via=[s.ctl_in_2, s.ctl_out_2])
        self.ctl_coil = Cable(CORE, ends=(box.k.a1, st.start.load), via=[g.cable3, g.out3, s.ctl_in_3, s.ctl_out_3])
        self.ctl_hold = Cable(CORE, ends=(box.k.l3, self.interlock.load), via=[g.cable2, g.out2])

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
                                 windows=[brand.window(s.door.window.pane, s.door.leaf)])
        # the router's mains side, here (it owns neither its station nor its inlet): and the door's interlock, a
        # second stop on the same supplies
        yield from r.mains_checks(self)
        yield estop_ok(self, self.interlock, cuts=r.supplies())
        # the router clear of the cabinet as posed (its travel's corners: the tests build them, and `envelope` is
        # held inside `interior` at every pose in its travel)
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
        yield feet_ok(self)
        yield screw_fits(M4, 10 * mm, through=self.inlet_plate.plate.screws, into=[n.thread for n in self.inlet_nuts])
        yield screw_fits(M3, 10 * mm, through=self.inlet_plate.inlet.mount_holes,
                         into=self.inlet_plate.plate.inlet_taps)


__main_part__ = EnclosedRouter
