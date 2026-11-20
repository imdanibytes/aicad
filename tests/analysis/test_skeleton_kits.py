"""Three skeleton kits shaped like the next real ones (analysis layer spec §2.8), run end to end with zero edits to
the core: each lives in one test file (`growth_kit`, `rf_kit`, `vib_kit`), registered here for a block.

- growth: port entities (the core's), a vec3 `sk_shift[port]`, a material key, `temperature` read by name (a
  `thermal.network` of the same checks() composed in, else the core's fallback), and a check that reads a cold gap
  (`kernel.measure.static.cold_gap`) and the facet: gap_hot_ok -> grow -> network all solve.
- RF: an entity kind of its own (antennas), a (θ, φ) grid facet (`("array", (3, 4))`), and a read of the growth
  kit's solved `sk_shift[port]` by facet name only (rf_kit imports nothing of growth_kit).
- vibration: an entity kind of its own (the checking assembly), `sk_f1` at the checking assembly's own path, a read
  of the core's `modulus`, and an existing check (`stiffness_ok`) reading a solved modulus through the generic reader
  (`backbone_reader.facet`)."""
import ast
import math
import sys
from pathlib import Path

import pytest

from aicad import Assembly, Box, Datum, Part, W, build, mm
from aicad.kits import thermal
from aicad.analysis import kits
from aicad import kit as registry
from aicad.analysis import store as fs
from aicad.analysis.entity_keys import EntityKey, PortKey
from aicad.cache import BuildCache
from tests.analysis import growth_kit, rf_kit, vib_kit
from tests.analysis.growth_kit import sk_growth
from tests.analysis.rf_kit import sk_rf
from tests.analysis.vib_kit import sk_vib

HERE = Path(__file__).parent


@pytest.fixture
def skeletons():
    fs.reset_counts()
    with registry.registered(growth_kit.KIT), registry.registered(rf_kit.KIT), registry.registered(vib_kit.KIT):
        yield
    fs.reset_counts()


class Block(Part):
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)
        self.face_at = Datum.frame(at=(10 * mm, 0 * mm, 0 * mm), normal="+x")
        self.port("face", self.face_at)
        self.back_at = Datum.frame(at=(-10 * mm, 0 * mm, 0 * mm), normal="-x")
        self.port("back", self.back_at)


class Patch(Block):
    antenna = True

    def build(self):
        super().build()
        self.feed_at = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("feed", self.feed_at)


class Rig(Assembly):
    networked = False
    least = 30.0

    def build(self):
        self.a = Block()
        self.b = Patch().at(50 * mm, 0 * mm, 0 * mm)

    def checks(self):
        if self.networked:
            yield thermal.source(self.a, 5 * W)
            yield thermal.network(ambient=30)
        yield sk_growth.grow(t_ref=20)
        yield sk_growth.gap_hot_ok(self.a.face, self.b.back, at_least=self.least)


def _checks(result, prefix: str) -> dict:
    return {c.name: c for c in result.checks if c.name.startswith(prefix)}


def _hot(message: str) -> float:
    return float(message.split("hot ")[1].split("mm")[0])


# --- growth ---------------------------------------------------------------------------------------------------------


def test_growth_shifts_ports_by_the_fallback_temperature_and_grows_the_cold_gap(skeletons):
    got = _checks(build(Rig(), only=["sk_growth"]), "sk_growth.")
    assert got["sk_growth.grow"].status == "pass" and "5 ports shifted" in got["sk_growth.grow"].message
    gap = got["sk_growth.gap_hot_ok(face, back)"]
    # the cold gap 30mm (a's face at x=10 to b's back at x=40), its ends grown at 25°C (service_temp's default)
    # from 20°C: (40 - 10) x 23e-6 x 5 along +x
    assert gap.status == "pass" and _hot(gap.message) == pytest.approx(30 + 30 * 23e-6 * 5, abs=1e-6)
    low = _checks(build(type("Tight", (Rig,), {"least": 30.01})(), only=["sk_growth"]), "sk_growth.gap")
    assert next(iter(low.values())).code == "sk-hot-gap"


def test_gap_hot_ok_grow_and_the_network_all_solve(skeletons):
    """The growth reads `temperature` by name: the thermal network of the same checks() is composed in (a kit never
    imports another), and a check that depends on the growth has both solved before the checks spread."""
    plain = _hot(_checks(build(Rig(), only=["sk_growth"]), "sk_growth.gap")["sk_growth.gap_hot_ok(face, back)"]
                 .message)
    fs.reset_counts()
    rig = type("Hot", (Rig,), {"networked": True, "least": 29.0})()
    got = _checks(build(rig, only=["sk_growth"]), "sk_growth.gap")["sk_growth.gap_hot_ok(face, back)"]
    # the network's temperatures: a, given 5W, far hotter than b in 30°C air, its face grown toward b
    assert got.status == "pass" and _hot(got.message) < plain
    assert fs.COUNTS["solves"]["thermal.network"] >= 1 and fs.COUNTS["solves"]["sk_growth.grow"] >= 1


