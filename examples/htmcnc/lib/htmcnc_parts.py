"""HTMCNC's machined parts (6061, `process = "cnc"`) and the two that are neither machined nor in `aicad.parts`: the
bench and the 6mm pin. Each is built in the machine's own coordinates (ASSUMPTIONS.md's: mm, the bench top z = 0, +X
right along the gantry, +Y back along the Y beams, +Z up), where it stands in the parked pose, so the assembly
(parts/htmcnc.py) places none of them; `cx` (or `xc`) says which side a handed part is on.

Every value here is ASSUMPTIONS.md's, its corrections included; the module's constants say where each comes from."""
from aicad import *
from aicad import hole
from aicad.kits.mech import Rod, RodSpec, screw_data

NUT = screw_data.NUT_1605   # the SFU1605's DIN 69051 form-B nut: Ø48 flange, flats 40, six M5 on a Ø38 circle
BK = screw_data.BK12        # its fixed support: four M6, 46 across x 13 along
NUT_BORE = 28 * mm          # the nut's body (DIN 69051 D)

# --- the parked pose (ASSUMPTIONS.md §7, as corrected) ---
Z_BOTTOM = 170 * mm         # the Z plate's bottom edge (and the router's clamp band's lower edge), mid-travel
Z_AXIS_Y = -83.5 * mm       # the Z screw's axis (correction 2): its nut's flats from y -63.5 to -103.5
Y_AXIS_X = 355 * mm         # each Y screw's axis, |x| (correction 2: outboard of the Y beams), at z 50
Y_AXIS_Z = 50 * mm
X_AXIS_Z = 205 * mm         # the X screw's axis, at y 0
ROUTER_Y = -140.5 * mm      # the router's axis


def tap(screw, thread):
    """`(spec, depth)` for `Holes(*tap(M5, 10 * mm), at=...)`: a tapped hole whose drill runs 0.5·D past its
    `thread` (as the router's lib/stage.py)."""
    return hole.tapped(screw, thread_length=thread), thread + screw.d * 0.5


def _rounded(w, h, r):
    """A w x h rectangle centred on its origin, its corners rounded to r (a pocket a cutter can make)."""
    a, b = w / 2, h / 2
    return (Sketch.path(start=(0 * mm, -b)).line_to((a, -b)).fillet(r).line_to((a, b)).fillet(r)
            .line_to((-a, b)).fillet(r).line_to((-a, -b)).fillet(r).close())


def _side(x) -> float:
    return 1.0 if x.value > 0 else -1.0


HOLD_GAP = 0.03 * mm        # the bench's top under its seats: see Bench
HOLD_YS = (-270 * mm, -180 * mm, -90 * mm, 90 * mm, 180 * mm, 270 * mm)  # the bench's screws along each Y beam


class Bench(Part):
    """The bench: rigid (`process = "none"`, a bought block), 900 x 700 x 20 under the base. It holds the Y beams'
    bottom faces (ASSUMPTIONS.md §2, "The bench") along their length: each beam's bottom slot is jointed to a seat
    on it at its middle (`seat_r`, `seat_l`, z = 0), and six M5 come up through it from below every 90mm either side
    (`hold_screws_r`, `_l`, at y ±90, ±180, ±270) into T-nuts in that slot. It is `tip_ok`'s work: the dial's base
    stands on it. Its top is `HOLD_GAP` (0.03mm) under the seats, so the middle hold is read as what it is, a
    `joint()` between touching parts (rigid: aicad reads parts a joint puts within 0.05mm as touching), not as a
    contact of flush faces (within 0.01mm), which pushes but never pulls and holds nothing. (Review fix: the first
    result held each beam at its middle seat alone.)"""

    process = "none"
    material = "steel"

    def build(self):
        self.slab = Box(900 * mm, 700 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm - HOLD_GAP)
        self.seat_r_frame = Datum.frame(at=(310 * mm, 0 * mm, 0 * mm), normal="+z")
        self.seat_l_frame = Datum.frame(at=(-310 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("seat_r", self.seat_r_frame)
        self.port("seat_l", self.seat_l_frame)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -20 * mm - HOLD_GAP), normal="-z")
        for tag, x in (("r", 310 * mm), ("l", -310 * mm)):
            setattr(self, f"hold_screws_{tag}", Holes(hole.clearance(M5, seat="counterbore"),
                                                      at=[xyz(x=x, y=y) for y in HOLD_YS]).through(self.under))


