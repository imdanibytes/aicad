"""What a part is made from and how, step by step: a `Route`, its blank, its setups, their tools and what holds the
part in each. All of it is stated by the design; what each tool reaches, which face each setup makes, and what the
part looks like between them is worked out (`aicad.kits.making.kernel.carried_out`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field

from aicad.core.directions import direction, direction_name
from aicad.core.graph import Feature, FeatureInstance, ModelError, Ref
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.making.removal import Cutter

CODE = "bad-route"


def _bad(text: str, source) -> ModelError:
    return ModelError(text, code=CODE, source=source)


def _length(value, what: str, source, *, zero: bool = False) -> float:
    v = float(require(value, "length", what, source).value)
    if not (math.isfinite(v) and (v > 0 or (zero and v == 0))):
        raise _bad(f"{what} is a length {'of 0 or more' if zero else 'over 0'}, got {value_text(value)}", source)
    return v


def _force(value, what: str, source) -> float:
    v = float(require(value, "force", what, source).value)
    if not (math.isfinite(v) and v > 0):
        raise _bad(f"{what} is a force over 0, got {value_text(value)}", source)
    return v


def _way(value, what: str, source) -> tuple:
    try:
        return direction(value, what, source)
    except ModelError as err:
        raise _bad(err.message, source) from None


def _faces(value, what: str, source) -> tuple:
    out = value if isinstance(value, (tuple, list)) else (value,)
    if not out or not all(isinstance(f, Ref) for f in out):
        raise _bad(f"{what} is a face of the part, or a tuple of them (self.base.bottom), got {value_text(value)}", source)
    return tuple(out)


# --- the blank ------------------------------------------------------------------------------------------------------


class RouteBlank:
    """What a route starts from."""


@dataclass(frozen=True)
class AsCast(RouteBlank):
    """The part as the foundry pours it: each face `Part.machined()` marks proud by `allowance`, give or take `varies`,
    and its holes solid."""

    allowance: float
    varies: float
    source: str | None = field(default=None, compare=False)


@dataclass(frozen=True)
class AsFormed(RouteBlank):
    """The part as its own process leaves it (bent, forged, printed): `faces` (face refs and features) are still to be
    cut, each flat or round one proud by `allowance`, give or take `varies`, and each hole among them not there yet."""

    faces: tuple
    allowance: float
    varies: float
    source: str | None = field(default=None, compare=False)


@dataclass(frozen=True)
class SawnBlock(RouteBlank):
    """A sawn block round the part: `extra` (mm) past it on each side, by direction in the part's own axes."""

    extra: tuple  # ((-x, +x), (-y, +y), (-z, +z))
    source: str | None = field(default=None, compare=False)


def as_cast(*, allowance, varies) -> AsCast:
    """`making.as_cast(allowance=3*mm, varies=1*mm)`: the route starts from the part's casting. `allowance` is the stock
    on each face marked `Part.machined()`; `varies` is how far the foundry's faces may lie either way of nominal. The
    tools are checked against the thickest casting, and the faces must still clean up on the thinnest."""
    source = caller_source()
    a, v = _length(allowance, "as_cast allowance", source), _length(varies, "as_cast varies", source, zero=True)
    return AsCast(a, v, source)


def as_formed(*faces, allowance=0 * mm, varies) -> AsFormed:
    """`making.as_formed(self.pivot, varies=0.5*mm)`: the route starts from the part as it was bent, forged or printed,
    with `faces` still to be cut. `varies`: how far that process leaves its faces from nominal."""
    source = caller_source()
    if not faces or not all(isinstance(f, (Ref, Feature, FeatureInstance)) for f in faces):
        raise _bad("as_formed takes the faces and features still to be cut (self.pivot, self.pad.top)", source)
    a, v = (_length(x, f"as_formed {n}", source, zero=True) for n, x in (("allowance", allowance), ("varies", varies)))
    return AsFormed(tuple(faces), a, v, source)


def block(extra=None, **sides) -> SawnBlock:
    """`making.block(3*mm)`: the route starts from a rectangular block, `extra` past the part on every side; or by side,
    `making.block(3*mm, below=12*mm)`, `below` and `above` being -z and +z, `left` and `right` -x and +x, `front` and
    `back` -y and +y."""
    source = caller_source()
    names = ("left", "right", "front", "back", "below", "above")
    wrong = [k for k in sides if k not in names]
    if wrong:
        raise _bad(f"block takes {', '.join(names)}, got {', '.join(wrong)}", source)
    every = 0.0 if extra is None else _length(extra, "block extra", source, zero=True)
    v = [_length(sides[n], f"block {n}", source, zero=True) if n in sides else every for n in names]
    return SawnBlock(((v[0], v[1]), (v[2], v[3]), (v[4], v[5])), source)


# --- tools ----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class RouteTool:
    """A `Cutter` and what its cut does to the part: `force` (N), the largest the cut puts across the part, and the
    `young` modulus (N/mm²) of the tool itself."""

    tool: Cutter
    force: float
    young: float
    source: str | None = field(default=None, compare=False)

    @property
    def name(self) -> str:
        return self.tool.name


