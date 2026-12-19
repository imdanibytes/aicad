"""W3 Task 12 (spec §8's last paragraph; Decision 36): the plotter's supply. A second machine with a board-integrated
driver runs `electrics_ok`: an LRS-50-12 in a bracket of the plotter's own feeds the EiBotBoard's V+ input (9 to 30V,
its v2.3 schematic), the board's two A4983 drivers feed the motors at the trimpot's 1.25A top (the 17HS19 is wound for
2A: `driver-current`, allowed with its reason), and the board's 5V servo regulator (an LM317M, 500mA) feeds the SG90
at its assumed running current."""
from pathlib import Path

import pytest

from aicad.kits.cnc.board_data import EIBOTBOARD
from aicad.kits.mech.catalogue.drive_data import SG90
from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "examples" / "plotter"


@pytest.fixture(scope="module")
def result():
    return build_file("parts/plotter.py", root=ROOT)


def _rules(result, rule):
    return [c for c in result.checks if c.name.startswith(f"electrics_ok({rule},")]


def test_it_builds_clean_with_electrics_ok(result):
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics if d.level == "warning"]
    assert any(c.name.startswith("electrics_ok(") for c in result.checks)
    assert not [d for d in result.diagnostics if d.code == "unused-allow"], [
        d.message for d in result.diagnostics if d.code == "unused-allow"]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]


def test_its_supply_is_the_lrs_50_12_and_passes_with_its_draw_pinned(result):
    root = result.built.part
    assert root.psu.spec.name == "LRS-50-12" and root.psu.spec.volts == 12
    (supply,) = [c for c in _rules(result, "supply") if "psu.dc_out" in c.name]
    assert supply.status == "pass", supply.message
    draw = next(i for i in supply.inputs if i.name == "draw")
    # W3 fix batch 16 (the final review's I1), re-pinned from 2.8475A (68%): 0.67 x the 1.25A each board output sets
    # (the walk now carries the drivers' top, not the 17HS19's 2A winding) for each motor, plus the servo's 0.25A
    # running whole (a linear regulator: share 1.0, not the chopper's 0.67) = 1.925A of the 4.2A at 12V (46%)
    assert draw.value.value == pytest.approx(0.67 * 2 * 1.25 + 0.25), supply.message
    assert "46%" in supply.message and "1 x board.servo 0.25A" in supply.message, supply.message


def test_the_board_takes_the_supplys_volts_and_the_motors_run_at_the_boards_top(result):
    volts = {c.name: c for c in _rules(result, "volts")}
    board = next(c for n, c in volts.items() if "board.dc_in" in n)
    assert board.status == "pass" and "12V" in board.message, board.message
    low, high = EIBOTBOARD.ports[0].power.volts
    assert (low.value, high.value) == (9, 30)
    for name in ("motor1", "motor2"):  # W3 fix batch 15: the board file's MOTOR1 and MOTOR2
        (wired,) = [c for c in _rules(result, "wired") if f"board.{name}" in c.name]
        assert wired.status == "pass" and "1.25A" in wired.message and "2A" in wired.message, wired.message


def test_each_motors_driver_current_warning_is_allowed_with_its_reason(result):
    allowed = [d for d in result.diagnostics if d.code == "driver-current"]
    assert allowed and all(d.suppressed_reason and "1.25A" in d.suppressed_reason for d in allowed), [
        (d.message, d.suppressed_reason) for d in allowed]
    subjects = " ".join(d.message for d in allowed)
    assert "board.motor1" in subjects and "board.motor2" in subjects, subjects
    # W3 fix batch 15 (review M1): the allow is the board's alone, not the whole plotter's
    root = result.built.part
    scoped = [a for a in root.scoped_allows if a.code == "driver-current"]
    assert [a.on for a in scoped] == [(root.board,)] and "driver-current" not in root.allows, (scoped, root.allows)


