"""R3 Task 9 step 4: HTMCNC, the all-aluminium howtomechatronics router reconstructed in `examples/htmcnc` (every
unknown fixed before the model in its ASSUMPTIONS.md), against the author's dial readings (ASSUMPTIONS §8). The
first result is frozen: nothing below was moved to fit a reading. One model error was fixed after it (the review):
the bench held each Y beam at one point, not along its bottom face as §2 says; the figures here are the fixed
model's, the first result's beside them.

- It builds clean: every check but tip_ok passes, and no warning or error is left unallowed.
- X's band (50N at the parked pose) brackets the author's 0.10mm: 88 to 201µm, centre 142µm (was 93 to 236, 162).
- Z's band (70N) centres within 2x of the author's 0.17mm: 225 to 390µm, centre 327µm, 1.92x (was 329, 1.93x).
- **Y misses, and the miss is pinned as the recorded result** (not loosened, not xfailed): 137 to 242µm, centre
  204µm against 0.10mm at 50N, 2.04x at the centre (was 208, 2.08x). The top term is the lower gantry beam (58%):
  the tip is 55mm under it and 225mm under the top one, so the X plate levers 66N onto the lower beam.
- **The load-point pushes all miss; X's split is pinned**: X's push at the gantry's top corner reads 0.88 of the
  tip's deflection against the author's 0.06 of 0.14 (0.43), 2.05x (was 0.94, 2.2x). Every push, its centre over
  the author's reading at 70N: X gantry top corner 175µm, 2.9x; X at the X plate 120µm, 2.0x; Y router middle
  97µm, 3.2x; Y lower gantry rail 182µm, 3.6x; Z router top 326µm, 2.5x; Z plate 270µm, 3.0x; Z gantry top
  133µm, 4.4x. The model's give is in the gantry (its sway along X, its beams' sag, twist and lever along Y and Z);
  the author's dial reads a stiffer gantry at every point it touched.

The diagnosis (the after-result review, ASSUMPTIONS "Found after the first result:"): besides the bench, no error
found. The X plate's four blocks tie both beams (its motion under Z's push a rigid lever on them); the beams lie
flat as §3 says; the corners read the bracket row once each; a hand check of Z (two flat 2040s on bracketed ends,
35N each and the overhang's couple) gives 0.28 to 0.35mm against the model's 0.33. What the model leaves out, as
candidates, none shown to be the cause: the steel HGR15 rails screwed along each gantry beam add nothing to the
beam on the loop (a rail is read as its guide only); credited as a full composite section, an upper bound, Y's
centre is 95µm and Z's 171µm, but X's split stays 0.92, so it does not account for the load points. The 2040's
torsion band's soft end (0.1·I on its weaker I, 1358mm⁴) is 4.2x under the It item publishes for its look-alike
40x20; torsion is 30% of Y's centre and 39% of Z's. The router mount's and the router's own give (a pin tip models
neither). Turning the beams on edge (their section only) makes Y and Z worse (418µm, 461µm).

The load-point pushes are read by reciprocity (Maxwell-Betti), not by loading each point. In a linear loop, the tip's
deflection along d under a force F·d at a point P equals P's deflection along d under F·d at the tip. So each push is
read from the tip_ok case along its own axis, on the loop tip_ok built, at the frame node nearest P on the part
pushed, carried rigidly to P (u + θ × (P − node)), scaled to 70N (`sensitivity.at`). It is read with every term at
its band's centre, and at the stiff and soft ends. A push down at P reads as the Z case's (up at the tip) deflection
up at P: the loop is linear, so both signs turn together. That linearity assumes the jaws' contacts (and every other
contact on the loop) keep their state, closed or open, under both loadings.

The sensitivity to ASSUMPTIONS §9's three and the alternatives (each "not the frozen model") are not run here: they
are `examples/htmcnc/sensitivity.py`'s, its output committed as `examples/htmcnc/SENSITIVITY.md` with the commit it ran
on, which this only checks is there. One build here, every check once: the loops are the ones tip_ok built and
solved (`sensitivity.captured`), never built again. No first-mode figure is pinned here."""
import importlib.util
import shutil
import time
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

HTMCNC = Path(__file__).parents[2] / "examples" / "htmcnc"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "*.md")
_spec = importlib.util.spec_from_file_location("htmcnc_sensitivity", HTMCNC / "sensitivity.py")
sens = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sens)
TIP, POINTS, PUSH, X_TIP_70 = sens.TIP, sens.POINTS, sens.PUSH, sens.X_TIP_70


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    """One build, every check: its result and the loops its tip_ok cases built and solved, by axis."""
    root = Path(shutil.copytree(HTMCNC, tmp_path_factory.mktemp("h") / "htmcnc", ignore=IGNORE))
    t = time.process_time()
    with sens.captured() as cases:
        result = build_file("parts/htmcnc.py", root=root)
    print(f"\nHTMCNC build, every check: {time.process_time() - t:.1f}s")
    assert set(cases) == {"x", "y", "z"}, sorted(cases)
    return result, cases


