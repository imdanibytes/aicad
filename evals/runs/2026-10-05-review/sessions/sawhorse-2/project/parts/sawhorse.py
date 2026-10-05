"""A pair of sawhorses from ordinary 2x4 pine, about 700mm high, to carry sheets of plywood while they are cut.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a pair of sawhorses to cut sheets of plywood on, in a driveway (given);
- what it carries: a person leaning on a board across the horses, so bending and bearing, not a hanging load;
  taken as a 100kg person with a 1.5 dynamic factor, all of it on one horse at midspan: 1.47kN (assumed);
- height: about 700mm (given); the top of the beam is 700mm above the floor (assumed: "about" read as exactly);
- timber: ordinary 2x4 timber, pine (given), planed, 38 x 89mm (assumed: the usual metric size of a 2x4);
- stability: do not wobble, do not fold under a person (given): rigid, glued and screwed joints, no hinges, legs
  splayed both ways, the legs tied low (assumed: how that is made);
- plain or fancy: plain, a workshop tool, square cut ends, no finish modelled (assumed);
- length and spacing: a 900mm beam; the two horses 800mm apart (centre lines) so a 1220mm plywood sheet laid across
  both overhangs each beam by 191mm (assumed: the usual width of a sheet);
- tools and fixings: a saw and a chisel for the housings, exterior wood glue and 5mm wood screws (assumed), used outdoors
  so exterior glue and coated screws (assumed); it does not need to come apart or fold (given: "not fold").

Options considered (the horse is `Horse`, the pair is `Sawhorses`):
1. A (chosen): the beam on edge (38mm across, 89mm tall) in a dado across a cap, a flat 2x4 over each pair of legs; four
   legs splayed 14 degrees across and 8 along the beam, their tops in sockets in the cap's underside; a rail on edge
   across each pair of legs, its ends housed in the legs; a long stretcher on edge housed in the two rails.
   `aicad compare parts/sawhorse.py:Horse` (this) against option 2: 10 parts, 9.67kg, 56/56 checks pass.
2. B: no caps, the beam laid flat (89mm wide, 38mm tall) straight on the four legs' tops (`options/horse_flat_beam.py`,
   kept out of parts/): 8 parts, 9.12kg, 28/30 checks: the same load bends the flat beam at 15.5MPa against a 9MPa
   design value, and sags 6.9mm, over the span/300 of 3mm; on edge it is 6.6MPa and 1.3mm. Rejected on that.
3. C (not modelled): the legs lapped on the beam's two sides, as many plans show. Splayed legs leave only a wedge of
   contact on a vertical side, so the beam hangs on screws and glue with no bearing under it; rejected.
4. D (not modelled): a folding horse on hinges or a pivot. The user said "not fold"; rejected.
Chosen: A, because the beam is the one piece that bends, so it goes on edge (2.3 times the bending strength and 5.5 times
the stiffness of the same 2x4 flat), and the cap lets it bear on long grain with legs that stay clear of it.

Pieces (one Part each, all pine, process none; the horse is an Assembly, the pair an Assembly of two horses):
- `Beam`: 38 x 900 x 89mm on edge; its top (700mm up) carries the board, `load="down"`. It sits in a dado 12.67mm deep
  (`wood.dado_depth`, a third of the cap) across each cap: `wood.dado(cap, beam)`, glued and screwed from below.
- `Cap` (2 per horse): a 2x4 flat, 260mm long, 89mm along the beam; its top is the beam's seat, `load="down"`.
- `Leg` (4 per horse): a 2x4 about 622mm long with its ends cut flat to the floor and to the cap, splayed 14 degrees
  across and 8 along the beam (a loft between two horizontal sections: the foot flat on the floor, `load="up"`; the
  top end the head, `load="down"`). Its top stands 12.67mm in a socket in the cap's underside (`Cut(cap, by=leg)`, a
  housing for a tilted leg the kit's dado cannot cut; the leg is 89.9mm wide on the level, the cap 89mm, so the socket
  runs out through the cap's two faces). Screwed up through the cap into the leg.
- `Rail` (2 per horse): a 2x4 on edge across each pair of legs at 140 to 229mm up (a third of the height or lower), its
  ends cut parallel to the legs and housed 12.67mm in a stopped dado in each leg's inner face (`Cut(leg, by=rail)`),
  screwed through the leg. It ties the pair so they cannot spread.
- `Stretcher` (1 per horse): a 2x4 on edge, 764mm, housed 12.67mm in each rail's face (`wood.dado(rail, stretcher)`),
  screwed through the rail: it ties the two ends, so the legs' splay along the beam cannot open.
Every joint is glued with exterior glue as well as screwed. The wood kit's rules for boxes and carcasses do not name a
tilted leg, so the leg joints are written out with `Cut` (making-joints: "or one written out").

Cut list per horse (2x4, planed): 1 beam 900mm; 2 caps 260mm; 4 legs about 622mm (compound ends); 2 rails 366mm on the
long edge, ends cut at 14 degrees; 1 stretcher 764mm. The pair is about 10.8m of 2x4 with the cuts: four 3m lengths.

Bill of materials (the pair; screws as their holes, a 5.5mm clearance hole through the near piece, a 3mm pilot in the
far one, `clearance(SCREW)` and 0.6 of the screw's diameter):
- 4 x 3m of 2x4 pine, kiln-dried;
- 8 x 5x50mm, 8 x 5x60mm and 32 x 5x70mm exterior-coated wood screws, countersunk (24 a horse: 4 beam-to-cap, 8
  leg-to-cap, 8 rail-to-leg, 4 stretcher-to-rail);
- exterior PVA (D4) or polyurethane wood glue for every housing.

Departures from a skill's convention, and why:
- making-joints is written for boxes and carcasses; a sawhorse is a frame, so its corner, bottom, back, lid and rail items
  are not applicable. Its dados follow the kit (a third of the board); the tilted leg joints are written out.
- aicad has no structural check: the bending, sag, bearing, buckling and tipping rules are `check()`s from the model's
  own numbers, on typical C16 softwood values (9MPa design bending, 8GPa, 2.2MPa across the grain).
- The legs tilt in both directions (a compound splay), with each end cut flat; no diagonal brace: the splay makes the
  horse stable under load (a sway lifts the beam), and the rails and stretcher stop the legs spreading.
- The 5mm wood screw is not in the catalog: a custom `Bolt` sizes its holes (it needs a nut size, which a wood screw lacks,
  so the head's size is used).

    uv run aicad build parts/sawhorse.py --root <project>"""
