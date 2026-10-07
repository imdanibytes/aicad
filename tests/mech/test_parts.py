"""SpurGear and RingGear (G1 Task 7, spec §2.5), and the README's planetary
example, which is examples/gearbox verbatim."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import Assembly, Sketch, build, fit, mm
from aicad.kernel.measure_expr import measure
from aicad.kits import mech
from aicad.project import build_file

REPO = Path(__file__).parents[2]


class Pair(Assembly):
    def build(self):
        gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.5 * mm, planets=3)
        self.sun = mech.SpurGear(gb.sun, 6 * mm, bore=Sketch.d_shape(fit(5 * mm, "clearance"), 4.5 * mm)).at(
            gb.sun_pose())
        self.ring = mech.RingGear(gb.ring, 6 * mm, gb.rim_d).at(gb.ring_pose())


def test_ready_made_gears_build_with_their_ports_and_bore():
    result = build(Pair())
    assert result.ok, str(result)
    sun, ring = result.tree["children"]
    assert {p["name"] for p in sun["ports"]} == {"bottom", "top", "axis"}
    assert sun["params"]["spec"]["teeth"] == 12 and sun["params"]["width"] == {"value": 6.0, "unit": "mm"}
    assert [f["name"] for f in sun["features"]] == ["teeth", "hole"]
    assert any(f.get("kit") == "mech" for f in sun["features"])
    assert any(c.name.endswith("bore inside the root") and c.passed for c in result.checks)


def test_a_bore_too_big_for_the_root_fails_its_check():
    class Big(Assembly):
        def build(self):
            self.gear = mech.SpurGear(mech.GearSpec(12, 1 * mm), 4 * mm, bore=9 * mm)

    [check] = [c for c in build(Big()).checks if "bore" in c.name]
    assert not check.passed and "a smaller bore" in check.message


def test_the_wrong_spec_or_bore_is_bad_gear_at_the_line():
    with pytest.raises(mech.GearError) as exc:
        mech.SpurGear(mech.GearSpec(42, 1 * mm, internal=True), 4 * mm)
    assert "RingGear" in exc.value.message and exc.value.source.startswith(__file__)
    with pytest.raises(mech.GearError):
        mech.SpurGear(mech.GearSpec(20, 1 * mm), 4 * mm, bore="5mm")


def test_the_readme_gears_block_is_the_example():
    text = (REPO / "README.md").read_text(encoding="utf-8")
    section = text[text.index("## Gears"):]
    block = re.search(r"```python\n(.*?)```", section, re.DOTALL).group(1)
    assert block == (REPO / "examples" / "gearbox" / "parts" / "gearbox.py").read_text(encoding="utf-8")


def test_a_ring_takes_a_rings_spec_and_a_rim_outside_its_root():
    with pytest.raises(mech.GearError) as exc:
        mech.RingGear(mech.GearSpec(20, 1 * mm), 4 * mm)
    assert "SpurGear" in exc.value.message and exc.value.source.startswith(__file__)
    ring = mech.GearSpec(42, 1 * mm, internal=True)
    with pytest.raises(mech.GearError) as exc:
        mech.RingGear(ring, 4 * mm, rim_d=ring.root_d)
    assert "rim_d" in exc.value.message


def test_a_square_bore_is_judged_by_its_corners():
    class Square(Assembly):
        def build(self):
            self.gear = mech.SpurGear(mech.GearSpec(14, 1 * mm), 3 * mm, bore=Sketch.rect(8 * mm, 8 * mm))

    [check] = [c for c in build(Square()).checks if "bore" in c.name]
    assert not check.passed  # its corners are 5.66mm out, past the 5.93mm root circle less min_wall


def test_a_bore_off_the_axis_counts_its_offset_and_is_cut_there():
    class Off(Assembly):
        def build(self):
            self.gear = mech.SpurGear(mech.GearSpec(30, 1 * mm), 3 * mm, bore=Sketch.circle(2 * mm).at(4 * mm, 0 * mm))

    result = build(Off())
    assert result.ok, str(result)
    [check] = [c for c in result.checks if "bore" in c.name]
    assert check.passed and check.measured.value == pytest.approx(6.0)
    box = measure(result, "bbox(off.gear.hole.side)")["value"]  # cut at its offset: x 2 to 6mm
    assert box["min"][0]["value"] == pytest.approx(2.0, abs=1e-3), box
    assert box["max"][0]["value"] == pytest.approx(6.0, abs=1e-3), box


def test_a_rim_too_thin_fails_its_check():
    class Thin(Assembly):
        def build(self):
            ring = mech.GearSpec(42, 1 * mm, internal=True)
            self.ring = mech.RingGear(ring, 3 * mm, rim_d=ring.root_d + 1 * mm)

    [check] = [c for c in build(Thin()).checks if c.name.endswith("rim wall")]
    assert not check.passed and "a larger rim_d" in check.message



def _example_under(tmp_path, fits_in: str | None = None) -> Path:
    """A copy of examples/gearbox at a 0.6mm nozzle and 0.2mm gear_backlash (the final review's case), its envelope
    widened to `fits_in` when given."""
    root = tmp_path / "gearbox"
    shutil.copytree(REPO / "examples" / "gearbox", root)
    toml = root / "project.toml"
    toml.write_text(toml.read_text(encoding="utf-8") + '\n[fdm]\nnozzle = "0.6mm"\n\n[fits]\ngear_backlash = "0.2mm"\n',
                    encoding="utf-8")
    if fits_in is not None:
        part = root / "parts" / "gearbox.py"
        text = part.read_text(encoding="utf-8")
        assert "fits_in=60 * mm" in text
        part.write_text(text.replace("fits_in=60 * mm", f"fits_in={fits_in}"), encoding="utf-8")
    return root


def test_the_example_picks_its_gears_under_the_projects_nozzle_and_backlash(tmp_path):
    """G1 final fix I1, the final review's case: the example's module-level Planetary.options() runs under the
    project's profile. At a 0.6mm nozzle and 0.2mm gear_backlash with the envelope widened, it picks a set whose
    top lands pass (under the default profile it picked one that failed them)."""
    result = build_file("parts/gearbox.py", root=_example_under(tmp_path, "100 * mm"))
    assert result.ok, str(result)
    lands = [c for c in result.checks if c.name.endswith("top land")]
    assert len(lands) == 3 and all(c.passed for c in lands), [str(c) for c in lands]
    assert all(c.passed for c in result.checks), [str(c) for c in result.checks if not c.passed]


def test_the_example_inside_60mm_is_refused_at_its_line_under_a_coarse_nozzle(tmp_path):
    """Inside 60mm no set keeps a 0.6mm top land after 0.2mm backlash: the solver says so at the example's line,
    naming the project's nozzle and the fix, rather than offering a set the build then fails."""
    result = build_file("parts/gearbox.py", root=_example_under(tmp_path))
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-gear" and error.source.endswith("parts/gearbox.py:17"), str(error)
    assert "under 0.6mm" in error.message and "widen fits_in" in error.message