def _tip(result, axis):
    [c] = [c for c in result.checks if c.name == f"tip_ok {axis}"]
    return c


# found by parts-overlap after the assumptions were fixed (ASSUMPTIONS.md, Z screw): the Z screw's shaft 0.5mm into
# the Z plate's back and 3mm through its boss's top, kept as the model's and left unallowed, visible
Z_SCREW_IN_PLATE = "h_t_m_c_n_c.zplate and h_t_m_c_n_c.zscrew overlap by 799.309mm³"


def test_it_builds_clean(run):
    """Every check but tip_ok passes; every warning left is allowed, with its reason (the 10mm sheet's short
    engagements), but the Z screw's overlap with the Z plate, the recorded model's (Z_SCREW_IN_PLATE)."""
    built, _ = run
    assert built.built is not None
    bad = [c for c in built.checks if not c.name.startswith("tip_ok") and not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in built.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None
            and not d.message.startswith("tip_ok")]
    assert [(d.code, d.message[:len(Z_SCREW_IN_PLATE)]) for d in loud] == [("parts-overlap", Z_SCREW_IN_PLATE)], \
        [(d.code, d.message[:200]) for d in loud]


def _axis(run, axis):
    built, cases = run
    force, reading = TIP[axis]
    stiff, centre, soft = sens.band(cases[axis][3])
    print(f"\n{axis}: {stiff} to {soft}mm (centre {centre}) at {force:g}N against {reading}mm")
    print(_tip(built, axis).message)
    return stiff, centre, soft, reading


def test_x_brackets_its_reading(run):
    stiff, centre, soft, reading = _axis(run, "x")
    assert stiff <= reading <= soft, (stiff, centre, soft)


def test_z_centres_within_2x_of_its_reading(run):
    stiff, centre, soft, reading = _axis(run, "z")
    assert 0.5 <= centre / reading <= 2.0, (stiff, centre, soft)


# the frozen model's recorded misses (the module's docstring): pinned so that a change that moves them shows
Y_RECORDED = (0.1368, 0.2045, 0.2420)  # mm at 50N: centre 2.04x the author's 0.10mm
SPLIT_RECORDED = 0.88  # X's gantry corner over its tip at 70N: the author's 0.06/0.14 = 0.43, 2.05x


def test_y_misses_by_its_recorded_figures(run):
    """Y's band misses the author's 0.10mm, its centre 2.04x (the module's docstring: the lower gantry beam levered
    from the tip 55mm under it, the rails' own section left out): pinned as the recorded result."""
    stiff, centre, soft, reading = _axis(run, "y")
    assert centre / reading > 2.0  # the miss itself: were it to close, this is no longer the recorded result
    assert (stiff, centre, soft) == pytest.approx(Y_RECORDED, rel=0.02), (stiff, centre, soft)


def test_the_load_point_split_misses_by_its_recorded_figures(run):
    """X's push at the gantry's top corner reads 0.88 of the tip's at 70N against the author's 0.06 of 0.14 (0.43),
    2.05x: pinned as the recorded result. Every push is printed beside its reading."""
    _, cases = run
    for axis, what, unit, point, d, reading in POINTS:
        node, decl, loop, _ = cases[axis]
        reads, far = sens.at(node, loop, decl, unit, point, d, PUSH / TIP[axis][0])
        print(f"{axis} {what}: {reads} mm (stiff, centre, soft) at {PUSH:g}N, {far:.1f}mm from the node, against "
              f"{reading}mm")
    share = sens.corner_share(cases["x"])
    print(f"x: the corner's share {share:.2f} against {0.06 / X_TIP_70:.2f}")
    assert share / (0.06 / X_TIP_70) > 2.0  # the miss itself
    assert share == pytest.approx(SPLIT_RECORDED, abs=0.02), share


def test_the_sensitivity_is_recorded():
    """SENSITIVITY.md (sensitivity.py's output, never run here) is there, names the commit it ran on, ASSUMPTIONS
    §9's three and both alternatives, each of those "not the frozen model"."""
    text = (HTMCNC / "SENSITIVITY.md").read_text()
    assert "on commit " in text
    for label, _ in sens.VARIANTS:
        assert label in text, label
    assert sens.MOUNT in text
    for label, _ in sens.ALTERNATIVES:
        assert label in text, label
    assert text.count("not the frozen model") >= 2


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("htmcnc/parts/htmcnc.py")
