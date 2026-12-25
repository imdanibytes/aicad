"""R2 fix H1 (the R2 after-probe's stuck point #8): `holds` on a drive path names the drive parts missing from it.
The after-probe's Y path (its plate, carriages, rails, bed and the base) raised `ill-conditioned` ("they bend
y.rails[1], y.rails[0], base: give the slenderest a stiffer section ...") until the nut, the screw and the BK10 were
added by trial (the drive's spring stood between the bed and the plate, read from the parts its nut and support are
screwed to; with its parts on the path it held). Now the refusal names the drive beside the path and which of its
parts to add. R3 (spec §6): on the kinematic reference that path is no longer refused; the hint stays for one that
is."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.mech.test_tip_loop import IGNORE, ROUTER

HOLDY = '''from aicad import *
from aicad.kits.structure import holds_ok
from parts.router import Router


class HoldY(Router):
    def checks(self):
        yield holds_ok(self.y.plate, self.y.carriages, self.y.rails, self.y.bed, self.base, name="hold_y")
        yield holds_ok(self.y.plate, self.y.carriages, self.y.rails, self.y.bed, self.base, self.y.nut, self.y.screw,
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
    """R3 restated (spec §6, the study's C3 item 6; R2 refused this path `ill-conditioned`, no gap on its reference):
    on the kinematic reference the rails' free slide is classified cleanly and the load does no work on it, so the Y
    path without its drive passes, its "capacity unknown" lines saying what it can't rate. The drive-missing hint stays
    for a path still refused: pinned on the stage's too-soft refusal (test_drive_gaps'
    `test_holds_refuses_a_load_it_cant_place_in_the_users_terms`)."""
    c = held["hold_y"]
    assert c.status == "pass", c.message  # R3: passes (was refused ill-conditioned)
    assert "capacity unknown" in c.message, c.message


def test_with_its_drive_parts_on_it_the_path_holds(held):
    c = held["hold_y drive"]
    assert c.status == "pass", c.message
