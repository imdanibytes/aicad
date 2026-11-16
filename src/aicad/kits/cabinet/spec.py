"""The cabinet kit's specs (`aicad.kits.cabinet`): `shell(...)`, `door(...)`, `window(...)`, `entry(...)` and
`vent(...)` make frozen values, checked at the user's line, that the kit's parts build from; and the geometry they
share, in the shell's own axes, as plain mm floats.

The shell's axes: its origin at the middle of its floor's underside, x across (width), y from the front (-y, the
door) to the back, z up. Each panel is named by its side ("front", "back", "left", "right", "top", "bottom") and
has a frame on its outer face, at its middle, its n outward, u and v by aicad's face-frame rule (v is +z projected
onto the panel, +y on the top and bottom; u = v x n): seen from outside, u runs to the right and v up on the four
walls; on the top u is +x and v +y; on the bottom u is -x and v +y. An opening's `at=(u, v)` is its middle from the
panel's middle.

How the body is made (`Carcass`): one blank, the back with the four walls bent forward (the corners closed, overlapped
and welded), each wall's front edge returned inward as a lip; the lips frame the door's opening. Every one of those
bends has the shell's `radius` inside (the brand's one radius on every outer edge). Behind the lips, the door
frame (`DoorFrame`): a flanged ring set back so the door's gasket bears on it, its flanges welded to the walls
inside. The door lies in the lips' opening, flush with them, `reveal` all round.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field
from typing import ClassVar

from aicad.core.graph import ModelError
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.cabinet.rows import (
    DOOR_GASKET,
    WINDOW_GASKET,
    BrushRow,
    FanRow,
    GasketRow,
    GlandRow,
    SleeveRow,
)

PANELS = ("front", "back", "left", "right", "top", "bottom")
NORMALS = {"front": (0.0, -1.0, 0.0), "back": (0.0, 1.0, 0.0), "left": (-1.0, 0.0, 0.0), "right": (1.0, 0.0, 0.0),
           "top": (0.0, 0.0, 1.0), "bottom": (0.0, 0.0, -1.0)}
AXIS = {"front": "-y", "back": "+y", "left": "-x", "right": "+x", "top": "+z", "bottom": "-z"}
CORNERS = ("welded", "sealed", "open")
HINGES = ("left", "right")
BLOWS = ("in", "out")
GASKET_EDGE = 3.0  # mm: a door gasket's outer edge in from the door's edge
FRAME_FLANGE = 15.0  # mm: the door frame's flanges, along the walls inside (its seam's overlap)
FRAME_CLEAR = 3.0  # mm: the door frame's opening's edge past the gasket's inner edge
HINGE_R = 4.0  # mm: a hinge's knuckle's radius (its axis that far in front of the front face)
WINDOW_EDGE = 1.0  # mm: a window gasket's edge past the window's opening
PANE_CLEAR = 3.0  # mm: a pane's edge clear of the door frame's opening
BAND = 2.0  # mm: what an opening's housing keeps from a bend or the door frame
EARTH_CLEAR = 6.0  # mm: an earth stud's lugs' room in from the floor's flat field's edge (an M5 ring lug is ~10mm)


class CabinetError(ModelError):
    """A cabinet spec refused at the user's line (`bad-cabinet`)."""

    def __init__(self, message: str, *, source=None):
        super().__init__(message, code="bad-cabinet", source=source)


def _mm(value, what: str, source, *, zero: bool = False) -> float:
    got = require(value, "length", what, source).value
    if not (got > 0 or (zero and got == 0)):
        raise CabinetError(f"{what} is a length over 0mm, got {value_text(value)}", source=source)
    return float(got)


def _pair(value, what: str, source, *, zero: bool = False) -> tuple:
    if not isinstance(value, (tuple, list)) or len(value) != 2:
        raise CabinetError(f"{what} is (u, v): two lengths, like (40*mm, -60*mm), got {value_text(value)}",
                           source=source)
    return tuple(_mm(v, what, source, zero=zero) if not zero else float(require(v, "length", what, source).value)
                 for v in value)