import math
from itertools import combinations

from aicad import (Assembly, Bolt, Box, Cut, Cylinder, Datum, Extrude, Length, Loft, Part, Sketch, Tool, check,
                   clearance, mm, no_interference)
from aicad.kits import wood

T = 38 * mm  # a 2x4's thickness
W = 89 * mm  # a 2x4's width
TAN_X = math.tan(math.radians(14))  # the legs' splay across the beam
TAN_Y = math.tan(math.radians(8))  # and along it
SCREW = Bolt(name="5x70", d=5 * mm, head_d=9 * mm, head_h=3.5 * mm, nut_af=9 * mm, nut_h=3.5 * mm,
             clearances={"close": 5 * mm, "normal": 5.5 * mm, "loose": 6 * mm})
PILOT = 0.6 * SCREW.d  # the receiving piece's pilot hole


def stance_across(height, leg_x):
    """Outside to outside of the feet across the beam: the legs' tops, their splay over the rise, and half a leg's
    width each side."""
    rise = height - W - T + 2 * wood.dado_depth(T)
    return 2 * (leg_x + TAN_X * rise + T / math.cos(math.radians(14)) / 2)


class Beam(Part):
    material = "pine"
    length: Length = 900 * mm

    def build(self):
        self.body = Box(T, self.length, W)  # on edge: 38mm across x, 89mm tall
        self.port("top", self.body.top, load="down")  # the board across the horses rests here


