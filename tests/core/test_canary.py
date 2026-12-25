"""`aicad canary` (`aicad.canary`): what a design foretells of the machine made from it, the sheet it is written on, and what
readings say of the design. Every reading here is made up, to try the judging: none was taken on a machine."""
import json
from dataclasses import replace

import pytest

from aicad import canary
from aicad.canary import AS_DESIGNED, FAILS, HOLDS, OFF, UNSURE, UNTAKEN, CanaryError, CanaryRow, CanarySheet, judged, next_up
from aicad.cli import main
from aicad.core.foretold import Foretold
from aicad.core.units import UnitError, to_unit
from aicad.errors import AicadError

DESIGN = '''"""A pin in a block, a lid over them."""
from aicad import Assembly, Box, Holes, Length, Part, gap, min_wall, mm, reading


class Block(Part):
    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 20 * mm)
        self.bore = Holes(10 * mm).through(self.body.top)
        self.fit(self.bore, "H7")
        self.top = self.port("top", self.body.top)

    def checks(self):
        yield min_wall(2 * mm)


class Lid(Part):
    process, material = "cnc", "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 4 * mm)
        self.under = self.port("under", self.body.bottom)


class Rig(Assembly):
    space: Length = 1 * mm

    def build(self):
        self.block = Block()
        self.lids = [Lid().at(0 * mm, 0 * mm, 20 * mm + self.space), Lid().at(0 * mm, 0 * mm, -4 * mm - self.space)]

    def checks(self):
        yield gap(self.block.top, self.lids[0].under, at_least=0.5 * mm, at_most=1.5 * mm)
        yield reading("lid flatness", how="feelers under it on a flat plate", stage="parts", at_most=0.05 * mm, parts=self.lids[0])
        yield reading("rattle", how="shake it", stage="by hand", expect=(0, 0), unit="")


__main_part__ = Rig
'''


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "rig"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "cnc"\n')
    (root / "parts" / "rig.py").write_text(DESIGN)
    return root


def said(what="gap", stage="together", **how) -> Foretold:
    return Foretold(what, "a caliper", "mm", stage, **{"parts": ("rig.a",), **how})


def one(f, got, within) -> canary.Judged:
    return judged([CanaryRow(f, got, within)])[0]


# --- a reading against what was foretold -----------------------------------------------------------------------------


@pytest.mark.parametrize("got, within, how", [
    (1.0, 0.1, AS_DESIGNED), (0.8, 0.0, AS_DESIGNED),  # the end of a range is in it
    (0.75, 0.1, AS_DESIGNED),  # the range is within the instrument's error
    (0.6, 0.1, OFF), (1.9, 0.05, OFF),  # what is needed, but not what was foretold
    (2.1, 0.05, FAILS), (0.3, 0.05, FAILS),
    (1.95, 0.1, UNSURE), (2.05, 0.1, UNSURE), (0.5, 0.1, UNSURE),  # the instrument reaches past what is needed
    (None, None, UNTAKEN),
])
def test_a_reading_is_held_to_what_is_needed_first_then_to_the_range(got, within, how):
    f = said(likely=1.0, low=0.8, high=1.2, at_least=0.5, at_most=2.0)
    assert one(f, got, within).how == how


def test_with_no_range_a_reading_holds_and_is_not_called_as_designed():
    assert one(said(likely=1.0, at_least=0.5), 40.0, 0.1).how == HOLDS


def test_with_no_need_a_reading_out_of_its_range_is_off_the_model():
    f = said(likely=1.0, low=0.8, high=1.2)
    assert [one(f, got, 0.01).how for got in (1.1, 1.3, 0.7)] == [AS_DESIGNED, OFF, OFF]
    assert one(said(low=0.8), 9.0, 0.1).how == AS_DESIGNED  # no upper end is known


def test_a_reading_too_coarse_says_how_well_to_read_it():
    got = one(said(at_most=2.0), 1.9, 0.5)
    assert got.how == UNSURE and "read it to 0.1 mm or better" in got.words and got.why == ""


@pytest.mark.parametrize("how", [{"likely": 1.0}, {}, {"stage": "later", "at_least": 1.0}])
def test_a_reading_that_could_not_be_wrong_is_refused(how):
    with pytest.raises(AicadError) as err:
        said(**how)
    assert err.value.code == "bad-kit"


# --- why, and what next ----------------------------------------------------------------------------------------------

WEIGHT = said("weight", "parts", low=9.0, high=11.0, parts=("rig.arm.a",))
OTHER = said("other weight", "parts", low=9.0, high=11.0, parts=("rig.b",))
BEND = said("bend", "loaded", low=0.1, high=0.2, parts=("rig.arm",), assumes=("joint: a guess (typical)",))


