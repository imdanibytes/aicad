"""The framing fab pack's `timber.md` (`aicad.kits.framing.kernel.fab_timber.write_timber`) on a small frame built
in a second: a wall panel (a sub-assembly: a plate on a stud) and a rafter notched onto its plate, trimmed flush to a
ridge board and its tail plumb-cut, skew-nailed to the plate. The cut list gives each member its stock and length,
the rafter its notch, trim and end cut; the lengths to buy lay the pieces out; the nail schedule lists each joint
and where each skew nail goes; `TimberLoad`s add and scale. The shed's own pack test (tests/examples/test_shed.py)
holds the same writer to a whole building."""
import re

import pytest

from aicad import Assembly, build, kN, mm
from aicad.cards import timber
from aicad.kits import framing

S = timber.metric(47, 100)


def at(*c):
    return tuple(v * mm for v in c)


class Wall(Assembly):
    """A plate on a stud, face-nailed: a member of a sub-assembly, read through its placement."""

    def build(self):
        self.stud = framing.member(at(0, 0, 0), at(0, 0, 1000), spec=S, up=(1, 0, 0))
        self.plate = framing.member(at(-500, 0, 1050), at(500, 0, 1050), spec=S, up=(0, 0, 1))
        self.topped = framing.nail(self.plate, self.stud, size="3.75x90")
        self.port("plate", self.plate)


class Frame(Assembly):
    def build(self):
        self.wall = Wall()
        self.ridge = framing.member(at(0, 1500, 1800), at(0, 1500, 2300), spec=S, up=(0, 1, 0))
        # the rafter from outside the plate to past the ridge, sloping 0.6 up toward it, its underside 30mm below the
        # plate's top where it crosses it (the birdsmouth's seat)
        self.rafter = framing.member(at(0, -300, 948), at(0, 1700, 2148), spec=S, up=(0, 0, 1))
        self.bm = framing.notch(self.rafter, onto=self.wall.plate)
        self.rr = framing.trim(self.rafter, to=self.ridge)
        self.tail = framing.end_cut(self.rafter, end="a", cut="plumb")
        self.seat = framing.nail(self.rafter, self.wall.plate, nails=2, size="3.75x90", skew=True)


@pytest.fixture(scope="module")
def text():
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.framing.kernel.fab_timber import write_timber
    from aicad.profile import Profile

    result = build(Frame())
    assert result.built is not None, [d.message for d in result.diagnostics if d.level == "error"]
    profile = Profile()
    text, gaps = write_timber(result.built, bom_build(result, profile), profile)
    assert not gaps, gaps
    return text


def _section(text, title):
    return text.split(f"## {title}")[1].split("\n## ")[0]


def test_the_cut_list_gives_each_member_its_stock_and_the_rafter_its_cuts(text):
    cut = _section(text, "Cut list")
    rows = [line for line in cut.splitlines() if line.startswith("| P")]
    assert len(rows) == 4, rows  # the stud, the plate, the ridge, the rafter
    assert all("47 x 100mm" in row for row in rows), rows
    [rafter] = [row for row in rows if "rafter" in row]
    # its tail plumb-cut, its top trimmed flush to the ridge (both at the roof's 31deg), notched over the plate
    assert "| angled 31.0deg, cut plumb | angled 31.0deg, trimmed to ridge | `wall.plate` |" in rafter, rafter


def test_the_lengths_to_buy_lay_out_every_piece(text):
    buy = _section(text, "Lengths to buy")
    assert re.search(r"Bought [\d.]+m, cut [\d.]+m: \d+% offcut and kerf", text)
    rows = [line for line in buy.splitlines() if re.match(r"\| timber \d+ x \d+mm \S+ \| [\d.]+ \|", line)]
    # one 4.8m length holds all four pieces with the kerfs and end trims
    assert rows[0] == "| timber 47 x 100mm C16 | 4.8 | 1 | 2071 + 1000 + 1000 + 500 | 210 |", rows
    assert rows[1] == "| timber 47 x 100mm C16 | 1 | 4.8 |", rows  # the total by section


def test_the_nail_schedule_lists_each_joint_and_places_the_skew_nails(text):
    schedule = _section(text, "Nail schedule")
    joints = [line for line in schedule.split("### Skew nails")[0].splitlines()
              if line.startswith("| ") and "---" not in line]
    assert len(joints) - 1 == 2, joints  # its header, the wall's face nailing and the rafter's seat
    skew = [line for line in schedule.split("### Skew nails")[1].splitlines() if line.startswith("| seat |")]
    assert len(skew) == 2, skew  # the seat's two
    for row in skew:
        cells = [c.strip() for c in row.split("|")]
        assert float(cells[6]) > 0 and float(cells[7]) > 0, row
        assert float(cells[6]) + float(cells[7]) <= 90 + 0.5, row  # inside the nail's own 90mm


def test_timber_loads_add_and_scale():
    a = framing.load(dead=1 * kN, imposed=2 * kN)
    b = framing.load(dead=0.5 * kN)
    both = a + b
    assert both.terms == a.terms + b.terms
    assert str(2 * both) == "2 x 1kN dead + 2kN imposed + 2 x 0.5kN dead + 0kN imposed"
    assert a.__add__(3) is NotImplemented and a.__mul__(True) is NotImplemented
