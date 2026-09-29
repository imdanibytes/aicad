"""The whole pipeline in one build: a nested assembly with a forwarded port,
typed hardware (an M3 bolt into an M3 heat-set insert), a profile loaded
from a `project.toml`, lints with one `allow()`, a lid mated upside down
(printed as modelled: no false overhang), `fits` on a board mounted on the
case's own standoff, and a failing check. Pins the exact text form."""
import json
from pathlib import Path

import pytest

from aicad import (
    M3,
    M3_HEATSET,
    Bolt,
    Box,
    Holes,
    Length,
    Part,
    Shell,
    build,
    check,
    clearance,
    fits,
    format_result,
    insert_hole,
    mate,
    max_overhang,
    min_wall,
    mm,
    no_interference,
)
from aicad.kernel.faces import bounds, centroid
from aicad.profile import load_profile
from tests.helpers import without_deprecated

HERE = Path(__file__)

PROJECT_TOML = """\
[printer]
nozzle = "0.4mm"
min_wall = "1.0mm"
max_overhang = "45deg"

[fits]
clearance = "0.2mm"
"""


def line_of(marker: str) -> int:
    lines = HERE.read_text().splitlines()
    (n,) = [i for i, text in enumerate(lines, 1) if marker in text and "line_of(" not in text]
    return n


class Case(Part):
    """An open 60 x 40 x 20 box, walls 2mm, with its own standoff (1mm towards
    the back) carrying two M3 heat-set inserts, and a latch on the front."""

    wall: Length = 2 * mm

    def build(self):
        self.base = Box(60 * mm, 40 * mm, 20 * mm)
        self.cavity = Shell(self.base.top, self.wall)
        self.standoff = Box(30 * mm, 20 * mm, 8 * mm).on(self.cavity.inner(self.base.bottom), offset=(0 * mm, 1 * mm))
        d, _depth = insert_hole(M3_HEATSET)
        self.inserts = Holes(d, at=[(-10 * mm, -5 * mm), (10 * mm, 5 * mm)]).through(self.standoff.top)
        self.latch = Box(20 * mm, 4 * mm, 3 * mm).on(self.base.front, offset=(0 * mm, 5 * mm))  # marker: latch
        self.allow("potential-overhang", reason="printed on its back")
        self.port("rim", self.cavity.rim, hardware=M3_HEATSET)
        self.port("seat", self.standoff.top)


class Board(Part):
    def build(self):
        self.body = Box(40 * mm, 24 * mm, 1.6 * mm)
        self.port("bottom", self.body.bottom)


class Housing(Part):
    """A sub-assembly: the case with the board on the case's own standoff.
    It forwards the case's rim (and its M3_HEATSET hardware)."""

    def build(self):
        self.case = Case()
        self.pcb = Board()
        mate(self.case.seat, self.pcb.bottom)
        self.port("rim", self.case.rim)

    def checks(self):
        yield fits(self.pcb, inside=self.case, margin=1 * mm)


class Lid(Part):
    """A 2mm plate with a locating lip on top and M3 clearance holes. Modelled
    lip-up (as printed); the enclosure mounts it upside down."""

    bolt: Bolt = M3

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 2 * mm)
        self.lip = Box(52 * mm, 32 * mm, 3 * mm).on(self.plate.top)
        # The 3.6mm holes centred 2mm from the plate's edges leave only about 0.2mm of material at the
        # edge. thin-wall does not catch it: it only compares opposite flat faces, and a hole wall is curved.
        self.screws = Holes(clearance(self.bolt), at=[(-28 * mm, -18 * mm), (28 * mm, 18 * mm)]).through(self.plate.top)
        self.port("face", self.plate.top, hardware=self.bolt)

    def checks(self):
        yield max_overhang()


class Enclosure(Part):
    headroom_needed: Length = 12 * mm

    def build(self):
        self.housing = Housing()
        self.lid = Lid()
        mate(self.housing.rim, self.lid.face)  # M3 bolt into the M3 heat-set insert

    def checks(self):
        yield min_wall()
        yield no_interference(self.housing, self.lid)
        # cavity 18mm deep, standoff 8mm, board 1.6mm: 8.4mm left above the board
        headroom = 18 * mm - 8 * mm - 1.6 * mm
        yield check("pcb headroom", headroom >= self.headroom_needed, measured=headroom,
                    expected=f">= {self.headroom_needed}")  # marker: headroom


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    path = tmp_path_factory.mktemp("project") / "project.toml"
    path.write_text(PROJECT_TOML)
    return build(Enclosure(), load_profile(path))


