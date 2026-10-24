"""W3 Task 12 (spec §8's last paragraph; Decision 36): the plotter's supply. A second machine with a board-integrated
driver runs `electrics_ok`: an LRS-50-12 in a bracket of the plotter's own feeds the EiBotBoard's V+ input (9 to 30V,
its v2.3 schematic), the board's two A4983 drivers feed the motors at the trimpot's 1.25A top (the 17HS19 is wound for
2A: `driver-current`, allowed with its reason), and the board's 5V servo regulator (an LM317M, 500mA) feeds the SG90
at its assumed running current."""
from pathlib import Path

import pytest

from aicad.parts.drive_data import EIBOTBOARD, SG90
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
    # 0.67 x (2 motors x the winding's 2A + the servo's 0.25A running) = 2.8475A of the 4.2A at 12V (68%, under 80%)
    assert draw.value.value == pytest.approx(2.8475), supply.message
    assert "68%" in supply.message, supply.message


def test_the_board_takes_the_supplys_volts_and_the_motors_run_at_the_boards_top(result):
    volts = {c.name: c for c in _rules(result, "volts")}
    board = next(c for n, c in volts.items() if "board.dc_in" in n)
    assert board.status == "pass" and "12V" in board.message, board.message
    low, high = EIBOTBOARD.ports[0].power.volts
    assert (low.value, high.value) == (9, 30)
    for name in ("x_motor", "y_motor"):
        (wired,) = [c for c in _rules(result, "wired") if f"board.{name}" in c.name]
        assert wired.status == "pass" and "1.25A" in wired.message and "2A" in wired.message, wired.message


def test_each_motors_driver_current_warning_is_allowed_with_its_reason(result):
    allowed = [d for d in result.diagnostics if d.code == "driver-current"]
    assert allowed and all(d.suppressed_reason and "1.25A" in d.suppressed_reason for d in allowed), [
        (d.message, d.suppressed_reason) for d in allowed]
    subjects = " ".join(d.message for d in allowed)
    assert "x_motor" in subjects and "y_motor" in subjects, subjects


def test_the_servo_is_fed_from_the_board(result):
    root = result.built.part
    end = root.servo_cable.ends[1]
    assert end.name == "servo" and end.owner is root.board, end
    (rail,) = [c for c in _rules(result, "supply") if "board.servo" in c.name]
    assert rail.status == "pass" and "0.25A of its 0.5A" in rail.message, rail.message  # the LM317M's 500mA
    fed = [c for c in _rules(result, "fed") if "servo" in c.name]
    assert fed and all(c.status == "pass" for c in fed), [c.message for c in fed]
    assert "board.servo" in " ".join(c.message for c in fed), [c.message for c in fed]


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


def test_the_leads_cable_current_allow_stays_while_the_walk_carries_the_windings_2a(result):
    """cables_ok reads the motors' 2A winding, not the 1.25A the board sets: the 1.74A lead is still over its rating,
    so the W1 allow is still used (no unused-allow), and it says so."""
    cables = [d for d in result.diagnostics if d.code == "cable-current"]
    assert cables and all(d.suppressed_reason and "1.25A" in d.suppressed_reason for d in cables), [
        (d.message, d.suppressed_reason) for d in cables]
