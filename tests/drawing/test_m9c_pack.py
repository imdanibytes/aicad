"""M9c Tasks 11 and 14 (spec §11-§14): toleranced dimensions and the `drawing-tolerance` warning (a bore modelled at
8.05 and drawn `fit="H7", nominal=8*mm` warns, one at 8 does not, and one at 6.35 with no nominal reads `⌀6.35 H7`
and does not, fix batch 7), the profile's `[drawing]` section (third angle puts top above
front, on the assembly's symbol too; `sheet` and `formats` defaults), `aicad drawing --format dxf` and `--assembly`
on the f1_kit, the assembly's pages (`assembly-2.svg`) and the index `drawings.md`."""
import shutil
from pathlib import Path

import ezdxf
import pytest

from aicad import Assembly, Box, Dim, Holes, Part, build, hole, mm, xyz
from aicad.cli import main
from aicad.core import iso286 as tolerance
from aicad.drawing.lint import out_of_tolerance
from aicad.errors import AicadError
from aicad.drawing.kernel import drawing as kdrawing
from aicad.drawing.kernel.drawing_export import FORMATS, index_md, write_assembly, write_drawings
from aicad.profile import DRAWING_FORMATS, DRAWING_SHEETS, Profile

KIT = Path(__file__).parents[1] / "fixtures" / "f1_kit"


class Bored(Part):
    """A 60 x 40 x 10 plate with a bore modelled at `d` and drawn H7 on 8mm, and two holes 30 apart drawn
    `+0.1/+0.05`."""

    process = "cnc"
    material = "aluminium_6061"
    d = 8.05

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 10 * mm)
        self.bore = Holes(self.d * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)
        self.pair = Holes(4 * mm, at=[xyz(x=-20 * mm, y=10 * mm), xyz(x=10 * mm, y=10 * mm)]).through(self.body.top)

    def drawing(self):
        yield Dim.diameter(self.bore, fit="H7", nominal=8 * mm)
        yield Dim.distance("pair[0]", "pair[1]", tol=(0.1 * mm, 0.05 * mm))
        yield Dim.distance(self.body.top, self.body.bottom, tol=0.1 * mm)


class Exact(Bored):
    d = 8.0


class Inch(Bored):
    """A bore modelled at 6.35 (a quarter inch) drawn H7 with no nominal: on its modelled size."""

    d = 6.35

    def drawing(self):
        yield Dim.diameter(self.bore, fit="H7")


def _rows(part, tmp_path, **kw):
    r = build(part, checks=False)
    return write_drawings(r, r.profile, tmp_path, formats=["svg"], **kw)


def test_tolerance_bounds_and_nominal():
    assert tolerance.drawn_nominal(8.05) == 8.05 and tolerance.drawn_nominal(8.0049) == 8.005  # to 0.001mm
    assert tolerance.drawn_nominal(6.35) == 6.35 and tolerance.drawn_nominal(8.05, 8 * mm) == 8.0
    assert tolerance.bounds(8.05, fit="H7", nominal=8.0) == (8.0, 8.0, 8.015)
    assert tolerance.bounds(8.05, fit="H7") == (8.05, 8.05, 8.065)  # no rounding to 0.1mm
    assert tolerance.bounds(6.35, fit="H7") == (6.35, 6.35, 6.365)
    assert tolerance.bounds(7.991, fit="g6", nominal=8 * mm) == (8.0, 7.986, 7.995)
    assert tolerance.bounds(40, tol=0.05) == (40.0, 39.95, 40.05)
    assert tolerance.bounds(40, tol=(0.1, 0)) == (40.0, 40.0, 40.1)
    assert tolerance.bounds(20, fit="t6") is None  # outside the tables: a gap, no limits to check
    assert tolerance.bounds(40) is None
    assert not tolerance.outside(40.0, 40.0, 40.1) and tolerance.outside(39.99, 40.0, 40.1)


