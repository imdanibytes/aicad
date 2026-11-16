"""The analysis kit contract (analysis layer spec §2.8): a new analysis plugs in as one self-contained kit, with no
edits to core files. `tests/analysis/toy_kit.py` is such a kit, registered here for a block: a facet with a fallback
writer and its own backbone view, a plugin a user asks for, a deferred check with its own diagnostic code, a help
topic, a material property, an `aicad analyse` table and JSON list, and a solve cached by the facet store. Every one
of them reaches the core's commands through the registry alone; nothing in `src/aicad` names it."""
import json
from pathlib import Path

import pytest

from aicad import Assembly, Box, Part, build, mm
from aicad.analysis import facets
from aicad.analysis import kits
from aicad.analysis import store as fs
from aicad.cache import BuildCache
from tests.analysis import toy_kit
from tests.analysis.toy_kit import toy

SRC = Path(__file__).resolve().parents[2] / "src" / "aicad"


class Loud(Part):
    dba = 40.0

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)


class Soft(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)


class Rig(Assembly):
    below = 60.0

    def build(self):
        self.loud = Loud()
        self.soft = Soft().at(100 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield toy.noise(extra=10)
        yield toy.quiet_ok(self, below=self.below)


@pytest.fixture
def kit(monkeypatch):
    """The toy kit registered, and stored by the facet store as a built-in kit's plugins are."""
    monkeypatch.setattr(fs, "BUILTIN", (*fs.BUILTIN, toy_kit.__name__))
    fs.reset_counts()
    with kits.registered(toy_kit.KIT) as registered:
        yield registered
    fs.reset_counts()


def test_the_registry_takes_the_kit_and_lets_it_go(kit):
    assert facets.facet_named("loudness").unit == "dB" and "loudness" in facets.FACETS
    assert kits.kit_of_plugin("toy.noise") is kit and kits.solver_for(toy.noise()) is kit.solvers[0]
    assert kits.default_fallbacks(("loudness",))["loudness"] == toy_kit.Quiet()
    assert "toy.quiet_ok" in [r.check for r in facets.READERS]
    assert fs.storable(toy_kit.Noise("r", 1.0)) and fs.storable(toy_kit.Quiet())
    from aicad.diagnostics import allowable, analysis_codes

    assert "too-loud" in allowable() and "too-loud" in analysis_codes()
    assert kits.material_property("damping", "pla") == (0.5, "toy: every material damps by half", False)
    assert list(kits.KITS)[-1] == "toy"  # after the built-in kits, whatever order they were imported in


def test_a_kit_is_gone_once_its_block_ends():
    with kits.registered(toy_kit.KIT):
        pass
    assert "loudness" not in facets.FACETS and "toy" not in kits.KITS
    from aicad.diagnostics import allowable

    assert "too-loud" not in allowable()


def test_a_kit_that_takes_another_kits_name_is_refused(kit):
    from dataclasses import replace

    with pytest.raises(facets.AnalysisError, match="its facet 'loudness' is the toy kit's"):
        kits.register(replace(kit, name="toy2"))
    with pytest.raises(facets.AnalysisError, match="its code 'too-hot'"):
        kits.register(replace(kit, name="toy3", facets=(), fallbacks=(), plugins=(), views=(), materials=(),
                              topic=None, codes=(kits.Code("too-hot", "a copy"),)))


def test_help_pages_come_from_the_registry(kit, capsys):
    from aicad.analysis.help import analyses_text
    from aicad.cli import main
    from aicad.help_pages import help_index_text, project_text, topic_names, topic_text

    page = analyses_text()
    assert "loudness[part]  dB  consistent  toy.quiet" in page
    assert "toy.quiet (v1): reads nothing; writes loudness (a fallback)" in page
    assert "toy.noise (v1): reads nothing; writes loudness (asked for: yield toy.noise(...); aicad help toy)" in page
    assert "toy.quiet_ok: loudness[part]" in page and "codes too-loud" in page and "A toy noise is yielded" in page
    assert "toy" in topic_names() and topic_text("toy") == toy_kit.toy_text()
    assert "a toy kit: loudness, toy.noise, toy.quiet_ok" in help_index_text()
    assert "damping = 0.5  how much a material damps" in project_text()
    assert main(["help", "toy"]) == 0 and "a toy kit's page" in capsys.readouterr().out


def test_a_project_gives_the_kits_material_property(kit, tmp_path):
    from aicad.profile import ProfileError, load_profile

    (tmp_path / "project.toml").write_text('[materials.pla]\ndamping = 0.25\n')
    profile = load_profile(tmp_path / "project.toml")
    assert kits.material_property("damping", "pla", profile) == (0.25, "project.toml [materials.pla] damping", True)
    (tmp_path / "project.toml").write_text('[materials.pla]\ndamping = 3\n')
    with pytest.raises(ProfileError, match="expected a damping from 0 to 1"):
        load_profile(tmp_path / "project.toml")


def test_the_mcp_server_serves_its_page(kit):
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import create_server

    async def read():
        server = create_server()
        listed = {str(r.uri) for r in await server.list_resources()}
        assert "aicad://reference/toy" in listed
        return await server.read_resource("aicad://reference/toy")

    got = anyio.run(read)
    assert "a toy kit's page" in str(got)


def test_a_build_declares_its_analysis_and_runs_it_only_when_asked(kit):
    plain = build(Rig())
    assert not [c for c in plain.checks if c.name.startswith("toy.")]
    assert any(label.endswith("[analysis: toy]") for label in plain.deferred), plain.deferred
    asked = build(Rig(), only=["toy"])
    got = {c.name: c for c in asked.checks}
    assert got["toy.noise"].status == "pass" and "loudest rig.loud 50 dB" in got["toy.noise"].message
    assert got["toy.quiet_ok(rig)"].status == "pass"
    loud = build(type("Hot", (Rig,), {"below": 45.0})(), only=["toy"])
    failed = next(c for c in loud.checks if c.name.startswith("toy.quiet_ok"))
    assert failed.status == "fail" and failed.code == "too-loud"


def test_its_solve_is_cached_through_the_facet_store(kit, tmp_path):
    cache = BuildCache.for_root(tmp_path)
    build(Rig(), cache=cache, only=["toy"])
    assert fs.COUNTS["solves"]["toy.noise"] == 1
    fs.reset_counts()
    again = build(Rig(), cache=BuildCache.for_root(tmp_path), only=["toy"])
    assert fs.COUNTS["solves"]["toy.noise"] == 0 and fs.COUNTS["replays"]["toy.noise"] >= 1
    from aicad.analyse import scoped_tables

    lines = scoped_tables(again, BuildCache.for_root(tmp_path), every=True)
    assert lines[0] == "toy.noise on rig:" and lines[1].startswith("loudness[part] dB: 2 known")
    assert any("50 dB (47..53)" in line for line in lines), lines


def test_aicad_analyse_prints_and_serialises_it(kit, tmp_path):
    from aicad.analyse import analyse, text_lines, to_dict

    (tmp_path / "project.toml").write_text('')
    (tmp_path / "rig.py").write_text(
        "from aicad import Assembly\nfrom tests.analysis.test_kit_contract import Rig\n\n\n"
        "class ToyRig(Rig):\n    pass\n")
    out = analyse("rig.py", tmp_path, cache=BuildCache.for_root(tmp_path))
    assert not out.errors, out.errors
    assert "toy.noise" in out.schedule and [s.said for s in out.scoped] == ["toy.noise"]
    text = "\n".join(text_lines(out, ["loudness"], every=True, why="loud"))
    assert "toy.noise on toy_rig:" in text and "50 dB (47..53)" in text
    assert "loudness (toy.noise on toy_rig)[part] = 50" in text
    reply = json.loads(json.dumps(to_dict(out)))
    assert reply["noises"][0]["scope"] == "toy_rig" and reply["noises"][0]["loudness"]["writer"] == "toy.noise"
    assert reply["networks"] == []  # the built-in kits' lists are there, empty
    assert [r.status for r in out.results] == ["pass", "pass"]


def test_nothing_in_the_core_names_the_toy():
    """The kit took no edit outside its own file: no module of aicad names it, its facet or its code."""
    named = [p for p in SRC.rglob("*.py") if any(w in p.read_text(encoding="utf-8")
                                                  for w in ("toy_kit", "loudness", "too-loud", "toy.noise"))]
    assert not named, named
