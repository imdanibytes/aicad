"""The kernel side of the flexible-body hook (`aicad.flexible`): a `FlexibleBody` re-solves one kind of part at each
sweep pose, and a sweep (`measure.sweep`, `sweep_bands`, `sweep_bounds`, `grid`, `base`) asks it, never its class.

A held body (a belt, a cable, a member) is re-solved where its holders' moves put it, when its check lists it:

- `solve(bands, name, moves, key)`: its solve at a step's or probe's `moves` (`key` names the pose), checked: one
  that cannot be raises `BandBroken` at the pose's label; `bands` is the sweep's `_Bands`, which memoises
  each solve by (name, key);
- `unit(bands, name, solved)`: that solve as a unit the sweep measures (`distance._Unit` or `_Pieces`);
- `cleared(bands, name, part, moves, key)`: the indices of its pieces at a pose a sweep leaves out of its pair with
  `part` (a cable's spans its clear reads against a stop's part, a member's items seated on it), else none;
- `draw(built, part)`: its body in its owner as placed, once the owner's other children are (`solved_by_owner`);
- `length(node, part)`: the length to buy (mm) as placed in `node`, None for a body not bought by one;
- `drives(node, part, driver, moving, along)`: which way a + turn of `driver` moves the slide it pulls, `(sign, note)`;
- `shared`: True when a solve at moves alike up to a common translation is that solve moved (its `holders` only
  translate), so it is solved once (`_Bands._signature`); `holders(bands, part)` the parts whose moves place it;
- `kept(bands, part, moves)`: True when `moves` leave it as built though they move its holders (a belt whose wraps
  only spin about their own axes: a sprocket a crank turns), so its solve as built is drawn and measured there.

A rolled body (a drag chain) is re-solved where a motion's `Roll` puts it (`moves.rolls`: its slide's travel), and
every one below a sweep's node is:

- `place(bands, name, moves, key)`: `(q, rigid)`, its place at `moves` (a scalar of its own: a chain's moving end
  from mid-stroke) and the rigid move another motion gives it; past its range raises `BandBroken`;
- `unit_at(bands, name, q)`: its body at the place `q`; `travel(built, travel, decl)` how far a roll's world
  `travel` moves its place;
- `measured(built)`: the unit a check measures for it, where that is not its drawn body (None: itself);
- `rests(...)`: a pair proved clear once, over the whole sweep, and left out of the steps (`(its path, the other's)`);
  `apart(...)`: a lower bound on a pair's distance over an interval of the stroke, for the bisection; `lift(...)`: a
  transform the other unit of a pair is measured under (a part it rests on by design); `resting(...)`: a pair that
  rests on purpose, as a pass names it (`Resting`); `hint(...)` and `rest_words(...)`: what a failure and a pass add;
- `lines(...)` and `grid_words`: a pair's lines along the slide that rolls it, for a box of slides (`grid`).

A body laid over held ones (a sheath over its cables; `Flexible(swept=False)`, as they stand for it in a sweep):

- `laid_on(part)`: the held parts it lies on, none for any other body; `lay_at(bands, part, moves, key)`: its shape on
  their solves at `moves` (`measure.at_pose`).

`draw_all(built, parts)` draws the bodies of one kind that one owner holds, where they are solved together.

Every hook but the held body's `solve`, `unit`, `draw` and `drives` and the rolled body's `place` and `unit_at` has a
default that says nothing."""
from dataclasses import dataclass

from aicad import flexible


@dataclass(frozen=True)
class Resting:
    """A pair that rests on purpose (`FlexibleBody.resting`): read `lift` apart where it touches, `note` naming it in a pass,
    and `read`, said after a closest reading of it."""

    lift: float
    note: str
    read: str


class BandBroken(Exception):
    """A re-solved belt that cannot be where a step puts its clamps and wraps (G2b Task 6 fix round 1 I2), or a rolled
    body a step takes past its range (a drag chain's moving end past its stroke): the stroke fails at `label` with `message`
    (and `code`, `bad-belt` for a path that cannot be solved; `expected`, what was expected)."""

    def __init__(self, label: str, message: str, code: str | None = None, expected: str | None = None):
        super().__init__(message)
        self.label, self.message, self.code, self.expected = label, message, code, expected


