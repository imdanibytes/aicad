"""Feet and controller boards (G2b spec §1): `Foot` (3M Bumpon self-adhesive, Keystone screw-on; R1: rated feet,
Sorbothane, Newport, RS PRO) and `Board` (an Arduino Uno with a CNC shield, the EiBotBoard, BTT SKR Mini E3 V3, MKS
DLC32), each with its sourced outline and holes. Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import mm
from aicad.core.xyz import xyz
from aicad.parts.data import _bare_cbore, _maker_holes, _plain, _screw_hardware
from aicad.parts.drive_data import ARDUINO_UNO, BoardSpec, FootSpec, board, foot

WELL = 8 * mm  # the clear well round each board hole in the components envelope (assumed: an M3 head and its key)


class Foot(Part):
    """A bumper foot (`Foot("SJ5003")`, `Foot("720")`, `Foot("SORBOTHANE_150_70")`): origin at the face it mounts by,
    +z into the part it holds, its body below (−z). A dome or a cylinder is its d x h envelope; a square a d x d x h
    block; a Keystone screw-on foot a cylinder with its screw's hole and, from its bottom, the counterbore its head
    sits in; a Sorbothane hemisphere its d x h envelope (self-adhesive); a stud mount (Newport, RS PRO) its d x h
    body, its stud's thread its spec's `screw` (the part it holds is tapped for it). A rated foot's spec carries its
    load window (`feet_ok`). Ports `base` (the mounting face, n +z: `joint(self.plate.foot_a, self.feet[0].base)`)
    and on a screw foot `screw` (the counterbore's floor, n −z, hardware its screw). A dome is modelled as its full
    d x h cylinder, an envelope: its volume, and so its mass, reads about three times a real dome's (SJ5027: 1.75g
    against about 0.6g)."""

    process = "none"
    material = "rubber"
    spec: FootSpec = foot("SJ5003")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = foot(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        d, h = _plain(s.d), _plain(s.h)
        if s.family == "square":
            self.body = Box(d, d, h).at(0 * mm, 0 * mm, -h)
        else:
            self.body = Cylinder(d / 2, h).at(0 * mm, 0 * mm, -h)
        self.base_frame = Datum.frame(normal="+z")
        self.port("base", self.base_frame, hardware=s)
        if s.family == "screw":  # R1: its hole for its screw, the head in its counterbore from below
            self.hole = Holes(_maker_holes(s.screw, s.hole_d, (s.cb_d, s.cb_depth))).through(self.body.bottom)
            bare = _bare_cbore(s.screw, s.cb_d, s.cb_depth)
            if bare is not None:  # a foot of your own naming no screw: a bare hole, and the counterbore its own cut
                self.counterbore = Holes(*bare).through(self.body.bottom)
            self.screw_frame = Datum.frame(at=(0 * mm, 0 * mm, -h + _plain(s.cb_depth)), normal="-z")
            self.port("screw", self.screw_frame, **_screw_hardware(s.screw))


class Board(Part):
    """A controller board (`Board("arduino_uno")`, `"eibotboard"`, `"skr_mini_e3_v3"`, `"mks_dlc32"`): origin at
    its underside's centre, the board up to its thickness, its components envelope `parts_h` above it over the whole
    outline, a Ø8 well round each hole (assumed) so a screw's head and key reach it. Its holes `mounting_holes` (M3
    close clearance) are drilled from the board's top, so a screw driven down through them into standoffs below fits:
    `screw_fits(M3, 8*mm, through=self.board.mounting_holes, into=self.tray.inserts)`. Ports `mounting` (the holes,
    on the underside, n -z: `joint(self.tray.standoffs, self.board.mounting, turn=0*deg)`, `reach`), `top` (a frame
    on the board's top, n +z), `bottom` (its underside, `load="up"`: it rests on standoffs). Its material is
    `pcb_assembly`, an effective density over the solid envelope (a part has one material): the Uno reads Arduino's
    listed 25g, the others weigh by their volume at that density (the SKR Mini about 43g, the MKS DLC32 48g, the
    EiBotBoard 13g)."""

    process = "none"
    material = "pcb_assembly"
    spec: BoardSpec = ARDUINO_UNO

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = board(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        t = _plain(s.thickness)
        points = [xyz(x=u, y=v) for u, v in s.pattern()]
        self.slab = Box(_plain(s.length), _plain(s.width), t)
        # from the top, before the components envelope covers it: the screws go down into standoffs
        # R1: the board's own drawn hole (the Uno's Ø3.2, the EBB's Ø3.302) for its spec's screw
        self.mounting_holes = Holes(_maker_holes(s.screw, s.hole_d), at=points).through(self.slab.top)
        self.parts = Box(_plain(s.length), _plain(s.width), _plain(s.parts_h)).at(0 * mm, 0 * mm, t)
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, t), normal="+z")
        self.wells = Holes(WELL, _plain(s.parts_h), at=points).through(self.parts.top)
        self.port("mounting", self.mounting_holes, face=self.slab.bottom, **_screw_hardware(s.screw))
        self.port("top", self.top_frame)
        self.port("bottom", self.slab.bottom, load="up")
