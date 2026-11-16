"""The rf kit on its example, `examples/radar` (analysis layer spec §4.1, P6): a tracking array (24 x 24, Taylor
−30 dB, 6-bit phase shifters, steered to 20°) and a detection antenna (8 x 2, a fan beam).

- A plain build declares the analyses and runs none; `aicad analyse` runs them: every check passes, the figures
  against a golden (to 0.01 dB and 0.01°), the second run replays every rf solve from the facet store.
- The tracker's beam is a pencil (about 5.7° x 5.4°, about 31 dBi), the search antenna's a fan (about 12.7° x
  48°): narrow and far against wide and near.
- The warmed variant reads `temperature` from a `thermal.network` by facet name: the patches' resonance falls by
  TCεr x ΔT / 2 or so, its band the network's; a project's εr (RO4003C's process Dk, 3.38) detunes the patches
  sized at the design Dk (3.55): rf-detuned.
- Refusals: a beam_ok with no pattern, deform=True with no kit that writes `shift`, a part that is no antenna.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/rf/test_rf_radar.py
"""
import json
import os
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).resolve().parent / "golden" / "radar.json"
RECORD = os.environ.get("AICAD_RECORD_GOLDEN") == "1"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    return Path(shutil.copytree(REPO / "examples/radar", tmp_path_factory.mktemp("rf") / "radar", ignore=IGNORE))


def _analyse(project, target, **kw):
    from aicad.analyse import analyse
    from aicad.cache import BuildCache

    return analyse(target, project, cache=BuildCache.for_root(project), **kw)


def _figures(out) -> dict:
    got = {}
    for facet in ("gain", "beamwidth", "sidelobe", "pointing", "f_res"):
        for _, fv in out.of(facet):
            for k, v in fv.values.items():
                name = k.path.rsplit(".", 1)[-1]
                lo, hi = fv.bands[k]
                got[f"{name}.{facet}"] = [v, lo, hi]
    return got


def _close(got, want, tol):
    if isinstance(want, list):
        assert len(got) == len(want)
        for g, w in zip(got, want):
            _close(g, w, tol)
    else:
        assert got == pytest.approx(want, abs=tol)


def test_a_plain_build_declares_the_analyses_and_runs_none(project):
    from aicad import build_file

    result = build_file("parts/radar.py", root=project)
    assert not [c for c in result.checks if c.name.startswith("rf.")]


def test_the_radar_heads_beams_against_their_golden(project):
    from aicad.analysis import store as fs

    fs.reset_counts()
    out = _analyse(project, "parts/radar.py")
    assert not out.errors, out.errors
    assert [(r.name, r.status, r.warns) for r in out.results] == [
        ("rf.pattern(tracker, 20°/0°)", "pass", None), ("rf.beam_ok(tracker)", "pass", None),
        ("rf.pattern(search)", "pass", None), ("rf.beam_ok(search)", "pass", None),
        ("rf.patch(tracker)", "pass", None), ("rf.detune_ok(tracker)", "pass", None)], \
        [(r.name, r.message) for r in out.results]
    got = _figures(out)
    # narrow and far against wide and near
    assert max(got["tracker.beamwidth"][0]) < 6.0 < 10.0 < min(got["search.beamwidth"][0])
    assert got["search.beamwidth"][0][1] > 40.0
    assert got["tracker.gain"][0] > got["search.gain"][0] + 12.0
    assert fs.COUNTS["solves"]["rf.pattern"] >= 2
    if RECORD:
        GOLDEN.parent.mkdir(exist_ok=True)
        data = json.loads(GOLDEN.read_text()) if GOLDEN.exists() else {}
        data["radar"] = got
        GOLDEN.write_text(json.dumps(data, sort_keys=True, indent=1, ensure_ascii=False) + "\n")
    else:
        want = json.loads(GOLDEN.read_text())["radar"]
        assert got.keys() == want.keys()
        for k in want:
            _close(got[k], want[k], 1e-2 if not k.endswith("f_res") else 1e-6)
    fs.reset_counts()
    again = _analyse(project, "parts/radar.py")
    assert _figures(again) == got
    assert not fs.COUNTS["solves"].get("rf.pattern") and not fs.COUNTS["solves"].get("rf.patch")


