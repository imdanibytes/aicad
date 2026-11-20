"""The solid-wood cut list (wood and timber round two, C): a glue-up's boards sawn differently (`sawn` a tuple,
`board_widths`), its movement the sum of its boards' and `wood-mixed`; `[wood] stock`; the blanks laid out on the
boards sold (`aicad.kits.wood.wood_layout`: first fit decreasing guillotine packing with a kerf, a glue-up's boards in sequence
from one board, a thinner blank from a thicker board's offcut); and the fab pack's "Boards to buy" and
`wood/boards.svg`. Oracles are closed forms written here."""
import pytest

from aicad import Assembly, Box, Length, Part, build, mm
from aicad.kits.wood import wood_rules as rules
from aicad.errors import AicadError
from aicad.profile import Profile, load_profile
from aicad.settings import ProfileError
from aicad.kits.wood.wood_layout import Blank, lay_out, overlaps

OAK = Profile(process="wood", material="white_oak")
SIZES = [(length, width) for width in rules.STOCK_WIDTHS for length in rules.STOCK_LENGTHS]


# --- mixed sawing ----------------------------------------------------------------------------------------------------

def test_a_mixed_glue_up_moves_by_the_sum_of_its_boards():
    oak = rules.species("white_oak")
    s = rules.season(OAK)
    mixed = rules.Sawings(("quarter", "flat", "quarter"), (0.25, 0.5, 0.25))
    c = rules.coefficient(oak, mixed, "width")
    # 600mm: 150 quarter, 300 flat, 150 quarter, each by its own coefficient
    each = sum(w * sum(s.strains(rules.coefficient(oak, k, "width"))) for k, w in zip(mixed, (150, 300, 150)))
    assert 600 * sum(s.strains(c)) == pytest.approx(each, rel=1e-12)
    assert rules.coefficient(oak, mixed, "thickness") == max(oak.radial, oak.tangential)
    # a plain tuple is equal boards
    assert rules.coefficient(oak, ("flat", "quarter"), "width") == pytest.approx((oak.radial + oak.tangential) / 2)
    assert rules.sawn_text(mixed) == "mixed (quarter, flat, quarter)" and rules.sawn_text("rift") == "rift"


class MixedTop(Part):
    grain, boards = "x", 3
    sawn = ("quarter", "flat", "quarter")
    width: Length = 450 * mm

    def build(self):
        self.board = Box(1000 * mm, self.width, 25 * mm)


def _diags(part, profile=OAK):
    return {d.code: d for d in build(part, profile).diagnostics if d.code.startswith("wood-")}


def test_wood_mixed_names_the_boards_and_the_steps():
    from aicad.kits.wood.kernel.wood_lints import describe, glue_steps

    found = _diags(MixedTop())
    assert {"wood-stock", "wood-mixed"} <= set(found)
    mixed = found["wood-mixed"]
    assert mixed.level == "info" and "1 quartersawn 150mm" in mixed.message and "2 flatsawn" in mixed.message
    assert "boards 1-2" in mixed.message and "boards 2-3" in mixed.message
    assert "mixed (quarter, flat, quarter)" in found["wood-stock"].message
    oak, s = rules.species("white_oak"), rules.season(OAK)
    r = build(MixedTop(), OAK)
    d = describe(r.built.part, r.built.local_body.shape, OAK)
    # the width: the sum of the boards'; the step: 25mm through the two thicknesses' strains apart
    widths = [sum(s.strains(rules.coefficient(oak, k, "width"))) * 150 for k in MixedTop.sawn]
    assert sum(d["moves"]) == pytest.approx(sum(widths), rel=1e-9)
    q, f = s.strains(oak.tangential), s.strains(oak.radial)
    step = 25 * max(abs(q[0] - f[0]), abs(q[1] - f[1]))
    assert glue_steps(d, OAK) == [(0, pytest.approx(step)), (1, pytest.approx(step))]


def test_one_sawing_throughout_is_that_sawing():
    class Same(MixedTop):
        sawn = ("quarter",) * 3

    found = _diags(Same())
    assert "wood-mixed" not in found and "quartersawn" in found["wood-stock"].message


def test_board_widths_set_each_boards_share():
    from aicad.kits.wood.kernel.wood_lints import describe

    class Wide(MixedTop):
        board_widths = (100 * mm, 250 * mm, 100)  # lengths or mm

    r = build(Wide(), OAK)
    d = describe(r.built.part, r.built.local_body.shape, OAK)
    assert d["board_widths"] == (100, 250, 100) and d["sawn"].shares == pytest.approx((100 / 450, 250 / 450, 100 / 450))
    # its widest board (250mm) is wider than one board aicad takes
    assert "wood-blank" in _diags(Wide()) and "widest of 3 boards 250mm" in _diags(Wide())["wood-blank"].message


