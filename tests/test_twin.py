"""Build once, place many (A1 spec §9.2): the E1 after-probe's plotter, written flat by the probe agent (its two
belt axes mapped into one assembly by a hand-written `Place`), and the same machine with each axis a sub-assembly
placed twice, the bed's turned 90deg, its parts reached through exports (`tests/fixtures/plotter_probe2`). Every
check reads the same: its status, its measured value, where it fails or passes closest; and with the pen axis 12mm
lower, the collision between X's pen and Y's deck is caught at the same positions."""
import re
from pathlib import Path

import pytest

from aicad.project import build_file

ROOT = Path(__file__).parent / "fixtures" / "plotter_probe2"


def _build(spec: str):
    return build_file(str(ROOT / "parts" / spec), root=str(ROOT))


def _key(c) -> tuple[str, str]:
    """A check by its path below the root and its name (the root's own name left out of it: `min_wall on
    plotter.x.carriage.servo_pilots`), the flat model's `x_carriage` read as `x.carriage`."""
    def norm(text: str) -> str:
        return re.sub(r"\b([xy])_(?=[a-z])", r"\1.", text)

    root, _, below = c.path.partition(".")
    return norm(below), norm(re.sub(rf"(?<![\w.]){re.escape(root)}\.", "", c.name))


@pytest.fixture(scope="module")
def twins():
    return _build("plotter.py"), _build("nplotter.py")


def _by_key(checks) -> dict:
    out: dict = {}
    for c in checks:  # in declaration order: one name may be declared twice on one path (two screw_fits(M3x10))
        out.setdefault(_key(c), []).append(c)
    return out


def test_the_nested_plotter_reads_as_its_flat_twin(twins):
    flat, nested = twins
    assert flat.ok and nested.ok
    assert len(flat.checks) == len(nested.checks) == 142  # the pen carriage's pilots' min_wall among them
    f, n = _by_key(flat.checks), _by_key(nested.checks)
    assert {k: len(v) for k, v in f.items()} == {k: len(v) for k, v in n.items()}
    for key in n:
        for c, twin in zip(n[key], f[key]):
            assert (c.status, c.code, c.warns, str(c.measured)) == (twin.status, twin.code, twin.warns,
                                                                    str(twin.measured)), (key, c.message, twin.message)
            if twin.location is None:
                assert c.location is None, key
            else:
                assert c.location == pytest.approx(twin.location, abs=1e-6), key
    assert all(c.status == "pass" for c in nested.checks)


def test_the_two_axes_rectangle_names_the_same_pairs(twins):
    flat, nested = twins
    [f] = [c for c in flat.checks if c.name == "turns(x_carriage, y_carriage)"]
    [n] = [c for c in nested.checks if c.name == "turns(x.carriage, y.carriage)"]
    assert "closest n_plotter.x.belt and n_plotter.x.motor, 2.8622mm" in n.message, n.message
    assert "closest plotter.x_belt and plotter.x_motor, 2.8622mm" in f.message, f.message


def test_a_collision_between_the_axes_is_caught_where_the_flat_twin_catches_it(lowered):
    flat, nested = lowered
    [f] = [c for c in flat.checks if c.name == "turns(x_carriage, y_carriage)"]
    [n] = [c for c in nested.checks if c.name == "turns(x.carriage, y.carriage)"]
    assert f.status == n.status == "fail", (f.message, n.message)
    assert n.message.startswith("at x.carriage at -105mm, y.carriage at -43.2734mm, low_nest.x.pen and "
                                "low_nest.y.deck touch or overlap"), n.message
    assert f.message.startswith("at x_carriage at -105mm, y_carriage at -43.2734mm, low_flat.x_pen and "
                                "low_flat.y_deck touch or overlap"), f.message
    assert n.location == pytest.approx(f.location, abs=1e-6)


@pytest.fixture(scope="module")
def lowered():  # check levels: the certified sweep, the exact pose the axes first meet
    return (build_file(str(ROOT / "parts" / "low.py:LowFlat"), root=str(ROOT), level="heavy"),
            build_file(str(ROOT / "parts" / "low.py:LowNest"), root=str(ROOT), level="heavy"))
