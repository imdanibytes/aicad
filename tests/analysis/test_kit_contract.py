"""The analysis kit contract (analysis layer spec §2.8): a new analysis plugs in as one self-contained kit, with no
edits to core files. `tests/analysis/toy_kit.py` is such a kit, registered here for a block: a facet with a fallback
writer and its own backbone view, a plugin a user asks for, a heavy check with its own diagnostic code, a help
topic (from `toy_kit.help.toml` beside it, `aicad.help.kit_files`), a material property, an `aicad analyse` table and JSON list, and a solve cached by the facet store. Every one
of them reaches the core's commands through the registry alone; nothing in `src/aicad` names it."""
import json
from pathlib import Path

import pytest

from aicad import Assembly, Box, Part, build, mm
from aicad import kit as registry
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
def kit():
    """The toy kit registered (the facet store keeps a registered kit's solves, keyed on its source too)."""
    fs.reset_counts()
    with registry.registered(toy_kit.KIT) as registered:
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
    assert list(registry.KITS)[-1] == "toy"  # after the built-in kits, whatever order they were imported in


def test_a_kit_is_gone_once_its_block_ends():
    with registry.registered(toy_kit.KIT):
        pass
    assert "loudness" not in facets.FACETS and "toy" not in registry.KITS
    from aicad.diagnostics import allowable

    assert "too-loud" not in allowable()


def test_a_kit_that_takes_another_kits_name_is_refused(kit):
    from dataclasses import replace

    with pytest.raises(facets.AnalysisError, match="its facet 'loudness' is the toy kit's"):
        # its facets are what clash (its property, which names its owner, is left out)
        registry.register(replace(kit, name="toy2", properties=()))
    with pytest.raises(facets.AnalysisError, match="its code 'too-hot'"):
        registry.register(replace(kit, name="toy3", facets=(), fallbacks=(), plugins=(), views=(), properties=(),
                              codes=(kits.Code("too-hot", "a copy"),)))


def test_help_pages_come_from_the_registry(kit, capsys):
    from aicad.analysis.help import analyses_text
    from aicad.cli import main
    from aicad.help.pages import help_index_text, project_text, topic_names, topic_text

    page = analyses_text()
    assert "loudness[part]  dB  consistent  toy.quiet" in page
    assert "toy.quiet (v1): reads nothing; writes loudness (a fallback)" in page
    assert "toy.noise (v1): reads nothing; writes loudness (asked for: yield toy.noise(...); aicad help toy)" in page
    assert "toy.quiet_ok: loudness[part]" in page and "codes too-loud" in page
    assert "A toy noise is yielded" in " ".join(page.split())  # wherever the paragraph wraps
    assert "toy" in topic_names() and topic_text("toy") == toy_kit.toy_text()
    assert "a toy kit: loudness, toy.noise, toy.quiet_ok" in help_index_text()
    assert "damping = 0.5  how much a material damps" in project_text()
    assert main(["help", "toy"]) == 0 and "a toy kit's page" in capsys.readouterr().out


def test_a_project_gives_the_kits_material_property(kit, tmp_path):
    from aicad.profile import load_profile
    from aicad.settings import ProfileError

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
    assert any(a.name.startswith("toy.") and a.level == "heavy" for a in plain.above), plain.above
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


# --- the registry's rules ---------------------------------------------------------------------------------------------


def _bare(**fields):
    return registry.Kit(name=fields.pop("name", "bare"), module=fields.pop("module", "tests.bare"), **fields)


def test_a_kit_that_takes_another_kits_name_is_refused_by_the_registry():
    registry.load_builtin()
    with pytest.raises(registry.KitError, match="the name is the aicad.kits.thermal kit's"):
        registry.register(_bare(name="thermal"))
    assert registry.KITS["thermal"].module == "aicad.kits.thermal"


@pytest.mark.parametrize("make, why", [
    (lambda: _bare(codes=(kits.Code("unused-allow", "x"),)), "its code 'unused-allow' is the core's"),
    (lambda: _bare(tables=(kits.Table("temperature"),)), "its table 'temperature' is the thermal kit's"),
    (lambda: _bare(facets=(facets.Facet("f", ("sonar_head",), "1"),)), "per 'sonar_head', which no kit gives"),
    (lambda: _bare(facets=(facets.Facet("f", ("part",), "1", shape="grid"),)), "the shape 'grid'"),
    (lambda: _bare(solvers=(kits.Solver(toy_kit.NoiseAnalysis, "m:f", writes=("nothing",)),)),
     "writes 'nothing', no kit's facet"),
    (lambda: _bare(name="b2", solvers=(kits.Solver(toy_kit.NoiseAnalysis, "m:f", writes=("heat",),
                                                   json_key="networks"),)), "its JSON list 'networks'"),
])
def test_a_kit_that_takes_a_name_of_the_core_or_another_kit_is_refused(make, why):
    registry.load_builtin()
    with pytest.raises(facets.AnalysisError, match=why.replace("(", r"\(").replace(")", r"\)")):
        registry.register(make())
    assert "bare" not in registry.KITS and "b2" not in registry.KITS


