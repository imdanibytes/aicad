"""The enclosure redesign (2026-11-16): the router's controls and its mains inlet away from the mains box, so the box
can sit inside a closed cabinet while the operator's buttons are on its fascia and the plug on its back panel.

- `ControlStation`: a 3mm 6061 plate carrying the Harmony XB5AS8444 emergency stop over the XB5AA31 start button,
  each head from the front and its blocks clipped on behind (as `MainsBox` fits them), and the link from the stop's 12
  to the start's 13 behind them. Its origin is the plate's front face at its middle, +z out of it (a panel part's
  convention, `aicad.kits.devices.MainsButton`'s): its host places it with `.at(..., axis=<the way out of its panel>)` and
  screws it on from the front, four M4 through its corners (`mount`) into the host's taps. Its host is the
  cabinet's fascia; before there is one, a stand-in's (`variants/remote_router.py`).
- `InletPlate`: a 6mm 6061 plate carrying the Schurter KD inlet (fused T10A, switched) on its two M3 (the box's rear
  wall's 6mm, so the same screws), four M4 through its corners (`mount`). Same origin convention. Its host is the
  cabinet's back panel (the service face).
- `control_cores(owner, box, station, via=())` and `inlet_cord(owner, box, plate, via=())`: the cables between them and
  a `MainsBox` built with `controls_at="remote"` or `inlet_at="remote"`, declared on `owner`, the assembly that holds
  both ends (the router itself in the test variant; the enclosure, later, which places the station and the plate on
  its own panels). `via` is the owner's clips between, in order from the station or the plate.

The control cores. The circuit is the box's (IEC 60204-1 stop category 0, no restart on its own): the box's line to the
stop's NC 11, the stop's 12 on to the start's NO 13 (the station's link) and back to the contactor's hold-in pole
(5/L3), the start's 14 back to the coil (A1). So three conductors cross between the station and the box, each a
different circuit (the feed, the stop's output, the start's output). W5's vocabulary carries one circuit a cable
(`Cable(ends=(a, b))`, circuits Decision 11: a mains cord's earth and neutral cores ride beside its line as `pe=` and
`neutral=`, nothing more), so a multi-core control cable whose cores land on three different ports at the box is not a
`Cable` aicad can declare: the three are H07V-K 1mm² cores (the box's own wire), each its own `Cable`, through one M16
gland in the box's front wall with a three-hole sealing insert (`MultiGland`: each core sealed in its own 3.5mm hole, as
cables_ok's seat reads a gland's bore against its cable: a 2.9mm core in the plain gland's 7.2mm bore sits 3.6mm off
it), in a braided sleeve from the gland to the station (bought). Recorded as a contract gap: a multi-circuit cable (each
core pair landed on its own ports) would let it be one ÖLFLEX CLASSIC 110 4G1 with a spare, in the plain M16 gland.

The inlet cord: an H05VV-F 3G1 (the supplies' cords), its L from the box's line splice (`lbar`) to the inlet's L, its
blue from the neutral splice to the inlet's N (`neutral=`), its green-yellow from the stud to the inlet's earth tab
(`pe=`), out through an M16 gland in the box's rear wall; flat 4.8mm receptacles on the inlet's tabs. Each cable runs
from the box out, as the supplies' cords do (a gland's ports point out of its panel: `via=[gland.cable, gland.out]`)."""
from aicad import *
from aicad import hole
from aicad.cards import Source
from aicad.kits.devices import ButtonHead, IecInlet, MainsButton, button, inlet
from aicad.kits.wiring import Cable

from lib.stage import tap

MAINS_V = 230 * V
CORE = "H07V_K_1"                    # the control cores: the box's own wire, 1mm² (Ith 10A blocks take 0.5 to 1.5)
CORD = "H05VV_F_3G1"                 # the inlet's cord: the supplies' cords
TAB = "FASTON_48_F"                  # the inlet's 4.8mm tabs

# the control station's plate (mm, its own frame: x across, y up, the plate's front face at z 0)
STATION = (60 * mm, 140 * mm)        # its width and height
STATION_T = 3 * mm                   # 6061; the XB5's panel range is 1 to 6mm
STOP_Y, START_Y = 32 * mm, -38 * mm  # the stop over the start (IEC 60204-1 10.7: the stop where it is reached first)
STATION_SCREWS = ((-22 * mm, -62 * mm), (22 * mm, -62 * mm), (-22 * mm, 62 * mm), (22 * mm, 62 * mm))
# the inlet plate
PLATE = (104 * mm, 54 * mm)          # its width and height: the KD's 83.5 x 30mm flange and four M4 round it
PLATE_T = 6 * mm                     # the box's rear wall's 6mm: the inlet's M3 into the same tap
PLATE_SCREWS = ((-46 * mm, -21 * mm), (46 * mm, -21 * mm), (-46 * mm, 21 * mm), (46 * mm, 21 * mm))


