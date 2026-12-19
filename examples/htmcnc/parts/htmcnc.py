"""HTMCNC, all-aluminium (howtomechatronics.com's DIY CNC router, its aluminium upgrade): a reconstruction to compare
`tip_ok` with the author's dial readings (R3 Task 9). Nothing published gives its assembly geometry, so every unknown
was fixed before the model in `examples/htmcnc/ASSUMPTIONS.md` (here "ASSUMPTIONS"), each value labelled with the rule
that fixed it ([research], [convention], [practice]), and two corrections made before the first result. This
docstring restates them; ASSUMPTIONS is the record.

The machine (ASSUMPTIONS §1 to §5; units mm; the bench top z = 0, +X right along the gantry, +Y back, +Z up):
- **Base.** Two HFS5-2080 x 600 on edge at x ±300 to ±320 (the Y beams), their bottom slots held by a rigid
  bench (`Bench`, the check's work: a seat at each beam's middle and six M5 up into T-nuts every 90mm along it); three HFS5-2040 x 600 cross members on
  edge between them at y -290, 0, +290, their tops the bed at z 40. The cross members carry no load in a tip push:
  both beams are held.
- **Y.** One HGR15 x 600 on each beam's top face (x ±310, z 80) on HNTT5-4 T-nuts, two HGH15CA a rail 80 apart, a
  150 x 150 x 12 carriage plate on each pair (z 108 to 120). Two SFU1605 x 500, one a side, outboard of the beams
  (correction 2): axis x ±355, z 50, each on a BK12 (y +255) and a BF12 (y -207.5, where the screw's journal puts
  it) standing on 10mm adapter blocks screwed into T-nuts in the beam's outer face; the nut on an L bracket hanging
  from the carriage plate.
- **Gantry.** Each side an inverted T of 2040s: a 100 foot lying flat along Y on the carriage plate (x ±330 to
  ±370, z 120 to 140, correction 2: under the upright's outer half, so the brackets' legs meet a slot), screwed up
  into its bottom slots' T-nuts by four M5; a 200 upright standing on it (x ±350 to ±370, y ±20, z 140 to 340),
  joined by two BRACKET_2028 (front and back). Two 2040 x 700 beams lying flat between the uprights' inner faces:
  the top one z 320 to 340, the lower 150 to 170; each end on two BRACKET_2028 (correction 2: the top beam's on its
  bottom face, the lower's on its top, the only faces that meet the upright), every bracket leg on an HNTT5-5.
- **X.** One HGR15 x 600 on each beam's front face (y -20, z 330 and 160), on T-nuts; two HGH15CA a rail 65 apart;
  the X plate (the 300 x 130 x 15 stock, y -63 to -48, z 85 to 385) on them. An SFU1605 x 600 at y 0, z 205,
  between the beams: a BK12 at x +297 and a BF12 at -265.5, each on an adapter block on the lower beam's top face;
  the nut on an L bracket on the X plate's back.
- **Z.** Two HGR15 x 300 on the X plate's front at x ±45 (tapped; each rail's second hole left empty, where an X
  block's screw is); two HGH15CA a rail on the Z plate (150 x 145 x 12, y -91 to -103), flush with its ends. An
  SFU1605 x 300 at x 0, y -83.5 (correction 2): its BK12 (z 360 to 385) and BF12 (100 to 120) in 4.5mm pockets in
  the X plate's front; the nut's flange under the Z plate's bottom edge, its body up a boss on the plate's back
  (bolted on in the build, one piece with the plate here). Z travels 80 (correction 2: the flange under the plate
  and the screw's journals), the plate's bottom 130 to 210.
- **Router.** Two bar clamps, each a back jaw screwed to the Z plate's front by four M6 and a front jaw screwed to
  it by two (correction 2), a Ø65 arc 20 deep in each (the lower clamp flush with the plate's bottom, the upper 80 to 130 above
  it); the router's axis at y -140.5. A Makita RT0701C with a 6mm collet (`ROUTER_6MM`), its clamp band's lower
  edge on the lower back jaw's arc (rigid: a joint; the other jaws touch its body, a clamp's bore, rigid), its nose 40 to the collet nut's face; its own compliance is
  left out (no `stiffness=`).
- **The pin.** 6mm steel, 25 out of the collet nut and 20 in (`Pin`, a plain steel rod), its end the tip.

The parked pose (ASSUMPTIONS §7, correction 2): every axis at mid-travel; X and Y at 0, Z's plate bottom at 170 (each
slide's scale is the plate's own coordinate, so the pose is `y.to(0)`, `x.to(0)`, `z.to(170)`). The tip is at
(0, -140.5, 105).

The checks: `tip_ok` along X and Y at 50N and along Z (vertical, ASSUMPTIONS §8) at 70N, each `within=` the author's
own reading (X 0.10mm, Y 0.10mm, Z 0.17mm), at the parked pose. The pushes at other points (ASSUMPTIONS §8's load-point
series) are read in tests/examples/test_htmcnc.py.

The three assumptions the result is most sensitive to (ASSUMPTIONS §9): the Z lever arm (the nose, the pin and Z at
mid-travel); the router mount and the router's own compliance (omitted); the X and Z block pitches (65 and 83.6, two
blocks a rail).

What the model leaves out, and why it changes no stiffness `tip_ok` reads: the motors and couplers (a static push's
loop runs through the BK12s, not the motors; no holding torque is stated); the base's corner brackets (the bench holds
both Y beams); the screws' heads that lie under a rail or a jaw are counterbored and go in first (no `reach`). The
rails' screws have no `screw_fits`: an HGR15's M4 into an HNTT5-4 has no stock length (an M4x16 bottoms out 0.3mm at
the slot's floor: a washer under each head in the build), and each Z rail has one hole unscrewed, which screw_fits'
one-to-one pairing refuses. aicad reads each rail's screws from its coaxial holes all the same, and a rail is rigid to
what holds it. The bench's top is 0.03mm under the beams (`lib.htmcnc_parts.HOLD_GAP`), so the middle seat reads as a
rigid joint, not as a contact that only pushes (review fix: the first result held each beam at that seat alone). The Z nut's flats clear the X plate's front by
0.5mm.

    aicad build parts/htmcnc.py
"""
import dataclasses

