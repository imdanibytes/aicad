"""W3 Task 9 (spec §7; Decisions 25 and 31): the outputs of a model with electrics, on `tests/w3_fixtures.Bay` (an
LRS-350-48 and two DM556Ts, two NEMA 23s, a D2HW roller switch set at assembly with its `trips`, a DLC32 on an
LRS-50-24): the fab pack's BOM rows (sourced from their spec's `origin`) and ferrules, the power table, the harness's
sockets, `GAPS.md` and the adjusted switch's step note."""
import csv
import json
import re

import pytest

from aicad import A, Assembly, build, mm
from aicad.cables.kernel.harness import electrics_records, harness, power_table
from aicad.kernel.export import export
from aicad.electrics.kernel.fab_electrics import electrics_gaps
from aicad.kernel.measure import circuits_for
from aicad.parts import Cable, cables_ok, electrics_ok
from aicad.cables.catalogue import FERRULE_05, CableSpec
from aicad.cables.cable import model_cables
from aicad.electrics.device_catalogue import socket
from tests.w3_fixtures import Bay, Load, Src


@pytest.fixture(scope="module")
def bay(tmp_path_factory):
    result = build(Bay(), deferred=True)
    assert result.ok, [c.message for c in result.checks if not c.passed]
    out = tmp_path_factory.mktemp("bay")
    for kind in ("fab", "cables"):
        reply = export(result, kind, out_dir=out)
        assert "error" not in reply, reply
    return out, result


def _rows(out):
    return json.loads((out / "fab" / "bom.json").read_text())["rows"]


def _table(path):
    """A power table's rows: the `#` line and blank lines dropped."""
    with open(path, newline="") as f:
        return [r for r in csv.reader(f, delimiter="\t") if r and not r[0].startswith("#")]


def test_the_bom_buys_the_supply_drivers_and_switch_and_the_actuator_comes_with_it(bay):
    out, _ = bay
    by = {r["designation"]: r for r in _rows(out)}
    for name, qty in (("LRS-350-48", 1), ("LRS-50-24", 1), ("DM556T", 2), ("D2HW_ROLLER", 1)):
        row = by[name]
        assert row["kind"] == "bought" and row["qty"] == qty, row
        assert row["source"].startswith("http"), row  # the spec's origin, not "your own (no source given)"
    case, actuator = by["D2HW_ROLLER"], by["D2HW_ROLLER actuator"]
    assert actuator["comes_with"] == f"{case['id']} D2HW_ROLLER", actuator
    assert actuator["source"] == case["source"]
    gaps = (out / "fab" / "GAPS.md").read_text()
    assert "no source for this bought part" not in gaps, gaps


def test_the_ferrules_chosen_by_core_are_bought(bay):
    out, result = bay
    expected = 0
    for cable in model_cables(result.built.part):
        for i in (0, 1):
            term = cable.terminal_at(i)
            if term is not None and term.name == "FERRULE_05":
                expected += cable.spec.cores  # a ferrule on each core
    assert expected == 28
    for path in (out / "fab" / "cuts.tsv", out / "cables" / "bay.cuts.tsv"):
        assert re.search(rf"^FERRULE_05\t{expected}\tferrules$", path.read_text(), re.M), path