def test_a_project_gives_the_kits_expansion(skeletons, tmp_path):
    from aicad.profile import load_profile

    (tmp_path / "project.toml").write_text("[materials.aluminium_6061]\nsk_expansion = 1e-5\n")
    profile = load_profile(tmp_path / "project.toml")
    assert kits.material_property("sk_expansion", "aluminium_6061", profile)[:2] == (
        1e-5, "project.toml [materials.aluminium_6061] sk_expansion")


def test_a_projects_own_kit_is_registered_before_its_materials_are_read(tmp_path):
    """`[project] kits`: the project's kit module, imported from its folder, so its material key parses."""
    from aicad.profile import load_profile

    (tmp_path / "my_growth.py").write_text("from aicad.kit import register\n"
                                           "from tests.analysis.growth_kit import KIT\n\nregister(KIT)\n")
    (tmp_path / "project.toml").write_text('[project]\nkits = ["my_growth"]\n\n[materials.aluminium_6061]\n'
                                           'sk_expansion = 2e-5\n')
    try:
        profile = load_profile(tmp_path / "project.toml")
        assert profile.material_props == {"aluminium_6061": {"sk_expansion": 2e-5}}
    finally:
        registry.unregister("sk_growth")
        sys.modules.pop("my_growth", None)
    (tmp_path / "project.toml").write_text('[project]\nkits = ["no_such_kit"]\n')
    from aicad.settings import ProfileError

    with pytest.raises(ProfileError, match="no_such_kit"):
        load_profile(tmp_path / "project.toml")


# --- RF -------------------------------------------------------------------------------------------------------------


class Array(Rig):
    with_growth = True

    def checks(self):
        if self.networked:
            yield thermal.source(self.a, 5 * W)
            yield thermal.network(ambient=30)
        if self.with_growth:
            yield sk_growth.grow(t_ref=20)
        yield sk_rf.pattern()


def test_rf_reads_the_growth_kits_shift_by_its_name_alone(skeletons):
    got = _checks(build(Array(), only=["sk_rf"]), "sk_rf.")["sk_rf.pattern"]
    # b's feed at (50, 0, 10), grown at 25°C from 20°C: its shift's length times 100 dB/mm off a 10 dB peak
    moved = math.dist((0, 0, 0), tuple(x * 23e-6 * 5 for x in (50, 0, 10)))
    assert got.status == "pass" and f"array.b peak {10 - 100 * moved:.3f} dB" in got.message
    refused = _checks(build(type("Bare", (Array,), {"with_growth": False})(), only=["sk_rf"]), "sk_rf.")
    assert refused["sk_rf.pattern"].status == "fail" and "sk_shift" in refused["sk_rf.pattern"].message


def test_three_kits_compose_by_facet_name(skeletons):
    """RF reads sk_shift (growth), which reads temperature (thermal's network): one solve of all three."""
    rig = type("All", (Array,), {"networked": True})()
    got = _checks(build(rig, only=["sk_rf"]), "sk_rf.")["sk_rf.pattern"]
    assert got.status == "pass"
    assert {"thermal.network", "sk_growth.grow", "sk_rf.pattern"} <= set(fs.COUNTS["solves"])


