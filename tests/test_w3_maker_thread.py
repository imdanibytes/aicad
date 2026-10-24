"""W3 Task 11 (the router's LRS-350-48): a bought part's own thread shorter than the least engagement. Mean Well
draws the LRS-350's base threads M4, L = 3 (a longer screw reaches into the case), under 1·d in steel: no screw can
engage more, so `screw_fits` asks for the maker's depth and warns short-engagement naming it, instead of failing a
joint no length fixes. A screw short of the maker's depth still fails."""
from aicad import M4, Assembly, Box, Datum, Holes, Part, build, hole, mm, screw_fits, xyz
from aicad.parts import PowerSupply

HOLES = [xyz(x=x * mm, y=y * mm) for x in (-75, 75) for y in (-25, 25)]  # the supply's base pattern, its own frame


class _Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(200 * mm, 80 * mm, 7 * mm).at(0 * mm, 0 * mm, -7 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -7 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M4), at=HOLES).through(self.under)


class _Mounted(Assembly):
    length = 10

    def build(self):
        self.plate = _Plate()
        self.psu = PowerSupply("LRS-350-48")

    def checks(self):
        yield screw_fits(M4, self.length * mm, through=self.plate.screws, into=self.psu.mount_holes)


def _fit(length):
    a = type("_At", (_Mounted,), {"length": length})()
    [c] = [c for c in build(a).checks if c.name.startswith("screw_fits")]
    return c


def test_the_makers_3mm_thread_is_the_most_a_screw_engages():
    c = _fit(10)  # 7mm of plate: the M4x10 engages all 3mm
    assert c.passed and c.warns == "short-engagement", c.message
    assert "engages 3.0mm" in c.message and "short-engagement: the maker's 3mm thread is under 4mm" in c.message, \
        c.message


def test_a_screw_short_of_the_makers_depth_still_fails():
    c = _fit(8)  # 1mm engaged of the 3mm
    assert not c.passed, c.message