def rounded(w, h, r):
    """A w x h rectangle centred on its origin, its corners rounded to r (as lib/mains_box.py's)."""
    a, b = w / 2, h / 2
    return (Sketch.path(start=(0 * mm, -b)).line_to((a, -b)).fillet(r).line_to((a, b)).fillet(r)
            .line_to((-a, b)).fillet(r).line_to((-a, -b)).fillet(r).close())


class StationPlate(Part):
    """The control station's plate: 60 x 140 x 3mm 6061, the stop's and the start's 22.3mm holes, four M4 clearance
    holes in its corners for the screws into its host."""

    process = "cnc"
    material = "aluminium_6061"
    designation = "control station plate"

    def build(self):
        w, h = STATION
        self.body = Box(w, h, STATION_T).at(0 * mm, 0 * mm, -STATION_T)
        self.front = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.stop_hole = Holes(hole.panel(button("XB5AS8444").panel_part), at=[xyz(x=0 * mm, y=STOP_Y)]
                               ).through(self.front)
        self.start_hole = Holes(hole.panel(button("XB5AA31").panel_part), at=[xyz(x=0 * mm, y=START_Y)]
                                ).through(self.front)
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=x, y=y) for x, y in STATION_SCREWS]).through(self.front)


class ControlStation(Assembly):
    """The router's operator controls on a plate of their own (see the module): the stop over the start, each head
    from the front and its blocks behind, and the link from the stop's 12 to the start's 13. Ports: `stop`, `start`
    (their blocks: the control cores land on the stop's `line` (11) and `load` (12) and the start's `load` (14)),
    `plate` (its `screws` the four M4 into the host)."""

    mains = MAINS_V  # the line's volts, as MainsBox's

    def build(self):
        self.plate = StationPlate()
        self.stop = MainsButton("XB5AS8444", mains=self.mains).at(0 * mm, STOP_Y, 0 * mm)
        self.start = MainsButton("XB5AA31", mains=self.mains).at(0 * mm, START_Y, 0 * mm)
        self.stop_head = ButtonHead("XB5AS8444").at(0 * mm, STOP_Y, 0 * mm)
        self.start_head = ButtonHead("XB5AA31").at(0 * mm, START_Y, 0 * mm)
        # the stop's output on to the start: a short 1mm² link behind the plate, as the box's w_start was
        self.link = Cable(CORE, ends=(self.stop.load, self.start.line))
        for name in ("plate", "stop", "start"):
            self.port(name, getattr(self, name))


class InletPlateBody(Part):
    """The inlet plate: 104 x 54 x 6mm 6061, the KD's cut-out and its two M3 taps through, four M4 clearance holes in
    its corners for the screws into its host."""

    process = "cnc"
    material = "aluminium_6061"
    designation = "inlet plate"

    def build(self):
        w, h = PLATE
        s = inlet("SCHURTER_KD")
        cw, ch = s.cutout
        self.body = Box(w, h, PLATE_T).at(0 * mm, 0 * mm, -PLATE_T)
        self.front = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.inlet_cut = Extrude(rounded(cw * mm, ch * mm, 2 * mm).on(self.front), PLATE_T, cut=True)
        self.inlet_taps = Holes(*tap(M3, PLATE_T), at=[xyz(x=u * s.screws / 2 * mm, y=0 * mm) for u in (-1, 1)]
                                ).through(self.front)
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=x, y=y) for x, y in PLATE_SCREWS]).through(self.front)


class InletPlate(Assembly):
    """The router's mains inlet on a plate of its own (see the module): the Schurter KD (`fuse`, at `mains`) on its
    two M3. Ports: `inlet` (its `line` and `pe` the cord's ends), `plate` (its `screws` the four M4 into the host)."""

    mains = MAINS_V
    fuse = "LF218_T10A"

    def build(self):
        self.plate = InletPlateBody()
        self.inlet = IecInlet("SCHURTER_KD", fuse=self.fuse, mains=self.mains)
        for name in ("plate", "inlet"):
            self.port(name, getattr(self, name))