@dataclass(frozen=True, repr=False)
class WindowSpec:
    """`window(...)`: glazing in the door. `size` (w, h) its opening in the door, `at` (u, v) its middle from the
    door's middle (seen from outside), `t` the pane's thickness, its `material` and `colour`, and the `gasket` row
    between the pane and the door (None: no gasket, which `sealed_ok` fails)."""

    kind: ClassVar[str] = "cabinet window"

    def __repr__(self) -> str:
        return f"window {self.size[0]:g} x {self.size[1]:g}mm, {self.t:g}mm {self.material}"

    size: tuple
    at: tuple = (0.0, 0.0)
    t: float = 6.0
    material: str = "polycarbonate"
    colour: str = "#6B7682"
    gasket: GasketRow | None = WINDOW_GASKET


@dataclass(frozen=True, repr=False)
class DoorSpec:
    """`door(...)`: the shell's front door. `hinge` "left" or "right" (seen from outside), `reveal` its gap to the
    lips all round, the `gasket` row on its frame (None: none, which `sealed_ok` fails), `gap` the space the frame
    leaves the gasket shut (None: the middle of the gasket's range), its `window`, whether it has a `handle`, and
    the door's and the handle's colours."""

    kind: ClassVar[str] = "cabinet door"

    def __repr__(self) -> str:
        return f"door hinged {self.hinge}, reveal {self.reveal:g}mm"

    hinge: str = "left"
    reveal: float = 3.0
    gasket: GasketRow | None = DOOR_GASKET
    gap: float | None = None
    window: WindowSpec | None = None
    handle: bool = True
    colour: str | None = None
    handle_colour: str | None = None

    @property
    def hand(self) -> int:
        """+1: hinged on the left, the door running toward +x from its hinge; -1 on the right."""
        return 1 if self.hinge == "left" else -1

    @property
    def design_gap(self) -> float:
        """The space (mm) between the door's inside face and its frame, shut: what the gasket is compressed to."""
        if self.gap is not None:
            return self.gap
        row = self.gasket or DOOR_GASKET
        return row.height_at(row.middle)


@dataclass(frozen=True, repr=False)
class EntrySpec:
    """`entry(...)`: a cable entry `name` in `panel` at `at`: a gland (`GlandRow`) for one cable, or for a bundle in
    a `sleeve` (`SleeveRow`) with `lanes` ports in its bore, or a brush plate (`BrushRow`) for a bundle with `lanes`
    ports along its slot; `plugged` a gland closed by a blanking plug."""

    kind: ClassVar[str] = "cabinet entry"

    def __repr__(self) -> str:
        return f"entry {self.name} ({self.row}) in the {self.panel}"

    name: str
    panel: str
    at: tuple
    row: object
    lanes: int = 1
    plugged: bool = False
    sleeve: SleeveRow | None = None

    @property
    def laned(self) -> bool:
        """Whether its cable ports are lanes (`<name>_in_<i>`): a brush plate, or a gland on a sleeved bundle."""
        return isinstance(self.row, BrushRow) or self.sleeve is not None


@dataclass(frozen=True, repr=False)
class VentSpec:
    """`vent(...)`: a filter fan or an outlet grille `name` in `panel` at `at` (`FanRow`), the way air `blows`
    through it ("in" or "out"), and whether it has its `filter` mat."""

    kind: ClassVar[str] = "cabinet vent"

    def __repr__(self) -> str:
        return f"vent {self.name} ({self.row}) in the {self.panel}"

    name: str
    panel: str
    at: tuple
    row: FanRow
    blows: str = "in"
    filter: bool = True


