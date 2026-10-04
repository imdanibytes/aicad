"""A two-step stool in pine for children to reach a bathroom sink: the top step
450mm up, two equal 225mm rises, its sides leaning out so it stands wide.

Intake (given = the user's words, assumed = the conventional answer):
- purpose: a step for small children at a bathroom basin, moved about by
  them (given);
- what it carries: a child standing on a step, up to about 40kg; designed for
  a 100kg adult in the middle of a tread, so a parent can stand on it too
  (assumed);
- plain or fancy: plain and conventional: two shaped sides, two treads, one
  rail; the only decoration is a hand slot (assumed);
- sizes: the top step 450mm up (given, "about"); two steps (given), so
  the lower tread is at 225mm, two equal rises (assumed); treads 180mm and
  200mm deep, the lower one a child's foot long, 18mm pine boards
  throughout, the clear width between the sides 390mm at the floor and 311mm
  at the top tread (all assumed);
- material: pine (given); finish a water-based lacquer on every face, ends
  and housings included, and PVA D3 glue, because it is a damp bathroom
  (assumed);
- must not tip or wobble when a child stands on the edge of a step (given):
  met by a wide base (the sides lean out 6deg, so the floor footprint is
  426mm wide against a 311mm top tread, and its feet reach 40mm in front of
  the lower tread and 50mm behind the top one), four flat feet, and a stiff
  frame (treads and rail housed in dados);
- light enough for them to move (given): taken as 4kg or less, with a hand
  slot to carry it by (assumed);
- process: hand-made furniture, `process = "none"`; a table saw or router
  for the housings (assumed; no machine setup is modelled).

Bill of materials (bought in, not modelled):
- 18mm pine panel (edge-glued boards), two pieces 480 x 480mm for the sides,
  and 0.75m of 18mm x 200mm pine board for the treads and the rail, planed;
  the grain runs along each board's length (the sides' grain runs front to
  back);
- 1 bottle of PVA D3 (water resistant) glue; every housing is glued and
  clamped, there are no screws or nails;
- 4 x 25mm self-adhesive felt pads under the feet, so it does not slide on
  wet tiles (assumed);
- water-based lacquer, sandpaper: every edge eased, the treads' front edges
  are rounded 3mm in the model.

Options considered (`aicad compare parts/step_stool.py --option "straight
options/step_stool_straight.py -o heel=50mm" --option "rebated
options/step_stool_rebated.py"`, sheet in out/compare/):
1. Splayed sides, treads and rail in dados, a 15mm lip of side standing above
   each tread (chosen, this file): 426 x 470 x 467mm, 3818g.
2. Upright sides, treads in `wood.dado` (`options/step_stool_straight.py`):
   360 x 470 x 465mm, 3829g, the same weight and joints. Rejected: the feet
   are no wider than the sides, so a load on a tread's side edge is only 18mm
   (the side's thickness) from the tipping edge: the stool tilts 4.6deg (lower
   tread) and 2.3deg (top tread) before it goes over, against 10.5deg and
   8.3deg for the chosen one (the tipping checks below).
3. Splayed sides, treads in rebates across the sides' tops, no lip
   (`options/step_stool_rebated.py`): 426 x 470 x 452mm, 3678g, 140g lighter
   and lower. Rejected: a loaded board in an end rebate pulls out of it (the
   rebate's open side faces the load, so only the glue holds it, as
   `making-joints` says), and without the lip a foot can slide off the edge.
4. A plywood back panel or a bottom shelf instead of the rail: more weight
   and a place for a foot to catch; the housed treads and the rail already
   stop the sides racking.

Where it departs from a skill's convention:
- `making-joints`, shelf-housed: the kit's `wood.dado` refuses a joint that is
  not square (`bad-joinery: right and lower meet at 6deg`), so the housings
  are written out as the skill's "Writing a joint out" says:
  `meeting(side, tread)` and `Cut(side, by=...)`, one per tread end. The
  treads' and rail's ends are cut at 6deg (a trapezoid section), so each
  housing is a true 6mm dado, a third of the side's thickness, at the top
  and the bottom of the board alike (measured: bbox of the meeting is
  7.9mm wide, which is 6mm plus the lean over the tread's thickness).
  The lower tread's dado is stopped at both ends (40mm of side in front of
  it, the high part of the side behind); the top tread's is stopped at the
  back (50mm) and open at the front, where the side's riser edge is.
- `making-joints`' bottom and back items do not apply (see the Check items):
  there is no box, no drawer and no carcass back.

Layout: x across, y front (the way the child climbs) to back, z up.
- each side: one 18mm board, its outline cut to two levels (a 15mm lip above
  each tread), an arch between two 60mm feet; leant 6deg about y, its top
  inward, and its feet cut flat to the floor by one cut (`floor_cut`), so the
  stool stands on four flat feet in one plane;
- lower tread: top at 225mm, y 40 to 220 (180mm deep), 40mm behind the front
  feet; top tread: top at 450mm, y 220 to 420 (200mm deep), 50mm in front of
  the back feet, with a 120 x 25mm hand slot 28mm from its back edge;
- rail ("apron"): 18 x 60mm under the top tread's back edge, flush with its
  back, housed like the treads: it stops the sides racking and stiffens the
  tread's back.

Not modelled: the grain, glue, the finish, the felt pads, sanding.

    ../bin/aicad build parts/step_stool.py"""
