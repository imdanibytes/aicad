"""`[fits] hole` (M6a Task 2, spec §3): the printed-hole allowance a spec-made hole adds on FDM, 0.2mm by default
(CNC Kitchen's measured ~0.25mm undersize), 0mm for a slicer that compensates holes itself; kept out of `fits`,
whose keys are fit() modes."""
import pytest

from aicad.core.units import mm
from aicad.profile import Profile, load_profile
from aicad.settings import ProfileError


def _load(tmp_path, text):
    (tmp_path / "project.toml").write_text(text)
    return load_profile(tmp_path / "project.toml")


def test_the_default_is_0_2mm_and_not_a_fit_mode():
    assert Profile().hole_allowance == 0.2 * mm
    assert "hole" not in Profile().fits


def test_fits_hole_is_read(tmp_path):
    p = _load(tmp_path, '[project]\nprocess = "fdm"\n[fits]\nhole = "0mm"\n')
    assert p.hole_allowance == 0 * mm and p.fits == Profile().fits


@pytest.mark.parametrize("raw", ['"-0.1mm"', '"5deg"', '"0.2"'])
def test_a_bad_hole_allowance_is_bad_profile(tmp_path, raw):
    with pytest.raises(ProfileError) as exc:
        _load(tmp_path, f"[fits]\nhole = {raw}\n")
    assert exc.value.code == "bad-profile" and exc.value.path == "fits.hole"


def test_a_profile_refuses_a_negative_hole_allowance():
    with pytest.raises(ProfileError) as exc:
        Profile(hole_allowance=-0.1 * mm)
    assert exc.value.path == "fits.hole"


def test_it_is_no_printer_key(tmp_path):
    with pytest.raises(ProfileError) as exc:
        _load(tmp_path, '[fdm]\nhole_allowance = "0.2mm"\n')
    assert exc.value.path == "fdm.hole_allowance"
