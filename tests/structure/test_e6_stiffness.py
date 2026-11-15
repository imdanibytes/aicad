"""E6 (engine spec §2.6, §4 row E6): `structure.stiffness_ok(point, ground, load=, within=)`, the deflection at any point
of a solved structure under a stated load, on the loop `mech.tip_ok` built for a tool tip (frames, plates, joints,
guides, screws, play, bands, the first mode). `tip_ok` is its machine-tool case (tests/mech/test_e6_tip_golden.py holds
its every result to master's).

- A cantilever bar bonded to a block reads beam theory: δ = F L³ / (3 E I) across it, F L / (E A) along it.
- Its words are a structure's: no tool, cutter, spindle, work or machine, and no router's reference figures.
- Off a tool, `stiffness_ok` and `tip_ok` read the same loop to the last digit (a T-nut corner with a banded bracket).
- Its refusals name `stiffness_ok` and its own arguments.
"""
import re

import pytest

from aicad import N, build, mm
from aicad.core.graph import ModelError
from aicad.process import mechanical_of
from aicad.profile import Profile
from tests.structure.e6_rigs import GAP, cantilever, corner

L, B, H, F = 200.0, 10.0, 20.0, 10.0


def _check(result, prefix="stiffness_ok"):
    [c] = [c for c in result.checks if c.name.startswith(prefix)]
    return c


def _centre(c, axis: str) -> float:
    """A direction's centre (mm) from its head line."""
    m = re.search(rf"along {axis} at as built: .*?centre ([\d.e+]+)µm", c.message)
    assert m, c.message
    return float(m.group(1)) / 1000


@pytest.fixture(scope="module")
def bar():
    return build(cantilever(L, B, H)())


def test_a_cantilever_reads_beam_theory(bar):
    c = _check(bar)
    assert c.status == "pass" and c.warns is None, c.message
    _, data = mechanical_of(bar.built.part.bar, Profile())
    e = data.e.value  # N/mm²: aluminium 6061's, as aicad reads it
    span = L + GAP  # from the joint's tie at the block's face to the loaded end
    iy, iz, area = B * H ** 3 / 12, H * B ** 3 / 12, B * H
    across_y = F * span ** 3 / (3 * e * iz)  # bending about z: its 10mm side
    across_z = F * span ** 3 / (3 * e * iy)
    along_x = F * span / (e * area)
    # the model's beams are Timoshenko's: their shear adds F·L/(κ·G·A), about 0.2% across y and 0.8% across z
    assert _centre(c, "y") == pytest.approx(across_y, rel=0.01), (c.message, across_y)
    assert _centre(c, "z") == pytest.approx(across_z, rel=0.015), (c.message, across_z)
    assert _centre(c, "x") == pytest.approx(along_x, rel=0.01), (c.message, along_x)
    for axis in "xyz":  # no band on a bonded bar: its stiff and soft ends agree
        head = next(line for line in c.message.splitlines() if f"along {axis} at" in line)
        lo, hi = re.search(r"\(([\d.e+]+)µm–([\d.e+]+)µm at", head).groups()
        assert lo == hi, head


def test_its_words_are_a_structures(bar):
    c = _check(bar)
    for word in ("tip", "cutter", "spindle", "router", "the work", "machine", "tool", "Spindle(", "reference:"):
        assert word not in c.message, (word, c.message)
    assert "omitted: base: the ground: rigid, not priced" in c.message, c.message
    assert "the point" in next(i.source for i in c.inputs if i.name == "loop")
    record = " ".join(f"{i.name} {i.value} {i.source}" for i in c.inputs)
    for word in ("tip", "cutter", "the work", "machine"):
        assert word not in record, (word, record)


def test_a_stiffer_bar_deflects_less_and_a_longer_one_more():
    steel = _check(build(cantilever(L, B, H, material="steel")()))
    long = _check(build(cantilever(1.5 * L, B, H)()))
    alu = _check(build(cantilever(L, B, H)()))
    assert _centre(steel, "y") < _centre(alu, "y") < _centre(long, "y")
    # E ratio and L³ ratio, to the shear's share
    assert _centre(alu, "y") / _centre(steel, "y") == pytest.approx(200000 / 69000, rel=0.01)
    assert _centre(long, "y") / _centre(alu, "y") == pytest.approx(((1.5 * L + GAP) / (L + GAP)) ** 3, rel=0.01)


def test_off_a_tool_it_reads_what_tip_ok_reads(monkeypatch):
    """A T-nut corner (a bracket's banded row on the loop, no cutter): every pose, band end and direction the same
    reading, and the same verdict and figures in the head lines (only the check's name and words differ)."""
    from aicad.kernel import tip

    got = []
    real = tip.solve_loop
    monkeypatch.setattr(tip, "solve_loop", lambda node, loop, decl: got.append(real(node, loop, decl)) or got[-1])
    plain, tool = _check(build(corner()())), _check(build(corner(tool=True)()), "tip_ok")
    generic, tipped = got
    assert len(generic) == len(tipped) > 0
    for a, b in zip(generic, tipped):
        assert (a.pose, a.end, a.direction, a.free) == (b.pose, b.end, b.direction, b.free)
        assert a.delta == b.delta and a.cross == b.cross
    assert (plain.status, plain.warns) == (tool.status, tool.warns)

    def heads(c):
        return [line.split(": ", 1)[1] for line in c.message.splitlines() if " at as built: " in line]

    assert heads(plain) == heads(tool) and heads(plain), (plain.message, tool.message)


def test_its_refusals_name_it_and_its_arguments():
    from aicad.parts import Carriage

    block = Carriage("MGN12H")
    from aicad import structure

    with pytest.raises(ModelError) as exc:
        structure.stiffness_ok(block.rail, block, load=30 * N)
    assert exc.value.message.startswith("stiffness_ok needs one target"), exc.value.message
    assert "research's derived cases" not in exc.value.message
    with pytest.raises(ModelError, match="stiffness_ok point is a frame port"):
        structure.stiffness_ok(block.top, block, load=30 * N, within=0.1 * mm)
    with pytest.raises(ModelError) as exc:
        structure.stiffness_ok(block.rail, block, load=30 * mm, within=0.1 * mm)
    assert "stiffness_ok load is a force" in exc.value.message and "cutting_force" not in exc.value.message
    with pytest.raises(ModelError, match="stiffness_ok load is a force over 0, got"):
        structure.stiffness_ok(block.rail, block, load=-1 * N, within=0.1 * mm)