from aicad import *
from aicad.core.part import PartPattern
from aicad.kits import cnc, mech
from aicad.kits.mech import HGR15, BallNut, BallScrew, Carriage, EndSupport, Rail
from aicad.kits.cnc import Bracket, Extrusion, Spindle, TNut, frame_data, tool_data

from lib.htmcnc_parts import (HOLD_YS, Z_BOTTOM, Bench, FrontJaw, Jaw, Pin, XAdapter, XAdapterBF, XNutBracket, XPlate,
                              YAdapter, YAdapterBF, YCarriagePlate, YNutBracket, ZPlate)

HEAD = dataclasses.replace(tool_data.MAKITA_RT0701C, collet="ROUTER_6MM")   # ASSUMPTIONS §1: the 6mm collet
NOSE = 40 * mm              # ASSUMPTIONS §5: the band's lower edge to the collet nut's face
B28 = frame_data.BRACKET_2028
Y_BK, Y_BF = 255 * mm, -207.5 * mm      # the Y supports' centres (correction 2: the BF12 where the 500 screw's journal is)
X_BK, X_BF = 297 * mm, -265.5 * mm      # the X supports' (the 600 screw's)
Z_BK = 372.5 * mm                       # the Z BK12's housing's centre (z 360 to 385)
PARK_Z = Z_BOTTOM                       # Z's slide scale: the Z plate's bottom edge


def _holes(length):
    return list(HGR15.holes(length))