class FlexibleBody:
    """A flexible body's re-solver (the module docstring): the defaults."""

    shared = False
    strung = False
    grid_words = ""

    # --- held -------------------------------------------------------------------------------------------------------

    def solve(self, bands, name: str, moves: dict, key):
        raise NotImplementedError(f"{type(self).__name__} re-solves no held body")  # builtin-ok: a kit's bug

    def unit(self, bands, name: str, solved):
        raise NotImplementedError(f"{type(self).__name__} re-solves no held body")  # builtin-ok: a kit's bug

    def draw(self, built, part) -> None:
        raise NotImplementedError(f"{type(self).__name__} draws no solved body")  # builtin-ok: a kit's bug

    def draw_all(self, built, parts) -> None:
        for part in parts:
            self.draw(built, part)

    def length(self, node, part) -> float | None:
        return None

    def drives(self, node, part, driver, moving, along) -> tuple:
        raise NotImplementedError(f"{type(self).__name__} moves no slide")  # builtin-ok: a kit's bug

    def holders(self, bands, part) -> tuple:
        return flexible.holders(part)

    def kept(self, bands, part, moves: dict) -> bool:
        return False

    def cleared(self, bands, name: str, part, moves: dict, key) -> frozenset:
        return frozenset()

    # --- laid over held ones ----------------------------------------------------------------------------------------

    def laid_on(self, part) -> tuple:
        return ()

    def lay_at(self, bands, part, moves: dict, key):
        raise NotImplementedError(f"{type(self).__name__} lays no body")  # builtin-ok: a kit's bug

    # --- rolled -----------------------------------------------------------------------------------------------------

    def place(self, bands, name: str, moves: dict, key) -> tuple:
        raise NotImplementedError(f"{type(self).__name__} re-solves no rolled body")  # builtin-ok: a kit's bug

    def unit_at(self, bands, name: str, q: float):
        raise NotImplementedError(f"{type(self).__name__} re-solves no rolled body")  # builtin-ok: a kit's bug

    def travel(self, built, travel, decl) -> float:
        raise NotImplementedError(f"{type(self).__name__} re-solves no rolled body")  # builtin-ok: a kit's bug

    def measured(self, built):
        return None

    def rests(self, node, decl, bands, x, y, steps: list, units: dict) -> tuple | None:
        return None

    def apart(self, node, decl, bands, x, y, units: dict):
        return None

    def lift(self, bands, mine, other):
        return None

    def resting(self, node, a: str, b: str) -> Resting | None:
        return None

    def hint(self, node, decl, bad) -> str:
        return ""

    def rest_words(self, node, a: str, b: str) -> str:
        return ""

    def lines(self, node, decl, grid, i: int, part, other, units: dict, v: tuple, store: dict,
              gaps: list | None = None) -> list:
        raise NotImplementedError(f"{type(self).__name__} has no lines along a slide")  # builtin-ok: a kit's bug


class StrungBody(FlexibleBody):
    """A held body strung between its stops as spans of line (a cable), whose shape between two poses no bound by its
    ends gives, so a sweep measures how far its line moves (`measure.strung`) and proves a box of slides cell by cell.
    Its solve has:

    - `free`: its free spans in order, each with its `index`, its `pieces` (straight, or an arc with a `mid`, each with
      its `start`, `end`, `tangent` and `length`), its `length`, its `way_a` (where it starts, a `point`) and its `span`
      (None where it cannot run, and is drawn as its chord);
    - `lines()`: `(tag, piece)` for each piece a sweep draws, `span<index>` its tag; `swept_radii`: a tag's radius."""

    strung = True

    def solve_all(self, node, part, poses: list, decl) -> list:
        """Its solve at each of `poses` (moves), at once."""
        raise NotImplementedError(f"{type(self).__name__} solves no strung body")  # builtin-ok: a kit's bug

    def moved_stops(self, node, part, poses: list) -> list:
        """`[(the part holding it, its point at the first of poses, reach)]` for each stop `poses` move, `reach` how far
        from the point the line's own turn there takes it."""
        raise NotImplementedError(f"{type(self).__name__} says no stops")  # builtin-ok: a kit's bug

    def contact_fix(self, node, part, solved, location, other: str) -> str:
        """What to do where it meets `other` at `location` (world), solved as `solved` there (None: as built)."""
        return ""


def strung(part) -> StrungBody | None:
    """`part`'s re-solver where it is a strung body, else None."""
    found = flexible.body(part)
    return found if found is not None and found.strung else None