CARBIDE = 600_000.0  # N/mm²: cemented carbide, typical (550 to 650GPa)
STEEL = 210_000.0  # N/mm²: high-speed steel, typical
YOUNG = {"carbide": CARBIDE, "steel": STEEL}


def _steps(holder, what: str, source) -> tuple:
    try:
        return tuple((_length(d, f"{what} holder diameter", source), _length(n, f"{what} holder length", source))
                     for d, n in holder)
    except (TypeError, ValueError):
        raise _bad(f"{what} holder= is its steps from its face up, ((50*mm, 40*mm), (63*mm, 30*mm)): each a diameter "
                   f"and a length", source) from None


def _tool(kind: str, name: str, source, *, d, flute, out, holder, force, of, corner=0 * mm, shank=None, point=0.0):
    what = f"{kind} {name!r}"
    if of not in YOUNG:
        raise _bad(f"{what} of= is {' or '.join(map(repr, YOUNG))}, got {value_text(of)}", source)
    tool = Cutter(name, _length(d, f"{what} d", source), _length(flute, f"{what} flute", source),
                _length(out, f"{what} out", source), _steps(holder, what, source),
                _length(corner, f"{what} corner", source, zero=True),
                None if shank is None else _length(shank, f"{what} shank", source), kind, point)
    fault = tool.fault()
    if fault is not None:
        raise _bad(f"{what}: {fault}", source)
    return RouteTool(tool, _force(force, f"{what} force", source), YOUNG[of], source)


def mill(name: str, *, d, flute, out, holder, force, corner=0 * mm, shank=None, of: str = "carbide") -> RouteTool:
    """`making.mill("16mm end mill", d=16*mm, flute=32*mm, out=55*mm, holder=((50*mm, 40*mm), (63*mm, 60*mm)),
    force=600*N)`: a milling cutter in its holder. `flute` is its cutting length, `out` how far its tip stands from the
    holder's face, `holder` the holder's steps from that face up, `corner` its end's corner radius (`d/2`: a ball nose),
    `shank` its neck's diameter where it is relieved. `force` is the most its cut pushes on the part
    (`cnc.cutting_force(...).peak` works one out). `of`: `"carbide"` or `"steel"`."""
    return _tool("mill", name, caller_source(), d=d, flute=flute, out=out, holder=holder, force=force, of=of,
                 corner=corner, shank=shank)


def twist_drill(name: str, *, d, flute, out, holder, force, of: str = "steel") -> RouteTool:
    """`making.twist_drill("6.8mm drill", d=6.8*mm, flute=69*mm, out=80*mm, holder=..., force=500*N)`: a drill or reamer: it
    makes the holes of its own diameter that lie along the setup's axis. `force` is its thrust."""
    return _tool("drill", name, caller_source(), d=d, flute=flute, out=out, holder=holder, force=force, of=of)


def tap(name: str, *, d, flute, out, holder, force, of: str = "steel") -> RouteTool:
    """`making.tap("M8 tap", d=8*mm, flute=22*mm, out=60*mm, holder=..., force=100*N)`: a tap: it threads the tapped
    holes of diameter `d`, once each is drilled."""
    return _tool("tap", name, caller_source(), d=d, flute=flute, out=out, holder=holder, force=force, of=of)


# --- what holds the part --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Vise:
    """Two jaws closed on the part, which stands on parallels (`making.vise`)."""

    fixed: Ref
    moving: Ref
    rest: tuple
    width: float
    grip: float
    height: float
    thick: float
    force: float
    friction: float
    source: str | None = field(default=None, compare=False)


@dataclass(frozen=True)
class Straps:
    """The part on a plate, held down by strap clamps (`making.straps`): `at` each strap's foot on the part, `away` the
    way each strap leads off."""

    rest: tuple
    at: tuple
    away: tuple
    width: float
    thick: float
    length: float
    raised: float
    force: float
    friction: float
    source: str | None = field(default=None, compare=False)


def vise(fixed: Ref, moving: Ref, *, rest, width, grip, force, friction: float, height=50 * mm, thick=25 * mm) -> Vise:
    """`making.vise(self.a, self.b, rest=self.base.bottom, width=150*mm, grip=20*mm, force=15*kN, friction=0.15)`: the
    part between a fixed jaw on face `fixed` and a moving one on `moving`, standing on `rest`. The jaws are `width` wide,
    `height` tall and `thick` deep, and reach `grip` up the part from what it stands on. `force` is the screw's, and
    `friction` the jaws' on the part (there is no default: smooth steel on a machined face is far from serrated jaws)."""
    source = caller_source()
    f, m = _faces(fixed, "vise fixed", source)[0], _faces(moving, "vise moving", source)[0]
    v = Vise(f, m, _faces(rest, "vise rest", source), _length(width, "vise width", source),
             _length(grip, "vise grip", source), _length(height, "vise height", source),
             _length(thick, "vise thick", source), _force(force, "vise force", source), _mu(friction, "vise", source),
             source)
    if v.grip > v.height:
        raise _bad(f"vise grip {v.grip:g}mm is more than the jaws' {v.height:g}mm height", source)
    return v


