"""`aicad export --format cables` (W1 spec §7) and `export --no-checks` (Decision 28): the cut list and the WireViz
harness read from `cables_ok`'s records, the refusals, and the CLI and MCP surface. A project: a NEMA 17 on a
carriage, its stock lead (LEAD_17HS19: 1000mm, its colours and pins sourced) to a junction, a CF10_4X05C from there
through an IGUS_08_30_R48 to a ferrule on the base."""
import json
import shutil

import pytest

from aicad.cli import main
from aicad.core.units import mm
from aicad.kits.wiring.kernel.harness import yaml_text
from aicad.kernel.export import export
from aicad.project import build_file

RIG = '''from dataclasses import replace

from aicad import Assembly, Box, Datum, Length, Part, mm
from aicad.kits import mech
from aicad.kits.cnc import DragChain, chain_data
from aicad.kits.wiring import FERRULE_05, JST_VH, Cable, cables_ok
from aicad.kits.mech import Nema

LEAD = Nema(17, lead="LEAD_17HS19").record().lead_frame.at  # the lead port in the motor's own frame


class Base(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        # W1 fix batch 3 (seated): the terminal's block, the port 5mm off its face (in the FERRULE_05's 11mm)
        self.block = Box(10 * mm, 20 * mm, 40 * mm).at(-160 * mm, 0 * mm, 0 * mm)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, 30 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Carriage(Part):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
        # W1 fix batch 3 (seated): an arm back from the plate and a hanger down beside the junction, 5mm off it (in
        # the JST_VH's 10mm), clear of the cables through it along x
        self.arm = Box(100 * mm, 10 * mm, 10 * mm).at(-110 * mm, -10 * mm, 200 * mm)
        self.hanger = Box(10 * mm, 10 * mm, 45 * mm).at(-150 * mm, -10 * mm, 155 * mm)
        self.j_frame = Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal="+x")
        self.port("j", self.j_frame, hardware=JST_VH)


class SideBase(Base):
    def build(self):
        super().build()
        self.post = Box(20 * mm, 20 * mm, 25 * mm).at(50 * mm, 140 * mm, 0 * mm)  # W1 fix batch 3: 5mm under k
        self.k_frame = Datum.frame(at=(50 * mm, 140 * mm, 30 * mm), normal="+z")
        self.port("k", self.k_frame)


class SideCarriage(Carriage):
    def build(self):
        super().build()
        # W1 fix batch 3 (seated): an arm out from the plate and a drop behind k, 5mm off it
        self.side_arm = Box(10 * mm, 55 * mm, 10 * mm).at(0 * mm, 67.5 * mm, 200 * mm)
        self.drop = Box(10 * mm, 10 * mm, 45 * mm).at(0 * mm, 90 * mm, 155 * mm)
        self.k_frame = Datum.frame(at=(0 * mm, 100 * mm, 160 * mm), normal="+y")
        self.port("k", self.k_frame)


class Unchecked(Assembly):
    pos: Length = 0 * mm
    chain_name = "IGUS_08_30_R48"
    z_length = None  # a length z is already cut to
    clamps = ("bracket", "bracket")
    base_kind, carriage_kind = Base, Carriage

    def build(self):
        spec = chain_data.drag_chain(self.chain_name)
        h = 2 * spec.r.value + spec.outer_h.value / 2
        self.base = self.base_kind()
        self.chain = DragChain(spec=spec, stroke=300 * mm, position=self.pos, separator=1.5 * mm, tray=self.base,
                               clamps=self.clamps)
        self.carriage = self.carriage_kind().at(self.pos, 0 * mm, (h - 160) * mm)
        self.motor = Nema(17, lead="LEAD_17HS19").at(self.pos + (-250 - LEAD[0]) * mm, (100 - LEAD[1]) * mm,
                                                     (h - LEAD[2]) * mm)
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=self.pos,
                                chains=[self.chain], carried=[self.motor])
        self.lead = Cable("LEAD_17HS19", ends=(self.motor.lead, self.carriage.j))
        self.z = Cable("CF10_4X05C", ends=(self.carriage.j, self.base.t), via=[self.chain],
                       length=None if self.z_length is None else self.z_length * mm)
        self.port("travel", self.slide)


class Rig(Unchecked):
    def checks(self):
        yield from cables_ok(self, by=[self.slide])


class Given(Rig):
    z_length = 2000.0


class HousedBase(Base):
    """The base's terminal a 3-pin JST VH (the catalogue's JST_VH gives no pin count: its sizes run 2 to 16)."""

    def build(self):
        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.block = Box(10 * mm, 20 * mm, 40 * mm).at(-160 * mm, 0 * mm, 0 * mm)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, 30 * mm), normal="+x")
        self.port("t", self.t_frame, hardware=replace(JST_VH, pins=3))


class Housed(Rig):
    base_kind = HousedBase


class Unclamped(Rig):
    clamps = (None, "bracket")  # warns cable-clamp: the header names the line


class Sided(Rig):
    """A third cable straight across the slide: its span changes with it, so its row has poses and a bound."""

    base_kind, carriage_kind = SideBase, SideCarriage

    def build(self):
        super().build()
        self.side = Cable("CF9_4X05", ends=(self.carriage.k, self.base.k))


class Outer(Assembly):
    """The rig as a sub-assembly checking its own cables, and a root checking them again: written once."""

    def build(self):
        self.rig = Rig()

    def checks(self):
        yield from cables_ok(self, by=[self.rig.travel])


class NoBy(Unchecked):
    def checks(self):
        yield from cables_ok(self, by=[])  # refused at the call: the slide moves both cables' ends


class Tight(Rig):
    chain_name = "IGUS_08_10_R25"  # CF10_4X05C needs R35: bend fails


class Bare(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
'''
# WireViz 0.4.1's syntax.md (2024-07-13): the keys aicad writes, each documented there
WIREVIZ_KEYS = {"top": {"metadata", "options", "connectors", "cables", "connections"},
                "metadata": {"title", "notes"},
                "connector": {"type", "pincount", "pinlabels", "notes"},
                "cable": {"wirecount", "gauge", "length", "shield", "type", "colors", "notes"}}


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = tmp_path_factory.mktemp("w1_export")
    (root / "project.toml").write_text("")
    (root / "parts").mkdir()
    (root / "parts" / "rig.py").write_text(RIG)
    return root