def test_the_warm_radar_reads_its_boards_temperature_from_the_thermal_network(project):
    out = _analyse(project, "variants/warm_radar.py")
    assert not out.errors, out.errors
    by = {r.name: r for r in out.results}
    assert by["thermal.network"].status == "pass"
    [(_, f_res)] = out.of("f_res")
    [(_, temps)] = out.of("temperature")
    key = next(iter(f_res.values))
    board = next(k for k in temps.values if k.kind == "part" and k.path.endswith("tracker.board"))
    t, (t_lo, t_hi) = temps.values[board], temps.bands[board]
    assert t > 40.0
    # εr up by +40 ppm/K over (T − 20) K: f down by about half of it (εeff follows εr), 10 GHz
    for temp, f in ((t, f_res.values[key]), (t_hi, f_res.bands[key][0]), (t_lo, f_res.bands[key][1])):
        shift = (f - 10.0) / 10.0
        assert -40e-6 * (temp - 20) * 0.55 < shift < -40e-6 * (temp - 20) * 0.45, (temp, f)
    assert by["rf.detune_ok(tracker)"].status == "pass"


def test_a_projects_permittivity_detunes_patches_sized_at_the_design_dk(project, tmp_path):
    other = Path(shutil.copytree(project, tmp_path / "radar", ignore=IGNORE))
    toml = other / "project.toml"
    toml.write_text(toml.read_text() + "permittivity = 3.38  # its process Dk\n")
    out = _analyse(other, "parts/radar.py")
    by = {r.name: r for r in out.results}
    assert by["rf.detune_ok(tracker)"].status == "fail" and by["rf.detune_ok(tracker)"].code == "rf-detuned"
    assert "εr 3.38" in by["rf.patch(tracker)"].message


REFUSALS = {
    "no_pattern": ("yield rf.beam_ok(self.tracker, gain=30)", "missing-input", "has none: add yield rf.pattern"),
    "deform": ("yield rf.pattern(self.tracker, deform=True)", "missing-input", "reads shift"),
}


@pytest.mark.parametrize("case", sorted(REFUSALS))
def test_refusals_name_what_is_missing(project, tmp_path, case):
    line, code, said = REFUSALS[case]
    other = Path(shutil.copytree(project, tmp_path / "radar", ignore=IGNORE))
    (other / "variants" / "bad.py").write_text(
        "from aicad.kits import rf\nfrom parts.radar import Radar\n\n\nclass Bad(Radar):\n    def checks(self):\n"
        f"        {line}\n\n\n__main_part__ = Bad\n")
    out = _analyse(other, "variants/bad.py")
    text = " ".join(str(getattr(e, "message", e)) for e in out.errors) + " ".join(
        f"{r.code} {r.message}" for r in out.results if r.status != "pass")
    if "shift" in [f.name for f in __import__("aicad.analysis.facets", fromlist=["FACETS"]).FACETS.values()] \
            and case == "deform":
        pytest.skip("a kit that writes shift is installed: the deform case composes it (tests/rf/test_rf_growth.py)")
    assert code in text and said in text, text


def test_a_part_that_is_no_antenna_is_refused():
    from aicad import Assembly, Box, Part, mm
    from aicad.core.graph import ModelError
    from aicad.kits import rf

    class Plate(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 1 * mm)

    class Holder(Assembly):
        def build(self):
            self.plate = Plate()

    h = Holder()
    from aicad.checks import _CHECKING

    token = _CHECKING.set(h)
    try:
        h.build()
        with pytest.raises(ModelError, match="expected an antenna"):
            rf.pattern(h.plate)
    finally:
        _CHECKING.reset(token)


def test_help_rf_and_the_kits_listing():
    from aicad.analysis import kits
    from aicad.kits.rf.help import rf_text

    text = rf_text()
    for said in ("rf.PatchArray", "rf.pattern", "rf.beam_ok", "rf.patch", "rf.detune_ok", "ro4003c", "Ruze",
                 "grating lobe", "no mutual coupling" if "no mutual coupling" in text else "mutual coupling"):
        assert said in text, said
    rf_kit = next(k for k in kits.kits() if k.name == "rf")
    assert {f.name for f in rf_kit.facets} == {"pattern", "gain", "beamwidth", "sidelobe", "pointing", "f_res"}