@pytest.mark.parametrize("weight, other, why, never", [
    (10.0, 10.0, "look to the model, not the making. It takes for granted: joint: a guess (typical)", "weight"),
    (20.0, 10.0, "read wrong first, and may be all of it: weight", "granted"),
    (None, 10.0, "can't be told apart yet: first read weight", "granted"),
    (10.0, 20.0, "look to the model", "other weight"),  # it does not rest on that one
])
def test_a_wrong_reading_is_put_down_to_what_the_earlier_ones_leave(weight, other, why, never):
    def row(f, got):
        return CanaryRow(f, got, None if got is None else 0.1)
    got = judged([row(WEIGHT, weight), row(OTHER, other), CanaryRow(BEND, 0.5, 0.01)])[-1]
    assert got.how == OFF and why in got.why and never not in got.why


def test_with_nothing_read_before_it_a_wrong_reading_blames_neither():
    assert "may be the making or the model" in one(BEND, 0.5, 0.01).why


def test_a_wrong_reading_holds_back_the_stages_after_it_but_not_its_own():
    first, second, later = CanaryRow(WEIGHT, 20.0, 0.1), CanaryRow(OTHER), CanaryRow(BEND)
    wrong, after = next_up(judged([first, second, later]))
    assert [j.row for j in wrong] == [first] and [j.row for j in after] == [second]
    second = replace(second, got=10.0, within=0.1)
    assert next_up(judged([first, second, later]))[1] == []
    assert [j.row for j in next_up(judged([replace(first, got=10.0), second, later]))[1]] == [later]


# --- the file --------------------------------------------------------------------------------------------------------

SHEET = CanarySheet("parts/rig.py", "heavy", "2026-01-02", "abc", (CanaryRow(WEIGHT), CanaryRow(replace(BEND, how='a "dial" ⌀3\\')),), ("min_wall x2",))


def filled(*readings, text=None) -> str:
    text = canary.written(SHEET) if text is None else text
    for got, within in readings:
        text = text.replace('got = ""', f"got = {json.dumps(got)}", 1).replace('within = ""', f"within = {json.dumps(within)}", 1)
    return text


def test_a_sheet_reads_back_as_it_was_written():
    assert canary.read(canary.written(SHEET)) == SHEET


@pytest.mark.parametrize("got, within, value", [("9.5 mm", "10 um", 9.5), ("0.95 cm", "0.01", 9.5), (9.5, 0.01, 9.5), ("9.5", "1e-2 mm", 9.5)])
def test_a_reading_is_taken_in_any_unit_of_its_kind(got, within, value):
    row = canary.read(filled((got, within))).rows[0]
    assert (row.got, row.within) == (pytest.approx(value), pytest.approx(0.01))


@pytest.mark.parametrize("got, within, says", [
    ("9.5 mm", "", "how far off the reading may be"), ("9.5 N", "1 mm", "mm"), ("9.5 furlongs", "1 mm", "furlongs"),
    ("about 9", "1 mm", "a number with its unit"), ("1e999 mm", "1 mm", "a number with its unit"), (True, "1 mm", "a number with its unit"),
    ("9.5 mm", "-1 mm", "0 or more"),
])
def test_a_reading_that_is_none_is_refused(got, within, says):
    with pytest.raises(CanaryError, match=says):
        canary.read(filled((got, within)))


@pytest.mark.parametrize("bad", ["nan", "inf"])
def test_a_number_that_is_none_never_passes(bad):
    with pytest.raises(CanaryError, match="a number with its unit"):
        canary.read(canary.written(SHEET).replace('got = ""', f"got = {bad}", 1))


@pytest.mark.parametrize("was, now, says", [
    ("high = 11.0", "high = 30.0", "not the ones aicad wrote"),  # the model is never fitted to a reading
    ("low = 9.0\n", "", "not the ones aicad wrote"), ("format = 1", "format = 0", "not a canary sheet"),
    ('level = "heavy"\n', "", "lost a line"), ("format = 1", "format = ", "not a canary sheet"),
])
def test_a_sheet_whose_design_side_was_changed_is_refused(was, now, says):
    text = canary.written(SHEET)
    assert was in text
    with pytest.raises(CanaryError, match=says):
        canary.read(text.replace(was, now, 1))


def test_a_number_goes_from_unit_to_unit():
    assert to_unit(412, "um", "mm") == pytest.approx(0.412) and to_unit(350, "mA", "A") == pytest.approx(0.35)
    assert to_unit(1200, "mV", "V") == pytest.approx(1.2)
    with pytest.raises(UnitError):
        to_unit(1, "mm", "A")


# --- a design, end to end --------------------------------------------------------------------------------------------


def run(capsys, *argv) -> tuple:
    capsys.readouterr()
    code = main([*argv])
    got = capsys.readouterr()
    return code, got.out, got.err