@pytest.fixture(scope="module")
def written(project):
    result = build_file("parts/rig.py:Rig", root=project)
    out = export(result, "cables")
    assert "error" not in out, out
    return result, out, project / "out" / "cables"


def _records(result) -> dict:
    return {i["value"]: {j.name: j.value for j in c.inputs} for c in result.checks
            for i in [x.to_dict() for x in c.inputs if x.name == "cable"] if any(x.name == "cut" for x in c.inputs)}


def test_it_writes_the_cut_list_and_the_harness(written):
    result, out, folder = written
    # W5: the motor's lead has pins, so the export writes its wiring.md too
    assert [f["path"] for f in out["files"]] == [str(folder / "rig.cuts.tsv"), str(folder / "rig.harness.yml"),
                                                 str(folder / "rig.wiring.md")]
    assert out["format"] == "cables" and out["failed_checks"] == [] and "wireviz" in out


def test_a_row_per_cable_with_its_terms(written):
    """Spec §7: each term with its provenance, L_cut and its band, the poses, the marks, g/m and weight."""
    result, _, folder = written
    lines = (folder / "rig.cuts.tsv").read_text().splitlines()
    # W1 fix batch 4 (final review m8): no milestone's name in what a builder reads
    # W3: the current rule reads the conductor too: the 17HS19's stock lead (an assumed AWG 24: 1.74A at 40°C) under
    # its 2A winding warns (W3 Task 2's carry-over (a))
    assert lines[0].startswith("# rig: cut list: lengths from cables_ok's records") and \
        lines[1] == "# warnings: cable-current at rig: cables_ok(lead): current", lines[1]
    assert "W1" not in (folder / "rig.cuts.tsv").read_text() + (folder / "rig.harness.yml").read_text()
    head = lines[2].split("\t")
    rows = {r.split("\t")[0]: dict(zip(head, r.split("\t"))) for r in lines[3:5]}
    records = _records(result)
    assert rows["rig.z"]["cut mm"] == f"{records['rig.z']['cut'].value:g}"  # each by its full path, as export's
    z = rows["rig.z"]
    assert (z["spec"], z["cores"], z["mm2"], z["od mm"]) == ("CF10_4X05C", "4", "0.5", "7 (sourced)")
    assert z["end a"] == "JST_VH" and z["end a mm"] == "10 (typical)" and z["end b mm"] == "11 (sourced)"
    assert z["slack"] == "0.05 (typical)" and z["band mm"] == "51" and z["g/m"] == "68"
    assert z["clamp marks from end a"].startswith("chain.moving 167.5mm; chain.fixed ")
    lead = rows["rig.lead"]  # the 17HS19's own 1000mm lead: not cut
    assert lead["end a mm"] == "0 (none: its lead starts there)" and lead["chain mm"] == "0" and \
        lead["worst pose"] == "as built"  # W1 fixes (task 7 minor 2): "measured" is no provenance the spec has
    assert lead["od mm"] == "4 (typical)" and lead["slack"] == "" and lead["loop mm"] == "0"  # a lead's od: typical
    assert lead["cut mm"] == "1000 (stock: not cut)" and lead["band mm"] == ""


