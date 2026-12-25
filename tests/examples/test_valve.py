"""The hose pressure regulator example (`examples/valve`): it builds clean, every check passing; its chambers join the
inlet to the outlet through the piston, sealed, the spring chamber vented, and the piston on its seat parts them; its
wetted walls hold 15 bar and 10^6 cycles of 10; the three glands, the spring (its 10^7 strokes too), the bonnet's
thread, the hose washer and the regulation pass (fluids round two: the seal line matched to the tube's O-ring holds the
set point within 0.1 bar over 3 to 8 bar in). The diaphragm variant (`parts/diaphragm.py`) builds clean open and shut,
its diaphragm clamped, its dead band the tube's X-ring's alone."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

VALVE = Path(__file__).parents[2] / "examples" / "valve"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(VALVE, tmp_path_factory.mktemp("v") / "valve", ignore=IGNORE))
    return build_file("parts/valve.py", root=root, level="medium")  # the chambers and walls (check levels)


def _named(result, name):
    [check] = [c for c in result.checks if c.name == name]
    return check


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    assert len(result.checks) == 39


def test_its_chambers(result):
    open_ = _named(result, "passages(inlet, outlet)").message
    assert "inlet and outlet: " in open_ and "vent regulator.bonnet.vent reaches the outside air" in open_
    assert "wetting body, washer, seat, pad, guide, bonnet, piston, head_ring, rod_ring" in open_
    shut = _named(result, "passages(inlet, outlet) shut").message
    assert "outlet: " in shut and "; inlet: " in shut and "(moved: piston by (0, 0, -1.5)mm" in shut


def test_its_walls_hold_15_bar(result):
    walls = _named(result, "walls at 15bar").message
    for part in ("body", "guide", "bonnet", "piston"):
        assert f"{part} " in walls
    assert "a clamped plate 28.0mm across" in walls  # the bonnet's top wall over the outlet chamber


def test_its_walls_and_spring_are_cycled(result):
    """Task E (findings 9 and 11): the walls over 10^6 cycles of 0 to 10 bar, the spring over 10^7 strokes."""
    walls = _named(result, "walls at 10bar, 10^6 cycles")
    assert walls.passed, walls.message
    # the bonnet's G3/4 nipple at its root: the wall r 7 to its minor radius 12.06, the end load p inside the
    # bonnet's largest wetted radius 14: 1 x 196/(145.4 - 49) = 2.03MPa, Kt 1 + 2 sqrt(0.640327/0.137329) = 5.32,
    # so 5.41 amplitude and mean; brass at 10^6 in tension 125.7MPa: 1/n = 5.41/125.7 + 5.41/330, n 16.8 (its top
    # wall, a clamped plate round the outlet's concentric bore, is no port: Kt 1)
    assert ("bonnet at (3.5, 6.06, 89)mm (the G3/4 thread's root, the wall r 7.00 to 12.06mm: the end load's axial "
            "stress (p inside r 14.0mm), Kt 5.3: 5.41MPa amplitude and mean against Sf 126MPa and Sut 330MPa): "
            "Goodman safety 16.8") in walls.message
    # the body's M36x1.5 under the bonnet (the joint): the wall r 13 to 17.19, p inside r 13: 169/(295.4 - 169) =
    # 1.34MPa, Kt 5.16: 3.45 amplitude and mean, n 26.4
    assert ("body at (-17.19, 0, 31)mm (the M36x1.5 thread's root under its mating part, the wall r 13.00 to "
            "17.19mm: the joint's end load's axial stress (p inside r 13.0mm), Kt 5.2: 3.45MPa") in walls.message
    assert "Goodman safety 26.4" in walls.message
    for part in ("guide", "piston"):
        assert f"{part} at (" in walls.message
    spring = _named(result, "spring: fatigue")
    assert spring.passed and spring.measured == "169MPa"
    assert spring.expected == "<= 256MPa (tau_kH from tau_k1 450MPa)"


def test_its_wrench_flats(result):
    """The valve's finding 14: the body's hex 36 across flats over its socket and the bonnet's two flats 41 across,
    each flat half its width across from the axis; milled, so the turning lint accepts them by itself; each long
    enough for its open-end spanner's jaw."""
    import numpy as np

    from aicad.core.flats import WrenchFlats
    from aicad.kernel.faces import centroid, plane_normal

    def flats(part):
        node = result.built.children[part]
        table = node.local_body.table.faces
        faces = [k.face for k, tags in table.items()
                 if any(t.role == "flat" and isinstance(t.feature, WrenchFlats) for t in tags)]
        return [round(abs(float(np.array(centroid(f)) @ np.array(plane_normal(f)))), 6) for f in faces]

    assert flats("body") == [18.0] * 6
    assert flats("bonnet") == [20.5] * 2
    milled = [d for d in result.diagnostics if d.code == "turn-off-axis" and ".flats." in d.message]
    assert len(milled) == 2 and all(d.suppressed_reason == WrenchFlats.MILLED for d in milled)
    assert _named(result, "body flats take a 36mm spanner").passed
    assert _named(result, "bonnet flats take a 41mm spanner").measured == "18mm long"


