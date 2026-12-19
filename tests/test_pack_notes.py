"""W3 fix batch 14 (the Task 11 review): what the fab pack says that no part holds.

- A switch whose `mech.trips_ok` passed with `seek_only=True` leans on the controller (soft limits keeping rapids off
  it, the homing seek no faster than it was checked at): its build-order step gets a commissioning note and
  GAPS.md a line, generic to any model (`fab_electrics.seek_only_notes`, `seek_only_gaps`).
- A bought part of your own (no catalogue spec) states its source, `bought_source = Source(...)`, which the BOM's
  source column shows in place of the "no source" gap, and what the model does not check of it, `not_checked`, a
  GAPS.md line each."""
import csv
import json

import pytest

from aicad import Assembly, Box, Part, build, mm, s
from aicad.cards import Source
from aicad.kernel.export import export
from tests.w3_fixtures import Bay

SEEK = {"seek_only": True, "accel": 1000 * mm / s**2}


@pytest.fixture(scope="module")
def seek_pack(tmp_path_factory):
    result = build(Bay(trips_kw=SEEK), level="heavy")
    assert result.ok, [c.message for c in result.checks if not c.passed]
    out = tmp_path_factory.mktemp("seek")
    reply = export(result, "fab", out_dir=out)
    assert "error" not in reply, reply
    return out / "fab", result


def test_the_trips_record_names_what_a_seek_only_pass_leans_on(seek_pack):
    _, result = seek_pack
    [c] = [c for c in result.checks if c.name.startswith("trips(")]
    [seek] = [i for i in c.inputs if i.name == "seek only"]
    assert "soft limits" in seek.source and "$20=1" in seek.source and "$25" in seek.source, seek.source
    assert "500mm/min" in seek.source and "Grbl v1.1 Configuration" in seek.source, seek.source


def test_a_seek_only_switch_gets_a_commissioning_note_at_its_step(seek_pack):
    fab, _ = seek_pack
    lines = (fab / "build-order.md").read_text().splitlines()
    [at] = [i for i, line in enumerate(lines) if line.split(". ", 1)[-1].startswith("sw (")]
    notes = [line for line in lines[at + 1:at + 4] if line.startswith("    - note: ")]
    assert any("set sw at assembly" in n for n in notes), notes  # the adjusted note stays, first
    [commission] = [n for n in notes if "commission sw before the first job" in n]
    assert "soft limits" in commission and "$25" in commission, commission


def test_the_setting_note_names_its_slots_its_budget_and_the_room_left(seek_pack):
    """W3 fix batch 15 (the fix batch 14 review's M6): the adjusted switch's note names the slotted part it is set on,
    the +/-t (its own operating tolerance) the check passed on as the setting's budget, and the room left before the
    hard stop, each from the trips record (its "slots", "t" and "room" inputs)."""
    fab, result = seek_pack
    [c] = [c for c in result.checks if c.name.startswith("trips(")]
    got = {i.name: i for i in c.inputs}
    [note] = [line for line in (fab / "build-order.md").read_text().splitlines() if "set sw at assembly" in line]
    assert got["slots"].value in note and "pass slots along the travel" in note, note
    t = got["t"].value.value
    assert f"within +/-{t:g}mm of that point" in note, note
    room = f"{got['room'].value.value:.2f}".rstrip("0").rstrip(".")
    assert f"which leaves {room}mm before the hard stop" in note, note


def test_a_seek_only_switch_is_a_gap(seek_pack):
    fab, _ = seek_pack
    text = (fab / "GAPS.md").read_text()
    [row] = [line for line in text.splitlines() if line.startswith("| sw | not checked: the controller's settings")]
    assert "soft limits" in row and "homing seek" in row, row


def test_a_switch_checked_at_the_rapid_gets_neither(tmp_path):
    result = build(Bay(), level="heavy")
    reply = export(result, "fab", out_dir=tmp_path)
    assert "error" not in reply, reply
    assert "commission" not in (tmp_path / "fab" / "build-order.md").read_text()
    assert "controller's settings" not in (tmp_path / "fab" / "GAPS.md").read_text()


SHEET = Source("Acme XY-12 relay module", "its sheet, p1", "maker", url="https://example.com/xy12.pdf")


class Module(Part):
    """A bought module of your own: no catalogue spec."""

    process = "none"
    material = "aluminium_6061"
    bought_source = SHEET
    not_checked = ("its mount: a VHB pad, not modelled",)

    def build(self):
        self.body = Box(20 * mm, 10 * mm, 5 * mm)


class Bare(Module):
    bought_source = None
    not_checked = ()


class Given(Bare):
    """Its source given as a constructor keyword (a row of its own: the BOM groups alike designations)."""


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 5 * mm).at(0 * mm, 0 * mm, -5 * mm)


class Kit(Assembly):
    def build(self):
        self.plate = Plate()
        self.module = Module().at(-15 * mm, 0 * mm, 0 * mm)
        self.bare = Bare().at(15 * mm, 0 * mm, 0 * mm)
        self.given = Given(bought_source="https://example.com/given").at(0 * mm, 15 * mm, 0 * mm)


@pytest.fixture(scope="module")
def own_pack(tmp_path_factory):
    out = tmp_path_factory.mktemp("own")
    reply = export(build(Kit(), level="heavy"), "fab", out_dir=out)
    assert "error" not in reply, reply
    return out / "fab"


def _bom(fab):
    return {r["used_on"]: r for r in json.loads((fab / "bom.json").read_text())["rows"]}


def test_a_part_of_your_own_shows_its_stated_source_in_the_bom(own_pack):
    rows = _bom(own_pack)
    assert rows["module"]["source"] == "https://example.com/xy12.pdf (Acme XY-12 relay module, its sheet, p1)", rows
    assert rows["given"]["source"] == "https://example.com/given", rows  # a constructor keyword, its text
    assert rows["bare"]["source"] == "no spec: the part's own model", rows
    with open(own_pack / "bom.csv", newline="") as f:
        assert any("Acme XY-12 relay module" in ",".join(r) for r in csv.reader(f))


def test_gaps_lists_the_unsourced_part_and_what_a_part_says_is_not_checked(own_pack):
    text = (own_pack / "GAPS.md").read_text()
    assert "| bare | Bare: no source for this bought part |" in text, text
    assert "| module | Module: no source" not in text and "| given | " not in text, text
    assert "| module | Module: not checked: its mount: a VHB pad, not modelled |" in text, text
