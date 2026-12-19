"""The whiffletree lock (`examples/lock`): it builds clean with its true key, at rest and turned; the true key drives
the tailpiece and a wrong key spins the plug free of it; a fence forced in against a wrong key's gates hits the beams
that key moved (the geometry backs the code checks); the code, channel and spring checks read their figures."""
import shutil
from pathlib import Path

import pytest

from aicad import build, build_file, deg, mm
from aicad.project import find_profile
from tests.examples.golden import golden_test

LOCK = Path(__file__).parents[2] / "examples" / "lock"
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
    """#82: mech.every_ok over every key the keyway takes (a mech.Space under MACS), one expected, each wrong key
    blocked by at least 0.1mm: the nearest wrong key's margin is a quarter step (0.25mm) less the 0.1mm fit."""
    found = {c.name: c for c in result.checks}
    opening = found["only the true key opens"]
    assert opening.passed and opening.measured == 1 and "1 key of 103462 passes" in opening.message, opening.message
    assert "the passing key: cut_1=2, cut_2=6, cut_3=3, cut_4=7, cut_5=4, cut_6=1 at 0.1mm" in opening.message
    assert "the closest failing key: cut_1=2, cut_2=5, cut_3=3, cut_4=6, cut_5=4, cut_6=0 at -0.15mm" in \
        opening.message, opening.message
    assert opening.expected == ("one key of 103462, every failing margin at or under -0.1mm, every passing margin "
                                "at or over 0.055mm"), opening.expected  # clear=: the true key covers the stack
    # the budget against the margins the code leaves over every key, not two constants
    budget = found["tolerance budget: one step off is blocked"]
    assert budget.passed and budget.expected.startswith("< 0.15mm, the nearest wrong key's pin"), budget.expected
    fits = found["tolerance budget: the true key opens"]
    assert fits.passed and fits.expected.startswith("<= 0.1mm, the true key's pins' clearance"), fits.expected


def test_the_code_is_read_on_the_geometry_at_heavy(root):
    """#82's heavy form: the true key and the three nearest wrong keys built with the fence pushed home; the true key
    builds clear and each wrong one overlaps, as the code says."""
    r = build_file("parts/lock.py", root=root, level="heavy", only=["only the true key opens"])
    [opening] = r.checks
    assert opening.passed and opening.level == "heavy", opening.message
    assert opening.message.endswith("built: 1 passing clear, 3 failing overlapping, as the test says"), opening.message


def test_the_picker_channels_read_their_figures(result):
    found = {c.name: c for c in result.checks}
    timing = found["the clamp closes before the fence moves"]  # #83: each pusher's corner turned with the plug
    assert timing.passed and "the clamp closes at inner 11.411deg; the fence moves at inner 15.411deg" in \
        timing.message, timing.message
    assert float(timing.measured.value) == pytest.approx(4.0, abs=1e-5)
    assert found["the fence's drag hides under the clamp's hold"].measured == "4.1%"
    assert found["the fence's force (whatever the torque)"].measured == "0.27N"
    assert found["each beam clamped by its own spring"].measured == "6.51 to 6.85N"
    assert found["follower tips stay on their lands under the key's play"].passed
    assert found["follower shoulders clear the flanks under the key's play"].passed
    assert all(found[n].passed for n in found if n.startswith(("tension", "beams clear", "brute force")))
    # #82: on their pads over every key, the key of least margin named (the rested "beams on their pads" reads this
    # key's)
    pads = found["beams clear at every key: on their pads"]
    assert pads.passed and pads.measured == 103462 and "the passing key of least margin: cut_1=0" in pads.message


def test_the_placed_pushers_follow_the_events(root, result):
    """The pushers are placed by hand at each state from `events()` (the bore cam is not solved, #83's first half);
    the events read from the plug's turn (`mech.event`) agree with those angles to the bisection's tolerance."""
    import re

    from tests.helpers import example_lib

    with example_lib(root):
        from parts import lock

        closed, moves, _ = lock.events()
    timing = {c.name: c for c in result.checks}["the clamp closes before the fence moves"]
    got = [float(v) for v in re.findall(r"at inner ([0-9.]+)deg", timing.message)]
    assert got == [pytest.approx(closed, abs=1e-3), pytest.approx(moves, abs=1e-3)], timing.message


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("lock/parts/lock.py")