def test_the_power_table_has_each_supply_and_load_with_its_source(bay):
    out, result = bay
    rows = _table(out / "fab" / "power.tsv")
    assert (out / "fab" / "power.tsv").read_bytes() == (out / "cables" / "bay.power.tsv").read_bytes()
    heads = [i for i, r in enumerate(rows) if r[0] == "supply"]
    assert len(heads) == 2 and rows[heads[0]][4] == "derated at 40°C"  # a block per supply
    walk = circuits_for(result.built.part)
    psu = result.built.part.psu
    draw = walk.draw(psu.dc_out).amps.value
    supply = rows[heads[0] + 1]
    assert supply[:4] == ["psu", "dc_out", "48V", "7.3A"] and supply[4].startswith("7.3A")
    assert float(supply[5].rstrip("A")) == pytest.approx(draw, abs=0.01)
    assert "20% margin: passes" in supply[6] and "Mean Well's 70%" in supply[6] and supply[7]
    loads = rows[heads[0] + 3:heads[0] + 6]
    assert [r[0] for r in loads] == ["drv0", "drv1", "total"]
    assert all(r[1] == "dc_in" and r[5] for r in loads[:2])  # each load has its source
    assert sum(float(r[3].rstrip("A")) for r in loads[:2]) == pytest.approx(draw, abs=0.02)
    assert float(loads[2][3].rstrip("A")) == pytest.approx(draw, abs=0.01)
    other = rows[heads[1] + 1]
    assert other[:3] == ["psu24", "dc_out", "24V"]
    assert rows[heads[1] + 3][3] == "not found"  # the DLC32's draw is unpublished: listed, not counted
    # W3 fix batch 11 (Task 9 review I4): its only load has no figure, so the row never says it passes
    assert other[5] == "0A (not counted (1, no figure))", other
    assert "passes" not in other[6] and "draw unknown: 1 load not counted" in other[6], other


def test_a_hot_bay_derates_the_table_by_the_checks_own_ambient():
    """The table reads the ambient `electrics_ok` ran at: at 60°C the LRS-350-48's curve (read by eye) gives 80%,
    5.84A of its 7.3A, and the draw is held against that."""
    class Hot(Bay):
        ambient = 60

    result = build(Hot(), deferred=True)
    rows = _table_text(power_table("bay", circuits_for(result.built.part), electrics_records(result)))
    head = next(r for r in rows if r[0] == "supply")
    assert head[4] == "derated at 60°C"
    supply = rows[rows.index(head) + 1]
    assert supply[4].startswith("5.84A (derating curve at 60C"), supply[4]
    assert supply[6].startswith("64%"), supply[6]  # 3.75 of 5.84


def _table_text(text):
    return [r for r in csv.reader(text.splitlines(), delimiter="\t") if r and not r[0].startswith("#")]


def test_the_harness_names_ports_and_counts_socket_poles(bay):
    """W5: a landed port's connector has its own pins (the LRS-350's dc_out: its six of the barrier's nine), its
    socket and poles said."""
    out, _ = bay
    connectors = json.loads((out / "cables" / "bay.harness.yml").read_text())["connectors"]
    assert connectors["bay.psu.dc_out"]["pincount"] == 6  # the LRS-350's V- x3, V+ x3 on its nine-position barrier
    assert connectors["bay.psu.dc_out"]["pinlabels"] == ["-V(1)", "-V(2)", "-V(3)", "+V(1)", "+V(2)", "+V(3)"]
    assert connectors["bay.psu24.dc_out"]["pinlabels"] == ["-V", "+V"]
    assert connectors["bay.drv0.dc_in"]["pinlabels"] == ["+V", "GND"]
    assert connectors["bay.psu.dc_out"]["notes"].startswith("MW_BARRIER: 9 poles, this port's 6 pins")
    assert {"bay.drv0.motor", "bay.drv1.dc_in"} <= set(connectors)  # a driver's ports, a supply's and its loads


def test_cables_sharing_a_socket_take_their_own_pins(bay):
    """Task 9 review I1, I2: two 4-core feeds off the LRS-350's barrier each land a DC pair (Decision 7, the rule
    `cables_ok`'s conductors link counts), 4 cores in all, never both on one pin. W5: on the strip's own pins, each
    feed on the V- and V+ with the fewest cores so far, its other two cores spare."""
    out, _ = bay
    harness = json.loads((out / "cables" / "bay.harness.yml").read_text())
    assert harness["connectors"]["bay.psu.dc_out"]["notes"] == (
        "MW_BARRIER: 9 poles, this port's 6 pins, as its part lists them: bay.feed0 core 1 on -V(1), core 2 on "
        "+V(1); bay.feed1 core 1 on -V(2), core 2 on +V(2)")
    at = {next(iter(c[1])): c for c in harness["connections"]}
    assert at["bay.feed0"] == [{"bay.psu.dc_out": [1, 4]}, {"bay.feed0": [1, 2]}, {"bay.drv0.dc_in": [2, 1]}]
    assert at["bay.feed1"] == [{"bay.psu.dc_out": [2, 5]}, {"bay.feed1": [1, 2]}, {"bay.drv1.dc_in": [2, 1]}]
    assert harness["cables"]["bay.feed0"]["notes"] == (
        "core 3 spare: cut back and insulated at both ends; core 4 spare: cut back and insulated at both ends")


