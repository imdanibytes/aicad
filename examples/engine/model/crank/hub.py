"""The hub keyway shared by the sprocket and the pulley on the crank's nose (DIN 6885-1, 10 x 8 on a Ø32)."""
from aicad import Sketch, mm
from aicad.kits import mech

from model.crank.dims import NOSE_D


def keyway_sketch(z_top: float):
    """The keyway's section at the hub's top face (z_top): b wide, from inside the bore out to t2 over it, on +y."""
    key = mech.parallel_key(NOSE_D * mm)
    r = NOSE_D / 2
    top = r + key.t2.value
    h = top - (r - 3)
    return Sketch.rect(key.b, h * mm).at(0 * mm, (top - h / 2) * mm, z_top * mm)