@pytest.mark.parametrize("fields, why", [
    ({"views": (kits.KitView("leaf", "m:f"),)}, "its view 'leaf' is the core's"),
    ({"entities": {"part": "m:f"}}, "its entity kind 'part' is the core's"),
    ({"solvers": (kits.Solver(toy_kit.NoiseAnalysis, "m:f", writes=("x",), json_key="facets"),)},
     "its JSON list 'facets' is aicad analyse's own key"),
    ({"facets": (facets.Facet("x", ("part",), "1"),), "fallbacks": (toy_kit.Quiet,)},
     "its fallback toy.quiet writes loudness, not its own facets"),
    ({"facets": (facets.Facet("x", ("part",), "1", fallback="nobody"),)}, "fallback nobody is none of its"),
    ({"plugins": (object,)}, "plugins is a tuple of plugin classes"),
    ({"tables": (kits.Table("x"), kits.Table("x"))}, "its table 'x' is declared twice"),
])
def test_a_kit_that_is_wrong_on_its_own_is_refused(fields, why):
    with pytest.raises(facets.AnalysisError, match=why):
        _bare(**fields)


def test_a_failed_load_is_not_marked_loaded_and_the_next_read_tries_again(monkeypatch):
    registry.load_builtin()
    monkeypatch.setitem(registry._STATE, "loaded", False)
    monkeypatch.setattr(facets, "_LOADED", [False])
    monkeypatch.setitem(registry._STATE, "found", {"nothing": "tests.analysis.no_such_kit"})
    with pytest.raises(registry.KitError, match=r"builtin_kits/nothing.kit names the kit 'nothing'.*ModuleNotFoundError"):
        registry.load_builtin()
    assert not registry._STATE["loaded"] and not registry._STATE["loading"] and not facets._LOADED[0]
    monkeypatch.setitem(registry._STATE, "found", None)
    registry.load_builtin()
    assert registry._STATE["loaded"] and facets._LOADED[0]


def test_a_kit_registered_before_the_registry_is_read_comes_after_the_built_in_ones():
    """Early registration: `register` loads the built-in kits first (in a fresh process)."""
    import subprocess
    import sys

    code = ("from aicad import kit as registry\nfrom tests.analysis import toy_kit\nregistry.register(toy_kit.KIT)\n"
            "print(list(registry.KITS))\nprint([registry.KITS[k].module for k in registry.KITS])")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                         cwd=Path(__file__).resolve().parents[2])
    names, modules = (eval(line) for line in out.stdout.split("\n")[:2])  # noqa: S307 - our own print of two lists
    # every built-in kit first (each after what it requires, else in its files' order), the toy kit last
    assert set(modules[:-1]) == set(registry.builtin_modules()) and names[0] == "declared" and names[-1] == "toy"
    assert names.index("mech") < names.index("cnc") and names.index("weld") < names.index("sewn")
    assert {"electrics", "thermal"} <= set(names)


def test_a_reloaded_kit_keeps_its_declarations_solved(kit):
    """A declaration made before its kit's module was reloaded still finds its solver (by its class's name)."""
    import importlib

    made = toy.noise()
    importlib.reload(toy_kit)
    try:
        registry.register(toy_kit.KIT)  # the reloaded module's kit, the same name and module: replaced
        assert type(made) is not toy_kit.NoiseAnalysis and kits.solver_for(made) is toy_kit.KIT.solvers[0]
    finally:
        registry.register(kit)


def test_built_in_kits_are_found_one_file_each():
    files = sorted(registry.FOLDER.glob("*.kit"))
    # the core's kit first, then one module per file in the files' name order: a new kit adds a file, no list
    assert registry.builtin_modules() == ("aicad.analysis.fallbacks",
                                          *[p.read_text(encoding="utf-8").strip() for p in files])
    assert {"electrics.kit", "thermal.kit", "mech.kit"} <= {p.name for p in files}
    # each file is named for the kit its module registers
    registry.load_builtin()
    assert {p.name.removesuffix(".kit"): p.read_text(encoding="utf-8").strip() for p in files} == {
        k.name: k.module for k in registry.kits() if k.name != "declared"}