def test_the_to_buy_and_chains_blocks(written):
    result, _, folder = written
    text = (folder / "rig.cuts.tsv").read_text()
    records = _records(result)
    buy = text.split("# to buy\n")[1].split("\n\n")[0].splitlines()
    assert buy[0] == "item\tquantity\tunit"
    z = records["rig.z"]  # W1 fixes (task 7 minor 3): its cut and its A-620 band, which a cut may come out long by
    assert f"CF10_4X05C\t{round((z['cut'].value + z['band'].value) / 1000, 2):g}\tm" in buy
    assert "JST_VH\t2\tterminals" in buy and "FERRULE_05\t4\tferrules" in buy  # W1 fixes: one on each of 4 cores
    assert not any(b.startswith("LEAD_17HS19") for b in buy)
    assert "# not bought by the metre: rig.lead (LEAD_17HS19, 1000mm stock lead)" in text
    chains = text.split("# chains\n")[1].splitlines()
    assert chains[1] == "rig.chain\tIGUS_08_30_R48\t| CF10_4X05C |\tCF10_4X05C 8mm\t1.5mm\t9%"


def test_the_harness_is_wirevizs_keys_straight_through(written):
    """Spec §7: a connector per end port (the junction one, with two cables), a cable per Cable, pin i to wire i;
    the 17HS19's lead with its sourced colours and pin labels; only keys WireViz 0.4.1 documents."""
    result, _, folder = written
    harness = json.loads((folder / "rig.harness.yml").read_text())
    assert set(harness) == WIREVIZ_KEYS["top"] and set(harness["metadata"]) <= WIREVIZ_KEYS["metadata"]
    assert set(harness["connectors"]) == {"rig.motor.lead", "rig.carriage.j", "rig.base.t"}
    assert all(set(c) <= WIREVIZ_KEYS["connector"] for c in harness["connectors"].values())
    assert all(set(c) <= WIREVIZ_KEYS["cable"] for c in harness["cables"].values())
    # W5: the lead lands on the junction's pins by its own (LEAD_17HS19's BK is A+), core by core; the junction's
    # pins are numbered, as its terminal's are
    assert harness["connectors"]["rig.carriage.j"] == {
        "pincount": 4, "type": "JST_VH", "pinlabels": ["1", "2", "3", "4"],
        "notes": "4 pins, as its part lists them: rig.lead core 1 on 1, core 2 on 2, core 3 on 3, core 4 on 4; rig.z "
                 "core 1 on 1, core 2 on 2, core 3 on 3, core 4 on 4"}
    assert harness["connectors"]["rig.motor.lead"]["pinlabels"] == ["BK", "GN", "RD", "BU"]
    lead, z = harness["cables"]["rig.lead"], harness["cables"]["rig.z"]
    assert lead["colors"] == ["BK", "GN", "RD", "BU"] and "gauge" not in lead and lead["length"] == 1.0
    assert z == {"wirecount": 4, "length": _records(result)["rig.z"]["cut"].value / 1000, "type": "CF10_4X05C",
                 "shield": True, "gauge": "0.5 mm2", "notes": "its end at rig.base.t has no pins: drawn straight "
                                                              "through"}
    assert harness["connections"][1] == [{"rig.carriage.j": [1, 2, 3, 4]}, {"rig.z": [1, 2, 3, 4]},
                                         {"rig.base.t": [1, 2, 3, 4]}]
    assert '"connections": [\n    [\n      {\n        "rig.motor.lead": [1, 2, 3, 4]' in \
        (folder / "rig.harness.yml").read_text()  # a list of numbers on one line


