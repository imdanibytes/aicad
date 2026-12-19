"""W3 Task 11 (the router's LRS-350-48): a bought part's own thread shorter than the least engagement. Mean Well
draws the LRS-350's base threads M4, L = 3 (a longer screw reaches into the case), under 1·d in steel: no screw can
engage more, so `screw_fits` asks for the maker's depth and warns short-engagement naming it, instead of failing a
joint no length fixes. A screw short of the maker's depth still fails.

W3 fix batch 14 (the Task 11 review): the maker's depth is the most a screw may run in, so the screw's length
tolerance (js15, half ISO 286's IT15: 0.29mm at 10mm) stays under it, and the least asked is a pitch less; a screw
reaching the whole 3mm fails (re-pinned: the 7mm plate's M4x10 engaged all 3mm and passed). The maker's rule is
taken only where the depth is the maker's, sourced (`PowerSupply.thread_source`): a supply of your own, its 3mm
drawn with no source, keeps the rule's failure and says the depth is assumed."""
from dataclasses import replace

from aicad import M3, M4, Assembly, Box, Datum, Holes, Part, build, hole, mm, screw_fits, xyz
from aicad.kits.devices import PowerSupply
from aicad.kits.devices.device_catalogue import supply

HOLES = [xyz(x=x * mm, y=y * mm) for x in (-75, 75) for y in (-25, 25)]  # the supply's base pattern, its own frame


class _Plate(Part):
    process = "cnc"
    material = "aluminium_6061"
    t = 7.5

    def build(self):
        t = self.t * mm
        self.body = Box(200 * mm, 80 * mm, t).at(0 * mm, 0 * mm, -t)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -t), normal="-z")
        self.screws = Holes(hole.clearance(M4), at=HOLES).through(self.under)


class _Mounted(Assembly):
    length = 10
    t = 7.5
    own = False

    def build(self):
        self.plate = type("_P", (_Plate,), {"t": self.t})()
        spec = supply("LRS-350-48")
        if self.own:  # a supply of your own: the same row renamed, its base thread drawn 3mm with no source
            spec = replace(spec, name="MY-PSU-48", base_thread=(4, "M4", None))
        self.psu = PowerSupply(spec=spec)

    def checks(self):
        yield screw_fits(M4, self.length * mm, through=self.plate.screws, into=self.psu.mount_holes)


def _fit(length, t=7.5, own=False):
    a = type("_At", (_Mounted,), {"length": length, "t": t, "own": own})()
    [c] = [c for c in build(a).checks if c.name.startswith("screw_fits")]
    return c


def test_the_makers_3mm_thread_holds_the_screw_under_it_by_its_length_tolerance():
    c = _fit(10)  # 7.5mm of plate: the M4x10 engages 2.5mm, its longest 2.79mm, under the 3mm
    assert c.passed and c.warns == "short-engagement", c.message
    assert "engages 2.5mm" in c.message and "(needs 2.01mm)" in c.message, c.message
    assert "short-engagement: the maker's 3mm thread (Mean Well LRS-350 datasheet" in c.message, c.message
    assert "length tolerance 0.29mm under that depth" in c.message and "ISO 4753" in c.message, c.message


def test_a_screw_reaching_the_makers_whole_depth_fails():
    c = _fit(10, t=7)  # 7mm of plate: the M4x10 runs all 3mm in, no room for its length tolerance
    assert not c.passed, c.message


def test_a_screw_short_of_the_makers_depth_still_fails():
    c = _fit(8)  # 0.5mm engaged of the 3mm
    assert not c.passed, c.message


def test_a_supply_of_your_own_says_its_depth_is_assumed():
    c = _fit(10, own=True)
    assert not c.passed and c.warns is None, c.message
    assert "drawn 3mm hole is assumed, not its maker's depth" in c.message, c.message
    assert "base_thread" in c.message and "short-engagement" not in c.message.split(";")[0], c.message


def test_the_lrs_50s_m3_as_deep_as_its_least_engagement_takes_the_makers_rule():
    """An M3's least engagement is 3mm, the LRS-50's thread 3.0mm: no room for the length tolerance either, so the
    maker's rule is taken (2.21 to 2.71mm), and an M3x10 through 7.5mm passes it."""

    class Plate(_Plate):
        def build(self):
            t = 7.5 * mm
            self.body = Box(120 * mm, 100 * mm, t).at(0 * mm, 0 * mm, -t)
            self.under = Datum.frame(at=(0 * mm, 0 * mm, -t), normal="-z")
            # the LRS-50's two M3 (Mean Well: x 20.5 and 75.5, 40.5 from a long edge of its 99 x 82 base)
            self.screws = Holes(hole.clearance(M3), at=[xyz(x=-29 * mm, y=-0.5 * mm), xyz(x=26 * mm, y=-0.5 * mm)]
                                ).through(self.under)

    class Small(Assembly):
        def build(self):
            self.plate = Plate()
            self.psu = PowerSupply("LRS-50-24")

        def checks(self):
            yield screw_fits(M3, 10 * mm, through=self.plate.screws, into=self.psu.mount_holes)

    [c] = [c for c in build(Small()).checks if c.name.startswith("screw_fits")]
    assert c.passed and c.warns == "short-engagement", c.message
    assert "is no deeper than 3mm" in c.message and "(needs 2.21mm)" in c.message, c.message