class Cap(Part):
    material = "pine"
    length: Length = 260 * mm

    def build(self):
        self.body = Box(self.length, W, T)  # flat: 89mm along y, 38mm thick
        self.port("seat", self.body.top, load="down")  # the beam rests in a dado across this face


class Leg(Part):
    """A 2x4 splayed out_x across and out_y along the beam going down, both ends flat (level)."""

    material = "pine"
    rise: Length = 598 * mm
    out_x: Length = 150 * mm
    out_y: Length = 80 * mm

    def build(self):
        ax = math.atan2(abs(self.out_x) / mm, self.rise / mm)
        ay = math.atan2(abs(self.out_y) / mm, self.rise / mm)
        wx, wy = T / math.cos(ax), W / math.cos(ay)  # the level section of a 38 x 89mm stick leaning that way
        self.levels = Datum.offsets(self.origin, [0 * mm, self.rise])
        self.body = Loft([Sketch.rect(wx, wy).on(self.levels[0]),
                          Sketch.rect(wx, wy).on(self.levels[1], offset=(-self.out_x, -self.out_y))], ruled=True)
        self.port("foot", self.body.start, load="up")  # the floor holds the leg up
        self.port("head", self.body.end, load="down")  # the cap rests on the leg's top end


class Rail(Part):
    """A 2x4 on edge, drawn as a trapezoid in the x-z plane: its ends are cut parallel to the legs."""

    material = "pine"
    z0: Length = 140 * mm
    z1: Length = 229 * mm
    half_bottom: Length = 200 * mm
    half_top: Length = 190 * mm

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, -T / 2, 0 * mm), normal="+y")  # u -x, v +z; extruded 38mm along +y
        pts = [(-self.half_bottom, self.z0), (self.half_bottom, self.z0), (self.half_top, self.z1),
               (-self.half_top, self.z1)]
        self.body = Extrude(Sketch.polygon(points=pts).on(self.plane), T)


class Stretcher(Part):
    material = "pine"
    length: Length = 764 * mm

    def build(self):
        self.body = Box(T, self.length, W)  # on edge, along y


class Screw(Tool):
    """A wood screw as the holes it needs: a clearance hole through the near piece and a pilot in the far one."""

    near: Length = 25 * mm
    embed: Length = 40 * mm

    def build(self):
        self.shank = Cylinder(clearance(SCREW) / 2, self.near)
        self.pilot = Cylinder(PILOT / 2, self.embed).on(self.shank.end)


