"""Experiment: the pen-lift servo's cable run from the servo to the shoulder, with no waypoints: what does aicad say."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SCARA_FAST", "1")

from aicad import mm, Datum, deg
from aicad.parts import Cable, CableSpec, JST_XH, cables_ok
from parts.scara import Scara, Link1, SERVO


class Scara2(Scara):
    def build(self):
        super().build()
        self.cable_h = Cable("CF9_3X014", ends=(self.head.servo.lead, self.link1.join_h))

    def checks(self):
        yield from cables_ok(self, by=[self.sw_shoulder, self.sw_elbow, self.svc_shoulder, self.svc_elbow])


__main_part__ = Scara2
