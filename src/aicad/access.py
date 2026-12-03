"""Tool reach (D1 spec §3): `reach(holes, tool=None, room=None, *, at=None)`, an assembly check that each screw can
be driven once the parts are together. Each screw's tool envelope runs along its axis outward from the head's top:
a hex key's shaft Ø(across corners + 1mm) for `room` (default the key's long arm, DIN 911's l1: the long arm in the
socket, conservatively), then a Ø20 x 20mm hand zone; a hex head's socket (ISO 2725-1) to the ratchet's head (Wera's),
then the hand zone (#49: `socket_wrench`); a screwdriver's shaft for its blade, then its handle; a thumb
screw's Ø(knob + 20mm) finger zone. `room` is where the hand grips the tool: how far out from the head's top the
key's (or blade's) shaft runs before the hand zone starts (an M3's 2.5mm key: 56mm, its long arm in the socket;
room=18*mm, its short arm in the socket, the long arm in the hand; longer: a longer key). A blocked key's failure
lists the grips and tilts tried that clear it. The kernel cuts each against every other part (`kernel.access`). The
keys are DIN 911's (Böllhoff); the screwdrivers, the hand and the fingers are typical, so the check is conservative:
a false "blocked" costs a redesign, a false "reachable" a stripped build. `ball_key(angle=25*deg)` lets the key
tilt that far (a ball-end key, Wera's 25deg).

    yield reach(self.plate.motor_screws)                         # a 2.5mm key's room for each M3
    yield reach(self.carriage.nut_screws, tool=ball_key())       # tilting up to 25deg
    yield reach(self.plate.motor_screws, at=slide.to(0 * mm))    # with the carriage lowered (mech.Slide)
    yield reach([self.coupler.set_a, self.coupler.set_b])        # a port's screw, along its frame
    yield reach(self.tray.board_screws, without=[self.cover])    # with the cover off (E1), verified (R2)
    yield reach(self.bracket.screw, without=[self.over, self.lid], out={self.lid: "+x"})  # off in order (R2)
    yield reach(self.bed.screws, at=any_of([y.to(-145 * mm), y.to(145 * mm)]))  # each in one position at least

Pure Python: never imports OCP or `aicad.kernel`."""
import itertools
from dataclasses import dataclass

from aicad.catalog import Bolt, WoodScrew
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, deg, require, value_text
from aicad.errors import caller_source
from aicad.checks import declares
from aicad.mechanism import Posed, together
from aicad.core.graph import bad_check_args as _bad

TILT_STEPS = 12  # azimuths a ball-end key's tilts are tried at (and the default tool's, to name one in a fix)
PH1_UP_TO = 3.6  # mm: a Phillips screw up to this diameter (#6, M3.5) takes a PH1, a larger one a PH2 (typical)
MAX_TILT = 30.0  # deg: no ball end is sold that turns further (Wera and Bondhus give 25deg)
BALL_TILT = 25.0  # deg: a ball-end key's tilt (Wera's), ball_key()'s default and the one a fix offers


@dataclass(frozen=True)
class ReachPiece:
    """One cylinder of an envelope, along the screw's axis outward from the head's top: `start` to `start + length`
    (mm), `d` across; `what` names it (`"key"`, `"hand"`, `"shaft"`, `"handle"`, `"fingers"`)."""

    start: float
    length: float
    d: float
    what: str


@dataclass(frozen=True)
class KeyTool:
    """A hex key: `key` a DIN 911 `HexKey` (None: the screw's own), `room` its shaft's length (mm; None: its long
    arm): where the hand grips it, the hand zone starting that far out from the head; `tilt` how far a ball end may
    turn off the axis (deg)."""

    key: object = None
    room: float | None = None
    tilt: float = 0.0


@dataclass(frozen=True)
class DriverTool:
    """A screwdriver: `driver` a `Screwdriver` (None: PH1 or PH2 by the screw's size), `room` its shaft's length."""

    driver: object = None
    room: float | None = None


@dataclass(frozen=True)
class SocketTool:
    """#49: a hand socket on a ratchet, a hex head's tool: `socket` an ISO 2725-1 `HandSocket` (None: the screw's own,
    `socket_for`), `drive` its square drive in inches (None: by size), `room` how far out from the head's top the
    ratchet's head sits (mm; None: the socket's own length; longer: an extension bar between)."""

    socket: object = None
    drive: float | None = None
    room: float | None = None


@dataclass(frozen=True)
class FingerTool:
    """A thumb screw turned by hand: `knob_d` its knob (mm); the fingers take Ø(knob + 20mm), 20mm out."""

    knob_d: float