@dataclass(frozen=True, repr=False)
class ShellSpec:
    """`shell(...)`: the cabinet's outside `size` (width, depth, height), its sheet `t` and outer bends' inside
    `radius`, the lips' widths round the door (`frame`: left, right, bottom, top), how its body's `corners` are
    closed, its `door`, its `openings` (entries and vents, in the order given), its `colour`, and `earth` (u, v) on
    the floor where its body's earth stud stands (None: no studs). Its material is aicad's steel (DC01:
    7.85g/cm³)."""

    kind: ClassVar[str] = "cabinet shell"

    def __repr__(self) -> str:
        return f"cabinet {self.size[0]:g} x {self.size[1]:g} x {self.size[2]:g}mm, {self.door}, {len(self.openings)} openings"

    size: tuple
    t: float = 1.5
    radius: float = 3.0
    frame: tuple = (20.0, 20.0, 20.0, 20.0)
    corners: str = "welded"
    door: DoorSpec = field(default_factory=DoorSpec)
    openings: tuple = ()
    colour: str | None = None
    earth: tuple | None = None

    # --- the geometry, shell axes, mm ---------------------------------------------------------------------------

    @property
    def W(self) -> float:
        return self.size[0]

    @property
    def D(self) -> float:
        return self.size[1]

    @property
    def H(self) -> float:
        return self.size[2]

    @property
    def bend(self) -> float:
        """The outer bends' outside radius, r + t: a wall's flat face stops that far from the next one's face."""
        return self.radius + self.t

    def aperture(self) -> tuple:
        """The lips' opening (x0, x1, z0, z1): between the lips' ends."""
        fl, fr, fb, ft = self.frame
        return (-self.W / 2 + self.bend + fl, self.W / 2 - self.bend - fr, self.bend + fb, self.H - self.bend - ft)

    def door_rect(self) -> tuple:
        """The door's outline (x0, x1, z0, z1): the lips' opening less the reveal all round."""
        x0, x1, z0, z1 = self.aperture()
        g = self.door.reveal
        return (x0 + g, x1 - g, z0 + g, z1 - g)

    def door_gasket_loop(self) -> tuple:
        """The door gasket's centreline (x0, x1, z0, z1) on the door's inside face, shut."""
        x0, x1, z0, z1 = self.door_rect()
        row = self.door.gasket or DOOR_GASKET
        e = GASKET_EDGE + row.width / 2
        return (x0 + e, x1 - e, z0 + e, z1 - e)

    def frame_y(self) -> float:
        """The door frame's front face (y): the door's inside face plus the gap its gasket is compressed to."""
        return -self.D / 2 + self.t + self.door.design_gap

    def frame_opening(self) -> tuple:
        """The door frame's opening (x0, x1, z0, z1): inside the gasket's inner edge by `FRAME_CLEAR`."""
        x0, x1, z0, z1 = self.door_gasket_loop()
        row = self.door.gasket or DOOR_GASKET
        e = row.width / 2 + FRAME_CLEAR
        return (x0 + e, x1 - e, z0 + e, z1 - e)

    def hinge_axis(self) -> tuple:
        """The door's hinge axis (x, y): in the middle of the reveal on its hinge side, `HINGE_R` in front of the
        front face (each hinge's knuckle touches it)."""
        x0, x1, _, _ = self.aperture()
        g = self.door.reveal
        x = x0 + g / 2 if self.door.hand > 0 else x1 - g / 2
        return (x, -self.D / 2 - HINGE_R)

    def window_rect(self) -> tuple | None:
        """The window's opening in the door (x0, x1, z0, z1), shell axes, shut; None without a window."""
        w = self.door.window
        if w is None:
            return None
        x0, x1, z0, z1 = self.door_rect()
        cx, cz = (x0 + x1) / 2 + w.at[0], (z0 + z1) / 2 + w.at[1]
        return (cx - w.size[0] / 2, cx + w.size[0] / 2, cz - w.size[1] / 2, cz + w.size[1] / 2)

    def window_loop(self) -> tuple | None:
        """The window gasket's centreline (x0, x1, z0, z1), on the door's inside face."""
        r = self.window_rect()
        if r is None:
            return None
        row = self.door.window.gasket or WINDOW_GASKET
        e = WINDOW_EDGE + row.width / 2
        return (r[0] - e, r[1] + e, r[2] - e, r[3] + e)

    def pane_rect(self) -> tuple | None:
        """The pane's outline (x0, x1, z0, z1): the window gasket's outer edge."""
        loop = self.window_loop()
        if loop is None:
            return None
        row = self.door.window.gasket or WINDOW_GASKET
        e = row.width / 2
        return (loop[0] - e, loop[1] + e, loop[2] - e, loop[3] + e)

    def door_stud(self) -> tuple:
        """The door's earth stud (x, z) on its inside face, shut: on the hinge side, between the door frame's opening
        and the pane (below the pane, or 15mm in from the frame's opening's corner without one)."""
        fx0, fx1, fz0, fz1 = self.frame_opening()
        pane = self.pane_rect()
        if self.door.hand > 0:
            x = (fx0 + pane[0]) / 2 if pane is not None else fx0 + 15.0
        else:
            x = (fx1 + pane[1]) / 2 if pane is not None else fx1 - 15.0
        z = (fz0 + pane[2]) / 2 if pane is not None else fz0 + 15.0
        return (x, z)

    def window_gap(self) -> float:
        """The space between the door's inside face and the pane (mm): the window gasket compressed to the middle
        of its range."""
        row = (self.door.window.gasket if self.door.window else None) or WINDOW_GASKET
        return row.height_at(row.middle)

    def panel_frame(self, panel: str) -> tuple:
        """A panel's frame on its outer face at its middle: (origin, n, u, v), shell axes."""
        W, D, H = self.size
        origin = {"front": (0.0, -D / 2, H / 2), "back": (0.0, D / 2, H / 2), "left": (-W / 2, 0.0, H / 2),
                  "right": (W / 2, 0.0, H / 2), "top": (0.0, 0.0, H), "bottom": (0.0, 0.0, 0.0)}[panel]
        n = NORMALS[panel]
        v = (0.0, 1.0, 0.0) if panel in ("top", "bottom") else (0.0, 0.0, 1.0)
        u = (v[1] * n[2] - v[2] * n[1], v[2] * n[0] - v[0] * n[2], v[0] * n[1] - v[1] * n[0])
        return origin, n, u, v

    def at_point(self, panel: str, at: tuple, lift: float = 0.0) -> tuple:
        """The point `at` (u, v) from a panel's middle, `lift` out of its outer face: shell axes."""
        o, n, u, v = self.panel_frame(panel)
        return tuple(o[i] + at[0] * u[i] + at[1] * v[i] + lift * n[i] for i in range(3))

    def flat(self, panel: str) -> tuple:
        """A panel's flat field (u0, u1, v0, v1) in its frame: clear of its bends by `BAND`, and of the door
        frame's flanges where they lie along a wall."""
        W, D, H = self.size
        b = self.bend + BAND
        across = {"front": W, "back": W, "left": D, "right": D, "top": W, "bottom": W}[panel]
        up = {"top": D, "bottom": D}.get(panel, H)
        u0, u1, v0, v1 = -across / 2 + b, across / 2 - b, -up / 2 + b, up / 2 - b
        front = self.frame_y() + self.t + FRAME_FLANGE + BAND  # behind the door frame's flanges
        if panel in ("left", "right"):  # u runs -y on the left, +y on the right
            if panel == "left":
                u1 = min(u1, -front)
            else:
                u0 = max(u0, front)
        elif panel in ("top", "bottom"):  # v runs +y
            v0 = max(v0, front)
        return u0, u1, v0, v1


