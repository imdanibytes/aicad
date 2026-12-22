"""A spec hole's part keys what its geometry depends on (M6a Task 4, Decision 11): the profile fields the
resolution reads, and its effective process, an ancestor's included."""
from aicad import M3, Assembly, Box, Holes, Part, hole, mm
from aicad.cache import key_material
from aicad.profile import Profile


class Plate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 4 * mm)
        self.h = Holes(hole.clearance(M3)).through(self.body.top)


class Fdm(Assembly):
    process = "fdm"

    def build(self):
        self.p = Plate()


class Cnc(Assembly):
    process = "cnc"

    def build(self):
        self.p = Plate()


def _profile(part) -> dict:
    return dict(key_material(part, Profile())["profile"])


def test_the_effective_process_and_the_resolutions_fields_are_keyed():
    a, b = Fdm().record(), Cnc().record()
    ka, kb = _profile(a.p), _profile(b.p)
    assert ka["part.process"] == ["str", "fdm"] and kb["part.process"] == ["str", "cnc"]  # what each inherits
    assert ka["process"] == kb["process"] == "'none'"  # the project's own, under it
    assert {"hole_allowance", "fdm.max_overhang", "fdm.print_direction"} <= set(ka)


def test_a_diameter_hole_keys_nothing_new():
    class Bare(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 4 * mm)
            self.h = Holes(3.4 * mm).through(self.body.top)

    assert key_material(Bare(), Profile())["profile"] == []