TOOLS = (KeyTool, DriverTool, SocketTool, FingerTool)


def _room(room, source) -> float | None:
    if room is None:
        return None
    value = require(room, "length", "reach room", source).value
    if not value > 0:
        raise _bad(f"reach room must be positive, got {room}", source)
    return value


def hex_key(size=None, room=None) -> KeyTool:
    """A DIN 911 key of `size` (mm across flats, a number; None: the screw's own), its shaft `room` long: `room` is
    where the hand grips the key, the free length from the head's top to where the Ø20mm hand zone starts (None:
    the key's long arm, DIN 911's l1, in the socket; its short arm, l2, is `room=18*mm` on a 2.5mm key)."""
    from aicad.parts.data import hex_key as key

    source = caller_source()
    return KeyTool(None if size is None else key(size), _room(room, source))


def ball_key(angle=BALL_TILT * deg, size=None, room=None) -> KeyTool:
    """A ball-end hex key, tilting up to `angle` off the screw's axis (Wera's 25deg), its shaft `room` long: where
    the hand grips it, the hand zone starting that far out from the head along the tilted key (None: its long
    arm, as `hex_key`)."""
    from aicad.parts.data import hex_key as key

    source = caller_source()
    tilt = require(angle, "angle", "ball_key angle", source).value
    if not 0 < tilt <= MAX_TILT:
        raise _bad(f"ball_key angle: a ball end tilts at most {MAX_TILT:g}deg (Wera's is 25deg), got {angle}", source)
    return KeyTool(None if size is None else key(size), _room(room, source), tilt)


def screwdriver(tip=None, room=None) -> DriverTool:
    """A Phillips screwdriver, `tip` "PH1" or "PH2" (None: by the screw's size), its shaft `room` long: the
    handle starts that far out from the head (None: the blade's length)."""
    from aicad.parts.data import screwdriver as driver

    source = caller_source()
    return DriverTool(None if tip is None else driver(tip), _room(room, source))


def socket_wrench(size=None, drive=None, room=None) -> SocketTool:
    """#49: a hand socket (ISO 2725-1) on a ratchet, a hex head's tool: `size` mm across flats (a number; None: the
    head's own), `drive` 0.25, 0.375 or 0.5 (inches; None: 1/4in to 13mm, 3/8in to 19mm, 1/2in beyond), `room` where
    the ratchet's head sits out from the head's top (None: on the socket; longer: an extension bar)."""
    from aicad.parts.data import hand_socket

    source = caller_source()
    if drive is not None and drive not in (0.25, 0.375, 0.5):
        raise _bad(f"socket_wrench drive is 0.25, 0.375 or 0.5 (inches), got {value_text(drive)}", source)
    return SocketTool(None if size is None else hand_socket(size, drive), drive, _room(room, source))


def thumb_screw(knob_d) -> FingerTool:
    """A thumb screw's knob of `knob_d` across: the fingers round it take Ø(knob + 20mm) (typical)."""
    source = caller_source()
    knob = require(knob_d, "length", "thumb_screw knob_d", source).value
    if not knob > 0:
        raise _bad(f"thumb_screw knob_d must be positive, got {knob_d}", source)
    return FingerTool(knob)


def _key(tool: KeyTool, screw):
    """The DIN 911 key `tool` is: its own, else the screw's (`key_for`)."""
    from aicad.parts.data import key_for

    return tool.key if tool.key is not None else key_for(screw)


def _drive_text(drive: float) -> str:
    return {0.25: "1/4", 0.375: "3/8", 0.5: "1/2"}[drive]


def _a(number: str) -> str:
    """`number` with its article, as read aloud: "an 18mm", "an 8mm", "a 4mm"."""
    whole = "".join(itertools.takewhile(str.isdigit, number))
    return f"{'an' if whole.startswith('8') or whole in ('11', '18') else 'a'} {number}"


def tool_for(screw) -> KeyTool | DriverTool | SocketTool:
    """The tool a screw takes, by its head: a hex head (ISO 4014, 4017, ASME B18.2.1) a socket on a ratchet (#49:
    `socket_for`); a `Bolt` with a hex socket (a socket head, ISO 10642's flat head, or a `SetScrew`, a coupler's
    grub screw, with ISO 4026's smaller key: `key_for`) a hex key; a Phillips head (a wood screw, the oval-headed
    `UNC6_32`) a screwdriver."""
    if isinstance(screw, Bolt) and screw.head == "hex":
        return SocketTool()
    if isinstance(screw, Bolt) and screw.drive not in ("cross", "slot"):
        return KeyTool()
    return DriverTool()


