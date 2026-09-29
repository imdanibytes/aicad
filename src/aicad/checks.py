"""Part tests (spec §4.2): declarations a part yields from `checks()`, and
the `CheckResult`s they turn into (§4.3).

The helpers only record intent (and validate units): measuring happens in
`aicad.kernel.measure.run_checks`, on the evaluated and placed part tree.

    def checks(self):
        yield min_wall()                          # the profile's min wall
        yield no_interference(self.lid, self.body)
        yield fits(self.pcb, inside=self.body, margin=1 * mm)
        yield check("screw reach", self.reach >= 4 * mm, measured=self.reach, expected=">= 4mm")

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError, _plain, caller_source

PASS = "pass"
FAIL = "fail"
STATUSES = (PASS, FAIL)


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check. `path` is the part whose `checks()` declared
    it and `source` the `file.py:LINE` of the declaration. `measured` and
    `expected` may be Quantities (rendered with units by `to_dict()`) or
    strings. `code` is set when the check failed because of an error (the
    error's code, e.g. `encapsulation`); `location` is a world-space
    (x, y, z) point in mm for highlighting: the thinnest wall's midpoint,
    the steepest overhang's face, the closest point for `fits` and
    `no_interference`, or the centroid of an overlap."""

    name: str
    path: str
    status: str
    message: str
    measured: object = None
    expected: object = None
    source: str | None = None
    code: str | None = None
    location: tuple[float, float, float] | None = None

    def __post_init__(self):
        if self.status not in STATUSES:
            raise AicadError(
                f"check status must be one of {', '.join(STATUSES)}, got {value_text(self.status)}",
                path=self.path, code="bad-check",
            )

    @property
    def passed(self) -> bool:
        return self.status == PASS

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "name": self.name,
            "path": self.path,
            "source": self.source,
            "message": self.message,
            "measured": _plain(self.measured),
            "expected": _plain(self.expected),
            "code": self.code,
            "location": _plain(self.location),
        }


# --- declarations ----------------------------------------------------------------------


@dataclass(frozen=True)
class Declaration:
    """Base of every check declaration. `name` is the display name, or None
    for the helper's default."""

    name: str | None = field(default=None, kw_only=True)
    source: str | None = field(default=None, kw_only=True)

    @property
    def label(self) -> str:
        return self.name if self.name is not None else self.default_name()

    def default_name(self) -> str:
        raise NotImplementedError  # builtin-ok: abstract; every declaration type overrides it


@dataclass(frozen=True)
class MinWall(Declaration):
    t: Quantity | None = None  # None: the profile's min_wall

    def default_name(self) -> str:
        return "min_wall"


@dataclass(frozen=True)
class MaxOverhang(Declaration):
    a: Quantity | None = None  # None: the profile's max_overhang

    def default_name(self) -> str:
        return "max_overhang"


def _short(part: "Part | PartPattern") -> str:
    return part._name or part.path


@dataclass(frozen=True, eq=False)
class NoInterference(Declaration):
    a: Part = None
    b: Part = None

    def default_name(self) -> str:
        return f"no_interference({_short(self.a)}, {_short(self.b)})"


@dataclass(frozen=True, eq=False)
class Fits(Declaration):
    x: Part = None
    inside: Part = None
    margin: Quantity = 0 * mm

    def default_name(self) -> str:
        return f"fits({_short(self.x)}, {_short(self.inside)})"


@dataclass(frozen=True, eq=False)
class Check(Declaration):
    ok: bool = False
    measured: object = None
    expected: object = None

    def default_name(self) -> str:
        return "check"


def _part(value: object, what: str, source: str | None) -> "Part | PartPattern":
    """A part (an `Assembly` too: all its bodies) or a part pattern (every
    instance); anything else is `not-a-child`."""
    if not isinstance(value, (Part, PartPattern)):
        raise ModelError(
            f"{what}: expected a child Part like self.lid (or a part pattern like self.posts), got {value_text(value)}",
            code="not-a-child", source=source,
        )
    return value


def min_wall(t: Quantity | None = None, *, name: str | None = None) -> MinWall:
    """Every wall of this part (and its children) is at least `t` thick;
    `None` uses the profile's `min_wall`. Heuristic: opposite flat faces, as
    the `thin-wall` lint."""
    source = caller_source()
    if t is not None:
        require(t, "length", "min_wall t", source)
    return MinWall(t, name=name, source=source)


def max_overhang(a: Quantity | None = None, *, name: str | None = None) -> MaxOverhang:
    """No face of this part (and its children) overhangs more than `a` from
    vertical; `None` uses the profile's `max_overhang`. Heuristic, as the
    `potential-overhang` lint."""
    source = caller_source()
    if a is not None:
        require(a, "angle", "max_overhang a", source)
    return MaxOverhang(a, name=name, source=source)


def no_interference(a: Part, b: Part, *, name: str | None = None) -> NoInterference:
    """Direct children `a` and `b`, as placed, share no volume (touching is
    fine). Either may be an `Assembly` (all its bodies) or a part pattern
    (`self.posts`: every instance against the other side; a pattern against
    itself checks each pair of its instances)."""
    source = caller_source()
    return NoInterference(
        _part(a, "no_interference a", source), _part(b, "no_interference b", source), name=name, source=source
    )


def fits(x: Part, inside: Part, margin: Quantity = 0 * mm, *, name: str | None = None) -> Fits:
    """Direct child `x` lies within `inside`'s bounding box, does not
    interfere with it, and stays at least `margin` away from every face of
    `inside`. Only intended contact is left out: the port faces of `inside`
    that `x` is mated to (the standoff top a board rests on), and faces `x`
    touches only where it touches those (the standoff's sides, along its top
    edge). Any other face `x` touches is 0mm away, so a board pressed
    against a wall fails. With no mate between them, nothing is left out.
    `inside` is a direct child (an `Assembly` or a part pattern: all their
    bodies), or the checking part itself (`inside=self`: its own body only;
    an `Assembly` has none, so that is `needs-body`). `x` may be a part
    pattern: each instance must fit."""
    source = caller_source()
    require(margin, "length", "fits margin", source)
    return Fits(
        _part(x, "fits x", source), _part(inside, "fits inside", source), margin, name=name, source=source
    )


def check(name: str, ok: bool, measured=None, expected=None) -> Check:
    """A custom test: passes when `ok` is truthy."""
    source = caller_source()
    if not isinstance(name, str) or not name:
        raise ModelError(f"check() needs a non-empty name, got {value_text(name)}", code="bad-check-args", source=source)
    return Check(bool(ok), measured, expected, name=name, source=source)