def _row(value, kinds, what: str, source):
    if not isinstance(value, kinds):
        names = " or ".join(k.__name__ for k in kinds)
        raise CabinetError(f"{what} takes a catalogue row ({names}: cabinet.GLAND_M16, cabinet.BRUSH_100, "
                           f"cabinet.FAN_120, cabinet.GRILLE_120), got {value_text(value)}", source=source)
    return value


def _panel(panel, source, *, front: bool = False) -> str:
    allowed = PANELS if front else tuple(p for p in PANELS if p != "front")
    if panel not in allowed:
        raise CabinetError(f"a panel is one of {', '.join(allowed)} (the front is the door's), got "
                           f"{value_text(panel)}", source=source)
    return panel


def _name(name, source) -> str:
    if not (isinstance(name, str) and name.isidentifier() and not name.startswith("_")):
        raise CabinetError(f"an opening's name is a plain identifier (it names the shell's child), got "
                           f"{value_text(name)}", source=source)
    return name


def window(size, *, at=(0 * mm, 0 * mm), t=6 * mm, material: str = "polycarbonate", colour: str = "#6B7682",
           gasket=WINDOW_GASKET) -> WindowSpec:
    """The door's window, `cabinet.window(size=(200*mm, 150*mm))`: an opening `size` (w, h) in the door, its middle
    `at` (u, v) from the door's middle (seen from outside), glazed with a `t` pane of `material` (6mm polycarbonate
    by default: EN 12417 names it for a machine's guard windows) in `colour`, sealed by `gasket` (a `GasketRow`;
    None: none, which `sealed_ok` fails)."""
    source = caller_source()
    size = _pair(size, "window size", source)
    at = _pair(at, "window at", source, zero=True)
    if gasket is not None and not isinstance(gasket, GasketRow):
        raise CabinetError(f"window gasket takes a GasketRow (cabinet.WINDOW_GASKET) or None, got "
                           f"{value_text(gasket)}", source=source)
    if material != "polycarbonate":
        raise CabinetError(f"window material is \"polycarbonate\" (the guard glazing EN 12417 names; aicad holds its "
                           f"density), got {value_text(material)}", source=source)
    if not isinstance(colour, str):
        raise CabinetError(f"window colour is a string (\"#6B7682\"), got {value_text(colour)}", source=source)
    return WindowSpec(size, at, _mm(t, "window t", source), material, colour, gasket)