def _socket(tool: SocketTool, screw):
    """The `HandSocket` `tool` is: its own, else the screw's (`socket_for`) on the tool's drive."""
    from aicad.parts.data import hand_socket, socket_for

    if tool.socket is not None:
        return tool.socket
    return socket_for(screw) if tool.drive is None else hand_socket(screw.form.af, tool.drive)


def envelope(tool, screw, room=None) -> tuple[ReachPiece, ...]:
    """`tool`'s envelope for `screw`, from the head's top outward; `room` (mm or a length) overrides the tool's."""
    from aicad.parts.data import FINGERS, HAND_D, HAND_L, PH1, PH2

    r = room.value if isinstance(room, Quantity) else room
    hand_l = HAND_L.value
    if isinstance(tool, KeyTool):
        key = _key(tool, screw)
        shaft = r if r is not None else tool.room if tool.room is not None else key.l1.value
        return (ReachPiece(0.0, shaft, round(key.e.value + 1.0, 6), "key"), ReachPiece(shaft, hand_l, HAND_D.value, "hand"))
    if isinstance(tool, SocketTool):  # #49: the socket, an extension past it, the ratchet's head, then the hand
        from aicad.parts.data import RATCHETS

        sock = _socket(tool, screw)
        ratchet = RATCHETS[sock.drive]
        socket_l = sock.l.value
        reach_l = r if r is not None else tool.room if tool.room is not None else socket_l
        pieces = [ReachPiece(0.0, min(socket_l, reach_l), round(max(sock.d1.value, sock.d2.value), 6), "socket")]
        if reach_l > socket_l + 1e-9:
            pieces.append(ReachPiece(socket_l, reach_l - socket_l, sock.d2.value, "extension"))
        head_t = ratchet.head_t.value
        return (*pieces, ReachPiece(reach_l, head_t, ratchet.head_d.value, "ratchet"),
                ReachPiece(reach_l + head_t, hand_l, HAND_D.value, "hand"))
    if isinstance(tool, DriverTool):
        driver = tool.driver if tool.driver is not None else PH1 if screw.d.value <= PH1_UP_TO + 1e-9 else PH2
        shaft = r if r is not None else tool.room if tool.room is not None else driver.blade.value
        return (ReachPiece(0.0, shaft, driver.shaft_d.value, "shaft"),
                ReachPiece(shaft, hand_l, driver.handle_d.value, "handle"))
    return (ReachPiece(0.0, hand_l, tool.knob_d + FINGERS.value, "fingers"),)


def tool_text(tool, screw, room=None) -> str:
    """The tool in words, as a reach message names it."""
    pieces = envelope(tool, screw, room)
    if isinstance(tool, KeyTool):
        key = _key(tool, screw)
        kind = "ball-end hex key" if tool.tilt else "hex key"
        tilt = f", tilting up to {tool.tilt:g}deg" if tool.tilt else ""
        socket = f"{pieces[0].length:g}mm into the socket{tilt}, a hand beyond"
        return f"{_a(f'{key.s.value:g}mm')} {kind} (DIN 911), {socket}"
    if isinstance(tool, SocketTool):
        sock = _socket(tool, screw)
        ext = "" if len(pieces) == 3 else f", an extension to {pieces[1].start + pieces[1].length:g}mm"
        return (f"{_a(f'{sock.s.value:g}mm')} socket ({_drive_text(sock.drive)}in drive, ISO 2725-1) on a ratchet"
                f"{ext}, a hand beyond")
    if isinstance(tool, DriverTool):
        return f"a screwdriver, {pieces[0].d:g}mm shaft {pieces[0].length:g}mm long, {_a(f'{pieces[1].d:g}mm')} handle"
    return f"fingers round {_a(f'{tool.knob_d:g}mm')} knob"


# G2b: the Holes a screw is driven through (its head on the mouth's seat) or into (its head at the mouth, or a nut
# trap's at its bore's far end)
SCREW_HOLES = ("clearance", "pilot", "insert", "tapped", "nut_trap", "clinch_thread")


def screw_of(spec):
    """The screw driven in `spec`'s hole (an insert's is its bolt), or None: a tapped hole of a bare thread has none."""
    item = spec.item.bolt if spec.purpose in ("insert", "clinch_thread") else spec.item
    return item if isinstance(item, (Bolt, WoodScrew)) else None


