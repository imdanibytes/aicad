"""A bucket tappet: a case-hardened steel cup (16MnCr5), its crown carrying the shim that sets the lash (the shim
modelled with the crown, one piece), its skirt sliding in the head's bore (f7 in H7). Bought. Its own axes: the
crown's face (where the cam meets it) at z 0, the cup down its own -z."""
from aicad import Datum, Part, Revolve, Sketch, mm
from model.valvetrain.dims import (
    BUCKET_CROWN,
    BUCKET_D,
    BUCKET_FIT,
    BUCKET_H,
    BUCKET_WALL,
)


class Bucket(Part):
    process = "none"
    material = "steel_16mncr5"

    def build(self):
        r, w = BUCKET_D / 2, BUCKET_WALL
        path = (Sketch.path(start=(0 * mm, 0 * mm))
                .line_to((r * mm, 0 * mm))
                .line_to((r * mm, -BUCKET_H * mm))
                .line_to(((r - w) * mm, -BUCKET_H * mm))
                .line_to(((r - w) * mm, -BUCKET_CROWN * mm))
                .line_to((0 * mm, -BUCKET_CROWN * mm))
                .close())
        self.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.cup = Revolve(path.on(self.xz))
        self.fit(self.cup.side[1], BUCKET_FIT[0])
        self.port("face", self.cup.side[0])

    @property
    def designation(self) -> str:
        return f"bucket tappet {BUCKET_D:g} x {BUCKET_H:g}mm, shim in its crown (graded to set the lash)"