class YAdapter(Part):
    """A Y screw support's adapter block (ASSUMPTIONS.md §2, correction 2: on the Y beam's outer face): 10mm 6061,
    50 along Y about the support's centre `yc`, z 20 to 80; the support's M6 tapped through it from its outer face
    (`taps`: a BK12's four, 46 across x 13 along; `YAdapterBF` a BF12's two, 46 across), four M5 through it
    into HNTT5-5 T-nuts in the beam's outer slots at z 30 and 70, 19 either side of `yc` (`screws`)."""

    process = "cnc"
    material = "aluminium_6061"
    cx: SignedLength = 325 * mm       # the block's centre x: ±325 (the beam's outer face at ±320)
    yc: SignedLength = 255 * mm
    four = True

    def build(self):
        s, y = _side(self.cx), self.yc
        self.body = Box(10 * mm, 50 * mm, 60 * mm).at(self.cx, y, 20 * mm)
        self.outer = Datum.frame(at=(self.cx + s * 5 * mm, 0 * mm, 0 * mm), normal="+x" if s > 0 else "-x")
        along = [-BK.pitch_along / 2, BK.pitch_along / 2] if self.four else [0 * mm]
        self.taps = Holes(hole.tapped(M6), at=[xyz(y=y + a, z=Y_AXIS_Z + c * BK.pitch / 2) for a in along
                                                for c in (-1, 1)]).through(self.outer)
        self.screws = Holes(hole.clearance(M5), at=[xyz(y=y + d, z=z) for d in (-19 * mm, 19 * mm)
                                                    for z in (30 * mm, 70 * mm)]).through(self.outer)


class YAdapterBF(YAdapter):
    """A BF12's adapter: two M6, 46 across."""

    four = False


class YCarriagePlate(Part):
    """A Y carriage plate (ASSUMPTIONS.md §2): 150 x 150 x 12, z 108 to 120, over its rail at x ±310. Its two HGH15CA
    are screwed down into from the top (`cscrews0`, `cscrews1`: four M4 each, counterbored); the gantry foot's four
    M5 come up through it from below into T-nuts in the foot's bottom slots (`foot_screws`); the Y nut bracket's
    tab is screwed up into it (`bracket_taps`, M5 tapped through)."""

    process = "cnc"
    material = "aluminium_6061"
    cx: SignedLength = 320 * mm

    def build(self):
        s = _side(self.cx)
        self.slab = Box(150 * mm, 150 * mm, 12 * mm).at(self.cx, 0 * mm, 108 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 120 * mm), normal="+z")
        self.under = Datum.frame(at=(0 * mm, 0 * mm, 108 * mm), normal="-z")
        rail = s * 310 * mm
        for i, yc in enumerate((-40 * mm, 40 * mm)):
            pts = [xyz(x=rail + dx, y=yc + dy) for dx in (-13 * mm, 13 * mm) for dy in (-13 * mm, 13 * mm)]
            setattr(self, f"cscrews{i}", Holes(hole.clearance(M4, seat="counterbore"), at=pts).through(self.top))
        self.foot_screws = Holes(hole.clearance(M5, seat="counterbore"),
                                 at=[xyz(x=s * x, y=y) for x in (340 * mm, 360 * mm)
                                     for y in (-35 * mm, 35 * mm)]).through(self.under)
        self.bracket_taps = Holes(hole.tapped(M5), at=[xyz(x=s * x, y=y) for x in (337 * mm, 373 * mm)
                                                        for y in (-12 * mm, 12 * mm)]).through(self.under)