def test_the_harness_reads_a_housings_pins_and_cuts_back_a_core_it_has_none_for(project, tmp_path):
    """Cable-probe b, stuck point 10: every connector was written pincount 4, a 3-pin JST XH too. A terminal's pins
    where it gives them (a 3-pin JST XH: 3), else one per core used, said in its notes; a 4-core cable on a 3-pin
    housing lands three cores, the 4th cut back at both ends, said on the cable."""
    out = export(build_file("parts/rig.py:Housed", root=project), "cables", out_dir=tmp_path)
    assert "error" not in out, out
    harness = json.loads((tmp_path / "cables" / "housed.harness.yml").read_text())
    # W5: the cable lands on the junction's four pins (the lead's four cores there), so its 4th core reaches the
    # junction and is cut back at the 3-pin housing only
    assert harness["connectors"]["housed.base.t"] == {
        "pincount": 3, "type": "JST_VH",
        "notes": "no pins in the model: each core on its own pin, straight through (its terminal's 3 pins)"}
    assert harness["connections"][1] == [{"housed.carriage.j": [1, 2, 3]}, {"housed.z": [1, 2, 3]},
                                         {"housed.base.t": [1, 2, 3]}]
    assert harness["connections"][2] == [{"housed.carriage.j": [4]}, {"housed.z": [4]}]
    assert harness["cables"]["housed.z"]["notes"].startswith(
        "core 4's end at housed.base.t is not drawn: its terminal takes 3 pins (cut it back there)")
    assert harness["connectors"]["housed.carriage.j"]["pincount"] == 4  # the lead's four cores land there
    assert all(set(c) <= WIREVIZ_KEYS["connector"] for c in harness["connectors"].values())


@pytest.mark.skipif(shutil.which("wireviz") is None, reason="wireviz is not on PATH (pipx install wireviz)")
def test_wireviz_draws_it(written):
    _, out, folder = written
    assert out["wireviz"]["ran"], out["wireviz"]["message"]
    assert (folder / "rig.harness.svg").is_file() and (folder / "rig.harness.bom.tsv").is_file()


def test_yaml_text_is_json():
    value = {"a": [1, 2], "b": [[{"c": [3]}]], "d": {}}
    assert json.loads(yaml_text(value)) == value