def test_wood_cup_names_the_board_that_cups_in_a_mixed_glue_up():
    # only the 250mm flatsawn middle board cups (w^2 / t: about 1.7mm); the fix names it, not "boards = 4"
    class Wide(MixedTop):
        board_widths = (100 * mm, 250 * mm, 100 * mm)

    found = _diags(Wide())
    cup = found["wood-cup"].message
    assert "its board 2 (250mm wide, of 3)" in cup and "saw board 2 narrower than" in cup and "boards = " not in cup
    assert "its worst flatsawn board" in found["wood-stock"].message
    oak = rules.species("white_oak")
    assert float(found["wood-cup"].measured.removesuffix("mm")) == pytest.approx(
        rules.cup(oak, "flat", 250, 25, rules.season(OAK).swing), rel=0.05)


@pytest.mark.parametrize("attrs, match", [
    ({"sawn": ("quarter", "flat")}, "as many as its boards"),
    ({"sawn": ("quarter", "sideways", "flat")}, "each board's sawing"),
    ({"sawn": 3}, "sawn is how the board"),
    ({"board_widths": (150 * mm, 150 * mm)}, "board_widths"),
    ({"board_widths": (150 * mm, -1 * mm, 150 * mm)}, "board_widths"),
])
def test_bad_sawings_and_widths_are_refused(attrs, match):
    Bad = type("Bad", (MixedTop,), attrs)
    with pytest.raises(AicadError, match=match) as e:
        rules.check_part(Bad())
    assert e.value.code == "bad-profile"


def test_board_widths_must_sum_to_the_width():
    class Off(MixedTop):
        board_widths = (100 * mm, 100 * mm, 100 * mm)

    with pytest.raises(AicadError, match="sum to 300mm") as e:
        rules.board_widths(Off(), 450.0)
    assert e.value.code == "bad-profile"


# --- [wood] stock ----------------------------------------------------------------------------------------------------

def test_the_stock_section_is_read_and_checked(tmp_path):
    toml = tmp_path / "project.toml"
    toml.write_text('[project]\nprocess = "wood"\nmaterial = "white_oak"\n[wood]\nstock = [\n'
                    '  { quarter = "5/4", width = "200mm", length = "3m" },\n'
                    '  { quarter = "12/4", width = "8in", length = "1.8m", species = "white_oak" },\n]\n')
    p = load_profile(toml)
    assert [(q, w.value, round(length.value), s) for q, w, length, s in p.settings("wood").stock] == \
        [("5/4", 200, 3000, None), ("12/4", 203.2, 1800, "white_oak")]
    for bad in ('stock = [{ quarter = "3/4", width = "200mm", length = "3m" }]',
                'stock = [{ quarter = "5/4", width = "0mm", length = "3m" }]',
                'stock = [{ quarter = "5/4", width = "200mm" }]',
                'stock = [{ quarter = "5/4", width = "200mm", length = "3m", grade = "FAS" }]',
                'stock = [{ quarter = "5/4", width = "200mm", length = "30m" }]',
                'stock = []', 'stock = "lots"'):
        toml.write_text(f"[wood]\n{bad}\n")
        with pytest.raises(ProfileError, match="stock"):
            load_profile(toml)


def test_the_stock_sold_for_a_quarter_and_species():
    from aicad.kits.wood.kernel.fab_wood import stock_sizes

    oak = rules.species("white_oak")
    sizes, named = stock_sizes(OAK, "white_oak", oak, "5/4")
    assert named and len(sizes) == 9 and (3600, 250) in sizes  # the defaults
    p = Profile(process="wood", material="white_oak", sections={"wood": {"stock": (
        ("5/4", 200 * mm, 3000 * mm, None), ("5/4", 250 * mm, 2400 * mm, "oak"), ("5/4", 150 * mm, 2400 * mm, "walnut"),
        ("8/4", 200 * mm, 3000 * mm, None))}})
    sizes, named = stock_sizes(p, "white_oak", oak, "5/4")  # "oak" is white oak; walnut is not
    assert named and sorted(sizes) == [(2400, 250), (3000, 200)]
    sizes, named = stock_sizes(p, "white_oak", oak, "4/4")
    assert not named and len(sizes) == 9