def test_a_design_gives_a_sheet_that_is_filled_in_and_read(project, capsys, monkeypatch):
    monkeypatch.chdir(project)
    code, out, err = run(capsys, "canary", "parts/rig.py", "--out", "canary/first.toml")
    assert code == 0, err
    assert "min_wall" in out  # passed, and no reading tries it
    sheet = canary.read((project / "canary/first.toml").read_text())
    by = {r.foretold.what: r.foretold for r in sheet.rows}
    [fit] = [f for what, f in by.items() if "H7" in what]
    assert (fit.at_least, fit.at_most) == (10.0, pytest.approx(10.015))
    weights = [f for what, f in by.items() if what.endswith("weight")]
    assert len(weights) == 2  # the two lids are alike: one reading, both named
    assert any(f.parts == ("rig.lids[0]", "rig.lids[1]") and "the 2 alike" in f.how for f in weights)
    lid = next(f for f in weights if len(f.parts) == 2)
    assert lid.likely == pytest.approx(40 * 30 * 4 * 2.7e-3, rel=0.01) and lid.low < lid.likely < lid.high
    [between] = [f for f in by.values() if f.stage == "together"]
    assert (between.likely, between.at_least, between.at_most) == (pytest.approx(1.0), 0.5, 1.5)
    assert set(between.parts) == {"rig.block", "rig.lids[0]"}
    assert by["rig: lid flatness"].parts == ("rig.lids[0]",) and by["rig: rattle"].unit == ""
    stages = [canary.ORDER.index(r.foretold.stage) for r in sheet.rows]
    assert stages == sorted(stages)

    code, out, _ = run(capsys, "canary", "canary/first.toml")
    assert code == 1 and f"0 of {len(sheet.rows)} readings taken" in out and "next, parts" in out and "rattle" not in out
    path = project / "canary/first.toml"
    middle = [(f"{f.likely or f.at_most or 0} {f.unit}".strip(), "0") for f in (r.foretold for r in sheet.rows)]
    path.write_text(filled(*middle, text=path.read_text()))
    code, out, _ = run(capsys, "canary", "canary/first.toml", "--json")
    reply = json.loads(out)
    assert code == 0 and reply["ok"] and reply["next"] == [] and reply["changed"] is None

    (project / "parts/rig.py").write_text(DESIGN.replace("1 * mm\n", "1.1 * mm\n", 1))
    code, out, _ = run(capsys, "canary", "canary/first.toml")
    assert code == 0 and "the design's files have changed since" in out


def test_a_range_of_one_number_is_no_range():
    """A check unsure of nothing has not said how far off it may be: nothing it needs is missed, so the reading holds."""
    f = canary._ranged(said(likely=1.0, low=1.0, high=1.0, at_most=2.0))
    assert one(f, 1.01, 0.001).how == HOLDS
    count = said(likely=0.0, low=0.0, high=0.0)
    assert canary._ranged(count) == count and one(count, 1, 0).how == OFF


def test_a_kept_build_foretells_the_same(project, capsys, monkeypatch):
    monkeypatch.chdir(project)
    for name in ("a.toml", "b.toml"):
        assert run(capsys, "canary", "parts/rig.py", "--out", name)[0] == 0
    assert (project / "a.toml").read_text().replace("a.toml", "") == (project / "b.toml").read_text().replace("b.toml", "")


def test_a_sheet_is_not_written_over_or_from_a_design_that_fails(project, capsys, monkeypatch):
    monkeypatch.chdir(project)
    (project / "had.toml").write_text("mine")
    code, _, err = run(capsys, "canary", "parts/rig.py", "--out", "had.toml")
    assert code == 2 and "may hold readings" in err and (project / "had.toml").read_text() == "mine"
    assert run(capsys, "canary", "parts/rig.py")[0] == 2  # no --out
    (project / "parts/rig.py").write_text(DESIGN.replace("space: Length = 1 * mm", "space: Length = 3 * mm"))
    code, _, err = run(capsys, "canary", "parts/rig.py", "--out", "new.toml")
    assert code == 2 and "does not pass" in err and "gap" in err and not (project / "new.toml").exists()


@pytest.mark.parametrize("asked", [
    'reading("x", how="look", stage="parts")', 'reading("x", how="look", stage="parts", expect=1 * mm)',
    'reading("x", how="look", stage="soon", at_most=1 * mm)', 'reading("x", how="look", stage="parts", at_most=1)',
    'reading("x", how="", stage="parts", at_most=1 * mm)', 'reading("x", how="look", stage="parts", expect=(2 * mm, 1 * mm))',
    'reading("x", how="look", stage="parts", at_most=1 * mm, unit="N")',
])
def test_a_reading_asked_wrong_fails_the_design(asked):
    from aicad import Box, Part, build, mm
    from aicad import reading  # noqa: F401  (the asked text calls it)

    class Asks(Part):
        process = "none"

        def build(self):
            self.body = Box(5 * mm, 5 * mm, 5 * mm)

        def checks(self):
            yield eval(asked, {"reading": reading, "mm": mm})

    got = build(Asks())
    assert not got.passed and "bad-check-args" in {*(d.code for d in got.diagnostics), *(c.code for c in got.checks)}