@pytest.mark.parametrize("target, words", [
    ("Bare", "no Cable to cut: bare declares none"),
    ("Unchecked", "unchecked declares 2 Cables and checks none: add yield from cables_ok(self, by=[...]) (the "
                  "motions that move them) in Unchecked.checks()"),
])
def test_refusals(project, target, words):
    out = export(build_file(f"parts/rig.py:{target}", root=project), "cables")
    assert out["error"]["code"] == "bad-export-args" and words in out["error"]["message"], out


def test_a_cables_ok_refused_at_its_call_blocks_the_export(project, tmp_path):
    """W1 fixes (task 7 review 1, Decision 37): a cables_ok refused at its call leaves no record; it was answered
    "checks none: add yield from cables_ok(...)", a call already there; now it is export-blocked with its line."""
    out = export(build_file("parts/rig.py:NoBy", root=project), "cables", out_dir=tmp_path)
    assert out["error"]["code"] == "export-blocked" and "no_by.cables_ok: cables_ok: lead's lead moves with " \
        "carriage's motion, which by= does not list" in out["error"]["message"], out
    assert not (tmp_path / "cables").exists()


def test_a_wireviz_that_cannot_run_leaves_the_files_written(project, tmp_path, monkeypatch):
    """W1 fixes (task 7 minor 5): a wireviz that times out was export-failed though both files were written; it is
    reported as not run, as a failing wireviz is."""
    import subprocess

    from aicad.kits.wiring.kernel import harness as cable_export

    def hang(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 120)

    monkeypatch.setattr(cable_export.shutil, "which", lambda name: "/usr/local/bin/wireviz")
    monkeypatch.setattr(cable_export.subprocess, "run", hang)
    out = export(build_file("parts/rig.py:Rig", root=project), "cables", out_dir=tmp_path)
    assert "error" not in out and len(out["files"]) == 3 and out["wireviz"]["ran"] is False, out
    assert "wireviz could not run on" in out["wireviz"]["message"] and "TimeoutExpired" in out["wireviz"]["message"]


def test_a_wireviz_that_fails_says_the_files_are_written_and_how_to_see_why(project, tmp_path, monkeypatch):
    """W1 fix batch 4 (final review m10): "wireviz failed on ...: <stderr>" said nothing to do."""
    import subprocess

    from aicad.kits.wiring.kernel import harness as cable_export

    monkeypatch.setattr(cable_export.shutil, "which", lambda name: "/usr/local/bin/wireviz")
    monkeypatch.setattr(cable_export.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a[0], 1, "", "KeyError: 'pincount'"))
    out = export(build_file("parts/rig.py:Rig", root=project), "cables", out_dir=tmp_path)
    harness = tmp_path / "cables" / "rig.harness.yml"
    assert out["wireviz"]["ran"] is False and out["wireviz"]["message"] == (
        f"wireviz failed on {harness}: KeyError: 'pincount'; the cut list and the harness are written: run wireviz "
        f"{harness} to see why"), out["wireviz"]


def test_an_unknown_format_is_named_as_given(project):
    """W1 fix batch 4 (final review m5): the refusal printed the value's repr (Quantity(value=5.0, dim='length'))."""
    out = export(build_file("parts/rig.py:Rig", root=project), 5 * mm)
    assert out["error"]["message"].startswith("unknown export format 5mm; use one of"), out


def test_part_and_each_are_refused(project):
    """Decision 37: --format cables writes the whole model's cables."""
    result = build_file("parts/rig.py:Rig", root=project)
    for kwargs in ({"part": "carriage"}, {"each": True}):
        out = export(result, "cables", **kwargs)
        assert out["error"]["code"] == "bad-export-args" and "drop --part and --each" in out["error"]["message"]


def test_an_unchecked_build_is_refused_whatever_its_format_spelling(project):
    """W1 fixes (task 7 minor 4): the refusal was the action's alone and case-sensitive ("CABLES" got through to the
    misleading "checks none"); export_cables refuses a build that skipped its checks itself."""
    out = export(build_file("parts/rig.py:Rig", root=project, checks=False), "CABLES")
    assert out["error"]["code"] == "bad-export-args" and "drop --no-checks" in out["error"]["message"], out