def door(*, hinge: str = "left", reveal=3 * mm, gasket=DOOR_GASKET, gap=None, window=None, handle: bool = True,
         colour: str | None = None, handle_colour: str | None = None) -> DoorSpec:
    """The shell's front door, `cabinet.door(hinge="left", window=cabinet.window(...))`: hinged on its `hinge`
    side (seen from outside), `reveal` clear of the lips all round, `gasket` on its inside face bearing on the door
    frame (a `GasketRow`; None: none, which `sealed_ok` fails), the frame set `gap` behind the door (default: the
    gasket's range's middle), a `window`, a `handle` on its latch side, and its colours."""
    source = caller_source()
    if hinge not in HINGES:
        raise CabinetError(f"door hinge is \"left\" or \"right\" (seen from outside), got {value_text(hinge)}",
                           source=source)
    if gasket is not None and not isinstance(gasket, GasketRow):
        raise CabinetError(f"door gasket takes a GasketRow (cabinet.DOOR_GASKET) or None, got {value_text(gasket)}",
                           source=source)
    if window is not None and not isinstance(window, WindowSpec):
        raise CabinetError(f"door window takes cabinet.window(...), got {value_text(window)}", source=source)
    g = None if gap is None else _mm(gap, "door gap", source)
    return DoorSpec(hinge, _mm(reveal, "door reveal", source), gasket, g, window, bool(handle), colour, handle_colour)


def entry(panel: str, at, row, *, name: str, lanes: int = 1, plugged: bool = False,
          sleeve: SleeveRow | None = None) -> EntrySpec:
    """A cable entry `name` in `panel` (any but the front), its middle `at` (u, v): `row` a gland
    (`cabinet.GLAND_M16`: one cable in its clamping range; with `sleeve`, `cabinet.SLEEVE_PET_10`, a bundle gathered
    in the sleeve, the gland clamping the sleeve: its strain relief and its seal, `lanes` cable ports in its bore) or
    a brush plate (`cabinet.BRUSH_100`: a bundle up to its slot's width, `lanes` cable ports spread along the slot).
    `plugged`: a gland closed by a blanking plug (no cable through it)."""
    source = caller_source()
    _row(row, (GlandRow, BrushRow), "entry row", source)
    if not isinstance(lanes, int) or isinstance(lanes, bool) or not 1 <= lanes <= 12:
        raise CabinetError(f"entry lanes is a whole number from 1 to 12, got {value_text(lanes)}", source=source)
    if sleeve is not None:
        _row(sleeve, (SleeveRow,), "entry sleeve", source)
        if not isinstance(row, GlandRow):
            raise CabinetError("sleeve= is a gland's (the bundle's sleeve it clamps); a brush plate closes on the "
                               "bundle itself", source=source)
        if plugged:
            raise CabinetError("a sleeved gland holds its bundle: plugged= is a gland with no cable's", source=source)
    if lanes > 1 and isinstance(row, GlandRow) and sleeve is None:
        raise CabinetError("a gland takes one cable: lanes= is a brush plate's, or a gland's on a sleeved bundle "
                           "(sleeve=cabinet.SLEEVE_PET_10)", source=source)
    if plugged and not isinstance(row, GlandRow):
        raise CabinetError("plugged= is a gland's (a blanking plug); a brush plate closes on itself", source=source)
    return EntrySpec(_name(name, source), _panel(panel, source), _pair(at, "entry at", source, zero=True), row,
                     lanes, bool(plugged), sleeve)


