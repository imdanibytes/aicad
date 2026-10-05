"""Option 2 for the sawhorse, modelled to be compared with `parts/sawhorse.py:Horse` (`aicad compare`): two A-frame
ends, each two legs splayed across only, with a spreader, and the beam laid on the legs' tops, screwed down into
their end grain. No bolts, no housing in the beam, no splay along the beam: its fixings are listed, not modelled
(2 x 5 x 100 wood screws down through the beam into each leg's top, 8 in all).

It is the simpler horse to cut, and a plausible one; what it gives up is read off the compare sheet and the
render: the legs stand in two planes under the beam's ends, so nothing but the screws in end grain resists the
horse racking along the beam, and the beam bears on end grain (not across the grain in a housing)."""
import math

from aicad import Angle, Assembly, Cut, Datum, Length, deg, mm, no_interference

from parts.sawhorse import Beam, Leg, Slab, Spreader, axis_x, leg_geometry


class Trestle(Assembly):
    height: Length = 700 * mm
    beam_len: Length = 1000 * mm
    stock_t: Length = 38 * mm
    stock_w: Length = 89 * mm
    leg_x: Length = 400 * mm
    spreader_z: Length = 230 * mm
    across: Angle = 15 * deg

    def build(self):
        T, W = self.stock_t / mm, self.stock_w / mm
        H = self.height / mm
        under = H - W  # the beam's underside: the legs' tops are cut level to it
        ty = math.tan(self.across / deg * math.pi / 180)
        self.beam = Beam(length=self.beam_len, thick=self.stock_t, depth=self.stock_w).at(0 * mm, 0 * mm, under * mm)
        self.floor = Slab().at(0 * mm, 0 * mm, -400 * mm)
        geo = {}
        for sx, e in ((1, "e"), (-1, "w")):
            for sy, s in ((1, "n"), (-1, "s")):
                name = e + s
                g = leg_geometry(sx, sy, 0.0, ty, T, under, 0.0, self.leg_x / mm)  # inner corners meet at y=0
                setattr(self, f"p_{name}", Datum.frame(at=tuple(c * mm for c in g["foot"]), normal=g["d"],
                                                       turn=g["alpha"] * deg))
                setattr(self, f"leg_{name}", Leg(width=self.stock_w, thick=self.stock_t, length=g["length"] * mm).on(
                    getattr(self, f"p_{name}")))
                geo[name] = g
        self.top_cut = Slab().at(0 * mm, 0 * mm, under * mm)  # everything of a leg above the beam's underside
        for name in geo:
            leg = getattr(self, f"leg_{name}")
            setattr(self, f"c_floor_{name}", Cut(leg, by=self.floor))
            setattr(self, f"c_top_{name}", Cut(leg, by=self.top_cut))
        z_s = self.spreader_z / mm
        for e in ("e", "w"):
            g = geo[e + "n"]
            n = g["n"]

            def end_y(z):
                return abs(g["A"][1] + (-T / 2 - n[2] * (z - under)) / n[1])

            spr = Spreader(width=self.stock_w, thick=self.stock_t, half_bottom=(end_y(z_s - T / 2) + 12.67) * mm,
                           half_top=(end_y(z_s + T / 2) + 12.67) * mm).at((axis_x(g, z_s) - W / 2) * mm, 0 * mm,
                                                                         (z_s - T / 2) * mm)
            setattr(self, f"spreader_{e}", spr)
            for s in ("n", "s"):
                setattr(self, f"c_tie_{e}{s}", Cut(getattr(self, f"leg_{e}{s}"), by=spr))
        self.port("top", self.beam.top, load="down")
        # the shared parts carry ports that the main design's checks measure to; this option has no such checks
        for part in (self.beam, self.leg_en, self.leg_es, self.leg_wn, self.leg_ws, self.spreader_e, self.spreader_w):
            self.allow("unused-port", reason="a port of a part shared with sawhorse.py, measured there", on=part)

    def checks(self):
        for n in ("en", "es", "wn", "ws"):
            yield no_interference(getattr(self, f"leg_{n}"), self.beam)


__main_part__ = Trestle
