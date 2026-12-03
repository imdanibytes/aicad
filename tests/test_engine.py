"""The car engine example (`examples/engine`), build steps 1 and 2: the bottom end, the head and valvetrain. It builds
with every check passing; its displacement, read from the bores and the four solved strokes, is the class's 1,587cc
within 0.5%; the crowns stand at the deck at TDC; the mains, big ends, end float, fits, rods, gudgeon pins and cap bolts
pass. The top end: the compression ratio is 10.5 within 0.2 (its chamber's closed form against the chamber's solid,
measured); every valve clears its piston and its neighbour over the 720deg cycle; the cam drives' checks pass at the
redline; the head bolts fit and clamp. Step 3, the timing, oil and coolant: the HTD 8M cam belt turns both cams at
exactly half the crank (the 21T sprocket against the 42T pulleys, tied to each CamDrive's ratio) with at least six teeth
in mesh on the crank; the oil circuit, strainer to every big end and cam journal, and the coolant circuit, pump inlet
through the jackets and thermostat to the outlet, are each sealed and apart, their O-rings pass at their pressures; the
gerotor pump's flow covers the bearings' side flow at idle and at the redline. Step 4, the intake, exhaust, ignition
and cam cover: the plugs sit in the chambers clear of the crowns and valves, the injectors' sprays stay inside the
ports, the intake and the exhaust each reach every valve sealed and apart, and every new joint is bolted and its
gasket clamped.

The checks are read at `level="heavy"` (check levels), the exact forms these tests mean: the sweeps over every pose and
the passages traced in full. The cycle's sweep (`mech.turns_ok` over the linkage's 720deg, both cam drives moving with
it) runs in the build again since the sweep speed-up (GitHub #29); the shared build here skips it and the build order
(`skip=["turns", "build_order"]`, the build order tested by its own sub-assemblies' packs) and
`test_the_cycle_sweeps_clear` runs the sweep on its own (`only=["turns"]`), slow like the rest."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.measure_expr import measure

ENGINE = Path(__file__).parent.parent / "examples" / "engine"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(ENGINE, tmp_path_factory.mktemp("e") / "engine", ignore=IGNORE))
    return build_file("parts/engine.py", root=root, skip=["turns", "build_order"], level="heavy")


def _named(result, name):
    [found] = [c for c in result.checks if c.name == name]
    return found


def test_it_builds_with_every_check_passing(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [(c.name, c.message) for c in bad]
    errors = [d for d in result.diagnostics if d.level == "error" and d.suppressed_reason is None]
    assert not errors, [(d.code, d.message[:200]) for d in errors]


def test_its_displacement_is_measured_within_half_a_percent(result):
    displacement = _named(result, "displacement")
    assert displacement.passed
    cc = float(displacement.measured.removesuffix("cc"))
    assert abs(cc - 1587.0) / 1587.0 <= 0.005
    assert _named(result, "stroke").passed and _named(result, "deck height stack").passed


def test_the_crowns_stand_at_the_deck_at_tdc(result):
    for n in (1, 4):
        assert _named(result, f"piston {n}'s crown at TDC under the deck").passed


def test_the_cycle_sweeps_clear(tmp_path):
    """The four strokes and both cam drives swept over 720deg as one motion of the crank, each cam at its own timing:
    every pair of links kept apart, and every valve train clear of the head, the pistons and the other drive's."""
    root = Path(shutil.copytree(ENGINE, tmp_path / "engine", ignore=IGNORE))
    swept = build_file("parts/engine.py", root=root, only=["turns"], level="heavy")
    [sweep] = [c for c in swept.checks if c.name.startswith("turns")]
    assert sweep.name == "turns(cycle)" and sweep.passed, sweep.message
    assert "720deg" in sweep.message


def test_the_bearings_and_strength_checks(result):
    names = {c.name for c in result.checks}
    for n in range(1, 6):
        assert any(name.startswith(f"main {n}") for name in names)
    for n in range(1, 5):
        assert any(name.startswith(f"big end {n}") for name in names)
    for name in ("crank end float", "rod buckling at peak pressure", "gudgeon pin bending at peak pressure",
                 "gudgeon pin shear at peak pressure", "main cap bolts' clamp against the peak main load"):
        assert _named(result, name).passed


