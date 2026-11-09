"""Feet and controller boards (G2b spec §1): `Foot` (3M Bumpon self-adhesive, Keystone screw-on; R1: rated feet,
Sorbothane, Newport, RS PRO) and `Board` (an Arduino Uno with a CNC shield, the EiBotBoard, BTT SKR Mini E3 V3, MKS
DLC32), each with its sourced outline and holes. Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import Quantity, mm, value_text
from aicad.core.xyz import xyz
from aicad.errors import caller_source
from aicad.parts.data import PartError, _bare_cbore, _maker_holes, _plain, _screw_hardware
from aicad.parts.drive_data import ARDUINO_UNO, BoardSpec, FootSpec, board, foot
from aicad.electrics.device_catalogue import socket

WELL = 8 * mm  # the clear well round each board hole in the components envelope (assumed: an M3 head and its key)
WELL_WALL = 0.5 * mm  # the envelope a well leaves at the board's edge, at the least (assumed)


def well_d(s) -> Quantity:
    """The wells' diameter on board `s`: `WELL`, narrowed where a hole lies nearer the board's edge than half of it so
    each well keeps `WELL_WALL` of envelope at the edge (the envelope is assumed; a well cut through its side is a
    hole breaking out of the board's edge, which `hole-edge` reports). Never under the hole itself."""
    L, W = _plain(s.length).value, _plain(s.width).value
    edge = min(min(L / 2 - abs(u.value), W / 2 - abs(v.value)) for u, v in s.pattern())
    return max(min(WELL.value, 2 * (edge - WELL_WALL.value)), _plain(s.hole_d).value) * mm


def _window(s) -> None:
    """Batch 8 (carry-over 10): a foot's load window is two masses, each above zero, the least first; else refused,
    naming the field (a plain number crashed feet_ok, a force was read as grams)."""
    def kg(q) -> str:
        return f"{q.value / 1000:.3g}kg"

    for name in ("load_min", "load_max"):
        q = getattr(s, name)
        if q is None:
            continue
        if not isinstance(q, Quantity) or q.dim != "mass":
            raise PartError(f"FootSpec {s.name}: {name}= {value_text(q)} is not a mass: its maker's load per foot as "
                            f"a mass, FootSpec(..., {name}={2 if name == 'load_min' else 6}*kg)",
                            source=caller_source())
        if not q.value > 0:
            raise PartError(f"FootSpec {s.name}: {name}= {kg(q)}: a foot's load window is above zero, FootSpec(..., "
                            f"{name}={2 if name == 'load_min' else 6}*kg)", source=caller_source())
    if s.load_min is not None and s.load_max is not None and s.load_min.value > s.load_max.value:
        raise PartError(f"FootSpec {s.name}: load_min= {kg(s.load_min)} is over load_max= {kg(s.load_max)}: the least "
                        f"load per foot first, FootSpec(..., load_min={kg(s.load_max)[:-2]}*kg, "
                        f"load_max={kg(s.load_min)[:-2]}*kg)", source=caller_source())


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

    traits = frozenset({"foot"})  # `aicad.traits`

    process = "none"
    material = "rubber"
    spec: FootSpec = foot("SJ5003")

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = foot(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        _window(s)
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
    outline, a Ø8 well round each hole (assumed) so a screw's head and key reach it (narrower on a board whose hole
    lies nearer its edge: `well_d`). Its holes `mounting_holes` (M3
    close clearance) are drilled from the board's top, so a screw driven down through them into standoffs below fits:
    `screw_fits(M3, 8*mm, through=self.board.mounting_holes, into=self.tray.inserts)`. Ports `mounting` (the holes,
    on the underside, n -z: `joint(self.tray.standoffs, self.board.mounting, turn=0*deg)`, `reach`), `top` (a frame
    on the board's top, n +z), `bottom` (its underside, `load="up"`: it rests on standoffs). W3: a port per its
    spec's `BoardPort` (the MKS DLC32's `dc_in`, `x_limit`, `y_limit`, `z_limit`, `probe`, `spindle`, `spindle_ttl`,
    `x_step`, `y_step`, `z_step`), its `Socket` as hardware and its `power=`: a header plugged from above on the
    components envelope's top, an edge connector on its edge (`aicad catalog mks_dlc32`). Its material is
    `pcb_assembly`, an effective density over the solid envelope (a part has one material): the Uno reads Arduino's
    listed 25g, the others weigh by their volume at that density (the SKR Mini about 42g, the MKS DLC32 47g, the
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
        self.wells = Holes(well_d(s), _plain(s.parts_h), at=points).through(self.parts.top)
        self.port("mounting", self.mounting_holes, face=self.slab.bottom, **_screw_hardware(s.screw))
        self.port("top", self.top_frame)
        self.port("bottom", self.slab.bottom, load="up")
        for p in s.ports:  # W3: its electrical ports, each with its socket as hardware and its power
            self.add(f"{p.name}_at", Datum.frame(at=_port_at(s, p), normal=p.facing))
            hardware = _port_hardware(p.socket)
            self.port(p.name, getattr(self, f"{p.name}_at"), hardware=hardware, power=p.power,
                      pins=p.pins or None)  # W5: its terminals where its spec gives them, else derived


def _port_hardware(name):
    """A `BoardPort.socket`'s hardware: a catalogue `Socket`, or (W3 Task 12) a `Terminal`'s name where the board's
    header takes that housing itself (the EiBotBoard's 2.54mm headers take the 17HS19 lead's `HARWIN_254`); None."""
    from aicad.cables.catalogue import TERMINALS

    if name is None:
        return None
    if name in TERMINALS:
        return TERMINALS[name]
    try:
        return socket(name)
    except PartError as e:  # W3 fix batch 15 (M3): a misspelt Terminal's name is named as one too
        housings = ", ".join(sorted(k for k, t in TERMINALS.items() if t.form == "housing"))
        raise PartError(f"BoardPort socket {name!r} is neither a catalogue Socket (aicad catalog socket) nor a "
                        f"Terminal a header takes itself (a housing: {housings}; aicad catalog terminal): check "
                        f"socket=", source=getattr(e, "source", None)) from e


def _port_at(s, p) -> tuple:
    """A `BoardPort`'s frame origin in the board's frame (origin at its underside's centre): a header plugged from
    above (+z) on the components envelope's top over its connector's centre; an edge connector on that edge of the
    envelope, at half its height (assumed: no drawing gives a connector's height)."""
    L, W, t, h = (_plain(v).value for v in (s.length, s.width, s.thickness, s.parts_h))
    x, y = p.at[0].value - L / 2, p.at[1].value - W / 2
    z = t + h if p.facing == "+z" else t + h / 2
    x = {"-x": -L / 2, "+x": L / 2}.get(p.facing, x)
    y = {"-y": -W / 2, "+y": W / 2}.get(p.facing, y)
    return (x * mm, y * mm, z * mm)
