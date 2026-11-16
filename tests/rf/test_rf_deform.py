"""The composition test (analysis layer spec §4.1): the growth kit writes each element's `shift[port]` in the model's
axes and the board's `strain[part]`; the rf kit reads both by facet name alone, importing nothing of growth.

- A turned antenna (its boresight along the model's −y, its x along the model's z), grown uniformly at its service
  temperature from its board's middle: the shifts reach it through its frame's rotation, and its beam, steered to
  θ₀ along its own x, moves to asin(sin θ₀ / (1 + ε)) with ε the board's strain (its phases were set for the
  spacing as drawn); its patches resonate at f₀/(1 + ε).
- The radar head's hot variant (`examples/radar/variants/hot_radar.py`): network -> growth -> rf, its 20° beam
  moved by about −ε·tan 20°, no Ruze loss (free expansion is in-plane: nothing along the beam once the tilt is out)."""
import math
import re
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

PART = '''from aicad import Assembly, deg, mm
from aicad.kits import growth, rf


class Small(rf.PatchArray):
    freq = 10 * rf.GHz
    elements = (12, 12)
    element = "isotropic"


class Turned(Assembly):
    def build(self):
        self.ant = Small().at(0 * mm, 0 * mm, 0 * mm, axis="-y")

    def checks(self):
        yield growth.free(anchor=self.ant.board)
        yield rf.pattern(self.ant, steer=(35 * deg, 0 * deg), deform=True)
        yield rf.pattern(self.ant, steer=(35 * deg, 0 * deg), name="drawn")
        yield rf.patch(self.ant, strain=True, t_ref=25)


__main_part__ = Turned
'''


def _analyse(project, target):
    from aicad.analyse import analyse
    from aicad.cache import BuildCache

    return analyse(target, project, cache=BuildCache.for_root(project))


def test_a_grown_turned_antenna_moves_its_beam_through_its_own_frame(tmp_path):
    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text('[project]\nprocess = "none"\nmaterial = "aluminium_6061"\n')
    (tmp_path / "parts" / "turned.py").write_text(PART)
    out = _analyse(tmp_path, "parts/turned.py")
    assert not out.errors, out.errors
    by = {r.name: r for r in out.results}
    assert all(r.status == "pass" for r in out.results), [(r.name, r.message) for r in out.results]
    [(_, strain)] = out.of("strain")
    eps = next(v for k, v in strain.values.items() if k.path.endswith("ant.board"))
    assert eps > 1e-5  # fr4 grown from 20°C to its 25°C service temperature
    points = {s.decl.label: fv.values for s, fv in ((s, s.facets["pointing"]) for s in out.scoped
                                                     if "pointing" in s.facets)}
    moved = next(iter(points["rf.pattern(ant, 35°/0°, moved)"].values()))
    drawn = next(iter(points["drawn"].values()))
    assert drawn[0] == pytest.approx(35.0, abs=1e-4)
    want = math.degrees(math.asin(math.sin(math.radians(drawn[0])) / (1 + eps)))
    assert moved[0] == pytest.approx(want, abs=2e-5)
    assert moved[0] < drawn[0]
    # t_ref at the service temperature: the resonance moves by the strain alone, f0/(1+ε)
    [(_, f_res)] = out.of("f_res")
    assert next(iter(f_res.values.values())) == pytest.approx(10.0 / (1 + eps), rel=1e-9)
    assert "peak" in by["rf.pattern(ant, 35°/0°, moved)"].message


@pytest.mark.slow
def test_the_hot_radar_composes_network_growth_and_rf(tmp_path):
    project = Path(shutil.copytree(REPO / "examples/radar", tmp_path / "radar", ignore=IGNORE))
    out = _analyse(project, "variants/hot_radar.py")
    assert not out.errors, out.errors
    by = {r.name: r for r in out.results}
    assert [r.status for r in out.results] == ["pass"] * len(out.results), [(r.name, r.message) for r in out.results]
    line = by["rf.pattern(tracker, 20°/0°, moved)"].message
    a, b = (float(x) for x in re.search(r"θ ([0-9.]+)° to ([0-9.]+)°\)", line).groups())
    [(_, strain)] = out.of("strain")
    eps = next(v for k, v in strain.values.items() if k.path.endswith("tracker.board"))
    assert b - a == pytest.approx(-math.degrees(eps * math.tan(math.radians(a))), abs=2e-4)
    assert "Ruze's loss for it +0.0000 dB" in line
    assert by["rf.patch(tracker)"].message.count("under the board's strain") == 1
