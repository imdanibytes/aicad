"""Option B, for `aicad compare`: the beam laid flat on the four leg tops, no caps. Fewer pieces, but a 2x4
laid flat is a weak beam (the same 38 x 89 section, bending about its thin side)."""
from math import cos, radians, tan

from aicad import Angle, Assembly, Box, Cut, Length, check, deg, mm, no_interference
from aicad.kits import wood

from parts.sawhorse import FB_PINE, BODY_KG, DYNAMIC, T, W, Beam, Leg, Rung


class FlatBeam(Beam):
    """The same 2x4, flat: 89mm wide, 38mm deep."""

    def build(self):
        self.board = Box(W, self.length, T)
        self.port("work", self.board.top, load="down")


class FlatSawhorse(Assembly):
    height: Length = 700 * mm
    beam_length: Length = 900 * mm
    frame_y: Length = 350 * mm
    splay: Angle = 15 * deg
    lean: Angle = 8 * deg
    rung_z: Length = 250 * mm

    def build(self):
        sp, ln = radians(self.splay / deg), radians(self.lean / deg)
        leg_h = self.height - T  # the legs' tops meet the beam's underside
        wx, wy = T / cos(sp), W / cos(ln)
        dx, dy = leg_h * tan(sp), leg_h * tan(ln)
        xt = 3 * mm + wx / 2  # two legs side by side under the 89mm beam, 6mm apart
        fy = self.frame_y
        self.beam = FlatBeam(length=self.beam_length).at(0 * mm, 0 * mm, leg_h)
        legs = (("fl", -1, -1), ("fr", 1, -1), ("bl", -1, 1), ("br", 1, 1))
        for name, sx, sy in legs:
            setattr(self, "leg_" + name, Leg(height=leg_h, foot_dx=sx * dx, foot_dy=sy * dy, w_x=wx, w_y=wy)
                    .at(sx * xt, sy * fy, 0 * mm))
        up = leg_h - self.rung_z
        cx = xt + up * tan(sp)
        dado = wood.dado_depth(T)
        length = 2 * (cx - wx / 2 + dado)
        self.rung_f = Rung(length=length).at(0 * mm, -(fy + up * tan(ln)), self.rung_z - T / 2)
        self.rung_b = Rung(length=length).at(0 * mm, fy + up * tan(ln), self.rung_z - T / 2)
        for name, sx, sy in legs:
            setattr(self, "housing_" + name, Cut(getattr(self, "leg_" + name), by=self.rung_f if sy < 0 else self.rung_b))

    def checks(self):
        span = 2 * self.frame_y / mm
        load = BODY_KG * 9.81 * DYNAMIC
        z_flat = (W / mm) * (T / mm) ** 2 / 6  # a 2x4 laid flat
        stress = load * span / 4 / z_flat
        yield check(f"beam flat: bending stress under {BODY_KG}kg x {DYNAMIC} at midspan at most {FB_PINE} MPa (typical softwood)",
                    stress <= FB_PINE)
        for name in ("fl", "fr", "bl", "br"):
            yield no_interference(self.beam, getattr(self, "leg_" + name))


__main_part__ = FlatSawhorse
