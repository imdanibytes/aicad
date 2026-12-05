"""The whiffletree lock (`examples/lock`): it builds clean with its true key, at rest and turned; the true key drives
the tailpiece and a wrong key spins the plug free of it; a fence forced in against a wrong key's gates hits the beams
that key moved (the geometry backs the code checks); the code, channel and spring checks read their figures."""
import shutil
from pathlib import Path

import pytest

from aicad import build, build_file, deg, mm
from aicad.project import find_profile

LOCK = Path(__file__).parent.parent / "examples" / "lock"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(LOCK, tmp_path_factory.mktemp("l") / "lock", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/lock.py", root=root)


def failures(r):
    return [c.message for c in r.checks if not c.passed]


def loud(r):
    return [(d.code, d.message[:200]) for d in r.diagnostics
            if d.level in ("error", "warning") and d.suppressed_reason is None]


def test_it_builds_clean(result):
    assert result.built is not None
    assert not failures(result) and not loud(result)


def test_the_true_key_drives_the_tailpiece(root):
    r = build_file("parts/lock.py", root=root, overrides={"turn": "60deg"})
    assert not failures(r) and not loud(r)
    assert r.built.children["inner"].part.dropped


def test_a_wrong_key_spins_the_plug_free_to_its_stop(root):
    r = build_file("parts/lock.py", root=root, overrides={"turn": "115deg", "cut_3": "2mm"})
    assert not failures(r) and not loud(r)
    assert not r.built.children["inner"].part.dropped


def test_a_fence_forced_in_on_a_wrong_key_hits_the_beams_it_moved(root):
    """cut_3 one step off moves beams 3 and 4 (each rests on follower 3) by 0.25mm: dropping the fence anyway, the
    kernel finds it in those two beams' centre pins and in no other beam."""
    from tests.helpers import example_lib

    with example_lib(root):
        from parts import lock

        lock.opens = lambda cuts: True  # this module copy is dropped on leaving the context
        r = build(lock.Lock(turn=60 * deg, cut_3=2 * mm), find_profile(root))
    hit = sorted(c.name for c in r.checks if not c.passed)
    assert hit == ["no_interference(beams[2], fence)", "no_interference(beams[3], fence)"], hit


def test_only_the_true_key_opens(result):
    found = {c.name: c for c in result.checks}
    opening = found["only the true key opens"]
    assert opening.passed and opening.measured == 1 and "1 key of 103462" in opening.message, opening.message
    nearest = found["the nearest wrong key is blocked by"]
    assert float(nearest.measured.value) == pytest.approx(0.15)  # a quarter step (0.25mm) less the 0.1mm fit
    assert found["tolerance budget: one step off is blocked"].passed


def test_the_picker_channels_read_their_figures(result):
    found = {c.name: c for c in result.checks}
    assert found["the clamp closes before the fence moves"].measured == "11.4deg"
    assert found["the fence's drag hides under the clamp's hold"].measured == "4.1%"
    assert found["the fence's force (whatever the torque)"].measured == "0.27N"
    assert found["each beam clamped by its own spring"].measured == "6.51 to 6.85N"
    assert found["follower tips stay on their lands under the key's play"].passed
    assert found["follower shoulders clear the flanks under the key's play"].passed
    assert all(found[n].passed for n in found if n.startswith(("tension", "beams clear", "brute force")))
    # #82: on their pads over every key, the code's worst tilt (the rested "beams on their pads" reads this key's)
    assert found["beams clear at every key: on their pads"].passed
    assert "the worst tilt" in found["beams clear at every key: on their pads"].expected
