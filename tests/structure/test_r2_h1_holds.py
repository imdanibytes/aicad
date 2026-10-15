"""R2 fix H1 (the R2 after-probe's stuck point #8): `holds` on a drive path names the drive parts missing from it.
The after-probe's Y path (its plate, carriages, rails, bed and the base) raised `ill-conditioned` ("they bend
y.rails[1], y.rails[0], base: give the slenderest a stiffer section ...") until the nut, the screw and the BK10 were
added by trial (the drive's spring stood between the bed and the plate, read from the parts its nut and support are
screwed to; with its parts on the path it held). Now the refusal names the drive beside the path and which of its
parts to add."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.mech.test_r2_tip_loop import IGNORE, ROUTER

HOLDY = '''from aicad import *
from parts.router import Router


class HoldY(Router):
    def checks(self):
        yield holds(self.y.plate, self.y.carriages, self.y.rails, self.y.bed, self.base, name="hold_y")
        yield holds(self.y.plate, self.y.carriages, self.y.rails, self.y.bed, self.base, self.y.nut, self.y.screw,
                    self.y.bk, name="hold_y drive")


__main_part__ = HoldY
'''


@pytest.fixture(scope="module")
def held(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("h") / "router", ignore=IGNORE))
    (root / "parts" / "holdy.py").write_text(HOLDY)
    result = build_file("parts/holdy.py", root=root, only=["hold_y"])
    return {c.name: c for c in result.checks}


def test_an_ill_conditioned_drive_path_names_the_drive_parts_missing_from_it(held):
    c = held["hold_y"]
    assert c.status == "fail" and c.code == "ill-conditioned", c.message
    assert "can't tell a free motion from a soft one (ill-conditioned)" in c.message, c.message  # the refusal kept
    assert ("; y.screw's drive beside the path (SFU1204: y.nut to y.bk) has parts off it: add y.nut, y.screw and "
            "y.bk to the path (holds(..., y.nut, y.screw, y.bk)), so the drive is read through them") in c.message, \
        c.message
    assert "x.screw" not in c.message and "x.z.screw" not in c.message  # the drives elsewhere in the model


def test_with_its_drive_parts_on_it_the_path_holds(held):
    c = held["hold_y drive"]
    assert c.status == "pass", c.message