from math import atan, cos, degrees, radians, sin, tan

from aicad import (Angle, Assembly, Box, Cut, Datum, Extrude, Fillet, Length, Part, Sketch, check, deg, mm,
                   meeting, no_interference)
from aicad.kits import wood

T = 18 * mm  # every board is 18mm pine
PINE = 0.55  # g/cm3, aicad's pine (its mass over its volume on this model)
ADULT_KG = 100
PINE_E = 9000  # N/mm2, Young's modulus of pine along the grain (typical)


class Side(Part):
    """A side board, modelled upright: its thickness along x (the inner face is x = 0, the board reaches
    outward), its outline in y (front to back) and z (up). The assembly leans it by the splay.
    `mirror` is the left board: the same outline, front and back swapped, since it is placed turned
    half a turn about z."""

    process = "none"
    material = "pine"
    depth: Length = 460 * mm  # the floor footprint, front to back
    foot: Length = 60 * mm  # each foot's length
    arch: Length = 130 * mm  # the arch's height between the feet (along the board)
    step_y: Length = 220 * mm  # where the top step starts
    low_top: Length = 225 * mm  # the lower tread's top (along the board, at its inner face)
    high_top: Length = 450 * mm  # the top tread's top
    lip: Length = 15 * mm  # the side stands this far above each tread
    splay: Angle = 6 * deg  # how far the board leans from upright, its top inward
    mirror = False

    def build(self):
        self.plane = Datum.frame(normal="+x")  # u +y, v +z
        d, f, a = self.depth, self.foot, self.arch
        low = -3 * mm  # below the floor: the floor cut trims it flat
        m = self.mirror

        def pt(y, z):
            return (d - y if m else y, z)

        outline = (Sketch.path(start=pt(0 * mm, low))
                   .line_to(pt(f, low), key="foot_front")
                   .line_to(pt(f, a)).fillet(10 * mm)
                   .line_to(pt(d - f, a), key="arch").fillet(10 * mm)
                   .line_to(pt(d - f, low))
                   .line_to(pt(d, low), key="foot_back")
                   .line_to(pt(d, self.high_top + self.lip), key="back")
                   .line_to(pt(self.step_y, self.high_top + self.lip), key="top_lip")
                   .line_to(pt(self.step_y, self.low_top + self.lip), key="riser")
                   .line_to(pt(0 * mm, self.low_top + self.lip), key="low_lip")
                   .close())
        self.panel = Extrude(outline.on(self.plane), T)
        # the leaned board's feet would touch the floor at one edge: cut them flat to the floor, whose
        # normal in the board's axes is (sin, 0, cos) of the splay; a cut goes against its plane's normal, down
        sp = radians(self.splay / deg)
        self.floor_plane = Datum.frame(at=(0 * mm, d / 2, 0 * mm), normal=(sin(sp), 0.0, cos(sp)))
        self.floor_cut = Extrude(Sketch.rect(2000 * mm, 2000 * mm).on(self.floor_plane), 100 * mm, cut=True)
        # the floor holds the stool up through the feet: it pushes along the world's +z, which in the
        # leaned board's own axes is (sin, 0, cos) of the splay
        self.port("floor", self.floor_cut.start, load=(sin(sp), 0.0, cos(sp)))


class Board(Part):
    """A board between the sides: in section (x across, z up) a trapezoid, its ends cut at the sides' lean so
    a housing is as deep at the bottom of the board as at the top; it runs from y = 0 to its depth."""

    process = "none"
    material = "pine"
    bottom_width: Length = 356 * mm  # across at its underside, the housings included
    top_width: Length = 356 * mm  # across at its top face
    height: Length = T  # its thickness, bottom to top
    depth: Length = 200 * mm  # front to back

    def build(self):
        self.plane = Datum.frame(normal="+y")  # u -x, v +z
        b, t, h = self.bottom_width / 2, self.top_width / 2, self.height
        section = (Sketch.path(start=(-b, 0 * mm)).line_to((b, 0 * mm), key="bottom")
                   .line_to((t, h), key="right").line_to((-t, h), key="top").close(key="left"))
        self.board = Extrude(section.on(self.plane), self.depth)