class Horse(Assembly):
    height: Length = 700 * mm  # floor to the beam's top (given)
    length: Length = 900 * mm  # the beam
    end_y: Length = 330 * mm  # the cap's centre from the middle, along the beam
    leg_x: Length = 75 * mm  # a leg's top centre from the middle, across the beam
    RAIL = (140 * mm, 229 * mm)  # the rails' underside and top, above the floor
    PERSON_KG = 100  # assumed
    DYNAMIC = 1.5  # assumed: leaning and shifting weight
    EMBED = {"beam": 24.7 * mm, "leg_cap": 44.7 * mm, "stretcher": 34.7 * mm, "leg_rail": 43.9 * mm}  # into the far piece

    def levels(self):
        dado = wood.dado_depth(T)
        cap_top = self.height - W + dado  # the beam stands 12.67mm in the cap
        cap_bot = cap_top - T
        return dado, cap_top, cap_bot, cap_bot + dado  # the last: the legs' rise, floor to their top in the cap

    def build(self):
        dado, cap_top, cap_bot, rise = self.levels()
        self.beam = Beam(length=self.length).at(0 * mm, 0 * mm, self.height - W)
        caps = {}
        for ey, name in ((1, "a"), (-1, "b")):  # the +y end, then the -y end
            cap = Cap().at(0 * mm, ey * self.end_y, cap_bot)
            setattr(self, f"cap_{name}", cap)
            caps[ey] = cap
        legs = {}
        for ey, en in ((1, "a"), (-1, "b")):
            for ex, xn in ((1, "r"), (-1, "l")):  # right (+x), left (-x)
                ox, oy = ex * TAN_X * rise, ey * TAN_Y * rise  # the foot is this much further out than the top
                leg = Leg(rise=rise, out_x=ox, out_y=oy).at(ex * self.leg_x + ox, ey * self.end_y + oy, 0 * mm)
                setattr(self, f"leg_{en}{xn}", leg)
                legs[(ey, ex)] = leg
        z0, z1 = self.RAIL
        zm = (z0 + z1) / 2
        cx = 1 / math.cos(math.radians(14))
        hx = T * cx / 2  # half a leg's width across, on the level

        def xend(z):  # a rail's half length at height z: to the leg's inner face, and the housing's depth beyond it
            return self.leg_x - hx + TAN_X * (rise - z) + dado * cx

        rails = {}
        rail_y = self.end_y + TAN_Y * (rise - zm)  # the legs' centre line at the rails' mid height
        for ey, en in ((1, "a"), (-1, "b")):
            rail = Rail(z0=z0, z1=z1, half_bottom=xend(z0), half_top=xend(z1)).at(0 * mm, ey * rail_y, 0 * mm)
            setattr(self, f"rail_{en}", rail)
            rails[ey] = rail
        self.stretcher = Stretcher(length=2 * (rail_y - T / 2 + dado)).at(0 * mm, 0 * mm, z0)
        for ey, en in ((1, "a"), (-1, "b")):
            setattr(self, f"seat_{en}", wood.dado(caps[ey], self.beam, reason="the beam sits in a dado across the cap"))
            setattr(self, f"tie_{en}", wood.dado(rails[ey], self.stretcher, reason="the stretcher is housed in the rail"))
            for ex, xn in ((1, "r"), (-1, "l")):
                setattr(self, f"socket_{en}{xn}", Cut(caps[ey], by=legs[(ey, ex)]))  # the leg's top stands in the cap
                setattr(self, f"housing_{en}{xn}", Cut(legs[(ey, ex)], by=rails[ey]))  # the rail's end stands in the leg

        # the screws, as their holes: each a clearance hole through the near piece and a pilot in the far one
        drilled: dict[str, list] = {}

        def drive(name, at, toward, near_name, near_part, far_name, far_part, near, embed):
            frame = Datum.frame(at=at, normal=toward)  # at the screw's head, n the way it is driven
            setattr(self, f"{name}_at", frame)
            tool = Screw(near=near, embed=embed).on(frame)
            setattr(self, name, tool)
            for target_name, target in ((near_name, near_part), (far_name, far_part)):
                drilled.setdefault(target_name, [target]).append(tool)

        thin = T - dado  # the cap above a leg's top or under the beam's seat; a rail outside its housing: 25.33mm
        for ey, en in ((1, "a"), (-1, "b")):
            for n, dy in enumerate((-22 * mm, 22 * mm)):
                z = zm + dy  # the rails' screws: two, a hand apart up the 89mm edge
                drive(f"beamscrew_{en}{n}", (0 * mm, ey * self.end_y + dy, cap_bot), (0.0, 0.0, 1.0),  # up from below
                      f"cap_{en}", caps[ey], "beam", self.beam, thin, self.EMBED["beam"])
                drive(f"stretchscrew_{en}{n}", (0 * mm, ey * (rail_y + T / 2), z), (0.0, -float(ey), 0.0),
                      f"rail_{en}", rails[ey], "stretcher", self.stretcher, thin, self.EMBED["stretcher"])
                for ex, xn in ((1, "r"), (-1, "l")):
                    drive(f"legscrew_{en}{xn}{n}", (ex * self.leg_x, ey * self.end_y + dy, cap_top), (0.0, 0.0, -1.0),
                          f"cap_{en}", caps[ey], f"leg_{en}{xn}", legs[(ey, ex)], thin, self.EMBED["leg_cap"])
                    x_out = ex * (self.leg_x + hx + TAN_X * (rise - z))  # the leg's outer face at that height
                    drive(f"railscrew_{en}{xn}{n}", (x_out, ey * rail_y, z), (-float(ex), 0.0, 0.0),
                          f"leg_{en}{xn}", legs[(ey, ex)], f"rail_{en}", rails[ey], T * cx - dado * cx,
                          self.EMBED["leg_rail"])
        for target_name, items in drilled.items():
            setattr(self, f"holes_{target_name}", Cut(items[0], by=items[1:]))

    def checks(self):
        parts = [self.beam, self.cap_a, self.cap_b, self.leg_ar, self.leg_al, self.leg_br, self.leg_bl, self.rail_a,
                 self.rail_b, self.stretcher]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        dado, cap_top, cap_bot, rise = self.levels()
        F = self.PERSON_KG * 9.81 * self.DYNAMIC  # N, all on one horse, at its midspan
        t, w, L, E = T / mm, W / mm, self.length / mm, 8000.0  # mm, mm, mm, MPa (C16 pine, typical)
        yield check("beam on edge: bending stress under the design load at midspan <= 9MPa (C16 pine design value, typical)",
                    (F * L / 4) / (t * w ** 2 / 6) <= 9.0)
        yield check("beam on edge: sag under the design load <= span/300 (typical)",
                    F * L ** 3 / (48 * E * (t * w ** 3 / 12)) <= L / 300)
        net = (T - dado) / mm
        yield check("cap under the beam (net of the dado): bending stress over the legs' span <= 9MPa (C16 pine, typical)",
                    (F / 2 * (2 * self.leg_x / mm) / 4) / (w * net ** 2 / 6) <= 9.0)
        yield check("beam on the cap's dado floor: bearing across the grain <= 2.2MPa (C16, typical)",
                    (F / 2) / (t * w) <= 2.2)
        leg_len = math.hypot(rise / mm, TAN_X * rise / mm, TAN_Y * rise / mm)
        yield check("legs: Euler buckling load about the thin axis at least 3 times the load on a leg (F/2)",
                    math.pi ** 2 * E * (w * t ** 3 / 12) / leg_len ** 2 >= 3 * F / 2)
        yield check("rail ties the legs: the legs' outward thrust is within two 5mm screws' lateral capacity (0.5kN each, typical)",
                    F / 2 * TAN_X <= 2 * 500)
        yield check("rail at or below a third of the height, so it ties the legs low (typical)",
                    self.RAIL[1] <= self.height / 3)
        stance_x = stance_across(self.height, self.leg_x) / mm
        yield check("stance across the beam at least 0.65 of the height (typical for a sawhorse)",
                    stance_x >= 0.65 * self.height / mm)
        yield check("a sideways push of 150N at the beam top does not tip it with the design load on",
                    F * (stance_x / 2) / (self.height / mm) >= 150)
        yield check("legs splay 10 to 20deg across and at least 5deg along the beam (typical)",
                    10 <= math.degrees(math.atan(TAN_X)) <= 20 and math.degrees(math.atan(TAN_Y)) >= 5)
        yield check("each screw bites 4 diameters or more into the receiving piece (typical)",
                    min(self.EMBED.values()) >= 4 * SCREW.d)


class Sawhorses(Assembly):
    spacing: Length = 800 * mm  # between the two beams' centre lines (assumed)

    def build(self):
        self.horse_a = Horse().at(-self.spacing / 2, 0 * mm)
        self.horse_b = Horse().at(self.spacing / 2, 0 * mm)

    def checks(self):
        yield no_interference(self.horse_a, self.horse_b)
        yield check("the nearest feet of the two horses are 200mm or more apart (room to step between them, typical)",
                    self.spacing - stance_across(Horse.height, Horse.leg_x) >= 200 * mm)
        over = (1220 * mm - self.spacing - T) / 2  # a 1220mm sheet laid across both beams, centred
        yield check("a 1220mm plywood sheet laid across both beams overhangs each by 150 to 300mm (typical)",
                    150 * mm <= over <= 300 * mm)


__main_part__ = Sawhorses
