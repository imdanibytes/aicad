"""The growth kit (`aicad.kits.growth`, analysis layer spec §2.8, §4 row P5): `growth.free` and `growth.gap_hot_ok` on
models built from geometry.

- A uniform-ΔT bar held at one end: its far end's shift is α·ΔT·L, its strain α·ΔT; two bars end to end grow as one.
- The example (`Bed`): an aluminium heat-spreader plate (300 x 40 x 10mm) carrying a driver, resting on a steel frame
  bar, its far end 0.2mm from a steel stop on the frame. The plate at 60°C (its service_temp) against the frame's
  25°C grows 150mm x 23.1e-6 x 40K = 0.139mm toward the stop, the frame carries the stop 0.009mm away: 0.070mm hot,
  under the 0.1mm the check asks for (`hot-gap`), though the cold gap() passes. With a thermal.network solving the
  temperatures instead (8W on the plate in 25°C air) the hot gap is read across the network's band.
- A material with no α (a GT2 belt's) is `missing-input` naming `[materials.gt2_belt] expansion`; the project's key
  or the class's `expansion` gives it.
- The growth declarations are analyses, heavy checks: a fast build declares them and runs none (they are above it).
- `aicad analyse` prints the shift table, and a second run replays growth.free from the facet store.
- The kit took no core edit: no module of `aicad` outside its package names it."""
import math

import pytest

from aicad import Assembly, Box, Part, W, build, gap, mm
from aicad.kits import thermal
from aicad.analysis import PartKey, PortKey
from aicad.analysis import store as fs
from aicad.cache import BuildCache
from aicad.kits import growth
from aicad.kits.growth.growth_data import ALUMINIUM_A, STEEL_A

ALPHA = ALUMINIUM_A.number


class Bar(Part):
    process = "cnc"
    material = "aluminium_6061"
    service_temp = 70  # ΔT 50K over the 20°C the model is drawn at

    def __init__(self, length=300 * mm, **params):
        super().__init__(**params)
        self.length = length

    def build(self):
        self.body = Box(self.length, 20 * mm, 10 * mm)
        self.port("left", self.body.left)
        self.port("right", self.body.right)


class OneBar(Assembly):
    def build(self):
        self.bar = Bar()

    def checks(self):
        yield growth.free(anchor=self.bar.left)


class TwoBars(Assembly):
    def build(self):
        self.a = Bar(length=200 * mm)
        self.b = Bar(length=100 * mm).at(150 * mm, 0 * mm, 0 * mm)  # end to end: a's right face on b's left

    def checks(self):
        yield growth.free(anchor=self.a.left)


def _grown(part):
    from aicad.check_run import CheckRun, running
    from aicad.checks import _CHECKING
    from aicad.kernel.mass import MassReader
    from aicad.kits.growth.kernel.growth_reader import growth_of

    result = build(part)
    built, profile = result.built, result.profile
    token = _CHECKING.set(built.part)
    try:
        declared = list(built.part.checks())
        decl = next(d for d in declared if isinstance(d, growth.FreeAnalysis))
        with running(CheckRun(mass=MassReader(built, profile))):
            return built, growth_of(built, decl, profile, declared)
    finally:
        _CHECKING.reset(token)


def test_a_uniform_bar_grows_alpha_dt_l():
    built, solved = _grown(OneBar())
    root = built.part.path
    dx, dy, dz = solved["shift"].values[PortKey(f"{root}.bar.right")]
    assert dx == pytest.approx(ALPHA * 50 * 300, rel=1e-9) and abs(dy) < 1e-12 and abs(dz) < 1e-12
    assert solved["shift"].values[PortKey(f"{root}.bar.left")] == pytest.approx((0, 0, 0), abs=1e-12)
    assert solved["strain"].values[PartKey(f"{root}.bar")] == pytest.approx(ALPHA * 50, rel=1e-12)
    lo, hi = solved["shift"].bands[PortKey(f"{root}.bar.right")]
    assert lo[0] == pytest.approx(ALUMINIUM_A.band[0] * 50 * 300) and hi[0] == pytest.approx(ALUMINIUM_A.band[1] * 50 * 300)
    assert "free expansion only" in " ".join(str(a.value) for a in solved["shift"].assumed)