def test_the_rf_kit_imports_nothing_of_the_growth_kit():
    tree = ast.parse((HERE / "rf_kit.py").read_text(encoding="utf-8"))
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {
        n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not [n for n in names if "growth" in n or "thermal" in n], names


def test_a_grid_facet_is_tabled_serialised_and_stored(skeletons, tmp_path):
    from aicad.analyse import analyse, text_lines, to_dict

    (tmp_path / "project.toml").write_text("")
    (tmp_path / "array.py").write_text("from tests.analysis.test_skeleton_kits import Array\n\n\n"
                                       "class Antennas(Array):\n    pass\n")
    cache = BuildCache.for_root(tmp_path)
    out = analyse("array.py", tmp_path, cache=cache)
    assert not out.errors, out.errors
    text = "\n".join(text_lines(out, ["sk_pattern", "sk_shift"], every=True))
    assert "sk_pattern[sk_antenna] dB: 1 known" in text and "3x4 " in text, text
    assert "sk_shift[port] mm:" in text
    reply = to_dict(out)
    [grids] = reply["sk_patterns"]
    [(key, grid)] = grids["sk_pattern"]["values"].items()
    assert key == "antennas.b#sk_antenna" and len(grid) == 3 and len(grid[0]) == 4
    assert set(grids["sk_pattern"]["bands"]) == {key} and set(grids["sk_pattern"]["origins"]) == {key}
    [shifts] = reply["sk_growths"]
    assert all(k.endswith("#port") for k in shifts["sk_shift"]["values"])
    assert set(shifts["sk_shift"]["bands"]) == set(shifts["sk_shift"]["values"])
    fs.reset_counts()
    again = analyse("array.py", tmp_path, cache=BuildCache.for_root(tmp_path))
    assert fs.COUNTS["solves"]["sk_rf.pattern"] == 0 and fs.COUNTS["replays"]["sk_rf.pattern"] >= 1
    assert [s.facets["sk_pattern"].values for s in again.scoped if s.said == "sk_rf.pattern"] == \
        [s.facets["sk_pattern"].values for s in out.scoped if s.said == "sk_rf.pattern"]


# --- vibration ------------------------------------------------------------------------------------------------------


class Frame(Assembly):
    factor = None

    def build(self):
        self.a = Block()
        self.b = Block().at(50 * mm, 0 * mm, 0 * mm)

    def checks(self):
        if self.factor is not None:
            yield sk_vib.hot_modulus(factor=self.factor)
        yield sk_vib.modes()
        yield sk_vib.f1_ok(at_least=1.0)


def test_f1_at_the_checking_assemblys_own_path_from_the_cores_modulus(skeletons):
    from aicad.structure.data import material

    e = material("aluminium_6061").e.value
    got = _checks(build(Frame(), only=["sk_vib"]), "sk_vib.")
    assert got["sk_vib.modes"].message == f"f1 of frame {math.sqrt(e) / 2:.4f} Hz"
    assert got["sk_vib.f1_ok"].status == "pass"
    hot = _checks(build(type("Hot", (Frame,), {"factor": 0.25})(), only=["sk_vib"]), "sk_vib.")
    assert hot["sk_vib.modes"].message == f"f1 of hot {math.sqrt(e / 4) / 2:.4f} Hz"


def test_the_generic_reader_reads_a_facet_at_the_scopes_own_path(skeletons):
    """`covering` holds the scope's own path: a check reading `sk_f1` of the checking assembly gets the solve."""
    import functools

    from aicad.analysis.kernel.backbone_reader import facet
    from aicad.analysis.kernel.compose import solve
    from aicad.check_run import CheckRun, covering, running
    from aicad.profile import Profile

    built = build(Frame(), checks=False).built
    decl = sk_vib.modes()
    profile = Profile()
    solves = [(built, decl, functools.partial(solve, built, decl, profile, [decl]))]
    with running(CheckRun(solves=solves)):
        assert covering(built.part.path, "sk_f1") is solves[0]
        value, origin = facet(built.part, "sk_f1", profile=profile, kind="sk_structure")
    assert origin == "sk_vib.modes" and value == solve(built, decl, profile)["sk_f1"].values[
        EntityKey("sk_structure", "frame")]


def test_an_existing_check_reads_a_solved_modulus_through_the_generic_reader(skeletons, tmp_path):
    """`stiffness_ok` reads its members' modulus by `backbone_reader.facet`: a kit's solve of it, in a run that asks
    for it, reaches the check, which the check cache then leaves unkept; without one it reads `structure.data`'s."""
    from aicad import structure
    from aicad.core.units import N
    from tests.structure.e6_rigs import cantilever

    base = cantilever()

    class Soft(base):
        def checks(self):
            yield structure.stiffness_ok(self.bar.end, self.base, load=10 * N, within=1 * mm)
            yield sk_vib.hot_modulus(factor=0.5)

    def stiff(result):
        return next(c for c in result.checks if c.name.startswith("stiffness_ok"))

    plain = stiff(build(base(), only=["stiffness_ok"]))
    same = stiff(build(Soft(), only=["stiffness_ok"]))
    assert (same.status, same.message) == (plain.status, plain.message)  # no solve asked: the fallback's
    cache = BuildCache.for_root(tmp_path)
    soft = build(Soft(), only=["stiffness_ok", "sk_vib"], cache=cache)
    # half the modulus: the bar gives twice as much (bending and stretch both scale with 1/E here)
    assert "centre 0.145µm" in plain.message and "centre 0.29µm" in stiff(soft).message
    uncached = soft.check_cache["uncached"]
    assert any("stiffness_ok" in label and "modulus" in why for label, why in uncached), uncached


def test_the_skeletons_take_no_core_edit():
    """No module of aicad names a skeleton kit, its facets, kinds or codes."""
    src = Path(__file__).resolve().parents[2] / "src" / "aicad"
    words = ("growth_kit", "rf_kit", "vib_kit", "sk_shift", "sk_pattern", "sk_f1", "sk_antenna", "sk_structure",
             "sk-hot-gap", "sk-low-mode", "sk_expansion")
    named = [p for p in src.rglob("*.py") if any(w in p.read_text(encoding="utf-8") for w in words)]
    assert not named, named
