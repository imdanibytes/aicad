"""Simulation mode (`aicad.sim`, `aicad sim`): a probe's value and unit, the load params (Force, Pressure, Torque) and
their overrides, a sweep's range, its run over a small project (probes, measure expressions, checks at each step, a
failing probe), and the files it writes."""
import csv
import json
import math

import pytest

from aicad import Force, MPa, N, Part, Pressure, Torque, bar, build_file, mm, psi, sim
from aicad.cli import main
from aicad.core.graph import ModelError
from aicad.sim import chart
from aicad.sim.sweep import SweepError, csv_text, parse_range, run, table_lines, to_dict

PLATE = '''from aicad import Box, Force, Length, N, Part, check, mm, sim


class Plate(Part):
    width: Length = 40 * mm
    load: Force = 10 * N

    def build(self):
        self.body = Box(self.width, 20 * mm, 5 * mm)

    def checks(self):
        yield check("narrow", self.width.value <= 50, measured=self.width, expected="<= 50mm")

    def probes(self):
        yield sim.probe("section", self.width * (5 * mm))
        yield sim.probe("stress", self.load / (self.width * (5 * mm)))
        if self.width.value > 65:
            raise ValueError("too wide to read")
        yield sim.probe("ratio", self.width.value / 20, unit="")


__main_part__ = Plate
'''


@pytest.fixture
def project(tmp_path):
    (tmp_path / "project.toml").write_text("[project]\n")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "plate.py").write_text(PLATE)
    return tmp_path


# --- probes ---------------------------------------------------------------------------------------------------------


def test_a_probe_keeps_its_quantitys_unit_or_reads_in_one_named():
    p = sim.probe("outlet", 3 * bar)
    assert (p.value, p.unit, p.dim) == (pytest.approx(0.3), "MPa", "stress")
    q = sim.probe("outlet", 3 * bar, unit="bar")
    assert (q.value, q.unit) == (pytest.approx(3.0), "bar")
    assert sim.probe("p", 1 * MPa, unit="psi").value == pytest.approx(145.0377, rel=1e-5)
    assert sim.probe("torque", 0.5 * N * (10 * mm)).unit == "N·m"
    assert (sim.probe("strain", 0.4, unit="%").unit, sim.probe("n", 3).unit) == ("%", "")
    assert sim.probe("x", 1 * mm).source.endswith(f"test_sim.py:{_line()}")


def _line():
    import inspect

    return inspect.currentframe().f_back.f_lineno


@pytest.mark.parametrize("args, says", [
    (("", 1), "non-empty name"), (("x", True), "a quantity"), (("x", "3"), "a quantity"),
    (("x", math.nan), "not a finite"), (("x", 3 * bar, "mm"), "unit='mm'"),
])
def test_a_bad_probe_is_refused(args, says):
    name, value, *unit = args
    with pytest.raises(ModelError, match=says) as err:
        sim.probe(name, value, **({"unit": unit[0]} if unit else {}))
    assert err.value.code == "bad-probe"


# --- the load params ------------------------------------------------------------------------------------------------


LOADED = '''from aicad import Box, Force, Length, N, Part, Pressure, Torque, bar, mm


class Loaded(Part):
    inlet: Pressure = 3 * bar
    push: Force = 10 * N
    twist: Torque = 0.2 * N * (1000 * mm)
    wall: Length = 2 * mm

    def build(self):
        self.body = Box(10 * mm, 10 * mm, self.wall)


__main_part__ = Loaded
'''


class Loaded(Part):
    inlet: Pressure = 3 * bar
    push: Force = 10 * N
    twist: Torque = 0.2 * N * (1000 * mm)


@pytest.fixture
def loaded(project):
    (project / "parts" / "loaded.py").write_text(LOADED)
    return project


@pytest.mark.parametrize("key, text, value", [
    ("inlet", "45psi", 0.310264), ("inlet", "0.5MPa", 0.5), ("inlet", "300kPa", 0.3), ("inlet", "8bar", 0.8),
    ("push", "0.8kN", 800.0), ("twist", "0.4Nm", 0.4), ("twist", "1.5 N*m", 1.5),
])
def test_a_load_param_takes_an_override_in_its_units(loaded, key, text, value):
    result = build_file("parts/loaded.py", root=loaded, overrides={key: text}, checks=False)
    assert result.built is not None, [d.message for d in result.diagnostics]
    assert getattr(result.built.part, key).value == pytest.approx(value, rel=1e-5)