def test_each_axis_drives_at_the_current_its_board_output_sets(result):
    """W3 fix batch 15 (Decision 36, the review's I2): drives reads the 1.25A each EiBotBoard output sets, not the
    17HS19's 2A winding: the torque taken in proportion (0.625, Jones, labelled assumed), and both axes still pass:
    X x7.0, Y x6.5 (x11.2 and x10.5 at the winding's)."""
    drives = {c.path.rpartition(".")[2]: c for c in result.checks if c.name.startswith("drives(")}
    assert set(drives) == {"x", "y"}, list(drives)
    for axis, (port, margin) in {"x": ("board.motor1", "x7.0"), "y": ("board.motor2", "x6.5")}.items():
        c = drives[axis]
        got = {i.name: i for i in c.inputs}
        assert got["set current"].value.value == pytest.approx(1.25) and port in got["set current"].source, got
        assert got["current scale"].value == pytest.approx(0.625) and got["current scale"].provenance == "typical"
        assert "Jones" in got["current scale"].source and "assumed" in got["current scale"].source
        assert c.status == "pass" and "at the 1.25A its driver sets (0.625 of the" in c.message, c.message
        assert f": {margin};" in c.message, c.message
        need, avail = c.measured.value, c.expected.value
        assert avail >= need, (need, avail)


def test_the_servo_is_fed_from_the_board(result):
    root = result.built.part
    end = root.servo_cable.ends[1]
    assert end.name == "servo" and end.owner is root.board, end
    (rail,) = [c for c in _rules(result, "supply") if "board.servo" in c.name]
    assert rail.status == "pass" and "0.25A of its 0.5A" in rail.message, rail.message  # the LM317M's 500mA
    # W3 fix batch 16 (I4): the stall reported beside the verdict, as the lead's peak, never counted
    assert "peaks not counted" in rail.message and "0.65A over its 0.25A, over the 0.5A available" in rail.message
    fed = [c for c in _rules(result, "fed") if "servo" in c.name]
    assert fed and all(c.status == "pass" for c in fed), [c.message for c in fed]
    assert "board.servo" in " ".join(c.message for c in fed), [c.message for c in fed]


def test_the_servos_stall_against_the_boards_regulator_is_a_gap(result):
    """W3 fix batch 15 (review M2): the SG90's 0.65A stall over the LM317M's 500mA, which electrics_ok does not
    count, is the board's not_checked: a GAPS.md line in the fab pack."""
    root = result.built.part
    (said,) = root.board.not_checked
    assert "0.65A" in said and "500mA" in said and "running 0.25A only" in said, said


def test_the_servos_figures_are_labelled_assumed():
    assert SG90.volts == (4.8, 6.0) and SG90.run_amps == 0.25 and SG90.stall_amps == 0.65
    assert SG90.power_source.kind == "typical" and "assumed" in SG90.power_source.note
    for port in EIBOTBOARD.ports:
        assert port.power is not None and port.source.url or port.source.note.startswith("assumed")


def test_the_supplys_bracket_screws_fit_and_reach(result):
    reach = {c.name: c for c in result.checks if c.name.startswith("reach(")}
    for what in ("psu_bracket.screws", "psu_strap.screws"):
        hits = [c for n, c in reach.items() if what in n]
        assert hits and all(c.status == "pass" for c in hits), (what, [c.message for c in hits])
    fits = [c.message for c in result.checks if c.name.startswith("screw_fits(")]
    assert any(m.startswith("M3x10 engages 6.0mm in the 6.7mm insert hole") for m in fits), fits  # the strap's
    assert sum(m.startswith("M3x8 engages 5.2mm in the 6.7mm insert hole") for m in fits) >= 2, fits  # + the bracket's


def test_the_leads_carry_the_boards_1_25a_and_pass_with_no_allow(result):
    """W3 fix batch 16 (the final review's I1): the walk carries the 1.25A the board's drivers set, the figure drives
    reads, so each 17HS19 lead passes its 1.74A (an assumed AWG 24, which rated lists) with no cable-current allow
    (W1's allow, which silenced a failure of the 2A winding figure, is gone)."""
    assert not [d for d in result.diagnostics if d.code == "cable-current"], [
        d.message for d in result.diagnostics if d.code == "cable-current"]
    root = result.built.part
    assert not [a for a in root.scoped_allows if a.code == "cable-current"]
    for lead in ("x_lead", "y_lead"):
        (c,) = [c for c in result.checks if c.name == f"cables_ok({lead}): current"]
        assert c.status == "pass" and c.warns is None and c.message.startswith("1.25A"), c.message
    (rated,) = [c for c in result.checks if c.name.startswith("electrics_ok(rated")]
    assert "LEAD_17HS19: rated 1.74A, not by its maker" in rated.message, rated.message
