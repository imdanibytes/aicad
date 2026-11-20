"""The toy kit (open core spec §4.9): `tests/kits_toy/pottery`, a kit that lives in the tests, never in `src`, and
plugs in with no core edit. O1: it registers as a `Kit`, lists, and its catalog part is found by `aicad catalog`.
O2: its process, `slipcast`, with a feature, a lint and a drawing note. O3: its settings section, `[slipcast]`, read by
its hooks. Each section a later step adds (O4-O5) has its test here, skipped until it lands."""
import math

import pytest

from aicad import Box, Length, Part, Shell, build, mm
from aicad import kit as registry
from aicad.lints import lints
from aicad.profile import Profile
from aicad.library import builtin
from tests.kits_toy import pottery


@pytest.fixture
def kit():
    builtin._parts.cache_clear()  # the catalog reads the registry once a process
    with registry.registered(pottery.KIT) as registered:
        yield registered
    builtin._parts.cache_clear()


def test_it_registers_and_lists(kit):
    assert registry.KITS["pottery"] is kit and list(registry.KITS)[-1] == "pottery"
    assert registry.modules()["pottery"] == "tests.kits_toy.pottery"
    assert kit.requires == () and kit.parts == "tests.kits_toy.pottery.parts"


def test_it_is_gone_once_its_block_ends():
    with registry.registered(pottery.KIT):
        pass
    assert "pottery" not in registry.KITS


def test_its_part_is_in_the_catalog(kit, capsys):
    from aicad import library
    from aicad.cli import main

    assert "tests.kits_toy.pottery.parts" in builtin.kit_modules()
    entry = library.find("KilnShelfPost")
    assert entry.id == "tests.kits_toy.pottery.parts:KilnShelfPost" and entry.kind == "part"
    assert [n for n, _ in entry.params] == ["side", "height"]
    assert main(["catalog", "kiln shelf post"]) == 0
    assert "KilnShelfPost" in capsys.readouterr().out


def test_nothing_in_the_core_names_it():
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "src" / "aicad"
    named = [p for p in src.rglob("*.py") if any(w in p.read_text(encoding="utf-8")
                                                  for w in ("pottery", "KilnShelfPost", "kits_toy"))]
    assert not named, named


# --- O2: its process, `slipcast`, with a feature, a lint, a drawing note, BOM rows and a fab-pack file ------------------


class Pot(Part):
    """A slip-cast pot: a box shelled open at the top, `wall` thick, standing on a foot ring."""

    process = "slipcast"
    wall: Length = 2 * mm

    def build(self):
        self.pot = Box(60 * mm, 60 * mm, 40 * mm)
        self.hollow = Shell(self.pot.top, self.wall)
        self.foot = pottery.FootRing(self.pot.bottom, 40 * mm, 5 * mm, 4 * mm)


class Lugged(Pot):
    """A 4mm pot with a lug 2mm thin standing off its side: the lug's own two faces make the thin wall."""

    wall: Length = 4 * mm

    def build(self):
        super().build()
        self.lug = Box(10 * mm, 2 * mm, 20 * mm).at(35 * mm, 0 * mm, 10 * mm)


class AllowedLug(Lugged):
    def build(self):
        super().build()
        self.allow("slip-wall", on=self.lug, reason="cast solid, it is a lug")


_BUILT: dict = {}


@pytest.fixture
def pots(kit):
    """`(thin, thick, lugged, allowed)` pots, built once with the kit registered; the kit stays registered for the
    test (`kit`)."""
    if not _BUILT:
        _BUILT["pots"] = build(Pot()), build(Pot(wall=4 * mm)), build(Lugged()), build(AllowedLug())
    return _BUILT["pots"]


def _codes(result, code: str) -> list:
    return [d for d in result.diagnostics if d.code == code]


