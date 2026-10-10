"""A teardropped hole that fails a wall check names teardrop=False when the round hole would pass (D1 Task 8, spec
§5, §9.3): the D1 probe's insert in an upright wall, its teardrop's point 1.48mm under the top, round 1.9mm."""
from aicad import M3_HEATSET, Box, Holes, Part, build, hole, mm, xyz
from aicad.profile import Profile

FDM = Profile(process="fdm")


class Spine(Part):
    process = "fdm"
    teardrop = True

    def build(self):
        self.wall = Box(30 * mm, 10 * mm, 30 * mm)
        self.inserts = Holes(hole.insert(M3_HEATSET), at=[xyz(x=0 * mm, z=26 * mm)],
                             teardrop=self.teardrop).through(self.wall.back)


def test_the_teardrops_failure_names_teardrop_false():
    [check] = [c for c in build(Spine(), FDM).checks if c.name == "inserts: insert wall"]
    assert check.status == "fail" and "Holes(..., teardrop=False) keeps it round" in check.message, check.message


def test_round_it_passes():
    [check] = [c for c in build(type("Round", (Spine,), {"teardrop": False})(), FDM).checks
               if c.name == "inserts: insert wall"]
    assert check.status == "pass", check.message