def test_its_regulation(result):
    assert _named(result, "regulator: set point at 3bar in").measured == "1.71bar"
    assert _named(result, "regulator: set point at 8bar in").measured == "1.76bar"
    assert _named(result, "regulator: set point drift over 3 to 8bar in").measured == "+0.055bar"
    assert _named(result, "regulator: dead band").measured == "±0.48bar"  # at 8 bar, where the tube's ring drags most
    assert "the outlet line drops" in _named(result, "regulator: droop at 15 L/min").message


def test_its_probes_read_the_regulation(result):
    """Simulation mode: at the default inlet (3 bar) the outlet probe is the set point check's 1.71bar, the dead band
    either side of it, and the lift the full flow needs is the check's."""
    from aicad.sim import read_probes

    probes, errors = read_probes(result.built, result.profile)
    by = {p.name: p for p in probes}
    assert not errors
    assert by["outlet pressure"].unit == "bar" and f"{by['outlet pressure'].value:.2f}bar" == "1.71bar"
    assert by["outlet, rising (closes)"].value - by["outlet pressure"].value == pytest.approx(0.42, abs=0.01)
    assert f"{by['lift for 15 L/min'].value:.2f}mm" == _named(result, "regulator: lift for 15 L/min at 3bar").measured


def test_a_sweep_of_the_inlet(tmp_path):
    """Below the set point the outlet follows the inlet (the piston stands open, no lift is read); above it the
    outlet holds about 1.7 bar, rising a little with the inlet (the rim's land: 0.055 bar over 3 to 8); only the root's param changes, so the parts hit."""
    from aicad.sim.sweep import csv_text, parse_range, run

    root = Path(shutil.copytree(VALVE, tmp_path / "valve", ignore=IGNORE))
    out = run("parts/valve.py", root, parse_range("inlet=1bar,3bar,8bar"))
    by = {s.name: s for s in out["series"]}
    assert by["outlet pressure"].values == pytest.approx([1.0, 1.707, 1.762], abs=0.005)
    assert by["lift for 15 L/min"].values[0] is None and by["lift for 15 L/min"].values[1] > 0
    assert csv_text(out).splitlines()[0].startswith("inlet (bar),outlet pressure (bar),")


def test_its_build_order(tmp_path_factory):
    """Item 2 of plan rev 2: the O-rings ride their parts (`ride`), a thread's sweep envelope is a tube, so the valve
    has a build order again, each step saying how it goes on."""
    root = Path(shutil.copytree(VALVE, tmp_path_factory.mktemp("v") / "valve", ignore=IGNORE))
    r = build_file("parts/valve.py", root=root, level="heavy", only=["build_order"])
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert c.passed, c.message
    steps = {line.split()[1]: line for line in c.message.splitlines() if line[:2].strip().isdigit()}
    assert len(steps) == 8 and set(steps) >= {"body", "guide", "piston", "bonnet", "spring"}, c.message
    assert "with head_ring" in steps["piston"] and "with rod_ring, static_ring" in steps["guide"], c.message
    assert "(screwed onto body; " in steps["bonnet"], c.message  # its tapped bore on the body's thread
    assert not {"head_ring", "rod_ring", "static_ring"} & set(steps)  # no O-ring has a step of its own


def test_a_seal_left_loose_names_ride(tmp_path_factory):
    """Without its rides the O-rings are parts of their own, squeezed in their grooves: no order frees them, and the
    message says to ride each on its grooved part."""
    root = Path(shutil.copytree(VALVE, tmp_path_factory.mktemp("v") / "valve", ignore=IGNORE))
    src = root / "parts" / "valve.py"
    text = src.read_text()
    loose = "\n".join(line for line in text.splitlines() if "self.ride(" not in line)
    assert loose != text
    src.write_text(loose)
    r = build_file("parts/valve.py", root=root, level="heavy", only=["build_order"])
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert not c.passed and c.code == "no-build-order", c.message
    assert "goes on with the part whose groove holds it: ride it on that part" in c.message, c.message


@pytest.fixture(scope="module", params=[1.0, 0.0], ids=["open", "shut"])
def diaphragm(request, tmp_path_factory):
    root = Path(shutil.copytree(VALVE, tmp_path_factory.mktemp("d") / "valve", ignore=IGNORE))
    return request.param, build_file("parts/diaphragm.py", root=root, overrides={"lift": f"{request.param}mm"},
                                     level="medium")


def test_the_diaphragm_variant_builds_clean(diaphragm):
    lift, result = diaphragm
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    names = {c.name: c for c in result.checks}
    assert ("passages(inlet, outlet) shut" in names) == (lift == 0)
    assert "compressed 25%" in names["diaphragm seated"].message
    assert names["regulator: dead band"].measured == "±0.12bar"


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("valve/parts/diaphragm.py", "valve/parts/valve.py")