def test_a_cable_given_its_length_is_not_cut_and_not_bought(project, tmp_path):
    """Decision 32 and W1 fixes (task 7 minor 7): a length= cable's row says given, its band blank, its weight its
    2000mm; it is not bought by the metre; WireViz gets its 2m."""
    out = export(build_file("parts/rig.py:Given", root=project), "cables", out_dir=tmp_path)
    assert "error" not in out, out
    text = (tmp_path / "cables" / "given.cuts.tsv").read_text()
    head = text.splitlines()[2].split("\t")
    z = dict(zip(head, next(r for r in text.splitlines() if r.startswith("given.z\t")).split("\t")))
    assert z["cut mm"] == "2000 (given: not cut)" and z["band mm"] == "" and z["slack"] == "" and \
        z["weight g"] == "136"
    assert "given.z (CF10_4X05C, 2000mm given length=)" in text and "\nCF10_4X05C\t" not in text
    assert json.loads((tmp_path / "cables" / "given.harness.yml").read_text())["cables"]["given.z"]["length"] == 2.0


def test_a_sampled_row_has_its_poses_and_bound(project, tmp_path):
    """Spec §7 (task 7 minor 7): a span the slide changes is worst at a stroke's end, named as an override, with its
    0.5mm bound and its shortest pose."""
    out = export(build_file("parts/rig.py:Sided", root=project), "cables", out_dir=tmp_path)
    assert "error" not in out, out
    lines = (tmp_path / "cables" / "sided.cuts.tsv").read_text().splitlines()
    side = dict(zip(lines[2].split("\t"), next(r for r in lines if r.startswith("sided.side\t")).split("\t")))
    assert side["worst pose"] == "-o pos=-150mm" and side["bound mm"] == "0.5" and \
        side["shortest pose"].startswith("-o pos=")


def test_the_header_names_each_warnings_line(project, tmp_path):
    """W1 fixes (task 7 minor 1): "cable-clamp at unclamped" named only the checking assembly; it names the line."""
    out = export(build_file("parts/rig.py:Unclamped", root=project), "cables", out_dir=tmp_path)
    assert "error" not in out, out
    header = (tmp_path / "cables" / "unclamped.cuts.tsv").read_text().splitlines()[1]
    assert header == ("# warnings: cable-current at unclamped: cables_ok(lead): current; cable-clamp at unclamped: "
                      "cables_ok(z): strain"), header  # W3: the lead's conductor under its 2A (see above)


def test_a_cable_two_cables_ok_check_is_written_once(project, tmp_path):
    """Spec §7 (task 7 minor 7): the rig's own cables_ok and the root's both record its cables: a row each."""
    out = export(build_file("parts/rig.py:Outer", root=project), "cables", out_dir=tmp_path)
    assert "error" not in out, out
    rows = [r.split("\t")[0] for r in (tmp_path / "cables" / "outer.cuts.tsv").read_text().split("\n\n")[0]
            .splitlines()[3:]]
    assert rows == ["outer.rig.lead", "outer.rig.z"]


def test_a_failing_cables_ok_writes_nothing(project, tmp_path):
    out = export(build_file("parts/rig.py:Tight", root=project), "cables", out_dir=tmp_path)
    assert out["error"]["code"] == "export-blocked" and "cables_ok fails, so no cut list" in out["error"]["message"]
    assert "tight.cables_ok(z): bend" in out["error"]["message"] and not (tmp_path / "cables").exists()