def test_out_of_tolerance_is_a_warning_at_the_dims_line():
    recs = [{"expr": "p.bore.diameter", "value": 8.05, "limits": (8.0, 8.015), "text": "⌀8 H7 (+0.015/0)",
             "source": "parts/p.py:12"},
            {"expr": "p.ok.diameter", "value": 8.01, "limits": (8.0, 8.015), "text": "⌀8 H7 (+0.015/0)"},
            {"expr": "p.plain", "value": 3.0, "limits": None, "text": "3"}]
    (d,) = out_of_tolerance("p", recs)
    assert (d.level, d.code, d.source) == ("warning", "drawing-tolerance", "parts/p.py:12")
    assert d.message.startswith("p.bore.diameter measures 8.05, outside 8 to 8.015 (⌀8 H7 (+0.015/0))")


def test_a_bore_modelled_at_8_05_drawn_h7_warns(tmp_path):
    (row,) = _rows(Bored(), tmp_path)
    warned = [f for f in row["diagnostics"] if f["code"] == "drawing-tolerance"]
    assert [f["level"] for f in warned] == ["warning", "warning"]
    assert warned[0]["message"].startswith("bored.bore.diameter measures 8.05, outside 8 to 8.015 (⌀8 H7 (+0.015/0))")
    assert warned[0]["source"].endswith("test_m9c_pack.py:" + str(Bored.drawing.__code__.co_firstlineno + 1))
    assert "distance(bored.pair[0], bored.pair[1]) measures 30, outside 30.05 to 30.1" in warned[1]["message"]
    svg = Path(row["files"][0]).read_text()
    assert ">8 H7 (<" in svg and ">+0.015<" in svg and ">+0.1<" in svg and ">+0.05<" in svg  # stacked limits  # ⌀ is drawn as a path and "10 ±0.1" in svg


def test_a_bore_modelled_at_8_drawn_h7_does_not(tmp_path):
    (row,) = _rows(Exact(), tmp_path)
    assert [f["message"][:30] for f in row["diagnostics"] if f["code"] == "drawing-tolerance"] == \
        ["distance(exact.pair[0], exact."]  # the bore is inside H7; the pair's limits still exclude 30


def test_a_bore_modelled_at_6_35_drawn_h7_reads_its_size_and_does_not_warn(tmp_path):
    (row,) = _rows(Inch(), tmp_path)
    assert not [f for f in row["diagnostics"] if f["code"] == "drawing-tolerance"]
    svg = Path(row["files"][0]).read_text()
    assert ">6.35 H7 (<" in svg and ">+0.015<" in svg


def test_a_diameters_nominal_must_be_a_positive_length():
    from aicad import deg
    for bad in (0, -8 * mm, float("nan"), 90 * deg, "8", True):
        with pytest.raises(AicadError) as exc:
            Dim.diameter("bore", fit="H7", nominal=bad)
        assert exc.value.code == "bad-drawing-args" and "nominal=" in exc.value.message
    assert Dim.diameter("bore", nominal=8 * mm).nominal == 8.0 and Dim.diameter("bore", nominal=8).nominal == 8.0


def test_the_profile_drawing_section(tmp_path):
    assert DRAWING_FORMATS == FORMATS
    from aicad.drawing.sheet import LARGE, ORDER
    assert DRAWING_SHEETS == (*ORDER, *LARGE)
    for bad in ({"drawing_projection": "second"}, {"drawing_sheet": "A5"}, {"drawing_formats": ("svg", "jpg")},
                {"drawing_formats": ()}, {"drawing_formats": ("svg", "svg")}):
        with pytest.raises(AicadError) as exc:
            Profile(**bad)
        assert exc.value.code == "bad-profile"


def test_third_angle_puts_top_above_front(tmp_path, monkeypatch):
    got = []
    real = kdrawing.part_drawing

    def spy(*a, **kw):
        out = real(*a, **kw)
        got.append((kw["projection"], out[0]))
        return out

    monkeypatch.setattr(kdrawing, "part_drawing", spy)
    r = build(Exact(), checks=False)
    for projection in ("first", "third"):
        write_drawings(r, Profile(process="cnc", drawing_projection=projection), tmp_path / projection,
                       formats=["svg"])
    (p1, first), (p3, third) = got
    assert (p1, p3) == ("first", "third")

    def above(sh) -> bool:
        return sh.view("top").box[1] > sh.view("front").box[3]

    assert not above(first) and above(third)


