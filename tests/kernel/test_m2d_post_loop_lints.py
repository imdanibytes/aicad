"""M2d, after the proof loop: the lint `load-unstated` (a part carried on a
hardware hole pattern with no load stated where it touches its carrier:
round 3's enclosure-2), and `load-unsupported` no longer exempting a payload
face that a part is meant to rest on but does not touch (round 3's scorer:
a bracket arm lowered 10mm clear of its shelf).

Oracles are the closed-form positions written in each docstring here."""
from pathlib import Path

import pytest

from aicad import (M3, M3_HEATSET, Assembly, Box, Cylinder, Holes, Part, Shell, build, build_file, deg, insert_hole,
                   joint, mm)
from aicad.lints import lints


def of(result, code):
    return [d for d in result.diagnostics if d.code == code]


def corners(dx, dy):
    return [(u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


# --- load-unstated ------------------------------------------------------------------------------------


class Board(Part):
    """A 50 x 25 x 1.6mm board, M3 holes on 44 x 19mm; `mount` on its underside. `underside` and `top` give a load
    on those faces when set."""

    process = "none"
    underside = None
    top = None

    def build(self):
        self.board = Box(50 * mm, 25 * mm, 1.6 * mm)
        self.holes = Holes(3.2 * mm, at=corners(44 * mm, 19 * mm)).through(self.board.top)
        self.port("mount", self.holes, face=self.board.bottom, hardware=M3)
        if self.underside:
            self.port("underside", self.board.bottom, load=self.underside)
        if self.top:
            self.port("top_face", self.board.top, load=self.top)


class Case(Part):
    """A 70 x 40 x 20mm tub (2mm walls), four 8mm standoffs 5mm tall on the board's pattern, inserts in them;
    `seat` the standoff tops, loaded when set."""

    process = "none"
    seat = None
    allowed = False

    def build(self):
        self.body = Box(70 * mm, 40 * mm, 20 * mm)
        self.cavity = Shell(self.body.top, 2 * mm)
        self.standoffs = Cylinder(4 * mm, 5 * mm).on(self.cavity.inner(self.body.bottom)).at_each(
            corners(44 * mm, 19 * mm))
        d, length = insert_hole(M3_HEATSET)
        self.inserts = Holes(d, length + 1 * mm).through(self.standoffs.top)
        self.port("board", self.inserts, hardware=M3_HEATSET)
        if self.seat:
            self.port("board_seat", self.standoffs.top, load=self.seat)
        if self.allowed:
            self.allow("load-unstated", on=self.ports["board"], reason="a test: the board's weight is nothing")


class Enclosure(Assembly):
    board = {}
    case = {}

    def build(self):
        self.case = type("Case", (Case,), self.case)()
        self.pcb = type("Board", (Board,), self.board)()
        joint(self.case.board, self.pcb.mount, turn=0 * deg)


def _enclosure(board=None, case=None):
    return type("Enclosure", (Enclosure,), {"board": board or {}, "case": case or {}})()


def test_a_board_on_its_hole_pattern_with_no_load_fires():
    # round 3's enclosure-2: the board jointed by its pattern, no load on either side where they touch
    [d] = of(build(_enclosure()), "load-unstated")
    assert d.level == lints()["load-unstated"].level == "warning"
    assert lints()["load-unstated"].processes is None
    assert d.path == "enclosure.case.board"
    assert d.message.startswith("case.board carries pcb through a hole pattern, but no load is stated where they "
                                "touch; give the face of pcb that rests on case a load into it (a board's underside "
                                "load=\"up\"), or the face of case it rests on (standoff tops load=\"down\")")


def test_the_boards_underside_up_or_the_standoff_tops_down_state_it():
    assert of(build(_enclosure(board={"underside": "up"})), "load-unstated") == []
    assert of(build(_enclosure(case={"seat": "down"})), "load-unstated") == []


def test_a_load_on_a_face_away_from_the_carrier_does_not_count():
    # the board's top, loaded down (something presses on it): not where it touches the case
    [d] = of(build(_enclosure(board={"top": "down"})), "load-unstated")
    assert d.path == "enclosure.case.board"


def test_it_can_be_allowed_on_either_port():
    [d] = of(build(_enclosure(case={"allowed": True})), "load-unstated")
    assert d.suppressed_reason == "a test: the board's weight is nothing"


# --- load-unsupported: a payload face that a part is meant to rest on -------------------------------------


class Ledger(Part):
    """A 100 x 40 x 20mm ledger standing on z = 0; its top `shelf`, loaded "down" (a shelf presses on it)."""

    process = "none"

    def build(self):
        self.body = Box(100 * mm, 40 * mm, 20 * mm)
        self.port("shelf", self.body.top, load="down")


class Plank(Part):
    """A 300 x 100 x 18mm plank; its underside loaded "up" (it rests on the ledgers)."""

    process = "none"

    def build(self):
        self.board = Box(300 * mm, 100 * mm, 18 * mm)
        self.port("underside", self.board.bottom, load="up")


class Ledgers(Assembly):
    """Two ledgers at x = -100 and 100 under a plank at z = 20 (its underside on the ledgers' tops); the left one
    `drop` mm lower."""

    drop = 10.0

    def build(self):
        self.left = Ledger().at(-100 * mm, 0 * mm, -self.drop * mm)
        self.right = Ledger().at(100 * mm, 0 * mm, 0 * mm)
        self.plank = Plank().at(0 * mm, 0 * mm, 20 * mm)


def test_a_support_lowered_clear_of_the_plank_it_carries_fires_with_the_gap():
    [d] = of(build(type("Ledgers", (Ledgers,), {})()), "load-unsupported")
    assert d.path == "ledgers.left.shelf"
    assert d.message.startswith("nothing bears on ledgers.left.shelf: ledgers.plank.underside, loaded against it, "
                                "is meant to rest on it but stands 10mm clear of its face")
    assert d.measured.value == pytest.approx(10.0, abs=1e-6)


def test_level_supports_do_not_fire():
    assert of(build(type("Ledgers", (Ledgers,), {"drop": 0.0})()), "load-unsupported") == []


class Shelves(Assembly):
    """The plank on two level ledgers (z 20..38), and a low plank's top 110mm under it (z -90..-72), loaded "down"
    (jars, not modelled, stand on it): a shelf a storey down is not meant to touch the one above."""

    def build(self):
        self.left = Ledger().at(-100 * mm, 0 * mm, 0 * mm)
        self.right = Ledger().at(100 * mm, 0 * mm, 0 * mm)
        self.plank = Plank().at(0 * mm, 0 * mm, 20 * mm)
        self.low = Deck().at(0 * mm, 0 * mm, -90 * mm)


class Deck(Part):
    process = "none"

    def build(self):
        self.board = Box(300 * mm, 100 * mm, 18 * mm)
        self.port("top", self.board.top, load="down")


def test_a_payload_face_a_storey_under_a_loaded_face_does_not_fire():
    assert of(build(Shelves()), "load-unsupported") == []


class Block(Part):
    process = "none"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 40 * mm)
        self.port("foot", self.body.bottom)


class Stand(Assembly):
    """A block jointed onto a ledger's loaded top 5mm up (an n offset): jointed to it, but not resting on it."""

    lift = 5.0

    def build(self):
        self.ledger = Ledger()
        self.block = Block()
        joint(self.ledger.shelf, self.block.foot, offset=(0 * mm, 0 * mm, self.lift * mm))


def test_a_part_jointed_onto_a_payload_face_but_clear_of_it_fires():
    [d] = of(build(type("Stand", (Stand,), {})()), "load-unsupported")
    assert d.path == "stand.ledger.shelf"
    assert d.message.startswith("nothing bears on stand.ledger.shelf: stand.block is jointed to it but stands 5mm "
                                "clear of its face")
    assert d.measured.value == pytest.approx(5.0, abs=1e-6)
    assert of(build(type("Stand", (Stand,), {"lift": 0.0})()), "load-unsupported") == []


# --- the practice attempts, the examples and the skills' examples ------------------------------------------

REPO = Path(__file__).parents[2]
PRACTICE = REPO / "docs" / "superpowers" / "practice" / "m2d"


def _built(root: Path, overrides=None):
    [part] = [p for p in sorted((root / "parts").glob("*.py")) if "__main_part__" in p.read_text()]
    result = build_file(f"parts/{part.name}", root=root, overrides=overrides)
    assert result.built is not None, str(result)
    return result


@pytest.mark.parametrize("project, fires", [
    ("round-3/enclosure-2", ["enclosure.case.board"]),  # the miss: no load where the board sits on its standoffs
    ("round-3/enclosure-1", []),  # the board's underside "up" and the standoff tops "down"
    ("round-2/enclosure-1", []),  # the standoff tops "down"
    ("round-2/enclosure-2", []),  # both
    # round 1 was scored before round 2's ruling on loads (a hole-pattern port then refused load=): no load anywhere
    ("round-1/enclosure-1", ["enclosure.case.board"]),
    ("round-1/enclosure-2", ["enclosure.case.board"]),
])
def test_load_unstated_on_the_enclosure_attempts(project, fires):
    assert [d.path for d in of(_built(PRACTICE / project), "load-unstated")] == fires


@pytest.mark.parametrize("project", [
    *[f"round-{r}/{slug}" for r in (1, 2, 3)
      for slug in ("shelf_bracket-1", "shelf_bracket-2", "sliding_box-1", "sliding_box-2", "spice_rack-1",
                   "spice_rack-2", "storage_box-1", "storage_box-2")],
])
def test_load_unstated_on_no_other_attempt(project):
    assert of(_built(PRACTICE / project), "load-unstated") == []


@pytest.mark.parametrize("project", [
    "examples/enclosure", "examples/bookshelf",
    *[f"src/aicad/skills/{s}/example" for s in ("designing-an-object", "fitting-parts", "housing-electronics",
                                                "making-joints", "mounting-and-bracing")],
])
def test_load_unstated_on_no_example(project):
    assert of(_built(REPO / project), "load-unstated") == []


def test_the_round_3_bracket_lowered_clear_of_its_shelf():
    root = PRACTICE / "round-3" / "shelf_bracket-1"
    assert of(_built(root), "load-unsupported") == []
    lowered = _built(root, {"shelf_on_brackets.left.height": "100mm"})
    assert [d.path for d in of(lowered, "load-unsupported")] == ["shelf_on_brackets.left.shelf"]


@pytest.mark.parametrize("slug", ["enclosure-1", "enclosure-2", "shelf_bracket-1", "shelf_bracket-2",
                                  "sliding_box-1", "sliding_box-2", "spice_rack-1", "spice_rack-2", "storage_box-1",
                                  "storage_box-2"])
def test_load_unsupported_on_no_round_3_attempt(slug):
    assert of(_built(PRACTICE / "round-3" / slug), "load-unsupported") == []
