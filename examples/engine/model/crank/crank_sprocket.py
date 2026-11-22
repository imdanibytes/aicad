"""The crank's cam belt sprocket: 21 teeth, HTD 8M, 28mm face (the 25mm belt + 3mm, unflanged), sintered steel, keyed
on the nose (`mech.htd8m_pulley`: its pitch circle 53.48mm, its tips 1.372mm under it). Built along its own z from its
back face (z 0, on the seal journal's shoulder) to its front, the keyway toward +y (the key's side of the nose)."""
from aicad import Cylinder, Datum, Extrude, Holes, hole, mm
from aicad.kits import mech
from aicad.kits.mech.catalogue.drive_data import PulleySpec

from model.frames import auto
from model.crank.dims import NOSE_D, SPROCKET_TEETH, SPROCKET_W
from model.crank.hub import keyway_sketch
from model.timing.dims import BELT_W

SPROCKET = mech.htd8m_pulley(SPROCKET_TEETH, belt=BELT_W * mm, bore=NOSE_D * mm, name="crank sprocket")


class CrankSprocket(mech.Pulley):
    process = "cnc"
    material = "steel"
    spec: PulleySpec = SPROCKET

    def build(self):
        s = self.spec
        self.rim = Cylinder(s.od / 2, s.face)
        self.bore_hole = Holes(hole.bore(NOSE_D * mm, fit="snug")).through(self.rim.start)
        self.allow("hole-edge", on=self.bore_hole, reason="the hub's keyway opens into its bore by design")
        self.keyway = Extrude(keyway_sketch(SPROCKET_W), SPROCKET_W * mm, cut=True)
        self.allow("cnc-inside-corner", on=self.keyway, reason="broached (DIN 6885-1's hub keyway): the broach leaves "
                   "its own corner radius")
        self.port("bore", auto(self, 0, 0, 0, '-z'))
        self.port("belt", auto(self, 0, 0, s.face.value / 2, '+z'), hardware=s)

    @property
    def designation(self) -> str:
        return f"crank sprocket, HTD 8M {SPROCKET_TEETH}T, {SPROCKET_W:g}mm face, Ø{NOSE_D:g} keyed bore"
