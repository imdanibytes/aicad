"""Option 3 for the picture frame, modelled to compare with the mitred frame: the same four
oak rails (30 x 18mm, the same 177 x 227.8mm outside) with plain glued butt corners: the top and
bottom rails end against the side rails' inner edges. No splines, no rebate and no stack: only the
corner structure is being compared (`aicad compare parts/picture_frame.py
parts/picture_frame_butt.py --root ...`). It is not the design chosen (see `picture_frame.py`): the
top and bottom rails' end grain is glued to the side rails' long edge, the weakest joint in a frame."""
from aicad import Assembly, Length, deg, mm
from aicad.kits import wood

from parts.picture_frame import Rail


class ButtFrame(Assembly):
    x_out: Length = 177 * mm
    y_out: Length = 227.8 * mm
    w: Length = 30 * mm

    def build(self):
        X, Y, W = self.x_out, self.y_out, self.w
        self.top = Rail(length=X - 2 * W).at(0 * mm, Y / 2 - W / 2, 0 * mm)
        self.bottom = Rail(length=X - 2 * W).at(0 * mm, -(Y / 2 - W / 2), 0 * mm, turn=180 * deg)
        self.left = Rail(length=Y).at(-(X / 2 - W / 2), 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Rail(length=Y).at(X / 2 - W / 2, 0 * mm, 0 * mm, turn=90 * deg)
        why = "the plain option, compared with the mitred frame: end grain glued to a long edge"
        self.b_tl = wood.butt(self.left, self.top, reason=why)
        self.b_tr = wood.butt(self.right, self.top, reason=why)
        self.b_bl = wood.butt(self.left, self.bottom, reason=why)
        self.b_br = wood.butt(self.right, self.bottom, reason=why)


__main_part__ = ButtFrame
