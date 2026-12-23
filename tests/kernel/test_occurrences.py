"""A large assembly by its definitions (`aicad.kernel.occurrences`): the findings a whole-tree lint makes, for the work
of its different parts."""
from collections import Counter

from aicad import Assembly, Box, Holes, Part, mm
from aicad.cache import BuildCache
from aicad.core.units import Length
from aicad.kernel import occurrences
from aicad.kernel.evaluate import evaluate
from aicad.kernel.lint import lint
from aicad.kernel.occurrences import Store, compile_design
from aicad.profile import active_profile
from tests.helpers import counted

BODY_AND_PAIR = ("parts-overlap", "port-obstructed", "cnc-stock", "cnc-pocket-depth")


class Plate(Part):
    process = "cnc"
    thick: Length = 10 * mm

    def build(self):
        self.sheet = Box(100 * mm, 60 * mm, self.thick)
        self.hole = Holes(6 * mm).through(self.sheet.top)


class Peg(Part):
    tall: Length = 20 * mm

    def build(self):
        self.bar = Box(10 * mm, 10 * mm, self.tall)


class Ell(Part):
    def build(self):
        self.foot = Box(20 * mm, 10 * mm, 5 * mm)
        self.leg = Box(5 * mm, 10 * mm, 20 * mm).on(self.foot.top, offset=(-7.5 * mm, 0 * mm))


class Cell(Assembly):
    """A plate and three pegs, the third sunk 2 mm into it, and a cube standing in the crook of an L."""

    tall: Length = 20 * mm

    def build(self):
        self.plate = Plate()
        self.pegs = Peg(tall=self.tall).at_each([(x * mm, 20 * mm, z * mm) for x, z in ((-30, 10), (0, 10), (30, 8))])
        self.ell = Ell().at(-30 * mm, -20 * mm, 10 * mm)
        self.cube = Peg(tall=10 * mm).at(-27 * mm, -20 * mm, 15 * mm)


class Line(Assembly):
    """`cells` in a row, touching, and one more placed by itself that runs 5 mm into the last."""

    cells = 6
    tall = 20 * mm

    def build(self):
        self.cell = Cell(tall=self.tall).at_each([(100 * i * mm, 0 * mm) for i in range(self.cells)])
        self.last = Cell(tall=self.tall).at((100 * self.cells - 5) * mm, 0 * mm, 0 * mm)


class LongLine(Line):
    cells = 60


class Taller(Line):
    tall = 25 * mm


def compiled(part, cache, store=None):
    design = compile_design(part, active_profile(), cache, store)
    return design, design.findings()


def told(findings):
    out = Counter()
    for f in findings:
        out[f.diagnostic.code, str(f.diagnostic.measured)] += f.count
    return out


def test_it_finds_what_the_lint_of_the_whole_tree_finds(tmp_path):
    cache = BuildCache(tmp_path)
    _, found = compiled(Line(), cache)
    whole = Counter((d.code, str(d.measured)) for d in lint(evaluate(Line(), cache), active_profile())
                    if d.code in BODY_AND_PAIR)
    assert told(found) == whole, whole
    # each cell's sunk peg (seven of them), and the last cell run into the one before
    assert whole["parts-overlap", "200mm³"] == 7
    assert sum(n for (code, _), n in whole.items() if code == "parts-overlap") > 7


def test_more_copies_are_no_more_work(tmp_path, monkeypatch):
    steps = Counter()
    counted(monkeypatch, steps, occurrences, "evaluate", "body_findings")
    few, _ = compiled(Line(), BuildCache(tmp_path / "few"))
    first = dict(steps)
    many, _ = compiled(LongLine(), BuildCache(tmp_path / "many"))
    assert (few.top.count, many.top.count) == (42, 366)
    assert len(few.definitions) == len(many.definitions) == 6
    assert steps["body_findings"] == 2 * first["body_findings"] and many.booleans == few.booleans
    # a pattern of assemblies places each copy; nothing under one is evaluated
    assert steps["evaluate"] - first["evaluate"] == first["evaluate"]


def test_an_edit_reads_again_only_what_holds_the_edited_part(tmp_path):
    cache, file = BuildCache(tmp_path / "cache"), tmp_path / "found"
    before, _ = compiled(Line(), cache, Store(file))
    again, found = compiled(Line(), cache, Store(file))
    assert before.booleans > 0 and again.booleans == 0 and told(found) == told(before.findings())
    taller, found = compiled(Taller(), cache, Store(file))
    assert told(found) == told(compiled(Taller(), cache)[1])
    left = {type(d.part).__name__ for key, d in taller.definitions.items() if key in before.definitions}
    assert left == {"Plate", "Ell", "Peg"}  # the cube, a peg that did not change
    assert taller.booleans == before.booleans - 1  # the cube in the L was found clear, and is known so in the new cell


def test_a_pair_is_known_by_its_shapes_not_by_who_made_them(tmp_path):
    cache = BuildCache(tmp_path)
    made, _ = compiled(Peg(), cache)
    loaded, _ = compiled(Peg(), BuildCache(tmp_path))
    assert made.top.shape == loaded.top.shape != compiled(Peg(tall=21 * mm), cache)[0].top.shape


