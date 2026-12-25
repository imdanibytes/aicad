"""Identical parts go on in name order, whatever the last digits of their volumes: two alike nuts' volumes, summed in
two places, differ in their last digit, and which is the larger depends on the machine."""
import pytest

from aicad import Assembly, Box, Cylinder, Part, build, build_order, mm
from aicad.kernel import build_order as B
from aicad.kernel.build_order import orders_of


class Base(Part):
    def build(self):
        self.body = Box(100 * mm, 20 * mm, 5 * mm)


class Peg(Part):
    def build(self):
        self.body = Cylinder(4 * mm, 10 * mm)


class Pegs(Assembly):
    """Four alike pegs standing on a base."""

    def build(self):
        self.base = Base()
        self.pegs = [Peg().at(x * mm, 0 * mm, 5 * mm) for x in (-40, -15, 15, 40)]

    def checks(self):
        yield build_order(self)


@pytest.mark.parametrize("larger", [(), (0,), (3,), (1, 2)])
def test_alike_parts_go_on_in_name_order_whatever_the_noise(monkeypatch, larger):
    read = B._volume
    monkeypatch.setattr(B, "_volume", lambda node, keys: read(node, keys) * (
        1 + 1e-13 * any(f"pegs[{i}]" in str(k) for i in larger for k in keys)))
    r = build(Pegs(), level="heavy")
    assert r.ok, r.diagnostics
    [plan] = orders_of(r)
    assert [s.part for s in plan.steps] == ["base", "pegs[3]", "pegs[2]", "pegs[1]", "pegs[0]"]


def test_parts_of_other_sizes_keep_their_own():
    assert B._Sizes({"a": 100.0, "b": 100.0 + 1e-10, "c": 100.1}) == {"a": 100.0, "b": 100.0, "c": 100.1}