def test_its_process(pots):
    """The kit's `slipcast` is a process while it is registered, `none` still last; its lint is in the lints' table,
    the kit's."""
    from aicad.process import process_kinds, process_of, processes

    assert processes()["slipcast"] is pottery.slipcast.SLIPCAST
    assert list(processes())[-1] == "none" and "slipcast" in process_kinds()
    thin, *_ = pots
    assert process_of(thin.built.part, thin.profile).value == "slipcast"
    assert Profile(process="slipcast").process == "slipcast"
    assert "slipcast" in lints()["slip-wall"].processes and lints()["slip-wall"].origin == "tests.kits_toy.pottery"


def test_its_process_is_gone_once_its_block_ends():
    from aicad.process import processes

    with registry.registered(pottery.KIT):
        assert "slipcast" in processes()
    assert "slipcast" not in processes() and "slip-wall" not in lints()
    [d] = build(Pot()).diagnostics  # a part of it, the kit unregistered: refused by name
    assert d.code == "unknown-process" and "'slipcast'" in d.message


def test_its_feature(pots):
    """A `FootRing` under the pot's base, applied by the process's `features` hook: the ring's faces carry its role,
    and the body gains the annulus's volume."""
    from aicad.kernel.faces import volume

    thin, *_ = pots
    node = thin.built
    ring = [k for k, tags in node.local_body.table.faces.items() if any(t.role == "ring" for t in tags)]
    assert len(ring) == 3  # its outside, its inside and its sole (its top is fused to the base)
    hollow = 60 * 60 * 40 - 56 * 56 * 38
    annulus = math.pi * (20 ** 2 - 15 ** 2) * 4
    assert volume(node.local_body.shape) == pytest.approx(hollow + annulus, rel=1e-6)


def test_its_lint(pots):
    """`slip-wall` fires on each wall of the 2mm pot (the bottom twice: the ring splits it), on none of the 4mm one,
    and on a 2mm lug, where an allow on the lug covers it (the lint is scopable)."""
    thin, thick, lugged, allowed = pots
    found = _codes(thin, "slip-wall")
    assert len(found) == 6 and all(d.measured == 2 * mm and d.level == "warning" for d in found)
    assert {d.message.split(" and ")[1].split(" ")[0] for d in found} >= {"pot.pot.front", "pot.pot.bottom"}
    assert _codes(thick, "slip-wall") == []
    [lug] = _codes(lugged, "slip-wall")
    assert "lugged.lug." in lug.message and lug.suppressed_reason is None
    [lug] = _codes(allowed, "slip-wall")
    assert lug.suppressed_reason == "cast solid, it is a lug"
    from aicad.kernel.lint import implemented

    assert implemented()["slip-wall"] == ("slipcast",)


def test_its_drawing_note(pots):
    """The pot's drawing carries the process's notes, and its foot ring is covered by its note (not asked for)."""
    from aicad.drawing.kernel.drawing import part_drawing
    from aicad.drawing.svg import write_svg

    thin, *_ = pots
    sheet, notes = part_drawing(thin, "pot", thin.profile)
    svg = write_svg(sheet)
    assert "1. SLIP CAST: plaster mould, drained at 3mm wall" in svg
    assert "2. FOOT RING pot.foot: Ø40 x 5 wide x 4 high" in svg
    assert not [n for n in notes if "pot.foot" in n]


def test_its_bom_and_pack(pots, tmp_path):
    """Its BOM words (`blank`), its slip (`bom`) and the fab pack's `slipcast.md` (`pack`), listed in the README."""
    from aicad.kernel.fab_bom import bom_build
    from aicad.kernel.fab_export import export_fab

    thin, *_ = pots
    rows = {r.id: r for r in bom_build(thin, thin.profile).rows}
    assert rows["P01"].stock == "60 x 60 x 44 mm fired, 12% over in the mould" and rows["P01"].process == "slipcast"
    assert rows["P01"].file == "parts/P01-pot.step"
    slip = rows["C01"]
    assert (slip.designation, slip.unit, slip.used_on) == ("casting slip (stoneware)", "ml", "pot") and slip.qty > 0
    export_fab(thin, tmp_path)
    pack = tmp_path / "fab"
    assert "| pot | " in (pack / "slipcast.md").read_text() and "Ø40" in (pack / "slipcast.md").read_text()
    assert "`slipcast.md`" in (pack / "README.md").read_text()