def test_the_compression_ratio_is_within_a_fifth(result):
    cr = _named(result, "compression ratio")
    assert cr.passed, cr.message
    ratio = float(cr.measured.split(":")[0])
    assert abs(ratio - 10.5) <= 0.2


def test_the_chamber_measured_is_the_closed_form_the_ratio_reads(result):
    roof = float(re.search(r"the pent roof ([0-9.]+)cc", _named(result, "compression ratio").measured).group(1))
    volume = measure(result, "volume(head.chambers[0])")["value"]["value"] / 1000.0
    assert abs(volume - roof) <= 0.01, (volume, roof)


def test_every_valve_clears_its_piston_and_its_neighbour(result):
    for name in ("intake valve to piston", "exhaust valve to piston", "intake to exhaust valve in the overlap"):
        found = _named(result, name)
        assert found.passed, found.message
        least = float(found.measured.split("mm")[0])
        assert least > 0


def test_the_cam_drives_checks_pass_at_the_redline(result):
    cams = [c for c in result.checks if c.name.startswith(("intake cams", "exhaust cams"))]
    assert len(cams) >= 12
    assert all(c.passed for c in cams), [(c.name, c.message) for c in cams if not c.passed]
    assert any("3250rpm" in c.message for c in cams)  # the cams at half the crank's 6500


def test_the_head_bolts_fit_and_clamp(result):
    for name in ("head bolts in the deck", "head bolts' clamp on a fire ring", "head bolt stress at preload"):
        assert _named(result, name).passed


def test_the_cam_belt_turns_the_cams_at_half_the_crank_with_its_teeth_in_mesh(result):
    """The timing drive (build step 3): the crank's 21T sprocket over each 42T cam pulley is the CamDrive's ratio=0.5
    exactly; the crank's wrap meshes at least 6 teeth; the loop is a stock HTD 8M length; the cams' torque at idle and
    at the redline stays within the belt's working tension with the slack span taut."""
    for cams in ("intake cams", "exhaust cams"):
        found = _named(result, f"cam belt ratio: crank to {cams}")
        assert found.passed and "1:2" in found.measured, found.message
    mesh = _named(result, "cam belt: teeth in mesh on the crank")
    assert mesh.passed and int(mesh.measured.split()[0]) >= 6, mesh.message
    length = _named(result, "belt_ok(belt): length")
    assert length.passed and "stock loop" in length.message, length.message
    for at in ("idle", "redline"):
        for rule in ("effective tension", "slack span taut"):
            found = _named(result, f"cam belt: {rule} at {at}")
            assert found.passed, found.message


def test_the_oil_and_coolant_circuits_are_sealed_and_apart(result):
    """passages_ok over the whole engine: the oil from the strainer to the four big ends and ten cam journals in one
    sealed chamber, the coolant from the pump's inlet to the thermostat's outlet in another; the glands pass."""
    for name in ("oil circuit: sealed, the strainer to every big end and cam journal, apart from the coolant",
                 ("coolant circuit: sealed, the pump's inlet through the jackets and the thermostat to its outlet, "
                  "apart from the oil")):
        found = _named(result, name)
        assert found.passed and "sealed" in found.message, found.message
    glands = [c for c in result.checks if "O-ring" in c.name]
    assert len(glands) >= 4 * 4 and all(c.passed for c in glands), [(c.name, c.message) for c in glands if not c.passed]


def test_the_oil_pumps_flow_covers_the_bearings_demand(result):
    """The gerotor's delivery (13.9cc a crank turn) at hot idle and at the redline, against the plain bearings' side
    flow (Shigley) with a 1.5 margin."""
    for at in ("idle", "redline"):
        found = _named(result, f"oil pump flow at {at}")
        assert found.passed, found.message
        flow = float(found.measured.split("L/min")[0])
        need = float(re.search(r"the bearings' ([0-9.]+)L/min", found.expected).group(1))
        assert flow >= 1.5 * need > 0