def test_the_profile_sheet_and_formats_are_the_defaults(tmp_path):
    r = build(Exact(), checks=False)
    profile = Profile(process="cnc", drawing_sheet="A2", drawing_formats=("pdf", "dxf"))
    (row,) = write_drawings(r, profile, tmp_path)
    assert row["sheet"] == "A2" and [Path(f).suffix for f in row["files"]] == [".pdf", ".dxf"]
    (row,) = write_drawings(r, profile, tmp_path, formats=["svg"], sheet="A3")  # given ones win
    assert row["sheet"] == "A3" and [Path(f).name for f in row["files"]] == ["P01-exact.svg"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["P01-exact.svg"]  # the stale pdf and dxf removed


@pytest.fixture(scope="module")
def kit(tmp_path_factory):
    return Path(shutil.copytree(KIT, tmp_path_factory.mktemp("k") / "kit"))


def test_cli_format_dxf(kit, capsys):
    assert main(["drawing", str(kit / "parts" / "kit.py"), "--part", "plate", "--format", "dxf"]) == 0
    out = capsys.readouterr().out
    path = kit / "out" / "drawings" / "P01-plate.dxf"
    assert str(path) in out and path.is_file()
    doc = ezdxf.readfile(path)
    assert not doc.audit().has_errors and len(doc.modelspace()) > 10
    assert {e.dxf.layer for e in doc.modelspace()} >= {"VISIBLE", "CENTER", "DIMS", "TEXT"}


def test_cli_assembly(kit, capsys):
    assert main(["drawing", str(kit / "parts" / "kit.py"), "--assembly"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("ASM kit assembly  A")
    for name in ("assembly.svg", "assembly.pdf", "assembly.png"):
        assert (kit / "out" / "drawings" / name).is_file(), name
    assert main(["drawing", str(kit / "parts" / "kit.py"), "--assembly", "cap"]) == 0
    assert "ASM cap assembly" in capsys.readouterr().out
    assert (kit / "out" / "drawings" / "assembly_cap.svg").is_file()
    assert main(["drawing", str(kit / "parts" / "kit.py"), "--assembly", "--part", "plate"]) != 0
    assert "an assembly drawing takes no part" in capsys.readouterr().out


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"
    n = 0

    def build(self):
        self.body = Box((20 + self.n) * mm, 20 * mm, 10 * mm)


class Many(Assembly):
    def build(self):
        for i in range(40):
            setattr(self, f"b{i}", type(f"Block{i}", (Block,), {"n": i})().at((i % 8) * 60 * mm,
                                                                             (i // 8) * 30 * mm, 0 * mm))


def test_assembly_pages_and_the_index(tmp_path):
    from pypdf import PdfReader

    r = build(Many(), checks=False)
    third = Profile(drawing_projection="third")
    row = write_assembly(r, third, tmp_path, sheet="A4")
    assert row["sheets"] == 2 and row["id"] == "ASM" and row["number"] == "many-ASM"
    assert [Path(f).name for f in row["files"]] == ["assembly.svg", "assembly-2.svg", "assembly.pdf", "assembly.png",
                                                    "assembly-2.png"]
    assert len(PdfReader(tmp_path / "assembly.pdf").pages) == 2
    (tmp_path / "assembly-3.svg").write_text("stale")
    row = write_assembly(r, third, tmp_path, sheet="A3", formats=["svg"])  # one sheet now: the others go
    assert row["sheets"] == 1 and sorted(p.name for p in tmp_path.iterdir()) == ["assembly.svg"]
    text = index_md("many", [], row)
    assert "## Assembly" in text and "`many-ASM` many assembly: 1 sheet, A3" in text and "`assembly.svg`" in text
    assert "No assembly drawing: bad-drawing-args: x" in index_md("many", [], None, "bad-drawing-args: x")
