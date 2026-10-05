"""Option B, not built into the design: the same horse with no cap, the beam laid flat (89mm wide, 38mm
thick) straight on the four legs' tops, which stand side by side under it. Fewer pieces, but a flat 2x4
is a weak beam. Kept out of parts/ (aicad test builds every file there) for `aicad compare`."""
import math
from itertools import combinations

from aicad import Assembly, Box, Cut, Length, Part, check, mm, no_interference
from aicad.kits import wood
from parts.sawhorse import Leg, Rail, Stretcher, T, W


class FlatBeam(Part):
    material = "pine"
    length: Length = 900 * mm

    def build(self):
        self.body = Box(W, self.length, T)  # flat
        self.port("top", self.body.top, load="down")


class FlatBeamHorse(Assembly):
    height: Length = 700 * mm
    length: Length = 900 * mm
    end_y: Length = 330 * mm
    tan_x = math.tan(math.radians(14))
    tan_y = math.tan(math.radians(8))

    def build(self):
        dado = wood.dado_depth(T)
        rise = self.height - T + dado  # the legs' tops stand in sockets in the beam's underside
        cx = 1 / math.cos(math.radians(14))
        hx = T * cx / 2
        leg_x = hx  # side by side under the beam, touching
        self.beam = FlatBeam(length=self.length).at(0 * mm, 0 * mm, self.height - T)
        legs = {}
        for ey, en in ((1, "a"), (-1, "b")):
            for ex, xn in ((1, "r"), (-1, "l")):
                ox, oy = ex * self.tan_x * rise, ey * self.tan_y * rise
                leg = Leg(rise=rise, out_x=ox, out_y=oy).at(ex * leg_x + ox, ey * self.end_y + oy, 0 * mm)
                setattr(self, f"leg_{en}{xn}", leg)
                legs[(ey, ex)] = leg
        z0, z1 = 140 * mm, 229 * mm
        zm = (z0 + z1) / 2
        rail_y = self.end_y + self.tan_y * (rise - zm)

        def xend(z):
            return leg_x - hx + self.tan_x * (rise - z) + dado * cx

        rails = {}
        for ey, en in ((1, "a"), (-1, "b")):
            rail = Rail(z0=z0, z1=z1, half_bottom=xend(z0), half_top=xend(z1)).at(0 * mm, ey * rail_y, 0 * mm)
            setattr(self, f"rail_{en}", rail)
            rails[ey] = rail
        self.stretcher = Stretcher(length=2 * (rail_y - T / 2 + dado)).at(0 * mm, 0 * mm, z0)
        for ey, en in ((1, "a"), (-1, "b")):
            setattr(self, f"tie_{en}", wood.dado(rails[ey], self.stretcher, reason="the stretcher is housed in the rail"))
            for ex, xn in ((1, "r"), (-1, "l")):
                setattr(self, f"socket_{en}{xn}", Cut(self.beam, by=legs[(ey, ex)]))
                setattr(self, f"housing_{en}{xn}", Cut(legs[(ey, ex)], by=rails[ey]))

    def checks(self):
        parts = [self.beam, self.leg_ar, self.leg_al, self.leg_br, self.leg_bl, self.rail_a, self.rail_b, self.stretcher]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        F = 100 * 9.81 * 1.5  # the same design load as the chosen horse
        t, w, L = T / mm, W / mm, self.length / mm
        yield check("beam laid flat: bending stress under the design load at midspan <= 9MPa (C16 pine, typical)",
                    (F * L / 4) / (w * t ** 2 / 6) <= 9.0)
        yield check("beam laid flat: sag under the design load <= span/300 (typical)",
                    F * L ** 3 / (48 * 8000.0 * (w * t ** 3 / 12)) <= L / 300)


__main_part__ = FlatBeamHorse