def head_top(spec, screw) -> float:
    """How far (mm) the head's top stands out from a clearance hole's mouth along its axis (negative: below the
    surface): a socket head bears on its counterbore's floor (or the surface), a flat head sits in its countersink,
    `recess` below (or on the surface); a port's screw (`spec` None) has its head's top at the port's origin."""
    if spec is None:
        return 0.0
    from aicad.hole.checks import bearing_depth

    bear = bearing_depth(spec, screw)
    return -bear if screw.head in ("flat", "oval") else screw.head_h.value - bear


@dataclass(frozen=True)
class AnyOf:
    """`any_of([...])` (E1): positions of which each screw must be reachable in one at least; each a `Moved`
    (`slide.to(70*mm)`), several together being one (`combine`)."""

    moveds: tuple

    @property
    def label(self) -> str:
        return "any of " + ", ".join(m.label for m in self.moveds)


def any_of(positions) -> AnyOf:
    """`reach(..., at=any_of([y.to(-145*mm), y.to(145*mm)]))` (E1 spec §6): each screw reachable in at least one of
    the positions (a screw at the front with the bed pushed back, one at the back with it pushed forward); each
    position a `slide.to(...)` or a list of them together. A screw blocked in every position fails, naming its block
    at the first position in full and its blocker at each other; a position where a belt cannot run clears nothing
    (named; it fails the check only when no other position clears every screw)."""
    from aicad.checks import Moved

    source = caller_source()
    items = list(positions) if isinstance(positions, (list, tuple)) else [positions]
    out = []
    for item in items:
        if isinstance(item, (list, tuple)) and item and all(isinstance(m, Moved) for m in item):
            item = together(item)
        if not isinstance(item, Moved):
            raise _bad(f"any_of takes positions, slide.to(70*mm) (a Moved) or a list of them together, got "
                       f"{value_text(item)}", source)
        out.append(item)
    if len(out) < 2:
        raise _bad(f"any_of takes two positions or more (one is at=slide.to(...)), got {len(out)}", source)
    return AnyOf(tuple(out))


