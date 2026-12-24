"""What a kit brings to a motion sweep and to a part's checks, published by the kit and never named by the core: a
flexible body says what it lies on (`Flexible.rests`), a feature brings its own checks (`Kit.part_checks`), and a
declaration settles a sweep's pressed pairs (`Declaration.settles_pressed`), which are swept as any pair without one."""
from types import SimpleNamespace

import pytest

from aicad import Assembly, Box, Part, build, flexible, mm
from aicad.checks import RigidSweep, Swept
from aicad.flexible import Flexible
from aicad.kernel.measure import run
from aicad.kit import Kit, KitError


def on_its_drums(rope, top):
    return tuple(p for p in rope.drums if p is not top)


class Rope:
    flexible = Flexible("rope_kit.kernel:RopeBody", rests=f"{__name__}:on_its_drums")

    def __init__(self, *drums):
        self.drums = drums


def test_a_kits_flexible_body_says_what_it_lies_on():
    a, b = object(), object()
    assert flexible.rests(Rope(a, b), top=b) == (a,)


def test_one_that_says_nothing_lies_on_nothing():
    class Bare:
        flexible = Flexible("rope_kit.kernel:RopeBody")

    assert flexible.rests(Bare(), top=None) == ()


class Plain(Part):
    process = "cnc"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Two(Assembly):
    def build(self):
        self.a = Plain()
        self.b = Plain().at(15 * mm, 0 * mm, 0 * mm)


def test_a_kits_feature_brings_its_checks_to_the_part_that_has_it(monkeypatch):
    from aicad import gap

    brings = lambda part: [gap(part.a, part.b, at_least=6 * mm)] if isinstance(part, Two) else []  # noqa: E731
    assert not [c for c in build(Two()).checks if c.name.startswith("gap")]
    monkeypatch.setattr(run, "finders", lambda field: (brings,))
    [c] = [c for c in build(Two()).checks if c.name.startswith("gap")]
    assert c.status == "fail", c.message  # 5mm apart


def test_a_kits_part_checks_are_names():
    assert Kit(name="ropes", module=__name__, part_checks=(f"{__name__}:on_its_drums",)).part_checks
    for bad in ((on_its_drums,), ["a.b:c"], ("no colon",)):
        with pytest.raises(KitError, match="part_checks"):
            Kit(name="ropes", module=__name__, part_checks=bad)


def test_pressed_pairs_are_swept_as_any_pair_unless_a_check_beside_the_sweep_settles_them():
    lever, dog, wall = object(), object(), object()
    sweep = RigidSweep(steps=(), pairs=((dog, wall),), pressed=((lever, dog),))
    both = Swept(sweeps=(sweep,), what=("along it",)).with_lead("together: ")
    asked = []
    call = SimpleNamespace(declared=[both], again=lambda node, d: asked.append(d) or "measured")
    assert run._swept_through(None, both, call, None) == "measured"
    [plain] = asked
    assert plain.sweeps[0].pairs == ((dog, wall), (lever, dog)) and plain.sweeps[0].pressed == ()
    assert plain.lead == "together: "
    owner = SimpleNamespace(settles_pressed=f"{__name__}:settle")
    call.declared = [both, owner]
    assert run._swept_through(None, both, call, None) == ("settled", both, 2)
    assert both.depends_on([owner, sweep]) == [owner]


def settle(node, sweep, declared, measure):
    return "settled", sweep, len(declared)
