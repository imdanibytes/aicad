"""A part that turns without end (engine spec §2.3): `mech.Spin`, an impeller, a fan, a pulley or a disc on its axis,
and the declaration `turns_ok` makes of it (`Revolved`). Pure Python: the kernel's half is
`aicad.kits.mech.kernel.spin_measured`.

    self.spin = mech.Spin(self.impeller, about=self.motor.shaft, symmetry=14)
    yield mech.turns_ok(self, self.spin)       # the whole turn, by its revolved envelope

`turns_ok` proves the turn by the **revolved envelope**: the solid the moving parts sweep about the axis, every angle at
once. A still part clear of it is clear at every angle (one distance). A pair whose still part reaches into it (a
volute's tongue, a housing that is no body of revolution) is swept over one period (360/symmetry deg) instead, stepping
by its distance, and the reply says which pairs were proved which way. A bought motor's shaft turns with what is on
it: a spin about a motor's `shaft` port leaves the shaft's volume out of the motor's still body (`Nema.turns_with`)."""
from dataclasses import dataclass

from aicad.checks import Moved, Rotate, short_name
from aicad.core.declaration import Declaration, Measured
from aicad.core.graph import bad_check_args as _bad
from aicad.core.part import Part, Port
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source
from aicad.kits.mech.checks import STROKE_STEPS
from aicad.mechanism.moving import leaf_parts, named_moving, own_axis, sweep_units
from aicad.kits.mech.kinds import _Kind
from aicad.kits.mech.slide import carrying, expand
from aicad.mechanism.moving import Exported
from aicad.kits.mech.spec import GearError
from aicad.mechanism import Body, Coordinate, Rate

SPIN_FIX = ("the turn runs into it: move the part out of the rotor's way (a wider gap round the tips, a tongue set "
            "back), or make the rotor smaller")


class Rotor(Exported):
    """`mech.Spin(part, about, *, symmetry=None, carried=(), rides=())` (engine spec §2.3): `part` (a direct child)
    turns without end about `about` (a frame or datum port of a direct child: its origin on the axis, n along it,
    right-handed), as an impeller, a fan, a pulley or a disc does; `carried` parts turn with it; `rides` are never
    swept against them (what it touches by design: a bearing, a clamp). `symmetry`: the rotor repeats every
    360/symmetry deg (14 for a 14-blade wheel), so a sweep of one period covers every pose; the kernel confirms it
    from the rotor's vertices before trusting it, else sweeps the whole turn.

    `mech.turns_ok(self, spin)` proves the whole turn by its revolved envelope (the solid the rotor sweeps: still parts
    clear of it are clear at every angle), and sweeps one period only for a pair that reaches inside the envelope.
    About a motor's `shaft` (or `shaft_tip`) port, the shaft turns with the rotor: a hub's bore on it is no clash.
    `spin.to(angle)` is the rotor at `angle`, for `reach(..., at=)`. A Spin is checked alone, never in a list."""

    port_name = "spin"

    def __init__(self, part, about, *, symmetry=None, carried=(), rides=()):
        source = caller_source()
        if not isinstance(part, Part):
            raise GearError(f"Spin takes a child part (self.impeller), got {value_text(part)}", source=source)
        if not isinstance(about, Port) or about.kind not in ("frame", "datum"):
            raise GearError(f"Spin about is a frame or datum port on its axis (self.motor.shaft: its origin on the "
                            f"axis, n along it), got {value_text(about)}", source=source)
        if symmetry is not None and (isinstance(symmetry, bool) or not isinstance(symmetry, int) or symmetry < 1):
            raise GearError(f"Spin symmetry is how many times the rotor repeats in a turn, a whole number of at least "
                            f"1 (14 for a 14-blade wheel), got {value_text(symmetry)}", source=source)
        self.part, self.about, self.symmetry = part, about, 1 if symmetry is None else symmetry
        self.carried = expand(carried, "Spin carried", source)
        self.rides = expand(rides, "Spin rides", source)
        self.at = 0.0

    def __repr__(self) -> str:
        fold = f", {self.symmetry}-fold" if self.symmetry > 1 else ""
        return f"Spin({short_name(self.part)}{fold})"

    @property
    def moving(self) -> tuple:
        return carrying(self.part, self.carried)

    def ports_read(self) -> tuple:
        """Its axis, `about` (the `unused-port` lint counts it used)."""
        return (self.about,)

    @property
    def period(self) -> float:
        """Its period, deg: 360/symmetry."""
        return 360.0 / self.symmetry

    def turning(self) -> tuple:
        """`((part, radius, from, to), ...)`: volumes of still parts that turn with the rotor, mm along `about`'s n
        from its origin: a motor's shaft when it turns about one (`Nema.turns_with`)."""
        owner = self.about.owner
        found = owner.turns_with(self.about) if hasattr(owner, "turns_with") else None
        return () if found is None else ((owner, *found),)

    def kinematics(self) -> "SpinKind":
        """The spin as an `aicad.mechanism.MotionKind`: one coordinate, its angle over one period."""
        return SpinKind(self)

    def rotate(self, angle: float) -> Rotate:
        """The motion from where the part is built to `angle` (deg)."""
        return Rotate(self.about, round(angle - self.at, 12) + 0.0)

    def label(self, angle: float) -> str:
        """A pose's name, `impeller at 12deg`."""
        return f"{short_name(self.part)} at {angle:g}deg"

    def to(self, angle) -> Moved:
        """The rotor and its carried parts turned to `angle`, for `reach(..., at=)`."""
        source = caller_source()
        a = require(angle, "angle", "Spin.to angle", source).value
        move = self.rotate(a)
        return Moved(self.label(a), tuple((m, move) for m in self.moving), (self,))