def straps(*at, rest, away, force, friction: float, width=30 * mm, thick=16 * mm, length=80 * mm,
           raised=0 * mm) -> Straps:
    """`making.straps((40*mm, 0*mm, 12*mm), (-40*mm, 0*mm, 12*mm), rest=self.base.bottom, away=("+x", "-x"), force=8*kN,
    friction=0.15)`: the part standing on `rest`, each strap pressing down with `force` at a point of `at` (in the
    part's own axes, on its surface) and leading off `away`, `width` wide, `thick` thick and `length` long. `raised`: how far parallels hold it off the
    plate, the room a drill needs to come through."""
    source = caller_source()
    spots = []
    for p in at:
        if not (isinstance(p, tuple) and len(p) == 3 and all(isinstance(c, Quantity) for c in p)):
            raise _bad(f"straps take the points they press on, (x, y, z) lengths in the part's axes, got {value_text(p)}",
                       source)
        spots.append(tuple(float(require(c, "length", "straps point", source).value) for c in p))
    ways = away if isinstance(away, (tuple, list)) and not (away and isinstance(away[0], (int, float))) else (away,)
    ways = tuple(_way(w, "straps away", source) for w in ways)
    if len(spots) < 2 or len(ways) != len(spots):
        raise _bad(f"straps take two or more points and a way off for each, got {len(spots)} and {len(ways)}", source)
    return Straps(_faces(rest, "straps rest", source), tuple(spots), ways, _length(width, "straps width", source),
                  _length(thick, "straps thick", source), _length(length, "straps length", source),
                  _length(raised, "straps raised", source, zero=True),
                  _force(force, "straps force", source), _mu(friction, "straps", source), source)


def _mu(value, what: str, source) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 1:
        raise _bad(f"{what} friction= is a coefficient over 0 and up to 1, got {value_text(value)}", source)
    return float(value)


# --- the route ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Setup:
    """One clamping of the part and the tools used in it (`making.setup`)."""

    name: str
    up: tuple
    hold: object
    tools: tuple
    gives: float | None = None
    makes: tuple | None = None
    source: str | None = field(default=None, compare=False)

    @property
    def way(self) -> str:
        return direction_name(self.up)


@dataclass(frozen=True)
class Route:
    """A blank and the setups that make the part from it, in order (`making.route`)."""

    blank: object
    setups: tuple
    fine: float
    slack: float
    source: str | None = field(default=None, compare=False)


def setup(name: str, *, up, hold, tools, gives=None, makes=None) -> Setup:
    """`making.setup("op10", up="+z", hold=making.vise(...), tools=(ROUGH, FINISH, DRILL))`: the part clamped by `hold`
    with `up` (in its own axes) toward the spindle, and the tools used, in order. `gives`: the most the part and the
    tool may move apart under the cut, a length (None: not checked). `makes`: the faces and features this setup is there
    to make, so its tools leave the rest of the stock alone (None: they cut all they reach)."""
    source = caller_source()
    if not isinstance(hold, (Vise, Straps)):
        raise _bad(f"setup {name!r} hold= is making.vise(...) or making.straps(...), got {value_text(hold)}", source)
    tools = tuple(tools) if isinstance(tools, (tuple, list)) else (tools,)
    if not tools or not all(isinstance(t, RouteTool) for t in tools):
        raise _bad(f"setup {name!r} tools= is one or more of making.mill, making.twist_drill and making.tap", source)
    if makes is not None:
        makes = tuple(makes) if isinstance(makes, (tuple, list)) else (makes,)
        if not makes or not all(isinstance(m, (Ref, Feature, FeatureInstance)) for m in makes):
            raise _bad(f"setup {name!r} makes= is the faces and features it cuts (self.base.top, self.bore)", source)
    return Setup(name, _way(up, f"setup {name!r} up", source), hold, tools,
                 None if gives is None else _length(gives, f"setup {name!r} gives", source), makes, source)


def route(blank, *setups, fine=0.5 * mm, slack=None) -> Route:
    """`making.route(making.as_cast(...), making.setup("op10", ...), making.setup("op20", ...))`: what the part is made
    from and each setup in order. `fine` is the spacing the tools' reach is read at. `slack` is the material that may
    be left unread beside a face: 4 x `fine` unless given."""
    source = caller_source()
    if not isinstance(blank, RouteBlank):
        raise _bad(f"route starts from making.as_cast(...), making.block(...), making.as_formed(...) or"
                   f" making.as_welded(...), got {value_text(blank)}", source)
    if not setups or not all(isinstance(s, Setup) for s in setups):
        raise _bad("route takes its setups after its blank, making.setup(...)", source)
    names = [s.name for s in setups]
    if len(set(names)) != len(names):
        raise _bad(f"route's setups share a name ({', '.join(names)})", source)
    f = _length(fine, "route fine", source)
    return Route(blank, tuple(setups), f, 4 * f if slack is None else _length(slack, "route slack", source), source)
