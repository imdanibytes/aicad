"""Crossings T2's review fixes: a sweep re-solves a cable when a cable it lies over moves apart from it; an error from
a span-sheath mate's over= names that mate; two mates naming one cable at different sides are refused; a cable lain
over is solved once per poses, the model's gathers read once a node; a span's proposal reads its humps (never a clip
on one); over=(cable, side) is one item."""
import pytest

from aicad import Assembly, Box, Datum, Part, build, evaluate, mm
from aicad.kits.wiring.kernel.solve import solve_cable, solve_cables
from aicad.kits import mech
from aicad.kits.wiring import FERRULE_05, FERRULE_15, Cable
from tests.mech.test_crossings import CrossOver, Plate, SheathOver


def _errors(result) -> list:
    return [d for d in result.diagnostics if d.level == "error"]


# --- a sweep: what moves a cable's body ---------------------------------------------------------------------------

class Floor(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(600 * mm, 400 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        for name, at, n, hw in (("s", (0, -150, 3.5), "+y", FERRULE_05), ("w", (-150, 60, 4.5), "+x", FERRULE_15),
                                ("e", (150, 60, 4.5), "-x", FERRULE_15)):
            setattr(self, f"{name}_frame", Datum.frame(at=tuple(c * mm for c in at), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)


class Sled(Part):
    """A carriage over the floor: a terminal for b, and two for a cable lying wholly on it, across b's run."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(300 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, 30 * mm)
        for name, at, n, hw in (("n", (0, 150, 3.5), "-y", FERRULE_05), ("w", (-140, 0, 4.5), "+x", FERRULE_15),
                                ("e", (140, 0, 4.5), "-x", FERRULE_15)):
            setattr(self, f"{name}_frame", Datum.frame(at=tuple(c * mm for c in at), normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)


class Rig(Assembly):
    """b from the floor to the sled; `riding` wholly on the sled and `still` wholly on the floor, both lying over b. The
    sled slides along x."""

    def build(self):
        self.floor = Floor()
        self.sled = Sled()
        self.slide = mech.Slide(self.sled, along="+x", range=(-50 * mm, 50 * mm), at=0 * mm)
        self.b = Cable("CF10_4X05C", ends=(self.floor.s, self.sled.n))
        self.riding = Cable("CF10_4G15C", ends=(self.sled.w, self.sled.e), over=[self.b])
        self.still = Cable("CF10_4G15C", ends=(self.floor.w, self.floor.e), over=[self.b])


@pytest.fixture(scope="module")
def rig():
    part = Rig()
    return part, evaluate(part)


def test_a_cable_is_moved_by_what_moves_the_cables_it_lies_over(rig):
    from aicad.kits.wiring.kernel.crossings import holders
    from aicad.kits.mech.checks import _moving_belts

    part, _ = rig
    assert {p.name for p in holders(part.riding)} == {"sled", "floor"}
    assert {p.name for p in part.riding.holders} == {"sled"}
    moving = _moving_belts(part, (part.sled,))
    assert part.still in moving and part.riding in moving and part.b in moving


def test_a_sweep_never_moves_a_solve_rigidly_past_the_cable_it_lies_over(rig):
    """The sled's cable lies over b, which runs to the floor: each step's signature differs (each is solved afresh),
    where its own holders alone would make them one shifted solve."""
    from aicad.kernel.measure import _Bands, _step_moves

    part, built = rig
    sweep = mech.turns_ok(part, part.slide)
    bands = _Bands(built, sweep)
    sigs = {bands._signature(part.riding, _step_moves(built, sweep, motions))[0] for _, motions in sweep.steps}
    assert len(sigs) == len(sweep.steps) > 1


# --- errors from a mate's over= -----------------------------------------------------------------------------------

class MateOverMate(SheathOver):
    """z lies over sp, the mate it runs the span with."""

    def build(self):
        super().build()
        object.__setattr__(self.z, "_over", ((self.sp, None),))
        object.__setattr__(self.sp, "_over", ())


def test_a_mate_over_its_mate_names_the_mate_that_declares_it():
    errors = _errors(build(MateOverMate()))
    assert any("z lies over" in d.message and "sp, but they run together in" in d.message
               and "out of z's over=" in d.message for d in errors), [d.message for d in errors]
    assert not any("sp lies over" in d.message for d in errors)


class Sides(SheathOver):
    """sp and z both lie over w on the span they share, at opposite sides."""

    def build(self):
        super().build()
        object.__setattr__(self.sp, "_over", ((self.w, "+z"),))
        object.__setattr__(self.z, "_over", ((self.w, "-z"),))


def test_two_mates_naming_one_cable_at_different_sides_are_refused():
    errors = _errors(build(Sides()))
    assert any("on its side -z" in d.message and "names +z" in d.message for d in errors), \
        [d.message for d in errors]


# --- cost -----------------------------------------------------------------------------------------------------------

def test_a_cable_lain_over_is_solved_once_per_poses():
    result = build(CrossOver())
    node, root = result.built, result.built.part
    node.__dict__.pop("_crossing_solves", None)
    poses = [None]
    first, again = (solve_cables(node, root.a, poses) for _ in range(2))
    store = node.__dict__["_crossing_solves"]
    assert len(store) == 1 and [f.pieces for f in first[0].free] == [f.pieces for f in again[0].free]
    assert "found" in node.__dict__["_crossing_gathers"]


# --- a span's proposal --------------------------------------------------------------------------------------------

def test_a_proposal_reads_the_humped_span_and_offers_no_clip_on_its_hump():
    from aicad.kits.wiring.kernel.span_measured import Lifted, _at_length, _view

    result = build(CrossOver())
    root = result.built.part
    [fr] = solve_cable(result.built, root.a).free
    view = _view(fr, (root.a,))
    assert view.length == pytest.approx(fr.length) and fr.extra > 0
    lifted = [p for p in view.pieces if isinstance(p, Lifted)]
    assert lifted and len(lifted) < len(view.pieces)
    assert _at_length(view.pieces, fr.length / 2) is None  # the hump's top, over the middle
    assert _at_length(view.pieces, 20.0) is not None


# --- the declaration ----------------------------------------------------------------------------------------------

class Bare(Assembly):
    def build(self):
        self.plate = Plate()
        self.b = Cable("CF10_4X05C", ends=(self.plate.s, self.plate.n))
        self.a = Cable("CF10_4G15C", ends=(self.plate.w, self.plate.e), over=(self.b, "+z"))


def test_a_bare_cable_and_side_is_one_item():
    part = Bare()
    evaluate(part)
    assert part.a.over == ((part.b, "+z"),)