def vent(panel: str, at, row, *, name: str, blows: str | None = None, filter: bool = True) -> VentSpec:
    """A vent `name` in `panel` (any but the front), its middle `at` (u, v): `row` a filter fan
    (`cabinet.FAN_120`) or an outlet grille (`cabinet.GRILLE_120`); `blows` the way the air goes through it ("in"
    or "out"; default: in through a fan, out through a grille); `filter` its filter mat (False: none, which
    `sealed_ok` and `vents_ok` fail)."""
    source = caller_source()
    _row(row, (FanRow,), "vent row", source)
    blows = blows if blows is not None else ("in" if row.is_fan else "out")
    if blows not in BLOWS:
        raise CabinetError(f"vent blows is \"in\" or \"out\", got {value_text(blows)}", source=source)
    return VentSpec(_name(name, source), _panel(panel, source), _pair(at, "vent at", source, zero=True), row, blows,
                    bool(filter))


def footprint(opening) -> tuple:
    """An opening's outline on its panel's outer face, (half u, half v): a housing's frame or a gland's hole."""
    row = opening.row
    if isinstance(row, GlandRow):
        return (row.hole / 2 + 6.0, row.hole / 2 + 6.0)  # its dome and locknut stand 6mm round its hole
    if isinstance(row, BrushRow):
        return (row.frame[0] / 2, row.frame[1] / 2)
    return (row.frame[0] / 2, row.frame[0] / 2)


def cut_size(opening) -> tuple:
    """The cut-out an opening needs in its panel: ("circle", d) or ("rect", (l, w))."""
    row = opening.row
    if isinstance(row, GlandRow):
        return ("circle", row.hole)
    if isinstance(row, BrushRow):
        return ("rect", row.cut)
    return ("rect", (row.cut, row.cut))


def shell(size, *, t=1.5 * mm, radius=None, frame=(20 * mm, 20 * mm, 20 * mm, 20 * mm), corners: str = "welded",
          door=None, openings=(), colour: str | None = None, earth=None) -> ShellSpec:
    """A cabinet, `cabinet.shell(size=(400*mm, 300*mm, 350*mm), door=cabinet.door(...), openings=[...])`: its
    outside `size` (width, depth, height), bent from `t` sheet (1.5mm DC01 by default: aicad's steel) with every
    outer bend's inside `radius` (default 2t, the brand's), the lips' widths round the door (`frame`: left, right,
    bottom, top; a wide bottom lip is a fascia), its body's `corners` ("welded" or "sealed": closed; "open": a slit
    `sealed_ok` fails), its front `door` (default `cabinet.door()`), and its `openings` (`cabinet.entry(...)`,
    `cabinet.vent(...)`). `earth` (u, v) on the floor: the body's earth stud there inside (an M5 stud welded on,
    `Cabinet.earth` its bond for the enclosing assembly's protective conductor), a stud on the door's inside by
    the hinge and a green-yellow strap across the hinge between them (None: none; the body and the door bonded
    elsewhere). Refused at this line: an opening off its panel's flat field or over another, a window the door
    frame's opening does not clear, a door with no room, the earth stud off the floor's flat field."""
    source = caller_source()
    if not isinstance(size, (tuple, list)) or len(size) != 3:
        raise CabinetError(f"shell size is (width, depth, height), three lengths, got {value_text(size)}",
                           source=source)
    size = tuple(_mm(s, "shell size", source) for s in size)
    t_ = _mm(t, "shell t", source)
    r = 2 * t_ if radius is None else _mm(radius, "shell radius", source)
    if not isinstance(frame, (tuple, list)) or len(frame) != 4:
        raise CabinetError(f"shell frame is the lips' widths (left, right, bottom, top), four lengths, got "
                           f"{value_text(frame)}", source=source)
    frame = tuple(_mm(f, "shell frame", source) for f in frame)
    if corners not in CORNERS:
        raise CabinetError(f"shell corners is one of {', '.join(CORNERS)}, got {value_text(corners)}", source=source)
    door_ = DoorSpec() if door is None else door
    if not isinstance(door_, DoorSpec):
        raise CabinetError(f"shell door takes cabinet.door(...), got {value_text(door)}", source=source)
    openings = tuple(openings)
    for o in openings:
        if not isinstance(o, (EntrySpec, VentSpec)):
            raise CabinetError(f"shell openings take cabinet.entry(...) and cabinet.vent(...), got {value_text(o)}",
                               source=source)
    names = [o.name for o in openings]
    twice = sorted({n for n in names if names.count(n) > 1} | ({"door", "body", "frame"} & set(names)))
    if twice:
        raise CabinetError(f"an opening's name is the shell's child's: {', '.join(twice)} is taken (body, frame and "
                           f"door are the shell's own)", source=source)
    stud = None if earth is None else _pair(earth, "shell earth", source, zero=True)
    spec = ShellSpec(size, t_, r, frame, corners, door_, openings, colour, stud)
    _check_room(spec, source)
    if stud is not None:
        u0, u1, v0, v1 = spec.flat("bottom")
        if not (u0 + EARTH_CLEAR <= stud[0] <= u1 - EARTH_CLEAR and v0 + EARTH_CLEAR <= stud[1] <= v1 - EARTH_CLEAR):
            raise CabinetError(f"the earth stud at ({stud[0]:g}, {stud[1]:g})mm on the floor is off its flat field "
                               f"({u0:g} to {u1:g}, {v0:g} to {v1:g}mm, {EARTH_CLEAR:g}mm in for its lugs)",
                               source=source)
    return spec