MULTI_SOURCE = Source("an M16 cable gland with a three-hole sealing insert (LAPP's SKINTOP MULTI-M family, or any "
                      "maker's multi-hole insert)", "three holes for 2.5 to 3.5mm cables in an M16x1.5 gland, the "
                      "gland's body as LAPP's SKINTOP ST-M M16", "typical",
                      note="assumed: the insert's sizes were not read from a sheet; choose one whose holes take the "
                           "H07V-K 1mm² core's 2.9mm")
MULTI_HOLES = ((0 * mm, 2.9 * mm), (-2.5 * mm, -1.45 * mm), (2.5 * mm, -1.45 * mm))  # the insert's holes (x, y)
MULTI_BORE = 3.5 * mm


class MultiGland(Part):
    """An M16 cable gland with a three-hole sealing insert (`MULTI_SOURCE`, typical: its sizes assumed), in a panel
    `wall` thick: the plain gland's dome and thread (`aicad.kits.devices.CableGland`'s, LAPP's SKINTOP ST-M M16, 26mm
    proud), each of its three cores through its own 3.5mm hole. Ports `cable1`..`cable3` and `out1`..`out3`: each core's way into the gland (its
    thread's inner end) and out of it (its dome's tip), on its hole's axis, out of the panel (`via=[gland.cable1,
    gland.out1]` for a core leaving the box). Its locknut inside is `aicad.kits.devices.GlandNut`, the same wall and origin.
    Origin at the panel's outer face on the hole's axis, +z out; its panel hole `hole.panel(GLAND_M16)`."""

    process = "none"
    material = "nylon"
    wall: Length = 4 * mm
    designation = "M16x1.5 cable gland, three-hole sealing insert for 3mm cores"
    bought_source = MULTI_SOURCE

    def build(self):

        w, proud = self.wall, 26 * mm
        self.dome = Cylinder(11 * mm, proud)
        self.sleeve = Cylinder(8 * mm, w).at(0 * mm, 0 * mm, -w)
        for i, (x, y) in enumerate(MULTI_HOLES, start=1):
            setattr(self, f"bore{i}", Extrude(Sketch.circle(MULTI_BORE / 2).at(x, y, proud, axis="+z"), proud + w,
                                              cut=True))
            setattr(self, f"cable{i}_frame", Datum.frame(at=(x, y, -w), normal="+z"))
            self.port(f"cable{i}", getattr(self, f"cable{i}_frame"))
            setattr(self, f"out{i}_frame", Datum.frame(at=(x, y, proud), normal="+z"))
            self.port(f"out{i}", getattr(self, f"out{i}_frame"))


def control_cores(owner, box, station, via=()):
    """Declare the three control cores on `owner` between `box` (a `MainsBox` with `controls_at="remote"`) and
    `station` (a `ControlStation`), each from the box out through its own hole in the front gland and on through
    `via` (the owner's clips, in order from the box): `ctl_feed` the box's line to the stop's 11, `ctl_hold` the
    hold-in pole (5/L3) to the stop's 12, `ctl_coil` the coil (A1) to the start's 14. Returns the three."""
    g = box.ctl_gland
    owner.ctl_feed = Cable(CORE, ends=(box.feed(), station.stop.line), via=[g.cable1, g.out1, *via])
    owner.ctl_hold = Cable(CORE, ends=(box.k.l3, station.stop.load), via=[g.cable2, g.out2, *via])
    owner.ctl_coil = Cable(CORE, ends=(box.k.a1, station.start.load), via=[g.cable3, g.out3, *via])
    return owner.ctl_feed, owner.ctl_hold, owner.ctl_coil


def inlet_cord(owner, box, plate, via=()):
    """Declare the inlet's cord on `owner` from `box` out through its rear gland and on through `via` to `plate` (an
    `InletPlate`): its L from the line splice, its blue from the neutral splice, its green-yellow from the stud.
    Returns it."""
    owner.c_inlet = Cable(CORD, ends=(box.lbar.n, plate.inlet.line),
                          via=[box.cord_gland.cable, box.cord_gland.out, *via], terminals=(None, TAB),
                          pe=(box.stud.pe, plate.inlet.pe), neutral=(box.nbar.n, plate.inlet.line))
    return owner.c_inlet


__all__ = ["ControlStation", "InletPlate", "InletPlateBody", "MultiGland", "StationPlate", "control_cores",
           "inlet_cord", "rounded"]