def test_the_harness_without_poles_counts_the_cores():
    got = {n: type("I", (), {"value": v, "provenance": "declared"})() for n, v in {
        "cores": 4, "pins": "", "port a": "m.a", "port b": "m.b", "terminal a": "", "terminal b": "", "given": "",
        "cut": type("Q", (), {"value": 100.0})(), "spec": "X", "shielded": False, "mm2": "", "colors": ""}.items()}
    one = harness("m", {"m.c": got})["connectors"]["m.a"]
    assert one["pincount"] == 4
    assert harness("m", {"m.c": got}, {"m.a": ("BLK", 9)})["connectors"]["m.a"]["pincount"] == 9


def _record(port_a, port_b, cores=4):
    return {n: type("I", (), {"value": v, "provenance": "declared"})() for n, v in {
        "cores": cores, "pins": "", "port a": port_a, "port b": port_b, "terminal a": "", "terminal b": "",
        "given": "", "cut": type("Q", (), {"value": 100.0})(), "spec": "X", "shielded": False, "mm2": "",
        "colors": ""}.items()}


def test_a_socket_sums_what_lands_and_says_when_its_pins_cant_be_drawn():
    """Task 9 review I1, I2: each cable at a socket takes its own pins, the note sums them; where the cores outnumber
    the poles (two to a pole), which share one is the builder's, so that end is not drawn and both notes say so."""
    records = {"m.c1": _record("m.s", "m.b1"), "m.c2": _record("m.s", "m.b2")}
    got = harness("m", records, {"m.s": ("BLK", 9, {"m.c1": 4, "m.c2": 4})})
    assert got["connectors"]["m.s"]["notes"] == ("BLK: 9 poles, 8 used by the cores landed: m.c1 on pins 1-4; m.c2 "
                                                 "on pins 5-8")
    assert got["connections"][1] == [{"m.s": [5, 6, 7, 8]}, {"m.c2": [1, 2, 3, 4]}, {"m.b2": [1, 2, 3, 4]}]
    over = harness("m", records, {"m.s": ("BLK", 6, {"m.c1": 4, "m.c2": 4})})
    assert "6 poles, 8 cores landed" in over["connectors"]["m.s"]["notes"]
    assert "not drawn" in over["connectors"]["m.s"]["notes"]
    assert over["connections"][0] == [{"m.c1": [1, 2, 3, 4]}, {"m.b1": [1, 2, 3, 4]}]  # no false mapping
    assert "its end at m.s is not drawn" in over["cables"]["m.c1"]["notes"]


def test_gaps_lists_each_unrated_link_and_the_mains(bay):
    out, _ = bay
    gaps = (out / "fab" / "GAPS.md").read_text()
    for line in ("feed0", "feed1", "BLOCK_508_DEVICE at drv0.dc_in", "DC_JACK_55_21 at board.dc_in"):  # the unrated links
        assert line in gaps, line
    for port in ("psu.ac_in", "psu24.ac_in"):
        assert re.search(rf"\| {re.escape(port)} \| not checked: mains", gaps), port


class _NoSection(Assembly):
    """A source and a load on a cable whose core section nobody published: its terminals' fit is not read."""

    def build(self):
        self.src = Src()
        self.load = Load(amps=1 * A).at(300 * mm, 0 * mm, 0 * mm)
        self.cable = Cable(NO_SECTION, ends=(self.src.dc_out, self.load.dc_in), terminals=(FERRULE_05, FERRULE_05))

    def checks(self):
        yield from cables_ok(self)
        yield from electrics_ok(self)


NO_SECTION = CableSpec("FIX_NOSECTION", od=5 * mm, cores=2, k_moving=7.5, k_fixed=4, source="the test's own cable")


def test_gaps_lists_each_unread_fit():
    result = build(_NoSection(), deferred=True)
    [fit] = [g for g in electrics_gaps(result) if "fit not read" in g.what]
    assert "section is unpublished" in fit.what and "mm2=" in fit.fill, fit