def test_the_cli(project, monkeypatch, capsys):
    monkeypatch.chdir(project)
    assert main(["export", "parts/rig.py:Rig", "--format", "cables"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith(f"wrote {project / 'out' / 'cables' / 'rig.cuts.tsv'}  ")
    assert lines[-1].startswith("wireviz ")
    assert main(["export", "parts/rig.py:Rig", "--format", "cables", "--no-checks"]) == 1
    assert "error: bad-export-args: --format cables reads cables_ok's records" in capsys.readouterr().out


def test_no_checks_skips_them_for_a_geometry_format(project, monkeypatch, capsys):
    """Decision 28: the baseline probe's STEP waited six minutes on the router's checks."""
    monkeypatch.chdir(project)
    assert main(["export", "parts/rig.py:Rig", "--format", "step", "--no-checks", "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert reply["build"]["checked"] is False and reply["files"][0]["path"].endswith("rig.step")
    assert main(["export", "parts/rig.py:Rig", "--format", "step", "--json"]) == 0
    assert "checked" not in json.loads(capsys.readouterr().out)["build"]  # said only when they did not run


def test_no_checks_says_none_ran(project, monkeypatch, capsys):
    """W1 fixes (task 7 minor 6): with --no-checks an empty failed_checks read as "none failed"; the reply says none
    ran."""
    monkeypatch.chdir(project)
    assert main(["export", "parts/rig.py:Rig", "--format", "stl", "--no-checks"]) == 0
    assert "checks not run (--no-checks): no check failed because none ran" in capsys.readouterr().out


def test_a_lead_with_a_published_tolerance_reaches_with_it_off(written):
    """Task 6 minor 4: the 17HS19's lead is 1000 ± 15mm: it reaches with 985mm."""
    result, _, _ = written
    [reaches] = [c for c in result.checks if c.name == "cables_ok(lead): reaches"]
    assert reaches.passed and "of LEAD_17HS19's 1000mm less its 15mm tolerance (StepperOnline" in reaches.message, \
        reaches.message


def test_part_rejects_non_identifier_public_names():
    from aicad.core.graph import ModelError
    from aicad.core.part import Part

    class Box(Part):
        def build(self):
            pass

    part = Box()
    setattr(part, "items[0]", 1)
    for bad in ("../escape", "../escape[0]"):
        with pytest.raises(ModelError) as exc:
            setattr(part, bad, 1)
        assert exc.value.code == "bad-name"


def test_safe_path_confines_segments_and_symlinks(tmp_path):
    from aicad.kernel.export import ExportFailed, safe_path

    base = tmp_path / "out"
    base.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    assert safe_path(base, "box.step") == base.resolve() / "box.step"
    assert safe_path(base, "print", "kit.posts[0].stl") == base.resolve() / "print" / "kit.posts[0].stl"
    for bad in (("",), ("..",), (".",), ("a/b.step",), (r"a\b.step",), ("a\x00.step",)):
        with pytest.raises(ExportFailed):
            safe_path(base, *bad)
    (base / "link").symlink_to(outside)
    with pytest.raises(ExportFailed):
        safe_path(base, "link", "escape.step")


def test_export_rejects_traversal_path_and_fab_handles_unwritable_dir(tmp_path):
    from types import SimpleNamespace

    from aicad import Box, Part, build, mm
    from aicad.kernel.export import export
    from aicad.kernel.fab_export import export_fab

    class TinyBox(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)

    result = build(TinyBox(), level="heavy")
    fake_part = SimpleNamespace(path="../escape", kind="part")
    fake_node = SimpleNamespace(
        part=fake_part,
        children={},
        bodies=lambda: result.built.bodies(),
    )
    fake_result = SimpleNamespace(
        built=fake_node,
        diagnostics=[],
        checks=[],
        root=tmp_path,
        profile=result.profile,
        checked=True,
    )
    out = export(fake_result, "step", out_dir=tmp_path / "out")
    assert out["error"]["code"] == "export-failed"
    assert not (tmp_path / "escape.step").exists()

    blocker = tmp_path / "file"
    blocker.write_text("not a dir")
    fab_out = export(result, "fab", out_dir=blocker / "sub")
    assert fab_out["error"]["code"] == "export-failed"
    assert export_fab.__name__ == "export_fab"