@declares
def reach(holes, tool=None, room=None, *, at=None, without=None, out=None, empty=None, desk=True, cables=False,
          name: str | None = None):
    """Each screw of `holes` can be driven (D1 spec §3): `holes` a `hole.clearance` Holes of a direct child (each of
    its holes; a part pattern instance's too), a direct child's frame port whose `hardware` is a screw (a coupler's
    `set_a`), a hole-pattern port of such Holes (a servo's `tabs`, a board's `mounting`), or a list of them; `tool`
    None (by each screw: `tool_for`) or `hex_key()`, `ball_key()`, `screwdriver()`, `thumb_screw(knob_d)`; `room`
    the tool shaft's length, where the hand grips it (the hand zone starts that far out from the head's top;
    default the key's long arm); `at` a `Moved` (`slide.to(70*mm)`): the
    check at that position. A failure (`tool-blocked`) names the screw, the part in the way, where (its point and
    faces) and each fix found that clears it: a grip (room=) held straight, the key's short arm or a longer key; a
    ball-end key, tilted, at a grip; an access hole through the part. At a position, a part in the way that stayed
    put beside a part that moved is named: list it in the Slide's carried= if it rides on it. `holes` also a
    `hole.pilot`, `hole.insert` or `hole.tapped` Holes, its screw's head seated on the outer face of the part it
    clamps (another child whose own clearance hole the axis runs through; a stack of up to four; at the mouth when
    none), or a `hole.nut_trap`, the screw driven from its bore's far end (G2b); `at` a list of positions is them
    together, in any order (a swing turns about its axis as built, then a slide carries it), `[x.to(105*mm),
    y.to(0*mm)]`, and a belt whose clamps or wraps they move is re-solved there; E2: a motion riding another's
    body (a linkage grounded on another's link) is carried by it, in any order (`aicad.mechanism.together`), and a
    pose of `Mech(...).poses()` (a `Posed`) is a position. `at=any_of([...])` (E1): each
    screw reachable in one of the positions at least. `without` (E1) a direct child, a part pattern, or a list of
    them (empty: none) left out of the tool's way and off the head's seat (a cover off): not the part (or the
    pattern) whose screws it reaches. R2 (spec §7): `without` is ordered and verified, "taken off in this order" (a
    build step's "fitted after these screws", or a service's): each part's own fastening screws (those joining it to
    what remains) are reached with the earlier ones off, and it sweeps straight out, its own extent plus 5mm, along
    `out={part: "+z"}` (a direction in this assembly's axes) or the first clear of its screws' axes, its contacts'
    normals and the six axes; the parts held to it only by joint() come off with it. No straight way out fails
    `no-straight-escape`, its fix a state that passes (what is in its way taken off first, verified), else which part
    to change. Never the part a target screw is driven into or clamps (the screw would hold nothing). `empty=` the
    Holes no screw is in at that step (a spoilboard's clamp grid over the table's taps, spare holes; a Holes or a
    list): their screw places are never a part's fastening screws, and the record counts them. A hole a
    `screw_fits` also names is empty at this reach's step only: its screws are in the BOM (the build order still
    leaves them out: say how they go in with `step_note`). A failure in the full
    assembly offers the parts in the way taken off first, once that state passes (the desk included). A machine
    standing on feet (`aicad.parts.Foot` below this assembly) stands on a
    desk (A1): a tool reaching below the plane under its lowest foot (the feet taken to point down: the plane is
    level) is blocked by it ("drive it from above, or at the bench before the machine stands"); `desk=False` leaves
    it out, for a screw driven at the bench, and the check says so. Cables (`aicad.parts.Cable`, a drag chain's
    riders too) are left out of the tool's way and off the head's seat: they go in after the screws are driven, and a
    key pushes one aside; `cables=True` puts them in, for a screw driven with them fitted ("with cables"). Drag
    chains and clips are parts fitted before the cables: they stay in the way."""
    from aicad.checks import Moved, Reach
    from aicad.core.features import Holes
    from aicad.core.part import Port

    source = caller_source()
    targets = list(holes) if isinstance(holes, (list, tuple)) else [holes]
    # a hole-pattern port (a servo's tabs, a board's mounting): its Holes
    targets = [t.ref if isinstance(t, Port) and t.kind == "pattern" and isinstance(t.ref, Holes) else t
               for t in targets]
    if not targets:
        raise _bad("reach takes a Holes a screw is driven through or into, or a port whose hardware is a screw, or a "
                   "list of them; got an empty list", source)
    for t in targets:
        ok_holes = (isinstance(t, Holes) and t.spec is not None and t.spec.purpose in SCREW_HOLES
                    and screw_of(t.spec) is not None)
        ok_port = isinstance(t, Port) and t.kind in ("frame", "datum") and isinstance(t.hardware, (Bolt, WoodScrew))
        if not (ok_holes or ok_port):
            from aicad.hole.screw_fits import screw_field_hint

            if isinstance(t, Holes):  # audit m7: by its path and how it was made, never its repr
                made = str(t.spec) if t.spec is not None else f"Holes({value_text(Quantity(2 * t.r, 'length'))}), " \
                                                              f"no hole spec"
                got = f"{t.path} ({made}), which holds no screw{screw_field_hint(t)}"
            else:
                got = value_text(t)
            raise _bad(f"reach takes a Holes a screw is driven through or into (hole.clearance, hole.pilot, "
                       f"hole.insert, hole.tapped, hole.nut_trap) of a direct child, a hole-pattern port of one (a "
                       f"servo's tabs), or a frame port whose hardware is a screw (a coupler's set_a, a pulley's "
                       f"grub_a), got {got}", source)
    for t in targets:
        if isinstance(t, Holes) and t.spec.purpose == "nut_trap" and t.depth is not None:
            raise _bad(f"reach {t.path}: a blind nut trap's screw has no far end to be driven from: reach the "
                       f"clearance hole it passes through", source)
    if tool is not None and not isinstance(tool, TOOLS):
        raise _bad(f"reach tool= is hex_key(), ball_key(), screwdriver() or thumb_screw(knob_d), or None for each "
                   f"screw's own, got {value_text(tool)}", source)
    if isinstance(at, Posed):  # E2: a mechanism's pose (`Mech.poses()`)
        at = at.moved
    if isinstance(at, (list, tuple)):  # G2b: several positions together
        if not at or not all(isinstance(m, Moved) for m in at):
            raise _bad(f"reach at= takes a position, slide.to(70*mm), or a list of them, [x.to(105*mm), "
                       f"y.to(0*mm)], got {value_text(at)}", source)
        at = together(at)
    if at is not None and not isinstance(at, (Moved, AnyOf)):
        raise _bad(f"reach at= takes a position, slide.to(70*mm) (a Moved), a list of them, or any_of([...]), got "
                   f"{value_text(at)}", source)
    if not isinstance(cables, bool):
        raise _bad(f"reach cables= is True or False (True: the cables in the tool's way, fitted before the screws "
                   f"are driven), got {value_text(cables)}", source)
    left = _without(without, targets, source)
    return Reach(tuple(targets), tool, _room(room, source), at, left, bool(desk), cables, _out(out, left, source),
                 _empty(empty, targets, source), name=name, source=source)