def test_a_load_override_of_the_wrong_kind_is_refused_naming_its_kind(loaded):
    result = build_file("parts/loaded.py", root=loaded, overrides={"inlet": "3mm"}, checks=False)
    [err] = [d for d in result.diagnostics if d.level == "error"]
    assert err.code == "unit-mismatch" and "expected a pressure like 3bar" in err.message


def test_a_load_param_reads_as_its_kind():
    assert Loaded()._param_text("inlet") == "inlet: Pressure = 0.3MPa"
    assert Loaded()._param_text("push") == "push: Force = 10N"
    with pytest.raises(Exception, match="expected a stress"):
        Loaded(inlet=3 * mm)
    assert (1 * psi).value == pytest.approx(0.00689475729)


# --- the range ------------------------------------------------------------------------------------------------------


def test_a_range_steps_both_ends_in_its_starts_unit():
    r = parse_range("inlet=3bar..8bar", 6)
    assert r.texts == ("3bar", "4bar", "5bar", "6bar", "7bar", "8bar") and r.unit == "bar" and r.dim == "stress"
    assert parse_range("travel=-2.4mm..2.4mm", 3).xs == (-2.4, 0.0, 2.4)
    assert len(parse_range("a=0mm..1mm").texts) == 11
    assert parse_range("inlet=0.3MPa..8bar", 2).texts == ("0.3MPa", "0.8MPa")
    listed = parse_range("bolt=M3,M4,M5")
    assert listed.xs is None and listed.texts == ("M3", "M4", "M5")


@pytest.mark.parametrize("text, steps, says", [
    ("inlet", None, "KEY=START"), ("inlet=3..8bar", None, "with a unit"), ("a=3bar..3mm", None, "same kind"),
    ("a=3bar..3bar", None, "two different"), ("a=1mm..2mm", 1, "--steps is 2"), ("a=1mm,2mm", 5, "spaces a range"),
    ("a=1mm", None, "two or more"), ("a=1mm,M3", None, "mix"), ("a=1mm,2deg", None, "different kinds"),
])
def test_a_bad_range_is_refused(text, steps, says):
    with pytest.raises(SweepError, match=says) as err:
        parse_range(text, steps)
    assert err.value.code == "bad-sweep"


# --- a run ----------------------------------------------------------------------------------------------------------


def test_a_sweep_reads_each_probe_and_measure_at_each_step(project):
    out = run("parts/plate.py", project, parse_range("width=20mm..60mm", 3), measures=["volume(plate)"])
    by = {s.name: s for s in out["series"]}
    assert by["section"].values == pytest.approx([100, 200, 300]) and by["section"].unit == "mm²"
    assert by["stress"].values == pytest.approx([0.1, 0.05, 1 / 30]) and by["stress"].unit == "MPa"
    assert by["volume(plate)"].values == pytest.approx([2000, 4000, 6000]) and by["volume(plate)"].kind == "measure"
    assert all(st.ok is None and not st.errors for st in out["steps"])
    assert list(by) == ["section", "stress", "ratio", "volume(plate)"]


def test_checks_at_each_step_mark_where_they_fail(project):
    out = run("parts/plate.py", project, parse_range("width=40mm,60mm"), checks=True, only=["sec"])
    assert [st.ok for st in out["steps"]] == [True, False] and out["steps"][1].failed == ["narrow"]
    assert [s.name for s in out["series"]] == ["section"]
    assert csv_text(out).splitlines()[1:] == ["40,200,ok,", "60,300,1 failed,"]
    assert table_lines(out)[-1].endswith("1 failed")


def test_a_failing_probe_and_build_are_their_steps_errors(project):
    out = run("parts/plate.py", project, parse_range("width=60mm,70mm,-1mm"), measures=["bbox(plate)", "nope(x)"])
    first, second, third = out["steps"]
    assert {e["code"] for e in first.errors} == {"bad-sweep", "bad-expression"} or first.errors
    assert any(e["code"] == "probe-failed" and "too wide to read" in e["message"] for e in second.errors)
    ratio = next(s for s in out["series"] if s.name == "ratio")
    assert ratio.values[0] == pytest.approx(3) and ratio.values[1] is None  # the probes before the failure are kept
    assert third.errors and all(s.values[2] is None for s in out["series"])
    assert to_dict(out)["steps"][2]["errors"][0]["code"]


