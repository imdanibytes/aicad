"""examples/plotter (A1 spec §7, §9.2): the first whole machine. One `BeltAxis` class placed twice (the bed's turned
90deg), each exporting its travel, belt, carriage and the parts the machine checks; a servo pen lift on X's
carriage; a printed base split in four tiles by fdm.split, on rubber feet. It builds clean and passes each kind of
check: the two axes' rectangle and the pen lift, both belts, the drives, holds on both belt loops and on the bed's
weight through its bearings, and reach on the desk."""
from pathlib import Path

import pytest

from aicad.project import build_file
from tests.examples.golden import golden_test

ROOT = Path(__file__).parents[2] / "examples" / "plotter"


@pytest.fixture(scope="module")
def result():
    return build_file("parts/plotter.py", root=ROOT)


def test_it_builds_clean(result):
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics if d.level == "warning"]


def test_every_allow_suppresses_something(result):
    # the Base allows its inserts' floors only on the tiles fdm.split prints upside down
    assert not [d for d in result.diagnostics if d.code == "unused-allow"], [
        d.message for d in result.diagnostics if d.code == "unused-allow"]


@pytest.mark.parametrize("prefix",["turns(", "belt_ok(", "drives(", "sag(", "lifts(", "holds(", "reach(",
                                    "screw_fits(",
                                    "cables_ok("])  # W1 Task 10
def test_it_passes_each_kind_of_check(result, prefix):
    checks = [c for c in result.checks if c.name.startswith(prefix)]
    assert checks and all(c.status == "pass" for c in checks), [c.message for c in checks if c.status != "pass"]


def test_its_axes_are_one_class_placed_twice(result):
    root = result.built.part
    belt_axis = next(c for c in type(root.x).__mro__ if c.__name__ == "BeltAxis")  # the project's own class
    assert isinstance(root.y, belt_axis) and type(root.x) is not type(root.y)
    assert root.x.ports["travel"].kind == root.y.ports["travel"].kind == "motion"


def test_the_rectangle_and_the_pen_lift_are_swept(result):
    names = {c.name: c for c in result.checks}
    rectangle = names["turns(x.carriage, y.carriage)"]
    assert rectangle.status == "pass" and "over the rectangle" in rectangle.message, rectangle.message
    lift = next(c for n, c in names.items() if n.startswith("turns(x.horn"))
    assert lift.status == "pass" and "travels" in lift.message, lift.message


def test_holds_carries_the_beds_weight_through_its_bearings(result):
    weights = [c for c in result.checks if c.name.startswith("holds(") and "sliding joints" in c.message]
    assert weights and all(c.status == "pass" for c in weights), [c.message for c in weights]
    assert any("sliding on" in i.name for c in weights for i in c.inputs)


def test_reach_stands_it_on_the_desk(result):
    from aicad.parts import Foot

    root = result.built.part
    assert any(isinstance(c, Foot) for c in root.children.values())
    reaches = [c for c in result.checks if c.name.startswith("reach(")]
    assert reaches and not [c.name for c in reaches if c.name.endswith("at the bench")]


def test_its_base_is_four_tiles_that_fit_the_bed(result):
    root = result.built.part
    assert len(root.base.pieces) == 4
    assert not [d for d in result.diagnostics if d.code == "exceeds-build-volume"]


# --- W1 Task 10: the cables ---------------------------------------------------------------------------------------


def _cable(result, name, rule):
    [c] = [c for c in result.checks if c.name == f"cables_ok({name}): {rule}"]
    return c


def test_the_servo_cable_spans_x_at_k_moving(result):
    """Decision 36: from the junction on the pen carriage to the left end block, a free span the stroke moves apart:
    CF9_3X014 at k_moving (5 x 4mm + 2: W2 spec §6), rated for it, its slack over the stroke named."""
    turn = _cable(result, "servo_cable", "turn")
    assert turn.passed and "R22 (k_moving: its ends move apart)" in turn.message, turn.message
    assert "CF9_3X014 is rated for a moving chain" in _cable(result, "servo_cable", "rated").message
    assert "at its shortest (-o x_travel=" in _cable(result, "servo_cable", "slack").message