def _empty(empty, targets, source) -> tuple:
    """`reach(empty=)`'s Holes (after-probe stuck point 7): a Holes or a list of them, none a target's."""
    from aicad.core.features import Holes

    if empty is None:
        return ()
    items = list(empty) if isinstance(empty, (list, tuple)) else [empty]
    for h in items:
        if not isinstance(h, Holes):
            raise _bad(f"reach empty= takes the Holes no screw is in at this step (a clamp grid: "
                       f"empty=[self.spoil.clamp]), or a list of them, got {value_text(h)}", source)
        if any(h is t for t in targets):
            raise _bad(f"reach empty= names {h.path.split('.', 1)[-1]}, a hole it reaches: empty= is for holes no "
                       f"screw is in (leave its own out of it)", source)
    return tuple(items)


def _out(out, left: tuple, source) -> tuple:
    """`reach(out=)`'s declared directions (R2 spec §7): `{part: direction}`, each part one `without=` leaves out (a
    part port stands for its part), each direction "+x" ... "-z" or a non-zero (x, y, z) in the checking assembly's
    axes, as `((part, unit vector), ...)`; None or {}: none."""
    from aicad.core.directions import direction
    from aicad.core.part import Port, export_target

    if out is None:
        return ()
    if not isinstance(out, dict):
        raise _bad(f"reach out= takes {{part: direction}}, out={{self.lid: \"+z\"}}, the way a part left out comes "
                   f"off, got {value_text(out)}", source)
    found = []
    for part, way in out.items():
        part = export_target(part) if isinstance(part, Port) and part.kind == "part" else part
        if not any(part is p for p in left):
            name = getattr(part, "name", None)
            got = name if isinstance(name, str) else value_text(part)
            raise _bad(f"reach out= names {got}, which without= does not leave out: out= says how a part taken off "
                       f"comes off (list it in without= first)", source)
        try:
            found.append((part, direction(way, "reach out= direction", source)))
        except ModelError:
            raise _bad(f"reach out= gives {part.name} the direction {value_text(way)}: a direction is \"+x\" ... "
                       f"\"-z\" or a non-zero (x, y, z), in this assembly's axes", source) from None
    return tuple(found)


def _without(without, targets, source) -> tuple:
    """`reach(without=)`'s parts: a direct child (or a part pattern, or a part exported up to one, or its part port:
    A1) or a list of them (empty: none), none of them a part, or a pattern of parts, whose screws the check reaches,
    nor an assembly holding one (A1)."""
    from aicad.core.features import Holes
    from aicad.core.part import Part, PartPattern, Port, export_target, port_origin

    if without is None:
        return ()
    items = list(without) if isinstance(without, (list, tuple)) else [without]
    # a part port (self.mast.t) stands for its part, as `check_part` takes it
    items = [export_target(p) if isinstance(p, Port) and p.kind == "part" else p for p in items]
    if not all(isinstance(p, (Part, PartPattern)) for p in items):
        raise _bad(f"reach without= takes a part, self.cover, or a list of them (left out of the tool's way), got "
                   f"{value_text(without)}", source)
    owners = {id(t.owner) for t in targets if isinstance(t, (Holes, Port)) and t.owner is not None}
    above = set()  # A1: the assemblies holding a target's part (leaving one out leaves the part out too)
    for t in targets:
        part = port_origin(t).owner if isinstance(t, Port) else getattr(t, "owner", None)
        if part is not None:
            owners.add(id(part))
        while part is not None and part.owner is not None:
            part = part.owner
            above.add(id(part))
    for p in items:
        # a part pattern leaves out every instance: the one holding a target's screws too (review T10-I1)
        held = list(p.instances) if isinstance(p, PartPattern) else [p]
        if any(id(q) in owners for q in held):
            raise _bad(f"reach without= leaves out {p.name}, whose own screws it reaches: leave out only the parts in "
                       f"the tool's way", source)
        if any(id(q) in above for q in held):
            raise _bad(f"reach without= leaves out {p.name}, which holds the screws it reaches: leave out only the "
                       f"parts in the tool's way (inside {p.name}: the parts it exports, self.{p.name}.<port>)", source)
    return tuple(items)