class YNutBracket(Part):
    """A Y nut's bracket (ASSUMPTIONS.md §2, correction 2: outboard of its beam): an L of 10mm 6061 hanging from the
    carriage plate's underside, its tab (z 98 to 108) screwed up into the plate by four M5 (`screws`), its web
    (y -5 to 5, z 20 to 98) carrying the nut on its front face (`seat`, n -y: the body goes +y through the web's
    Ø28 bore), the nut's six M5 tapped through the web (`flange_taps`)."""

    process = "cnc"
    material = "aluminium_6061"
    cx: SignedLength = 355 * mm

    def build(self):
        s = _side(self.cx)
        self.tab = Box(50 * mm, 40 * mm, 10 * mm).at(self.cx, 0 * mm, 98 * mm)
        self.web = Box(50 * mm, 10 * mm, 78 * mm).at(self.cx, 0 * mm, 20 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, 98 * mm), normal="-z")
        self.screws = Holes(hole.clearance(M5, seat="counterbore"),
                            at=[xyz(x=s * x, y=y) for x in (337 * mm, 373 * mm)
                                for y in (-12 * mm, 12 * mm)]).through(self.under)
        self.face = Datum.frame(at=(0 * mm, -5 * mm, 0 * mm), normal="-y")
        self.bore = Holes(hole.bore(NUT_BORE, fit="slide"), at=[xyz(x=self.cx, z=Y_AXIS_Z)]).through(self.face)
        self.flange_taps = Holes(hole.tapped(M5), at=[xyz(x=self.cx + u, z=Y_AXIS_Z + v) for u, v in NUT.pattern()]
                                 ).through(self.face)
        self.seat_frame = Datum.frame(at=(self.cx, -5 * mm, Y_AXIS_Z), normal="-y")
        self.port("seat", self.seat_frame)


class XAdapter(Part):
    """An X screw support's adapter block (ASSUMPTIONS.md §3): 10mm 6061 on the lower beam's top face (z 170 to
    180), 60 across Y, 50 along X about the support's centre `xc`; the support's M6 tapped through (`taps`: a
    BK12's four; `XAdapterBF` a BF12's two), four M5 down through it into T-nuts in the beam's top slots at
    y ±10, 19 either side of `xc` (`screws`)."""

    process = "cnc"
    material = "aluminium_6061"
    xc: SignedLength = 297 * mm
    four = True

    def build(self):
        x = self.xc
        self.body = Box(50 * mm, 60 * mm, 10 * mm).at(x, 0 * mm, 170 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 180 * mm), normal="+z")
        along = [-BK.pitch_along / 2, BK.pitch_along / 2] if self.four else [0 * mm]
        self.taps = Holes(hole.tapped(M6), at=[xyz(x=x + a, y=c * BK.pitch / 2) for a in along
                                                for c in (-1, 1)]).through(self.top)
        self.screws = Holes(hole.clearance(M5), at=[xyz(x=x + d, y=y) for d in (-19 * mm, 19 * mm)
                                                    for y in (-10 * mm, 10 * mm)]).through(self.top)


class XAdapterBF(XAdapter):
    """A BF12's adapter: two M6, 46 across."""

    four = False