def test_two_bars_end_to_end_grow_as_one():
    built, solved = _grown(TwoBars())
    root = built.part.path
    dx = solved["shift"].values[PortKey(f"{root}.b.right")][0]
    assert dx == pytest.approx(ALPHA * 50 * 300, rel=1e-9)
    assert solved["shift"].origins[PortKey(f"{root}.b.right")] == f"{root}.a -> {root}.b"


# --- the example: a hot plate on a steel frame -------------------------------------------------------------------


class Frame(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(400 * mm, 40 * mm, 20 * mm)


class Stop(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(10 * mm, 40 * mm, 20 * mm)
        self.port("face", self.body.left)


class Plate(Part):
    """A heat-spreader plate under a stepper driver: 60°C in use (declared)."""

    process = "cnc"
    material = "aluminium_6061"
    service_temp = 60

    def build(self):
        self.body = Box(300 * mm, 40 * mm, 10 * mm)
        self.port("end", self.body.right)


class Bed(Assembly):
    min_gap = 0.1

    def build(self):
        self.frame = Frame()
        self.plate = Plate().at(0 * mm, 0 * mm, 20 * mm)  # on the frame's top
        self.stop = Stop().at(155.2 * mm, 0 * mm, 20 * mm)  # its face 0.2mm past the plate's end

    def checks(self):
        yield gap(self.plate.end, self.stop.face, at_least=0.1 * mm)
        yield growth.free(anchor=self.frame)
        yield growth.gap_hot_ok(self.plate.end, self.stop.face, min=self.min_gap * mm)


def _lines(result) -> dict:
    return {c.name: c for c in result.checks}


def _hand_hot_gap() -> float:
    """0.2mm, less the plate's end moving 150mm x α_Al x 40K toward the stop, plus the frame carrying the stop: from
    the frame's centre (0, 0, 10) to its contact with the stop (155.2, 0, 20), 155.2mm x α_steel x 5K, less the stop's
    own 5mm back from that contact to its face."""
    return 0.2 - 150 * ALPHA * 40 + 155.2 * STEEL_A.number * 5 - 5 * STEEL_A.number * 5


def test_the_plate_on_the_frame_closes_its_gap_hot():
    lines = _lines(build(Bed(), only=["growth", "gap"]))
    assert lines["gap(plate.end, stop.face)"].passed  # cold: 0.2mm
    grown = lines["growth.free"]
    assert grown.passed and "3 parts from frame" in grown.message and "free expansion only" in grown.message
    hot = lines["growth.gap_hot_ok(plate.end, stop.face)"]
    assert not hot.passed and hot.code == "hot-gap", hot.message
    assert hot.measured.value == pytest.approx(_hand_hot_gap(), abs=1e-6)
    assert math.isclose(_hand_hot_gap(), 0.0703, abs_tol=5e-4)
    assert "hot 0.070mm" in hot.message and "from 0.200mm cold" in hot.message
    assert any(i.name == "cold gap" and i.provenance == "measured" for i in hot.inputs)


def test_a_looser_limit_passes_and_a_straddled_one_warns():
    ok = _lines(build(type("B", (Bed,), {"min_gap": 0.05})(), only=["growth"]))
    assert ok["growth.gap_hot_ok(plate.end, stop.face)"].passed
    assert ok["growth.gap_hot_ok(plate.end, stop.face)"].warns is None
    # the band runs 0.067 to 0.072 (each α across its sources): 0.07 sits inside it
    near = _lines(build(type("B", (Bed,), {"min_gap": 0.07})(), only=["growth"]))
    line = near["growth.gap_hot_ok(plate.end, stop.face)"]
    assert line.passed and line.warns == "hot-gap-band" and "straddles 0.07mm" in line.message


def test_a_plain_build_runs_no_growth():
    result = build(Bed())
    names = {c.name for c in result.checks}
    assert "gap(plate.end, stop.face)" in names
    assert not any(n.startswith("growth.") for n in names)
    assert any(a.name.startswith("growth.free") and a.level == "heavy" for a in result.above), result.above


class NetBed(Bed):
    """The plate's 60°C solved instead: an 8W driver on it in 25°C still air."""

    def checks(self):
        yield thermal.source(self.plate, 8 * W)
        yield thermal.network(ambient=25, convection=thermal.convection(5.0, 2.5, 10.0))
        yield growth.free(anchor=self.frame)
        yield growth.gap_hot_ok(self.plate.end, self.stop.face, min=0.1 * mm)


def test_the_network_s_temperatures_and_bands_carry_into_the_hot_gap():
    lines = _lines(build(NetBed(), only=["growth"]))
    grown = lines["growth.free"]
    assert grown.passed and "solved by thermal.network" in grown.message, grown.message
    hot = lines["growth.gap_hot_ok(plate.end, stop.face)"]
    # the network's 45°C plate: 0.158mm nominal, its band 0.040 to 0.251mm straddling the 0.1mm asked for
    assert hot.passed and hot.warns == "hot-gap-band" and "straddles 0.1mm" in hot.message, hot.message
    assert hot.measured.value == pytest.approx(0.158, abs=2e-3)
    # every temperature of the network has a band, so the hot gap's is wider than the α's alone
    said = hot.message.split("(")[1].split(")")[0]
    lo, hi = (float(x.rstrip("m")) for x in said.split(" to "))
    assert hi - lo > 0.01 and lo <= hot.measured.value <= hi
    assert any(i.name == "convection h" for i in hot.inputs)


class TwoNets(Bed):
    """Two networks: growth.free names the one it reads (network=), else it is refused as ambiguous."""

    pick = "warm"

    def checks(self):
        yield thermal.source(self.plate, 8 * W)
        yield thermal.network(ambient=25, name="warm")
        yield thermal.network(ambient=60, name="hot")
        yield growth.free(anchor=self.frame, network=self.pick)
        yield growth.gap_hot_ok(self.plate.end, self.stop.face, min=0.01 * mm)


def test_network_names_which_temperatures_growth_reads():
    def hot(pick):
        return _lines(build(type("T", (TwoNets,), {"pick": pick})(), only=["growth"]))

    warm, hotter = hot("warm"), hot("hot")
    assert warm["growth.free"].passed and hotter["growth.free"].passed
    # 35K hotter air: the plate grows further into the gap (it is longer than the frame's lever to the stop)
    assert hotter["growth.gap_hot_ok(plate.end, stop.face)"].measured.value < \
        warm["growth.gap_hot_ok(plate.end, stop.face)"].measured.value
    wrong = hot("nope")["growth.free"]
    assert wrong.code == "missing-input" and "'nope'" in wrong.message and "warm, hot" in wrong.message, wrong.message
    either = hot(None)["growth.free"]
    assert either.code == "bad-check-args" and "say which it reads" in either.message, either.message


def test_a_class_expansion_out_of_range_is_refused():
    class Micro(Plate):
        expansion = 23  # µm/(m·K) given by mistake: refused, not read as 23/K

    class Odd(Plate):
        expansion = (20e-6, 25e-6, 30e-6)  # low over nominal

    for plate in (Micro, Odd):
        bed = type("B", (Bed,), {"build": lambda self, p=plate: (
            setattr(self, "frame", Frame()), setattr(self, "plate", p().at(0 * mm, 0 * mm, 20 * mm)),
            setattr(self, "stop", Stop().at(155.2 * mm, 0 * mm, 20 * mm)))})
        line = _lines(build(bed(), only=["growth"]))["growth.gap_hot_ok(plate.end, stop.face)"]
        assert line.code == "missing-input" and f"{plate.__name__}.expansion" in line.message, line.message


class Belt(Part):
    process = "cnc"
    material = "gt2_belt"

    def build(self):
        self.body = Box(100 * mm, 40 * mm, 10 * mm)
        self.port("end", self.body.right)


class BeltBed(Bed):
    def build(self):
        self.frame = Frame()
        self.plate = Belt().at(105.2 * mm, 0 * mm, 20 * mm)
        self.stop = Stop().at(160.4 * mm, 0 * mm, 20 * mm)


def test_a_material_with_no_alpha_names_the_key_that_gives_it(tmp_path):
    hot = _lines(build(BeltBed(), only=["growth"]))["growth.gap_hot_ok(plate.end, stop.face)"]
    assert not hot.passed and hot.code == "missing-input", hot.message
    assert "[materials.gt2_belt] expansion = 23e-6" in hot.message and "gt2_belt" in hot.message

    class Declared(Belt):
        expansion = 20e-6

    fixed = type("B", (BeltBed,), {"build": lambda self: (
        setattr(self, "frame", Frame()), setattr(self, "plate", Declared().at(105.2 * mm, 0 * mm, 20 * mm)),
        setattr(self, "stop", Stop().at(160.4 * mm, 0 * mm, 20 * mm)))})
    line = _lines(build(fixed(), only=["growth"]))["growth.gap_hot_ok(plate.end, stop.face)"]
    assert line.code != "missing-input", line.message


def test_the_project_s_materials_table_gives_an_alpha(tmp_path):
    from aicad.analysis.kits import material_property
    from aicad.profile import load_profile
    from aicad.settings import ProfileError

    (tmp_path / "project.toml").write_text("[materials.gt2_belt]\nexpansion = 1.2e-5\n"
                                           "[materials.cf_petg]\ndensity = \"1.3g/cm3\"\nexpansion = 5.5e-5\n")
    profile = load_profile(tmp_path / "project.toml")
    assert profile.material_props == {"gt2_belt": {"expansion": 1.2e-5}, "cf_petg": {"expansion": 5.5e-5}}
    assert material_property("expansion", "gt2_belt", profile)[0] == 1.2e-5
    assert material_property("expansion", "aluminium_6061", profile)[0] == ALPHA  # the kit's table
    (tmp_path / "project.toml").write_text("[materials.gt2_belt]\nexpansion = 12\n")  # µm/(m·K): refused
    with pytest.raises(ProfileError, match="1/K like 23e-6"):
        load_profile(tmp_path / "project.toml")


def test_gap_hot_ok_refuses_a_bad_spelling():
    from aicad.core.graph import ModelError

    class Bad(Bed):
        def checks(self):
            yield growth.gap_hot_ok(self.plate.end, self.stop.face)

    [line] = build(Bad()).checks  # refused as checks() is read, in any build
    assert line.code == "bad-check-args" and "give min=" in line.message, line.message
    with pytest.raises(ModelError, match="0mm or more"):
        growth.gap_hot_ok(None, None, min=-1 * mm)


# --- aicad analyse: the tables, and the store's replay ------------------------------------------------------------


@pytest.fixture
def counts():
    fs.reset_counts()
    yield fs.COUNTS
    fs.reset_counts()


def _stored(root):
    return build(NetBed(), cache=BuildCache.for_root(root), only=["growth"])  # one line: the same call source


def test_a_second_run_replays_the_growth(tmp_path, counts):
    _stored(tmp_path)
    assert counts["solves"]["growth.free"] >= 1
    fs.reset_counts()
    again = _stored(tmp_path)
    assert counts["solves"]["growth.free"] == 0 and counts["replays"]["growth.free"] >= 1, dict(counts["solves"])
    assert _lines(again)["growth.free"].passed


def test_aicad_analyse_prints_the_shift_table_and_a_second_run_replays_it(tmp_path):
    """Two `aicad analyse` processes on one project: the second replays every plugin, growth.free among them."""
    import subprocess
    import sys
    from pathlib import Path

    repo = Path(__file__).resolve().parents[2]
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "bed.py").write_text("from tests.analysis.test_growth_kit import NetBed\n__main_part__ = NetBed\n")

    def run(*facets) -> str:
        proc = subprocess.run([sys.executable, "-c", "import sys; from aicad.cli import main; sys.exit(main())", "analyse", "--root", str(tmp_path), "bed.py",
                               "--facet", ",".join(facets)], cwd=repo, capture_output=True, text=True, timeout=600,
                              env={**__import__("os").environ, "PYTHONPATH": str(repo)})
        assert proc.returncode in (0, 1), proc.stderr
        return proc.stdout

    out = run("shift", "strain")
    assert "growth.free on" in out and "shift[port] mm: 2 known" in out and "plate.end" in out, out
    assert "strain[part]" in out and "µε" in out and "growth.free" in out.splitlines()[0], out
    again = run("shift")
    assert "every plugin replayed from the facet store" in again.splitlines()[0], again


def test_the_kit_takes_no_core_edit():
    """No module of aicad outside the kit's package names it, its facets' plugin or codes (spec §2.8: a kit is one
    package and one .kit file)."""
    from pathlib import Path

    src = Path(__file__).resolve().parents[2] / "src" / "aicad"
    words = ("aicad.kits.growth", "growth.free", "growth.gap_hot_ok", "hot-gap", "growth_reader")
    kit = src / "kits" / "growth"
    named = [p for p in src.rglob("*.py") if kit not in p.parents and any(w in p.read_text(encoding="utf-8")
                                                                         for w in words)]
    assert not named, named
    assert (src / "builtin_kits" / "growth.kit").read_text(encoding="utf-8").startswith('module = "aicad.kits.growth"\n')