LATER = "lands in O4..O5"


# --- O3: its settings section, `[slipcast]`, read by its lint, its notes, its BOM and its pack -------------------------


def test_its_settings(kit, tmp_path):
    """`[slipcast]` is a section while the kit is registered: read by the core's generic reader, refused naming the
    section and key, shown on `aicad help project`, and gone with the kit."""
    from aicad.help_pages import project_text
    from aicad.profile import load_profile
    from aicad.settings import ProfileError, sections

    toml = tmp_path / "project.toml"
    toml.write_text('[project]\nprocess = "slipcast"\n\n[slipcast]\nmin_wall = "1.5mm"\nshrinkage = 0.1\n')
    own = load_profile(toml).settings("slipcast")
    assert (own.min_wall, own.shrinkage) == (1.5 * mm, 0.1) and sections()["slipcast"] is pottery.settings.SlipcastSettings
    assert Profile().settings("slipcast").min_wall == 3 * mm
    assert "[slipcast]  slip casting" in project_text() and '  min_wall = "3mm"  slip-wall' in project_text()
    for body, path, words in (('min_wall = "3"', "slipcast.min_wall", "expected a length like 3mm, got '3'"),
                              ("shrinkage = 0.5", "slipcast.shrinkage", "expected a fraction from 0 to 0.2"),
                              ("glaze = 1", "slipcast.glaze", "unknown key (keys: min_wall, shrinkage)")):
        toml.write_text(f"[slipcast]\n{body}\n")
        with pytest.raises(ProfileError) as err:
            load_profile(toml)
        assert err.value.path == path and err.value.message.startswith(words)


def test_its_settings_are_gone_once_its_block_ends(tmp_path):
    from aicad.help_pages import project_text
    from aicad.profile import load_profile
    from aicad.settings import ProfileError

    with registry.registered(pottery.KIT):
        pass
    (tmp_path / "project.toml").write_text("[slipcast]\n")
    with pytest.raises(ProfileError, match="unknown section"):
        load_profile(tmp_path / "project.toml")
    assert "[slipcast]" not in project_text()


def test_its_lint_and_notes_read_its_settings(kit):
    """The 2mm pot's walls pass under `[slipcast] min_wall = "1.5mm"`; its notes and BOM words carry the shrinkage."""
    from aicad.drawing.kernel.drawing import part_drawing
    from aicad.drawing.svg import write_svg
    from aicad.kernel.fab_bom import bom_build

    lax = Profile(sections={"slipcast": {"min_wall": 1.5 * mm, "shrinkage": 0.1}})
    result = build(Pot(), lax)
    assert _codes(result, "slip-wall") == []
    assert len(_codes(build(Pot(), Profile(sections={"slipcast": {"min_wall": 2.5 * mm}})), "slip-wall")) == 6
    sheet, _ = part_drawing(result, "pot", result.profile)
    assert "1. SLIP CAST: plaster mould, drained at 1.5mm wall" in write_svg(sheet)
    rows = {r.id: r for r in bom_build(result, result.profile).rows}
    assert rows["P01"].stock == "60 x 60 x 44 mm fired, 10% over in the mould"


@pytest.mark.skip(reason=LATER)
def test_its_material():
    """O4: a `stoneware` material."""


@pytest.mark.skip(reason=LATER)
def test_its_property():
    """O4: a fired-strength property, given per material."""


@pytest.mark.skip(reason=LATER)
def test_its_trait():
    """O5: a `kiln-shelf` trait."""