# --- the layout ------------------------------------------------------------------------------------------------------

def _check(layout, blanks, kerf):
    placed = [c.blank for b in layout.boards for c in b.cuts]
    assert sorted(map(id, placed + list(layout.unplaced))) == sorted(map(id, blanks))
    for b in layout.boards:
        assert (b.length, b.width) in [(max(s), min(s)) for s in SIZES]
        for c in b.cuts:
            assert -1e-9 <= c.x and c.x + c.blank.length <= b.length + 1e-9
            assert -1e-9 <= c.y and c.y + c.blank.width <= b.width + 1e-9
        for i, c in enumerate(b.cuts):
            assert not any(overlaps(c, o, kerf) for o in b.cuts[i + 1:])


def test_a_panel_in_sequence_from_one_board():
    top = [Blank("T", f"T {i + 1}/4", 1100, 96, "top", i) for i in range(4)]
    layout = lay_out(top, SIZES, 3)
    _check(layout, top, 3)
    # four 1100 x 96 blanks: two along a 2.4m board, two rows across 200mm (195 with the kerf), one board
    assert len(layout.boards) == 1 and layout.matched("top")
    assert (layout.boards[0].length, layout.boards[0].width) == (2400, 200)
    assert layout.panels() == {"top": [0, 0, 0, 0]}


def test_a_panel_too_big_for_one_board_comes_from_several():
    top = [Blank("T", f"T {i + 1}/5", 1675, 186, "top", i) for i in range(5)]
    layout = lay_out(top, SIZES, 3)
    _check(layout, top, 3)
    assert not layout.matched("top") and len(layout.boards) == 3
    where = layout.panels()["top"]
    assert where[0] == where[1] and where[2] == where[3] and len(set(where)) == 3  # in pairs, end to end


def test_each_board_the_smallest_that_holds_it():
    legs = [Blank("L", "L", 750, 74) for _ in range(4)]
    layout = lay_out(legs, SIZES, 3)
    _check(layout, legs, 3)
    # four in a row need 3009mm, over 3m: two rows on a 2.4m x 200mm board is smaller than 3.6m x 150mm
    assert [(b.length, b.width) for b in layout.boards] == [(2400, 200)]
    assert layout.boards[0].yield_ == pytest.approx(4 * 750 * 74 / (2400 * 200))


def test_a_blank_no_board_holds_is_unplaced():
    wide, long = Blank("W", "W", 1000, 400), Blank("X", "X", 4000, 100)
    layout = lay_out([wide, long, Blank("S", "S", 500, 100)], SIZES, 3)
    assert set(layout.unplaced) == {wide, long} and len(layout.boards) == 1


def test_offcuts_take_thinner_blanks_first():
    first = lay_out([Blank("T", "T", 1675, 186)], SIZES, 3)
    [board] = first.boards
    buttons = [Blank("B", "B", 67, 36) for _ in range(6)]
    again = lay_out(buttons, SIZES, 3, offcuts=[board])
    assert not again.boards and not again.unplaced and len(board.cuts) == 7
    for i, c in enumerate(board.cuts):
        assert not any(overlaps(c, o, 3) for o in board.cuts[i + 1:])


# --- the fab pack ----------------------------------------------------------------------------------------------------

class Leg(Part):
    grain = "z"

    def build(self):
        self.stock = Box(68 * mm, 68 * mm, 400 * mm)


class Bench(Assembly):
    def build(self):
        self.top = MixedTop()
        self.leg_0 = Leg().at(-400 * mm, 0 * mm, -200 * mm)
        self.leg_1 = Leg().at(400 * mm, 0 * mm, -200 * mm)


def test_the_boards_to_buy(tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.wood.kernel.fab_wood import pack

    r = build(Bench(), OAK)
    text, listed, gaps = pack(r.built, bom_build(r, OAK), tmp_path, OAK)
    assert listed and not gaps
    assert "## Boards to buy" in text and "with 30%" not in text and "10% of the boards' board feet" in text
    # the top's three 156mm blanks, 1025mm long, end to end on one 3.6m board: matched
    assert "| 3 | 1-3 from board" in text and "| yes |" in text
    assert "mixed (quarter, flat, quarter)" in (tmp_path / "wood" / "cutlist.csv").read_text()
    svg = (tmp_path / "wood" / "boards.svg").read_text()
    assert svg.startswith("<svg") and svg.count("<rect") >= 2 + 2 + 3  # the page, 2 boards, their 5 blanks
    assert ">P01 1/3<" in svg and ">P01 3/3<" in svg