class XPlate(Part):
    """The X plate (ASSUMPTIONS.md §3): the whole 300 x 130 x 15 stock, x ±65, y -63 (front) to -48 (back), z 85 to
    385. Its four HGH15CA are screwed into from the front (`cscrews0`..`3`, M4 counterbored: the outer column lies
    under the Z rails, so they go in before the rails); the Z rails' M4 are tapped in its front at x ±45
    (`rail_taps_l`, `_r`: four of each rail's five holes, its second left empty, where the lower X block's outer
    screw is); the Z supports sit in 4.5mm pockets in its front (correction 2), their M6 tapped through the
    pockets' floors (`bk_taps`, `bf_taps`); the X nut bracket's four M5 are tapped in its back (`bracket_taps`)."""

    process = "cnc"
    material = "aluminium_6061"
    pitch: Length = 65 * mm     # the two blocks a rail, on centres

    def build(self):
        self.slab = Box(130 * mm, 15 * mm, 300 * mm).at(0 * mm, -55.5 * mm, 85 * mm)
        self.front = Datum.frame(at=(0 * mm, -63 * mm, 0 * mm), normal="-y")
        self.back = Datum.frame(at=(0 * mm, -48 * mm, 0 * mm), normal="+y")
        xs = (-self.pitch / 2, self.pitch / 2)
        for i, (xc, zc) in enumerate([(xc, zc) for zc in (160 * mm, 330 * mm) for xc in xs]):
            pts = [xyz(x=xc + dx, z=zc + dz) for dx in (-13 * mm, 13 * mm) for dz in (-13 * mm, 13 * mm)]
            setattr(self, f"cscrews{i}", Holes(hole.clearance(M4, seat="counterbore", recess=3.5 * mm), at=pts
                                               ).through(self.front))
        zs = [85 * mm + h for i, h in enumerate((30 * mm, 90 * mm, 150 * mm, 210 * mm, 270 * mm)) if i != 1]
        self.rail_taps_l = Holes(*tap(M4, 8 * mm), at=[xyz(x=-45 * mm, z=z) for z in zs]).through(self.front)
        self.rail_taps_r = Holes(*tap(M4, 8 * mm), at=[xyz(x=45 * mm, z=z) for z in zs]).through(self.front)
        # the Z supports' pockets, 4.5 deep, 3mm more than each base all round with r 3 corners (a cutter's, each
        # base's corner on its corner's centre): the BK12's z 357 up, open through the top edge, the BF12's z 97
        # to 123; their floors at y -58.5, the supports' bases
        self.bk_pocket = Extrude(_rounded(66 * mm, 31 * mm, 3 * mm).on(self.front, offset=xyz(x=0 * mm,
                                                                                            z=372.5 * mm)),
                                 4.5 * mm, cut=True)
        self.bf_pocket = Extrude(_rounded(66 * mm, 26 * mm, 3 * mm).on(self.front, offset=xyz(x=0 * mm, z=110 * mm)),
                                 4.5 * mm, cut=True)
        self.floor = Datum.frame(at=(0 * mm, -58.5 * mm, 0 * mm), normal="-y")
        self.bk_taps = Holes(hole.tapped(M6), at=[xyz(x=c * BK.pitch / 2, z=372.5 * mm + a)
                                                  for a in (-BK.pitch_along / 2, BK.pitch_along / 2)
                                                  for c in (-1, 1)]).through(self.floor)
        self.bf_taps = Holes(hole.tapped(M6), at=[xyz(x=c * BK.pitch / 2, z=110 * mm) for c in (-1, 1)]
                             ).through(self.floor)
        self.bracket_taps = Holes(hole.tapped(M5), at=[xyz(x=x, z=z) for x in (-20 * mm, 20 * mm)
                                                          for z in (190 * mm, 250 * mm)]).through(self.back)