class HTMCNC(Assembly):
    """The machine in its parked pose (the module's docstring). Its parameters are ASSUMPTIONS' values, there to be
    varied for the sensitivity reads (tests/examples/test_htmcnc.py): `nose` (§5), `x_pitch` and `z_pitch` (the X and Z
    blocks' spacing along their rails, §3, §4)."""

    nose: Length = NOSE
    x_pitch: Length = 65 * mm
    z_pitch: Length = 145 * mm - 61.4 * mm

    def build(self):
        self.bench = Bench()
        self.base()
        self.y_axis()
        self.gantry()
        self.x_axis()
        self.z_axis()
        self.router()
        self.slides()
        self.allowances()

    def allowances(self):
        thin = ("the supports' M6x40 engage 9mm (1.5·d) in the 10mm sheet's adapter blocks (ASSUMPTIONS §2, §3: the "
                "BOM's 250 x 250 x 10 sheet); a longer screw comes out into the extrusion's face")
        for name in ("ybk_block_r", "ybf_block_r", "ybk_block_l", "ybf_block_l", "xbk_block", "xbf_block"):
            self.allow("short-engagement", on=getattr(self, name), reason=thin)
        self.allow("short-engagement", on=self.xplate,
                   reason="the Z supports' M6x40 engage 9mm in the 10.5mm left under their 4.5mm pockets (correction "
                          "2), the 15mm stock's whole")
        self.allow("short-engagement", on=self.zplate,
                   reason="the back jaws' M6x30 engage 11.2mm in the 12mm plate; an M6x35 would come 4.2mm out of its "
                          "back, under the Z blocks")

    # --- base ---------------------------------------------------------------------------------------------------
    def base(self):
        self.ybeam_r = Extrusion("HFS5-2080", length=600 * mm)
        joint(self.bench.seat_r, self.ybeam_r.slot_ny0)
        self.ybeam_l = Extrusion("HFS5-2080", length=600 * mm)
        joint(self.bench.seat_l, self.ybeam_l.slot_ny0)
        for tag in ("r", "l"):  # the bench's screws along each beam's bottom slot (Bench; review fix)
            setattr(self, f"hold_nuts_{tag}", TNut("HNTT5-5").on(getattr(self, f"ybeam_{tag}").slot_ny0).at_each(
                [Pose(0 * mm, y, 0 * mm) for y in HOLD_YS]))
        for i, y in enumerate((-290 * mm, 0 * mm, 290 * mm)):
            setattr(self, f"cross{i}", Extrusion("HFS5-2040", length=600 * mm).at(-300 * mm, y, 20 * mm, axis="+x"))

    # --- Y ------------------------------------------------------------------------------------------------------
    def y_axis(self):
        for s, tag in ((1, "r"), (-1, "l")):
            beam = getattr(self, f"ybeam_{tag}")
            rail = Rail("HGR15", 600 * mm).at(s * 310 * mm, -300 * mm, 80 * mm, turn=90 * deg)
            setattr(self, f"yrail_{tag}", rail)
            setattr(self, f"yrail_nuts_{tag}", TNut("HNTT5-4").on(beam.slot_y0).at_each(
                [Pose(0 * mm, -300 * mm + h, 0 * mm) for h in _holes(600 * mm)]))
            setattr(self, f"ycar_{tag}", Carriage("HGH15CA").at_each(
                [Pose(s * 310 * mm, y, 80 * mm, 90 * deg) for y in (-40 * mm, 40 * mm)]))
            setattr(self, f"yplate_{tag}", YCarriagePlate(cx=s * 320 * mm))
            # the screw: BK12 at the back, BF12 at the front, each on an adapter on the beam's outer face
            outer = ("slot_nx1", "slot_nx3") if s > 0 else ("slot_x1", "slot_x3")
            for end, yc, kind in (("bk", Y_BK, YAdapter), ("bf", Y_BF, YAdapterBF)):
                setattr(self, f"y{end}_block_{tag}", kind(cx=s * 325 * mm, yc=yc))
                for k, slot in enumerate(outer):
                    setattr(self, f"y{end}_nuts{k}_{tag}", TNut("HNTT5-5").on(getattr(beam, slot)).at_each(
                        [Pose(0 * mm, yc + d, 0 * mm) for d in (-19 * mm, 19 * mm)]))
            bk = EndSupport("BK12").at(s * 330 * mm, Y_BK, 50 * mm, axis="+x" if s > 0 else "-x", turn=270 * deg)
            setattr(self, f"ybk_{tag}", bk)
            screw = BallScrew("SFU1605", 500 * mm)
            setattr(self, f"yscrew_{tag}", screw)
            joint(bk.shoulder, screw.shoulder)
            bf = EndSupport("BF12")
            setattr(self, f"ybf_{tag}", bf)
            joint(screw.float_shoulder, bf.shoulder)
            bracket = YNutBracket(cx=s * 355 * mm)
            setattr(self, f"ynut_bracket_{tag}", bracket)
            nut = BallNut("SFU1605")
            setattr(self, f"ynut_{tag}", nut)
            joint(bracket.seat, nut.flange)

    # --- the gantry ---------------------------------------------------------------------------------------------
    def gantry(self):
        for s, tag in ((1, "r"), (-1, "l")):
            foot = Extrusion("HFS5-2040", length=100 * mm).at(s * 350 * mm, -50 * mm, 130 * mm, axis="+y",
                                                               turn=90 * deg)
            setattr(self, f"foot_{tag}", foot)
            bottom = (foot.slot_x0, foot.slot_x1)      # x = centre + 10, centre - 10
            for k, slot in enumerate(bottom):
                setattr(self, f"foot_nuts{k}_{tag}", TNut("HNTT5-5").on(slot).at_each(
                    [Pose(0 * mm, y, 0 * mm) for y in (-35 * mm, 35 * mm)]))
            up = Extrusion("HFS5-2040", length=200 * mm).at(s * 360 * mm, 0 * mm, 140 * mm)
            setattr(self, f"up_{tag}", up)
            top = foot.slot_nx0 if s > 0 else foot.slot_nx1   # the foot's top slot under the upright, x ±360
            for k, (dy, turn, face) in enumerate(((-30 * mm, 270 * deg, up.slot_ny0), (30 * mm, 90 * deg, up.slot_y0))):
                br = Bracket(spec=B28)
                setattr(self, f"foot_br{k}_{tag}", br)
                joint(top, br.face_a, offset=(0 * mm, dy, 0 * mm), turn=turn)
                setattr(self, f"foot_br{k}_na_{tag}", TNut("HNTT5-5").on(top, offset=(0 * mm, dy)))
                setattr(self, f"foot_br{k}_nb_{tag}", TNut("HNTT5-5").on(face, offset=(0 * mm, -90 * mm)))
        self.beam_top = Extrusion("HFS5-2040", length=700 * mm).at(-350 * mm, 0 * mm, 330 * mm, axis="+x",
                                                                    turn=90 * deg)
        self.beam_lo = Extrusion("HFS5-2040", length=700 * mm).at(-350 * mm, 0 * mm, 160 * mm, axis="+x",
                                                                   turn=90 * deg)
        # each end's two brackets: the lower beam's on its top face (slot_x0 y 10, slot_x1 y -10), the top beam's on
        # its bottom face (slot_nx0 y 10, slot_nx1 y -10); leg b on the upright's inner face, its slot at the same y
        for s, tag in ((1, "r"), (-1, "l")):
            up = getattr(self, f"up_{tag}")
            inner = {10: up.slot_nx1, -10: up.slot_nx0} if s > 0 else {10: up.slot_x1, -10: up.slot_x0}
            for beam, name, slots, zb, turns in (
                    (self.beam_lo, "lo", {10: self.beam_lo.slot_x0, -10: self.beam_lo.slot_x1}, 180 * mm,
                     (270 * deg, 90 * deg)),
                    (self.beam_top, "top", {10: self.beam_top.slot_nx0, -10: self.beam_top.slot_nx1}, 310 * mm,
                     (BOTTOM_TURN_R, BOTTOM_TURN_L))):
                for y in (10, -10):
                    br = Bracket(spec=B28)
                    setattr(self, f"br_{name}{'p' if y > 0 else 'm'}_{tag}", br)
                    joint(slots[y], br.face_a, offset=(0 * mm, s * 340 * mm, 0 * mm),
                          turn=turns[0] if s > 0 else turns[1])
                    setattr(self, f"br_{name}{'p' if y > 0 else 'm'}_na_{tag}",
                            TNut("HNTT5-5").on(slots[y], offset=(0 * mm, s * 340 * mm)))
                    setattr(self, f"br_{name}{'p' if y > 0 else 'm'}_nb_{tag}",
                            TNut("HNTT5-5").on(inner[y], offset=(0 * mm, zb - 240 * mm)))

    # --- X ------------------------------------------------------------------------------------------------------
    def x_axis(self):
        for beam, tag, z in ((self.beam_top, "top", 330 * mm), (self.beam_lo, "lo", 160 * mm)):
            setattr(self, f"xrail_{tag}", Rail("HGR15", 600 * mm).at(-300 * mm, -20 * mm, z, axis="-y"))
            setattr(self, f"xrail_nuts_{tag}", TNut("HNTT5-4").on(beam.slot_y0).at_each(
                [Pose(0 * mm, -300 * mm + h, 0 * mm) for h in _holes(600 * mm)]))
            for k, x in enumerate((-self.x_pitch / 2, self.x_pitch / 2)):
                setattr(self, f"xcar{k}_{tag}", Carriage("HGH15CA").at(x, -20 * mm, z, axis="-y"))
        self.xplate = XPlate(pitch=self.x_pitch)
        for end, xc, kind in (("bk", X_BK, XAdapter), ("bf", X_BF, XAdapterBF)):
            setattr(self, f"x{end}_block", kind(xc=xc))
            for k, slot in enumerate((self.beam_lo.slot_x0, self.beam_lo.slot_x1)):
                setattr(self, f"x{end}_nuts{k}", TNut("HNTT5-5").on(slot).at_each(
                    [Pose(0 * mm, xc + d, 0 * mm) for d in (-19 * mm, 19 * mm)]))
        self.xbk = EndSupport("BK12").at(X_BK, 0 * mm, 180 * mm, turn=-90 * deg)
        self.xscrew = BallScrew("SFU1605", 600 * mm)
        joint(self.xbk.shoulder, self.xscrew.shoulder)
        self.xbf = EndSupport("BF12")
        joint(self.xscrew.float_shoulder, self.xbf.shoulder)
        self.xnut_bracket = XNutBracket()
        self.xnut = BallNut("SFU1605")
        joint(self.xnut_bracket.seat, self.xnut.flange)

    # --- Z ------------------------------------------------------------------------------------------------------
    def z_axis(self):
        self.zrail_l = Rail("HGR15", 300 * mm).at(-45 * mm, -63 * mm, 85 * mm, axis="-y", turn=90 * deg)
        self.zrail_r = Rail("HGR15", 300 * mm).at(45 * mm, -63 * mm, 85 * mm, axis="-y", turn=90 * deg)
        lo, hi = Z_BOTTOM + 72.5 * mm - self.z_pitch / 2, Z_BOTTOM + 72.5 * mm + self.z_pitch / 2
        for k, (x, z) in enumerate([(x, z) for z in (lo, hi) for x in (-45 * mm, 45 * mm)]):
            setattr(self, f"zcar{k}", Carriage("HGH15CA").at(x, -63 * mm, z, axis="-y", turn=90 * deg))
        self.zplate = ZPlate(pitch=self.z_pitch)
        self.zbk = EndSupport("BK12").at(0 * mm, -58.5 * mm, Z_BK, axis="-y")
        self.zscrew = BallScrew("SFU1605", 300 * mm)
        joint(self.zbk.shoulder, self.zscrew.shoulder)
        self.zbf = EndSupport("BF12")
        joint(self.zscrew.float_shoulder, self.zbf.shoulder)
        self.znut = BallNut("SFU1605")
        joint(self.zplate.seat, self.znut.flange)

    # --- the router ---------------------------------------------------------------------------------------------
    def router(self):
        self.jaw_lo = Jaw(z0=Z_BOTTOM)
        self.jaw_lo_f = FrontJaw(z0=Z_BOTTOM)
        self.jaw_hi = Jaw(z0=Z_BOTTOM + 80 * mm)
        self.jaw_hi_f = FrontJaw(z0=Z_BOTTOM + 80 * mm)
        self.spindle = Spindle(spec=HEAD, nose=self.nose)
        joint(self.jaw_lo.saddle, self.spindle.clamp)
        self.pin = Pin()
        joint(self.spindle.nut, self.pin.seat)

    # --- the slides ---------------------------------------------------------------------------------------------
    def slides(self):
        kids = {n: v for n, v in vars(self).items() if not n.startswith("_") and isinstance(v, (Part, PartPattern))}

        def named(*prefixes):
            return [p for n, p in sorted(kids.items()) if n.startswith(prefixes)]

        on_z = named("zcar", "znut", "jaw_", "spindle", "pin")
        self.z = mech.Slide(self.zplate, along="+z", range=(130 * mm, 210 * mm), at=PARK_Z, carried=on_z,
                            rides=[self.zrail_l, self.zrail_r, self.zscrew])
        on_x = named("xcar", "xnut", "zrail", "zbk", "zbf", "zscrew", "zplate") + on_z
        self.x = mech.Slide(self.xplate, along="+x", range=(-225 * mm, 225 * mm), at=0 * mm, carried=on_x,
                            rides=[self.xrail_top, self.xrail_lo, self.xscrew])
        on_y = named("yplate_l", "ycar", "ynut", "foot", "up_", "br_", "beam_", "xrail", "xbk", "xbf", "xscrew",
                     "xplate") + on_x
        self.y = mech.Slide(self.yplate_r, along="+y", range=(-175 * mm, 175 * mm), at=0 * mm, carried=on_y,
                            rides=[self.yrail_r, self.yrail_l, self.yscrew_r, self.yscrew_l])
        self.ypair_r = mech.BallScrewPair(self.yscrew_r, self.ynut_r, supports=(self.ybk_r, self.ybf_r))
        self.ypair_l = mech.BallScrewPair(self.yscrew_l, self.ynut_l, supports=(self.ybk_l, self.ybf_l))
        self.xpair = mech.BallScrewPair(self.xscrew, self.xnut, supports=(self.xbk, self.xbf))
        self.zpair = mech.BallScrewPair(self.zscrew, self.znut, supports=(self.zbk, self.zbf))

    def checks(self):
        yield from self.screws()
        park = (self.y.to(0 * mm), self.x.to(0 * mm), self.z.to(PARK_Z))
        # ASSUMPTIONS §8: each tip case at the pin's end, within the author's own reading
        yield cnc.tip_ok(self.pin.tip, self.bench, load=(50 * N, 0 * N, 0 * N), within=0.10 * mm, at=[park],
                          name="tip_ok x")
        yield cnc.tip_ok(self.pin.tip, self.bench, load=(0 * N, 50 * N, 0 * N), within=0.10 * mm, at=[park],
                          name="tip_ok y")
        yield cnc.tip_ok(self.pin.tip, self.bench, load=(0 * N, 0 * N, 70 * N), within=0.17 * mm, at=[park],
                          name="tip_ok z")

    def screws(self):
        """Every screw on the tip's loop, each a length a stock screw comes in."""
        for tag in ("r", "l"):
            def g(n, tag=tag):
                return getattr(self, f"{n}_{tag}")

            yield screw_fits(M5, 20 * mm, through=getattr(self.bench, f"hold_screws_{tag}"),
                             into=[n.thread for n in g("hold_nuts")])
            for i in range(2):
                yield screw_fits(M4, 12 * mm, through=getattr(g("yplate"), f"cscrews{i}"), into=g("ycar")[i].taps)
            yield screw_fits(M5, 20 * mm, through=g("ynut_bracket").screws, into=g("yplate").bracket_taps)
            yield screw_fits(M5, 20 * mm, through=g("ynut").holes, into=g("ynut_bracket").flange_taps)
            yield screw_fits(M6, 40 * mm, through=g("ybk").holes, into=g("ybk_block").taps)
            yield screw_fits(M6, 40 * mm, through=g("ybf").holes, into=g("ybf_block").taps)
            for end in ("bk", "bf"):
                nuts = list(g(f"y{end}_nuts0")) + list(g(f"y{end}_nuts1"))
                yield screw_fits(M5, 16 * mm, through=g(f"y{end}_block").screws, into=[n.thread for n in nuts])
            nuts = list(g("foot_nuts0")) + list(g("foot_nuts1"))
            yield screw_fits(M5, 12 * mm, through=g("yplate").foot_screws, into=[n.thread for n in nuts])
            for k in range(2):
                br = g(f"foot_br{k}")
                yield screw_fits(M5, 10 * mm, through=br.holes_a, into=g(f"foot_br{k}_na").thread)
                yield screw_fits(M5, 10 * mm, through=br.holes_b, into=g(f"foot_br{k}_nb").thread)
            for name in ("lop", "lom", "topp", "topm"):
                br = g(f"br_{name}")
                yield screw_fits(M5, 10 * mm, through=br.holes_a, into=g(f"br_{name}_na").thread)
                yield screw_fits(M5, 10 * mm, through=br.holes_b, into=g(f"br_{name}_nb").thread)
        for i, car in enumerate((self.xcar0_lo, self.xcar1_lo, self.xcar0_top, self.xcar1_top)):
            yield screw_fits(M4, 12 * mm, through=getattr(self.xplate, f"cscrews{i}"), into=car.taps)
        for end in ("bk", "bf"):
            nuts = list(getattr(self, f"x{end}_nuts0")) + list(getattr(self, f"x{end}_nuts1"))
            yield screw_fits(M5, 16 * mm, through=getattr(self, f"x{end}_block").screws, into=[n.thread for n in nuts])
        yield screw_fits(M6, 40 * mm, through=self.xbk.holes, into=self.xbk_block.taps)
        yield screw_fits(M6, 40 * mm, through=self.xbf.holes, into=self.xbf_block.taps)
        yield screw_fits(M5, 16 * mm, through=self.xnut_bracket.screws, into=self.xplate.bracket_taps)
        yield screw_fits(M5, 20 * mm, through=self.xnut.holes, into=self.xnut_bracket.flange_taps)
        for i in range(4):
            yield screw_fits(M4, 12 * mm, through=getattr(self.zplate, f"cscrews{i}"),
                             into=getattr(self, f"zcar{i}").taps)
        yield screw_fits(M6, 40 * mm, through=self.zbk.holes, into=self.xplate.bk_taps)
        yield screw_fits(M6, 40 * mm, through=self.zbf.holes, into=self.xplate.bf_taps)
        yield screw_fits(M5, 20 * mm, through=self.znut.holes, into=self.zplate.flange_taps)
        yield screw_fits(M6, 30 * mm, through=self.jaw_lo.screws, into=self.zplate.jaw_taps_lo)
        yield screw_fits(M6, 30 * mm, through=self.jaw_hi.screws, into=self.zplate.jaw_taps_hi)
        yield screw_fits(M6, 65 * mm, through=self.jaw_lo_f.screws, into=self.jaw_lo.front_taps)
        yield screw_fits(M6, 65 * mm, through=self.jaw_hi_f.screws, into=self.jaw_hi.front_taps)



BOTTOM_TURN_R = 270 * deg
BOTTOM_TURN_L = 90 * deg

__main_part__ = HTMCNC