def test_the_cli_writes_the_table_json_and_chart(project, capsys):
    code = main(["sim", "parts/plate.py", "--root", str(project), "--sweep", "width=20mm..60mm", "--steps", "5",
                 "--checks", "--measure", "plate.mass", "-o", "load=20N"])
    text = capsys.readouterr()
    assert code == 0, text.err
    sim_dir = project / "out" / "sim"
    rows = list(csv.reader((sim_dir / "plate-width.csv").open()))
    assert rows[0][:3] == ["width (mm)", "section (mm²)", "stress (MPa)"] and rows[0][-2:] == ["checks", "errors"]
    assert [r[0] for r in rows[1:]] == ["20", "30", "40", "50", "60"] and rows[1][2] == "0.2"
    reply = json.loads((sim_dir / "plate-width.json").read_text())
    assert reply["schema"] == 1 and reply["values"][-1] == "60mm" and reply["steps"][-1]["ok"] is False
    assert (sim_dir / "plate-width.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert "<svg" in (sim_dir / "plate-width.svg").read_text()
    assert "step 5/5  width=60mm" in text.err and f"wrote {sim_dir / 'plate-width.png'}" in text.out


def test_the_cli_refuses_a_bad_range_and_a_swept_override(project, capsys):
    assert main(["sim", "parts/plate.py", "--root", str(project), "--sweep", "width=1..2"]) == 2
    assert main(["sim", "parts/plate.py", "--root", str(project), "--sweep", "width=1mm,2mm", "-o", "width=3mm"]) == 2
    assert "both swept and overridden" in capsys.readouterr().err


def test_the_cli_exits_1_when_a_step_failed(project, capsys):
    code = main(["sim", "parts/plate.py", "--root", str(project), "--sweep", "width=60mm,70mm", "--json", "--no-chart"])
    reply = json.loads(capsys.readouterr().out)
    assert code == 1 and reply["steps"][1]["errors"][0]["code"] == "probe-failed"
    assert not (project / "out" / "sim" / "plate-width.png").exists()


# --- the chart ------------------------------------------------------------------------------------------------------


def test_the_chart_has_a_panel_a_unit_and_shades_failed_steps(project):
    out = run("parts/plate.py", project, parse_range("width=40mm,60mm"), checks=True)
    _, h, items = chart.scene(out, "plate")
    units = [it.text for it in items if isinstance(it, chart.ChartText) and it.text in ("mm²", "MPa", "(no unit)")]
    assert units == ["mm²", "MPa", "(no unit)"] and h == chart.TOP + 3 * chart.PANEL_H + chart.BOTTOM
    bands = [it for it in items if isinstance(it, chart.Rect) and it.colour == chart.CRITICAL]
    assert len(bands) == 3 + 3  # the failed step's band on each panel, and its legend's swatch
    assert any(isinstance(it, chart.ChartText) and it.text == "checks fail at this step" for it in items)


def test_a_listed_sweep_is_a_categorical_axis(project):
    out = run("parts/plate.py", project, parse_range("width=20mm,40mm"))
    out = {**out, "xs": None}
    texts = [it.text for it in chart.scene(out, "plate")[2] if isinstance(it, chart.ChartText)]
    assert "20mm" in texts and "40mm" in texts
    assert chart.png(out, "plate")[:4] == b"\x89PNG"


@pytest.mark.parametrize("lo, hi", [(0, 1), (-2.4, 2.4), (1.38, 2.2), (5, 5), (1e-6, 3e-6), (-40, -10)])
def test_ticks_cover_the_range(lo, hi):
    ticks = chart.nice_ticks(lo, hi)
    assert ticks[0] <= lo and ticks[-1] >= hi and len(ticks) <= 12


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_a_reading_that_is_no_number_is_a_gap_in_the_line(bad):
    """#210: neither a point of the line nor a dot, and the readings beside it are drawn."""
    from types import SimpleNamespace as Row

    def drawn(values):
        out = {"key": "t", "unit": "mm", "xs": [1.0, 2.0, 3.0, 4.0], "steps": [Row(ok=True, errors=(), text="")] * 4,
               "series": [Row(name="gap", unit="mm", values=values)]}
        return chart.svg(out, "t"), chart.png(out, "t")

    assert drawn([1.0, 2.0, bad, 3.0]) == drawn([1.0, 2.0, None, 3.0])


def test_the_time_limit_bounds_each_step(project):
    """#110: `aicad sim` runs under --timeout, its clock restarted as each step starts its build."""
    from aicad.run_context import on_test_file

    started = []
    token = on_test_file.set(started.append)
    try:
        run("parts/plate.py", project, parse_range("width=20mm,30mm,40mm", None))
    finally:
        on_test_file.reset(token)
    assert started == ["parts/plate.py"] * 3