def _check_room(spec: ShellSpec, source) -> None:
    W, D, H = spec.size
    if min(W, H) < 2 * (spec.bend + 40) or D < spec.bend + FRAME_FLANGE + 40:
        raise CabinetError(f"a shell {W:g} x {D:g} x {H:g}mm leaves no room for its door and frame", source=source)
    fx0, fx1, fz0, fz1 = spec.frame_opening()
    if fx1 - fx0 < 20 or fz1 - fz0 < 20:
        raise CabinetError(f"the door frame's opening is {fx1 - fx0:g} x {fz1 - fz0:g}mm: narrow the lips (frame=) "
                           f"or make the shell larger", source=source)
    if spec.frame_y() < -D / 2 + spec.bend:
        raise CabinetError(f"the door frame lies {spec.door.design_gap:g}mm behind the door, inside the lips' bends "
                           f"({spec.radius:g}mm): a door gap of at least {spec.radius:g}mm", source=source)
    pane = spec.pane_rect()
    if pane is not None:
        c = PANE_CLEAR
        if pane[0] < fx0 + c or pane[1] > fx1 - c or pane[2] < fz0 + c or pane[3] > fz1 - c:
            raise CabinetError(f"the window's pane ({pane[1] - pane[0]:g} x {pane[3] - pane[2]:g}mm) does not clear "
                               f"the door frame's opening ({fx1 - fx0:g} x {fz1 - fz0:g}mm) by {c:g}mm: a smaller "
                               f"window, or move it (at=)", source=source)
    boxes = []
    for o in spec.openings:
        hu, hv = footprint(o)
        u0, u1, v0, v1 = spec.flat(o.panel)
        u, v = o.at
        if u - hu < u0 - 1e-9 or u + hu > u1 + 1e-9 or v - hv < v0 - 1e-9 or v + hv > v1 + 1e-9:
            raise CabinetError(f"{o.name} ({2 * hu:g} x {2 * hv:g}mm at ({u:g}, {v:g})mm on the {o.panel}) runs off "
                               f"the panel's flat field ({u0:g} to {u1:g}, {v0:g} to {v1:g}mm: clear of its bends and "
                               f"the door frame's flanges)", source=source)
        for other, (p, a, b) in boxes:
            if p == o.panel and abs(a[0] - u) < hu + b[0] and abs(a[1] - v) < hv + b[1]:
                raise CabinetError(f"{o.name} overlaps {other} on the {o.panel}", source=source)
        boxes.append((o.name, (o.panel, (u, v), (hu, hv))))


def as_quantity(x: float) -> Quantity:
    return x * mm


__all__ = [
    "PANELS",
    "CabinetError",
    "DoorSpec",
    "EntrySpec",
    "ShellSpec",
    "VentSpec",
    "WindowSpec",
    "cut_size",
    "door",
    "entry",
    "footprint",
    "shell",
    "vent",
    "window",
]