def test_the_text_form(result):
    latch, headroom = line_of("marker: latch"), line_of("marker: headroom")
    checks = line_of("yield check(\"pcb headroom\"")
    assert headroom == checks + 1
    fail_src, warn_src = f"{HERE.name}:{checks}", f"{HERE.name}:{latch}"
    # the 1d fixture's two Parts with child parts and two mate() lines: exactly their deprecated rows (M2a)
    enc_src, housing_src = f"{HERE.name}:{line_of('class Enclosure(Part):')}", f"{HERE.name}:{line_of('class Housing(Part):')}"
    enc_mate = f"{HERE.name}:{line_of('mate(self.housing.rim, self.lid.face)')}"
    housing_mate = f"{HERE.name}:{line_of('mate(self.case.seat, self.pcb.bottom)')}"
    width = max(len(fail_src), len(warn_src), len(enc_src), len(housing_src), len(enc_mate), len(housing_mate))
    mate_text = "mate() is deprecated: use joint(), which means the same (mate() is removed in M3)"
    assert format_result(result, root=HERE.parent) == "\n".join([
        f"{fail_src.ljust(width)}  enclosure               FAIL     pcb headroom        "
        "measured 8.4mm, expected >= 12mm",
        f"{warn_src.ljust(width)}  enclosure.housing.case  warning  potential-overhang  "
        "enclosure.housing.case.latch.front overhangs 90deg from vertical (max 45deg; heuristic: ignores "
        "bridges/supports) [allowed: printed on its back]",
        f"{enc_src.ljust(width)}  enclosure               warning  deprecated          "
        "enclosure is a Part with child parts and no body: declare it class Enclosure(Assembly) "
        "(a Part with child parts is an error from M3)",
        f"{enc_mate.ljust(width)}  enclosure               warning  deprecated          {mate_text}",
        f"{housing_src.ljust(width)}  enclosure.housing       warning  deprecated          "
        "enclosure.housing is a Part with child parts and no body: declare it class Housing(Assembly) "
        "(a Part with child parts is an error from M3)",
        f"{housing_mate.ljust(width)}  enclosure.housing       warning  deprecated          {mate_text}",
        "FAILED — 1 failed check, 4 checks passed, 4 warnings",
    ])


def test_the_checks(result):
    by_name = {c.name: c for c in result.checks}
    assert list(by_name) == ["min_wall", "no_interference(housing, lid)", "pcb headroom", "fits(pcb, case)",
                             "max_overhang"]
    fit = by_name["fits(pcb, case)"]
    assert fit.passed and fit.path == "enclosure.housing"
    # 5mm to the back wall, not the 8mm down to the floor, nor 0 to the standoff it rests on
    assert fit.measured.value == pytest.approx(5.0)
    assert fit.message == (
        "enclosure.housing.pcb fits inside enclosure.housing.case, 5mm clear of "
        "enclosure.housing.case.cavity.inner[enclosure.housing.case.base.back]"
    )
    lid = by_name["max_overhang"]
    assert lid.passed and lid.path == "enclosure.lid" and lid.measured.value == pytest.approx(0.0)
    assert by_name["min_wall"].measured.value == pytest.approx(1.6)  # the board


def test_the_lid_really_is_upside_down_and_uses_the_profile(result):
    lid = result.built.children["lid"]
    assert centroid(lid.faces(lid.part.plate.bottom).one().face)[2] == pytest.approx(22.0)
    walls = list(lid.faces(lid.part.screws.wall))
    x0, _, _, x1, _, _ = bounds(walls[0].face)
    assert x1 - x0 == pytest.approx(3.4 + 0.2)  # ISO 273 normal + the TOML's clearance


def test_only_the_allowed_lint_and_no_false_overhang(result):
    assert [(d.code, d.path, d.suppressed_reason) for d in without_deprecated(result.diagnostics)] == [
        ("potential-overhang", "enclosure.housing.case", "printed on its back"),
    ]


def test_to_dict_is_strict_json(result):
    out = json.loads(json.dumps(result.to_dict(), allow_nan=False))
    assert out["ok"] is False
    failed = [c for c in out["checks"] if c["status"] == "fail"]
    assert [(c["name"], c["measured"], c["expected"], c["code"]) for c in failed] == [
        ("pcb headroom", {"value": 8.4, "unit": "mm"}, ">= 12mm", None),
    ]
    fit = next(c for c in out["checks"] if c["name"] == "fits(pcb, case)")
    assert fit["measured"] == {"value": pytest.approx(5.0), "unit": "mm"} and len(fit["location"]) == 3