def test_an_unread_fit_is_read_from_the_links_fields_not_its_words(monkeypatch):
    """The Task 10 review's Minor 2: `unread_fits` keys on `wire_read`, as `_link_gap` does, so a reworded basis cannot
    drop a GAPS.md line (fail closed): with every basis blanked the line stays, and its fix still names the section."""
    import dataclasses

    import aicad.electrics.links as lk_mod

    result = build(_NoSection(), deferred=True)
    before = [g for g in electrics_gaps(result) if "FERRULE_05" in g.what and "terminal" in g.what]
    real = lk_mod.links
    monkeypatch.setattr(lk_mod, "links", lambda *a, **k: [dataclasses.replace(x, basis="") for x in real(*a, **k)])
    after = [g for g in electrics_gaps(result) if "FERRULE_05" in g.what and "terminal" in g.what]
    assert before and len(after) == len(before), (before, after)
    assert all("mm2=" in g.fill for g in after), after


def test_an_adjusted_switch_gets_its_step_note(bay):
    out, _ = bay
    lines = (out / "fab" / "build-order.md").read_text().splitlines()
    [at] = [i for i, line in enumerate(lines) if re.match(r"\d+\. sw \(", line)]
    assert "set sw at assembly" in lines[at + 1] and lines[at + 1].startswith("    - note: "), lines[at:at + 2]
    assert "103.25" in lines[at + 1] and "t = 0.5mm" in lines[at + 1]
    # Decision 25 (Task 9 review M3): the trip as the distance past the travel's end, checked with a meter
    assert re.search(r"with the axis [\d.]+mm past the travel's end", lines[at + 1]), lines[at + 1]
    assert "with a meter" in lines[at + 1]


class _Unchecked(Bay):
    """The `Bay` with `cables_ok` and no `electrics_ok`."""

    def checks(self):
        yield from super(Bay, self).checks()
        yield from cables_ok(self)


def test_a_model_that_never_calls_electrics_ok_gets_no_assumed_power_table(tmp_path):
    """Task 9 review I3: no electrics_ok, no ambient or margin declared: power.tsv is one line saying so, never a
    table at 40°C that "passes"."""
    result = build(_Unchecked(), deferred=True)
    assert result.ok, [c.message for c in result.checks if not c.passed]
    assert not electrics_records(result)
    reply = export(result, "fab", out_dir=tmp_path)
    assert "error" not in reply, reply
    text = (tmp_path / "fab" / "power.tsv").read_text()
    assert text.count("\n") == 1 and re.match(r"# \S+: no power table: electrics_ok checks none", text), text
    assert "psu.dc_out" in text and "psu24.dc_out" in text and "passes" not in text and "40" not in text
    assert "no power table" in (tmp_path / "fab" / "README.md").read_text()


class _Tight(Assembly):
    """A 10A source (no supply row: its own figure) and a 7.5A load: 75%, inside the 20% margin, over Mean Well's
    70%."""

    def build(self):
        self.src = Src()
        self.load = Load(amps=7.5 * A).at(300 * mm, 0 * mm, 0 * mm)
        self.cable = Cable("CF9_4X05", ends=(self.src.dc_out, self.load.dc_in))

    def checks(self):
        yield from electrics_ok(self)


def test_mean_wells_70_percent_can_be_over_where_the_margin_passes():
    """The spec's own example row (§7): the 20% margin passes, Mean Well's 70% load does not."""
    result = build(_Tight(), deferred=True)
    rows = _table_text(power_table("m", circuits_for(result.built.part), electrics_records(result)))
    supply = rows[1]
    assert supply[5] == "7.5A" and supply[6] == "75% (20% margin: passes; Mean Well's 70%: over)", supply


def test_a_model_without_a_supply_writes_no_power_table(tmp_path):
    from tests.w3_fixtures import w1_motor_to_tray

    class Plain(type(w1_motor_to_tray())):
        def checks(self):
            yield from cables_ok(self)

    result = build(Plain(), deferred=True)
    assert power_table("m", circuits_for(result.built.part), {}) == ""