def test_the_motors_stock_leads_reach_the_board(result):
    """LEAD_17HS19: 1000mm less its 15mm tolerance (StepperOnline's drawing), a coil to stow; the servo's own lead
    stated, its reach checked to the junction."""
    for name in ("x_lead", "y_lead"):
        reaches = _cable(result, name, "reaches")
        assert reaches.passed and "LEAD_17HS19's 1000mm less its 15mm tolerance" in reaches.message, reaches.message
    assert _cable(result, "servo_lead", "reaches").passed


def test_its_cut_list_exports(result, tmp_path):
    from aicad.kernel.export import export

    out = export(result, "cables", out_dir=tmp_path)
    assert "error" not in out, out
    folder = tmp_path / "cables"
    # W1 fix batch 4 (the final review's I3 (d)): the harness beside the cut list, each cable its cut in metres; fix
    # batch 5 (its re-review's minor 5: this read neither the harness's sections nor its wires): the router's helper
    from tests.examples.test_router import _harness_matches_cuts

    cuts = _harness_matches_cuts(out, folder, "plotter", power=True, wiring=True,
                                    cables={"plotter.x_lead", "plotter.y_lead", "plotter.servo_lead",
                                            "plotter.servo_cable", "plotter.feed"})  # W3 Task 12: + the supply's
    rows = (folder / "plotter.cuts.tsv").read_text().split("\n\n")[0].splitlines()
    head = rows[2].split("\t")
    text = (folder / "plotter.cuts.tsv").read_text()
    # W1 fix batch 4 (final review m7): the docstring's numbers are the export's and reaches' ("used": what reaches
    # needs, its path and its ends' allowances; the metres to buy, cut and band)
    import ast
    import re

    doc = " ".join(ast.get_docstring(ast.parse((ROOT / "parts" / "plotter.py").read_text())).split())
    buy = dict(line.split("\t")[:2] for line in text.split("# to buy\n")[1].split("\n\n")[0].splitlines()[1:]
               if line.count("\t") == 2)
    band = next(r for r in rows if r.startswith("plotter.servo_cable\t")).split("\t")[head.index("band mm")]
    free = next(i for i in _cable(result, "servo_cable", "length").inputs if i.name == "free").value.value
    said = (f"{buy['CF9_3X014']}m of CF9_3X014 (the servo's cable, cut {cuts['plotter.servo_cable']:g}mm +{band}/−0: "
            f"its free spans {round(free, 1):g}mm at their worst")
    assert said in doc, said
    needs = {n: re.search(r"([\d.]+)mm needed", _cable(result, n, "reaches").message)[1]
             for n in ("x_lead", "y_lead", "servo_lead")}
    said = (f"(1000mm; {needs['x_lead']} and {needs['y_lead']}mm used, the rest a coil to stow) and the SG90's own "
            f"(250mm; {needs['servo_lead']}mm used")
    assert said in doc, said
    # od with its provenance (the W1 fixes' export)
    assert "\nplotter.servo_cable\tCF9_3X014\t3\t0.14\t4 (sourced)\t" in text, text[:600]
    # W2 Task 7: its two printed tie slots buy no clip, a tie each
    assert buy["HT_T18R"] == "2" and "TIE_SLOT" not in buy, buy
    # fix batch F (fix C re-review m3): its footnote explains the ties it buys and not the screws, nuts and inserts it
    # buys none of
    [note] = [line for line in text.splitlines() if line.startswith("# clips:")]
    assert note.startswith("# clips: none bought (a printed TIE_SLOT is its host's own feature); ties: one per") \
        and "screws" not in note, note
    assert "# not bought by the metre: plotter.servo_lead" in text


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("plotter/parts/plotter.py")