class Tread(Board):
    """A step: the top face is stood on."""

    slot: Length = 0 * mm  # a hand slot's length; 0: none
    slot_from_back: Length = 28 * mm  # its edge to the tread's back edge

    def build(self):
        super().build()
        self.edge = Fillet(3 * mm, edges_between=(self.board.side["top"], self.board.start))  # the front edge
        if self.slot > 0 * mm:  # on the top face, v is +y: toward the back
            at = (0 * mm, self.depth / 2 - self.slot_from_back - 25 * mm / 2)
            self.hand = Extrude(Sketch.slot(self.slot, 25 * mm).on(self.board.side["top"], offset=at), cut=True)
        # a child stands on the top: the tread holds them up (they push down on it)
        self.port("step", self.board.side["top"], load="down")

    def checks(self):
        if self.slot > 0 * mm:
            yield check("a hand slot is 100mm or more long, for a hand (typical)", self.slot >= 100 * mm)
            yield check("25mm or more of wood left between the slot and the tread's back edge",
                        self.slot_from_back >= 25 * mm)


class Apron(Board):
    """The rail between the sides under the top tread's back edge."""


class StepStool(Assembly):
    base_in: Length = 390 * mm  # the clear width between the sides at the floor
    splay: Angle = 6 * deg
    toe: Length = 40 * mm  # the feet reach this far in front of the lower tread
    lower_depth: Length = 180 * mm
    upper_depth: Length = 200 * mm
    heel: Length = 50 * mm  # and this far behind the top tread
    low_top: Length = 225 * mm  # the lower tread's top
    high_top: Length = 450 * mm  # the top tread's top: the height the user asked for
    lip: Length = 15 * mm
    foot: Length = 60 * mm
    arch: Length = 130 * mm
    apron_h: Length = 60 * mm
    hand_slot: Length = 120 * mm
    joint = "dado"  # the structure; the rebated option subclasses this

    @property
    def depth(self) -> Length:
        return self.toe + self.lower_depth + self.upper_depth + self.heel

    def inner_half(self, z) -> Length:
        """Half the clear width between the sides at height z (they lean in as they rise)."""
        return self.base_in / 2 - z * tan(radians(self.splay / deg))

    def housing(self) -> Length:
        return wood.dado_depth(T) if self.joint == "dado" else wood.rebate_depth(T)

    def board_width(self, z) -> Length:
        """A board's width at height z: the clear width there and a housing each end."""
        return 2 * (self.inner_half(z) + self.housing())

    def build(self):
        step_y, D = self.toe + self.lower_depth, self.depth
        sp = radians(self.splay / deg)
        c = cos(sp)
        along = 1 / c  # heights along a leaned board are the world's over cos(splay)
        side = dict(depth=D, foot=self.foot, arch=self.arch * along, step_y=step_y, low_top=self.low_top * along,
                    high_top=self.high_top * along, lip=self.lip * along, splay=self.splay)
        # the right side leans its top toward -x: its x axis outward (cos, 0, sin), y along y, z up (-sin, 0, cos)
        self.right_plane = Datum.frame(at=(self.base_in / 2, 0 * mm, 0 * mm), normal=(-sin(sp), 0.0, c))
        # the left is the right turned half a turn about z, so its front is at y = D: the mirrored outline
        self.left_plane = Datum.frame(at=(-self.base_in / 2, D, 0 * mm), normal=(sin(sp), 0.0, c), turn=180 * deg)
        self.right = Side(**side).on(self.right_plane)
        self.left = LeftSide(**side).on(self.left_plane)
        low_z, high_z = self.low_top - T, self.high_top - T
        apron_z = high_z - self.apron_h

        def across(z):  # the housed width of a board whose underside is at z, thick h: (bottom, top)
            return lambda h: dict(bottom_width=self.board_width(z), top_width=self.board_width(z + h), height=h)

        self.lower = Tread(depth=self.lower_depth, **across(low_z)(T)).at(0 * mm, self.toe, low_z)
        self.upper = Tread(depth=self.upper_depth, slot=self.hand_slot, **across(high_z)(T)).at(0 * mm, step_y, high_z)
        self.apron = Apron(depth=T, **across(apron_z)(self.apron_h)).at(0 * mm, step_y + self.upper_depth - T, apron_z)
        # the wood kit's joints need a square corner and a leaned side is not square to a tread: the
        # housing is written out, the overlap of each tread end with the side, cut from the side
        # (`aicad skill making-joints`, "Writing a joint out"); each is deep where the tread end reaches
        # into the board, a dado's third of the board's thickness in the middle of the tread's thickness
        for name, board in (("lower", self.lower), ("upper", self.upper), ("apron", self.apron)):
            for hand, side_part in (("l", self.left), ("r", self.right)):
                housing = meeting(side_part, board)
                setattr(self, f"{self.joint}_{name}_{hand}", housing)
                setattr(self, f"cut_{name}_{hand}", Cut(side_part, by=housing))

    def checks(self):
        D = self.depth
        tilt = tan(radians(self.splay / deg))
        for board in (self.lower, self.upper, self.apron):
            for side in (self.left, self.right):
                yield no_interference(board, side)
        yield no_interference(self.upper, self.apron)
        yield no_interference(self.lower, self.apron)
        yield check("each housing is at most half the side's thickness deep (a dado's limit; a third is typical)",
                    self.housing() <= T / 2)
        yield check("the sides run 10mm or more below the lowest tread: the material under a housing carries it",
                    self.low_top - T >= 10 * mm)
        yield check("two equal rises: the lower tread's top is half the top tread's", self.high_top == 2 * self.low_top)
        yield check("a tread is deep enough for a child's foot, 170mm or more (typical)",
                    min(self.lower_depth, self.upper_depth) >= 170 * mm)
        # tipping: where the stool's footprint ends, against the edge of each tread a child may stand on.
        # The stool must tilt this far, about the footprint's edge, before the load there passes over it:
        # atan(margin / height of the tread). 5deg or more is assumed (a child shifting weight, a bump).
        outer = self.base_in / 2 + T / cos(radians(self.splay / deg))
        cases = [("front edge of the lower tread", self.toe, self.low_top),
                 ("back edge of the top tread", self.heel, self.high_top),
                 ("side edge of the lower tread", outer - self.inner_half(self.low_top), self.low_top),
                 ("side edge of the top tread", outer - self.inner_half(self.high_top), self.high_top)]
        for name, margin, height in cases:
            tilt_deg = degrees(atan(margin / height))
            yield check(f"tipping: standing on the {name}, the stool tilts 5deg or more before the load passes "
                        f"the feet ({margin / mm:.0f}mm in from them, {tilt_deg:.1f}deg; assumed)", tilt_deg >= 5)
        yield check("a foot is cut flat to the floor and 50mm or more long: four feet, one plane, no wobble",
                    self.foot >= 50 * mm)
        yield check("the sides splay 4 to 10deg (a stool's usual lean)", 4 * deg <= self.splay <= 10 * deg)
        # strength: a tread is a beam between the sides, a point load at mid-span
        span = 2 * self.inner_half(self.high_top - T / 2)
        inertia = (self.upper_depth / mm) * (T / mm) ** 3 / 12  # mm4
        sag = ADULT_KG * 9.81 * (span / mm) ** 3 / (48 * PINE_E * inertia)
        yield check(f"a {ADULT_KG}kg adult at the middle of the top tread sags it under 1.5mm "
                    f"(pine E {PINE_E / 1000:.0f}GPa, typical): {sag:.2f}mm", sag < 1.5)
        yield check(f"light enough for children to move: the stool weighs 4kg or less (assumed): "
                    f"about {self.estimated_mass_kg():.2f}kg", self.estimated_mass_kg() <= 4.0)

    def estimated_mass_kg(self) -> float:
        """The boards' volume in pine, from the params (mm, then cm3 at 0.55g/cm3)."""
        d, front = self.depth / mm, (self.toe + self.lower_depth) / mm
        along = 1 / cos(radians(self.splay / deg))
        side_area = (front * ((self.low_top + self.lip) / mm) + (d - front) * ((self.high_top + self.lip) / mm)
                     - (d - 2 * self.foot / mm) * (self.arch / mm)) * along
        t = T / mm
        low = self.board_width(self.low_top - T / 2) / mm
        high = self.board_width(self.high_top - T / 2) / mm
        treads = t * (low * self.lower_depth / mm + high * self.upper_depth / mm)
        apron = self.board_width(self.high_top - T - self.apron_h / 2) / mm * t * (self.apron_h / mm)
        return (2 * side_area * t + treads + apron) / 1000 * PINE / 1000


class LeftSide(Side):
    mirror = True


__main_part__ = StepStool