def test_the_spark_plugs_sit_in_the_chambers_clear_of_the_crowns_and_valves(result):
    """Build step 4, the ignition: each M14x1.25 19mm-reach plug's end flush with the roof's ridge (its thread in the
    head's is a found thread relation: `test_every_thread_is_found_and_engaged`); its spark gap inside the chamber; its
    ground strap over the crown at TDC and its electrodes clear of every valve's face over the 720deg cycle."""
    for name in ("spark plugs' ends flush with the roof",
                 "spark plugs' head threads' strip strength", "spark gaps in the chambers"):
        found = _named(result, name)
        assert found.passed, found.message
    for name in ("spark plugs' straps over the crowns at TDC", "spark plugs' electrodes clear of the valves"):
        found = _named(result, name)
        assert found.passed, found.message
        assert float(found.measured.split("mm")[0]) >= 3.0
    coils = [c for c in result.checks if c.name.startswith("coil ")]
    assert len(coils) == 4 and all(c.passed for c in coils), [(c.name, c.message) for c in coils]


def test_the_injectors_aim_inside_the_ports(result):
    """Each twin spray's line, from the injector's tip to the back of its intake valve's head, stays at least 2mm
    inside the head's port; the two sprays part by a twin-spray injector's angle; the injectors' O-rings pass."""
    aim = _named(result, "injectors' sprays clear of the intake ports' walls")
    assert aim.passed, aim.message
    assert float(aim.measured.split("mm")[0]) >= 2.0
    assert _named(result, "injectors' twin sprays' angle").passed
    rings = [c for c in result.checks if c.name.startswith("injectors' ") and "O-ring" in c.name]
    assert len(rings) == 8 and all(c.passed for c in rings)


def test_the_intake_and_exhaust_reach_every_valve_sealed_and_apart(result):
    """passages_ok with every valve shut: the throttle's mouth reaches all eight intake valves' ports, the collector's
    outlet all eight exhaust valves', each sealed from the air and apart from the other, the oil, the coolant and the
    fuel."""
    intake = _named(result, "intake: sealed, the throttle's mouth through the plenum and the runners to every intake "
                            "valve, apart from the exhaust, the oil, the coolant and the fuel")
    exhaust = _named(result, "exhaust: sealed, every exhaust valve through the manifold to the collector's outlet, "
                             "apart from the oil, the coolant and the fuel")
    for found in (intake, exhaust):
        assert found.passed and "sealed" in found.message, found.message


def test_the_manifolds_and_cover_are_bolted_and_their_gaskets_clamped(result):
    for name in ("intake manifold's bolts in the head", "intake manifold gasket's clamp",
                 "exhaust manifold gasket's clamp", "cam cover's bolts in the head's lugs",
                 "cam cover gasket's squeeze", "cam cover gasket's groove fill", "cam cover bolts' clamp on its gasket",
                 "throttle body's bolts in the plenum's pad", "heat shield's bolts in the manifold's bosses"):
        found = _named(result, name)
        assert found.passed, found.message


def test_every_thread_is_found_and_engaged(result):
    """W1 (relations): no thread is allowed into its tapped hole by hand. Every bolt, plug, stud end, spark plug, the
    switch's spigot and the filter's nipple in a tapped hole (or a nut) is a found thread relation: `parts-overlap`
    reads it less its thread's zone, and `thread-engagement` finds each engaged and none bottomed out."""
    from aicad.kernel.related import of_kind

    # two model faults no thread explains, left visible (W1 task 9's report): the dipstick's tube through the
    # block's mount boss and the mount bracket, and the rear main cap's bolt heads below the sump face
    known = ("lubrication.dipstick", "block.cap_bolts[8]", "block.cap_bolts[9]")
    loud = [d for d in result.diagnostics if d.code in ("parts-overlap", "thread-engagement")
            and d.suppressed_reason is None and not any(k in f.path for f in d.flags for k in known)]
    assert not loud, [d.message[:300] for d in loud]
    threads = of_kind(result.built, "thread")
    threaded = {type(r.a).__name__ for r in threads} | {type(r.b).__name__ for r in threads}
    for kind in ("SparkPlug", "Stud", "Nut", "OilPressureSwitch", "FilterNipple", "CoverPost", "Screw"):
        assert kind in threaded, kind
    plugs = [r for r in threads if "SparkPlug" in (type(r.a).__name__, type(r.b).__name__)]
    assert len(plugs) == 4 and all(abs(r.thread.length - 17.5) < 1e-6 for r in plugs)