class XNutBracket(Part):
    """The X nut's bracket (ASSUMPTIONS.md §3): an L of 10mm 6061 on the X plate's back, its plate (y -48 to -38,
    x ±30, z 182 to 260) screwed to it by four M5 from behind (`screws`), its web (x -5 to 5) reaching back between
    the beams to y 28, the nut on the web's -x face (`seat`, n -x: the body goes +x through the web's Ø28 bore at
    y 0, z 205), its six M5 tapped through the web (`flange_taps`)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(60 * mm, 10 * mm, 78 * mm).at(0 * mm, -43 * mm, 182 * mm)
        self.web = Box(10 * mm, 66 * mm, 48 * mm).at(0 * mm, -5 * mm, 182 * mm)
        self.rear = Datum.frame(at=(0 * mm, -38 * mm, 0 * mm), normal="+y")
        self.screws = Holes(hole.clearance(M5, seat="counterbore"), at=[xyz(x=x, z=z) for x in (-20 * mm, 20 * mm)
                                                                        for z in (190 * mm, 250 * mm)]
                            ).through(self.rear)
        self.face = Datum.frame(at=(-5 * mm, 0 * mm, 0 * mm), normal="-x")
        self.bore = Holes(hole.bore(NUT_BORE, fit="slide"), at=[xyz(y=0 * mm, z=X_AXIS_Z)]).through(self.face)
        self.flange_taps = Holes(hole.tapped(M5), at=[xyz(y=u, z=X_AXIS_Z + v) for u, v in NUT.pattern()]
                                 ).through(self.face)
        self.seat_frame = Datum.frame(at=(-5 * mm, 0 * mm, X_AXIS_Z), normal="-x")
        self.port("seat", self.seat_frame)


class ZPlate(Part):
    """The Z plate (ASSUMPTIONS.md §4, correction 2): 150 x 145 x 12, y -91 (back) to -103 (front), its bottom at
    `bottom`; with the Z nut's boss on its back (x ±26, y -64 to -91, 40 tall from the bottom edge), which the
    build bolts on and the model makes one piece with the plate. The nut's flange sits under the plate's bottom edge
    (`seat`, n -z), its body up a Ø28 bore through the boss (into the plate's back to y -97.5), its six M5 tapped in
    the bottom edge (`flange_taps`). Its four HGH15CA are screwed into from the front (`cscrews0`..`3`, M4
    counterbored: the inner column lies under the back jaws, so they go in first); the jaws' M6 are tapped through it
    at x ±38 (`jaw_taps_lo`, `jaw_taps_hi`)."""

    process = "cnc"
    material = "aluminium_6061"
    bottom: SignedLength = Z_BOTTOM
    pitch: Length = 145 * mm - 61.4 * mm   # the two blocks a rail, on centres: flush with the plate's ends

    def build(self):
        b = self.bottom
        self.slab = Box(150 * mm, 12 * mm, 145 * mm).at(0 * mm, -97 * mm, b)
        self.boss = Box(52 * mm, 27 * mm, 40 * mm).at(0 * mm, -77.5 * mm, b)
        self.base = Datum.frame(at=(0 * mm, 0 * mm, b), normal="-z")
        self.bore = Holes(hole.bore(NUT_BORE, fit="slide"), 37 * mm, at=[xyz(x=0 * mm, y=Z_AXIS_Y)]
                          ).through(self.base)
        self.flange_taps = Holes(*tap(M5, 12 * mm), at=[xyz(x=u, y=Z_AXIS_Y + v) for u, v in NUT.pattern()]
                                 ).through(self.base)
        self.seat_frame = Datum.frame(at=(0 * mm, Z_AXIS_Y, b), normal="-z")
        self.port("seat", self.seat_frame)
        self.front = Datum.frame(at=(0 * mm, -103 * mm, 0 * mm), normal="-y")
        lo, hi = b + 72.5 * mm - self.pitch / 2, b + 72.5 * mm + self.pitch / 2
        for i, (xc, zc) in enumerate([(xc, zc) for zc in (lo, hi) for xc in (-45 * mm, 45 * mm)]):
            pts = [xyz(x=xc + dx, z=zc + dz) for dx in (-13 * mm, 13 * mm) for dz in (-13 * mm, 13 * mm)]
            setattr(self, f"cscrews{i}", Holes(hole.clearance(M4, seat="counterbore"), at=pts).through(self.front))
        self.jaw_taps_lo = Holes(hole.tapped(M6), at=[xyz(x=x, z=b + z) for x in (-38 * mm, 38 * mm)
                                                      for z in (12.5 * mm, 37.5 * mm)]).through(self.front)
        self.jaw_taps_hi = Holes(hole.tapped(M6), at=[xyz(x=x, z=b + z) for x in (-38 * mm, 38 * mm)
                                                      for z in (92.5 * mm, 117.5 * mm)]).through(self.front)


class Jaw(Part):
    """A router clamp's jaw (ASSUMPTIONS.md §5): half a 25 x 50 x 200 bar, 100 (X) x 50 (Z) x 25 (Y), from `z0` up,
    a Ø65 arc 20 deep in its face toward the router's axis (y -140.5). A back jaw (y -103 to -128) is screwed to the
    Z plate by four M6 from its front, counterbored, at x ±38 and 12.5 and 37.5 up (`screws`), and takes the front
    jaw's two M6 (M6x65, across the 25mm between the jaws) in taps at x ±44, 25 up (`front_taps`; correction 2: two,
    not four, between the back jaw's own); its `saddle` (the arc's lower edge on the router's axis, n -z) seats the
    router's clamp band. A front jaw (`FrontJaw`, y -153 to -178) is screwed to it through `screws` at x ±44."""

    process = "cnc"
    material = "aluminium_6061"
    z0: SignedLength = Z_BOTTOM
    back = True

    def build(self):
        z0 = self.z0
        y0 = -115.5 * mm if self.back else -165.5 * mm
        self.bar = Box(100 * mm, 25 * mm, 50 * mm).at(0 * mm, y0, z0)
        self.lower = Datum.frame(at=(0 * mm, 0 * mm, z0), normal="-z")
        self.arc = Holes(hole.bore(65 * mm, fit="slide"), at=[xyz(x=0 * mm, y=ROUTER_Y)]).through(self.lower)
        self.allow("hole-edge", on=self.arc, reason="the router's clamp: each jaw holds an arc of the Ø65 bore, open "
                   "at the jaws' split by design")
        zs = (z0 + 12.5 * mm, z0 + 37.5 * mm)
        front = [xyz(x=x, z=z0 + 25 * mm) for x in (-44 * mm, 44 * mm)]   # the front jaw's two, between these
        if self.back:
            self.face = Datum.frame(at=(0 * mm, -128 * mm, 0 * mm), normal="-y")
            self.screws = Holes(hole.clearance(M6, seat="counterbore"), at=[xyz(x=x, z=z) for x in (-38 * mm, 38 * mm)
                                                                            for z in zs]).through(self.face)
            self.front_taps = Holes(*tap(M6, 17 * mm), at=front).through(self.face)
            self.saddle_frame = Datum.frame(at=(0 * mm, ROUTER_Y, z0), normal="-z")
            self.port("saddle", self.saddle_frame)
        else:
            self.face = Datum.frame(at=(0 * mm, -178 * mm, 0 * mm), normal="-y")
            self.screws = Holes(hole.clearance(M6), at=front).through(self.face)


class FrontJaw(Jaw):
    """A clamp's front jaw (y -153 to -178)."""

    back = False


PIN_SPEC = RodSpec("PIN6", 6 * mm, source="ASSUMPTIONS.md §5: a plain 6mm steel pin, E 200GPa (the research's 6mm "
                                          "shaft for the dial pushes)")


class Pin(Rod):
    """The dial pushes' 6mm steel pin (ASSUMPTIONS.md §5), 45 long: 20 in the collet, 25 out of its nut. A `Rod` (a
    steel member, read as a plain rod, not a cutter's 0.8·D): `seat` (z 25, n +z) is the nut's face, `tip` (z 0,
    n -z) its end, the dial's point."""

    spec: RodSpec = PIN_SPEC
    length: Length = 45 * mm

    def build(self):
        super().build()
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 25 * mm), normal="+z")
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("seat", self.seat_frame)
        self.port("tip", self.tip_frame)