# `mech.Spin`: the class is defined as Rotor, since `aicad.checks.Spin` (a gear's motion in its own frame) holds the
# class name (tests/architecture: one class per public name), and named Spin as the user spells it (help, reprs; a
# pickle finds it by that name here)
Rotor.__name__ = Rotor.__qualname__ = "Spin"
Spin = Rotor


class SpinKind(_Kind):
    """A `mech.Spin`: one coordinate in deg, its turn over one period (sampled: its end is its start); its part and
    carried parts one body turning about its axis."""

    word = "spin"
    posed = True

    def coordinates(self) -> tuple:
        s = self.motion
        return (Coordinate(short_name(s.part), 0.0, s.period, 0.0, "deg", STROKE_STEPS, True, s.period),)

    def bodies(self) -> tuple:
        return (Body(leaf_parts(self.motion.moving), 0),)

    def moves(self, values) -> Moved:
        s, (a,) = self.motion, values
        move = s.rotate(a)
        return Moved(s.label(round(a, 6)), tuple((m, move) for m in s.moving), (s,))

    def rates(self) -> tuple:
        return (Rate(1.0, 0.0, about=self.motion.about),)

    def rides(self) -> tuple:
        return leaf_parts(self.motion.rides)

    def touching(self) -> tuple:
        s = self.motion
        return tuple((m, r) for m in leaf_parts(s.moving) for r in leaf_parts(s.rides))

    def declared(self) -> tuple:
        return tuple(self.motion.moving)

    def check_args(self, given: dict, source) -> None:
        for what in ("mesh", "crank", "sun", "planets", "ring", "over", "allow", "also", "steps"):
            if given.get(what) is not None:
                raise _bad(f"turns of a spin takes no {what}: it proves the whole turn, by its revolved envelope and, "
                           f"where a part reaches inside that, by one period swept as far as each pair's distance "
                           f"allows: mech.turns_ok(self, spin)", source)

    def sweep(self, assembly, *, others=(), steps=None, over=None, also=None, allow=None, name=None, source=None):
        if others:
            raise _bad("turns: a Spin is proved alone, mech.turns_ok(self, spin), not in a list", source)
        self.check_args({"steps": steps}, source)
        s = self.motion
        named_moving(assembly, tuple(s.moving), "spin", source, motion=s)
        moving = leaf_parts(s.moving)
        skip = {id(u) for u in (*moving, *leaf_parts(s.rides))}
        still = tuple(u for u in sweep_units(assembly) if id(u) not in skip)
        pairs = tuple((m, u) for m in moving for u in still)
        if not pairs:
            raise _bad("turns: nothing still to sweep the spin against", source)
        return Revolved(about=s.about, pairs=pairs, period=s.period, symmetry=s.symmetry, turning=s.turning(),
                        rotor=short_name(s.part), named=own_axis(assembly, s), source=source,
                        name=name if name is not None else f"turns({short_name(s.part)})")


@dataclass(frozen=True, eq=False)
class Revolved(Declaration):
    """`mech.turns_ok(self, spin)`'s declaration: each pair of `pairs` (a moving unit, a still one) kept more than
    `clear` apart as the moving units turn about `about`, by the moving unit's revolved envelope, else over one
    `period` (deg; `symmetry` its fold, confirmed by the kernel) stepped by the pair's distance. `turning`: `(part,
    radius, from, to)` volumes of still parts that turn with the rotor (a motor's shaft), mm along `about`'s n from its
    origin, left out of those parts. `rotor`: the rotor's name in a pose's label (`wheel at 12deg`)."""

    measured_by = Measured("aicad.kits.mech.kernel.spin_measured:run_revolved", names="aicad.kernel.measure:name_sweep")
    scope = "assembly"
    reads_world = False

    about: object = None
    pairs: tuple = ()
    period: float = 360.0
    symmetry: int = 1
    turning: tuple = ()
    rotor: str = ""
    clear: Quantity = 1e-6 * mm
    fix: str = SPIN_FIX
    named: tuple = ()

    def default_name(self) -> str:
        return "turns"
