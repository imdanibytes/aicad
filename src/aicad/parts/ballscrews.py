"""Ball screws, their nuts and their support units as parts (R1 spec §2): `BallScrew` (its thread a plain cylinder of
its outside, its machined journal ends THK's shapes), `BallNut` (the DIN 69051 form-B flange), `EndSupport` (THK's
BK, BF, FK and FF envelopes, their counterbored holes for their screw). Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, Quantity, mm, value_text
from aicad.core.xyz import xyz
from aicad.parts.data import PartError, _bare_cbore, _maker_holes, _plain, _screw_hardware, check_size
from aicad.parts.screw_data import (NUT_1204, SFU1204, BK10, BallNutSpec, BallScrewSpec, EndSupportSpec, FixedEnd,
                                    ball_nut, ball_screw, end_support)
from aicad.errors import caller_source


class BallScrew(Part):
    """A rolled ball screw (`BallScrew("SFU1204", length=400*mm)`), along +z from its floating end's tip at z = 0 to
    its motor journal's tip at `length`: the floating journal (THK shape K: `floating`'s Ø and its snap ring's
    groove), the thread (its outside, a plain cylinder), the fixed end's bearing journal (`journal` long, default
    THK's 39 for a BK10; 36 for a TBI or Hiwin clone), its M10x1 lock-nut thread drawn plain, the motor journal.
    `fixed` and `floating` name the support units the ends are machined for (default the spec's, BK10/BF10 on a
    1204); `floating=None` leaves the far end a plain thread (fixed-free). A `BallScrewSpec` of your own names units
    aicad lists, or carries its own journals (`fixed_end=FixedEnd(...)`, `floating_end=FloatingEnd(...)`; a FixedEnd
    there machines both ends for fixed units, fixed-fixed); `fixed=None` is a plain thread to the motor's tip. An end
    aicad does not know is refused, naming the ones it does. Ports `bottom` (n −z), `float_shoulder`
    (the floating journal's shoulder, n −z: `joint(self.screw.float_shoulder, self.bf.shoulder)`), `shoulder` (the
    fixed end's, n +z: `joint(self.screw.shoulder, self.bk.shoulder)`), `motor_tip` (n +z: the coupler's seat),
    `centre`; `.thread_start`, `.thread_end` (z of the thread, mm) and `.lead`."""

    traits = frozenset({"ball-screw", "drive"})  # `aicad.traits`

    process = "none"
    material = "steel"
    spec: BallScrewSpec = SFU1204
    length: Length = 400 * mm

    def __init__(self, name=None, length=None, *, fixed=None, floating="", journal=None, **params):
        if name is not None or fixed is not None or floating != "" or journal is not None:
            params["spec"] = ball_screw("SFU1204" if name is None else name, fixed=fixed, floating=floating,
                                        journal=journal)
        if length is not None:
            params["length"] = length
        super().__init__(**params)

    @property
    def lead(self) -> Quantity:
        return self.spec.lead

    def build(self):
        s = self.spec
        check_size(self.length, f"BallScrew(\"{s.name}\") length", caller_source())  # batch 10 (fuzz B21)
        fixed, floating = s.ends()
        if fixed is not None:
            e = _plain(s.journal) if s.journal is not None else _plain(fixed.e)
            f = _plain(fixed.f)
        else:  # a plain thread to that tip
            e = f = 0 * mm
        start = _plain(floating.e) if floating is not None else 0 * mm
        shoulder = self.length - e - f
        if not (shoulder - start).value > 0:
            raise PartError(f"BallScrew length {self.length} leaves no thread between its ends ({start} and "
                            f"{e + f}): a longer screw", source=caller_source())
        self.thread_start, self.thread_end = start.value, shoulder.value
        if isinstance(floating, FixedEnd):  # batch 8 (M3): fixed-fixed, a bearing journal at the far end too
            self.float_journal = Cylinder(_plain(floating.bearing) / 2, start)
        elif floating is not None:
            at, w = _plain(floating.groove_at), _plain(floating.groove_w)
            self.float_tip = Cylinder(_plain(floating.d) / 2, start - at - w)
            self.groove = Cylinder(_plain(floating.groove_d) / 2, w).at(0 * mm, 0 * mm, start - at - w)
            self.float_journal = Cylinder(_plain(floating.d) / 2, at).at(0 * mm, 0 * mm, start - at)
        self.thread = Cylinder(_plain(s.d) / 2, shoulder - start).at(0 * mm, 0 * mm, start)
        if fixed is not None:
            self.bearing_journal = Cylinder(_plain(fixed.bearing) / 2, e).at(0 * mm, 0 * mm, shoulder)
            self.motor_journal = Cylinder(_plain(fixed.motor) / 2, f).at(0 * mm, 0 * mm, shoulder + e)
        self.bottom_frame = Datum.frame(normal="-z")
        self.float_frame = Datum.frame(at=(0 * mm, 0 * mm, start), normal="-z")
        self.shoulder_frame = Datum.frame(at=(0 * mm, 0 * mm, shoulder), normal="+z")
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, self.length), normal="+z")
        self.centre_frame = Datum.frame(at=(0 * mm, 0 * mm, (start + shoulder) / 2), normal="+z")
        self.port("bottom", self.bottom_frame, hardware=s)
        self.port("float_shoulder", self.float_frame)
        self.port("shoulder", self.shoulder_frame)
        self.port("motor_tip", self.tip_frame)
        self.port("centre", self.centre_frame)


class BallNut(Part):
    """A ball screw's DIN 69051 form-B nut (`BallNut("SFU1204")`, TBI's table): the flange's body-side face at z = 0,
    the flange below it (round, two flats across y), the body rising from it, its bore the screw's outside (the screw
    touches it). Ports `flange` (that face, n +z: `joint(self.table.nut_seat, self.nut.flange)`), `screws` (its six
    holes for its `screw`, `hole.clearance(M4, d=4.5*mm)` on a 1204, from the flange's far side so the heads bear
    on it: `screw_fits(M4, 16*mm, through=self.nut.holes, into=self.table.nut_taps)`)."""

    traits = frozenset({"ball-nut", "drive"})

    process = "none"
    material = "steel"
    supplied_with = "BallScrew"  # F1: the nut comes on its screw (the BOM's "comes with" row)
    spec: BallNutSpec = NUT_1204

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = ball_nut(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        t, r, half = _plain(s.flange_t), _plain(s.flange_d) / 2, _plain(s.flats) / 2
        self.flange_disc = Cylinder(r, t).at(0 * mm, 0 * mm, -t)
        # each flat a cut down from the flange's body-side face (a cut runs against its plane's n)
        self.flat_a_frame = Datum.frame(at=(0 * mm, half + r / 2, 0 * mm), normal="+z")
        self.flat_b_frame = Datum.frame(at=(0 * mm, -half - r / 2, 0 * mm), normal="+z")
        self.flat_a = Extrude(Sketch.rect(2 * r, r).on(self.flat_a_frame), t, cut=True)
        self.flat_b = Extrude(Sketch.rect(2 * r, r).on(self.flat_b_frame), t, cut=True)
        self.body = Cylinder(_plain(s.body_d) / 2, _plain(s.length) - t)
        self.bore = Holes(_plain(s.screw_d)).through(self.body.top)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -t), normal="-z")
        self.holes = Holes(_maker_holes(s.screw, s.hole_d), at=s.pattern()).through(self.under)
        self.flange_frame = Datum.frame(normal="+z")
        self.port("flange", self.flange_frame, hardware=s)
        self.port("screws", self.holes, **_screw_hardware(s.screw))


# batch 8 (M3): the fields each shape of support unit draws beyond EndSupportSpec's required ones
_DRAWS = {"block": ("centre_h", "body_w", "ear_h"), "flange": ("flange_d", "flange_t", "pilot")}


class EndSupport(Part):
    """A ball screw's support unit (`EndSupport("BK10")`, THK): a block unit (BK, BF) stands on its base at z = 0,
    its bore along +y at `centre_h` (22mm on a BK10/BF10), its housing `length` along y and `width` across x (ears
    `ear_h` tall, the raised middle `body_w` wide to `height`), its counterbored holes from the ears' top for its
    `screw` (M6 under Ø10.8 x 5 on a BK10: `hole.clearance(M6, d=6.6*mm, cbore=(10.8*mm, 5*mm))`; a BF's two
    holes are assumed: centred along its length, as THK does not dimension them); a fixed unit's lid (lock nut) on +y and
    collar on −y. A flange unit (FK, FF) has its flange's mounting face at z = 0, its spigot
    below, the bore along +z. Ports `base` (n −z; a flange unit's flange face), `axis` (a frame on the bore's axis
    at the housing's middle, n along it), `shoulder` (the screw-side face, where a fixed unit's collar meets the
    screw's shoulder, n toward the screw: `joint(self.screw.shoulder, self.bk.shoulder)`), `screws` (its holes)."""

    traits = frozenset({"screw-support", "drive"})

    process = "none"
    material = "steel"
    spec: EndSupportSpec = BK10

    def __init__(self, name=None, **params):
        if name is not None:
            params["spec"] = end_support(name)
        super().__init__(**params)

    def build(self):
        s = self.spec
        if s.shape not in _DRAWS:
            raise PartError(f"EndSupportSpec {s.name}: shape={value_text(s.shape)}: give shape=\"block\" (a BK or BF "
                            f"housing) or \"flange\" (an FK or FF)", source=caller_source())
        need = list(_DRAWS[s.shape])
        if s.shape == "block" and s.holes == 4:
            need.append("pitch_along")
        if s.shape == "block" and s.lid_l is not None:  # a fixed block unit's lid and collar
            need += ["lid_d", "collar_l", "collar_d"]
        missing = [n for n in need if getattr(s, n) is None]
        if missing:
            raise PartError(f"EndSupportSpec {s.name}: a {s.shape} unit draws {', '.join(need)}, and it has no "
                            f"{', '.join(missing)}: give EndSupportSpec(..., "
                            f"{', '.join(n + '=...' for n in missing)}) from your unit's drawing"
                            + (" (or lid_l=None for no lid)" if any(n in missing for n in ("lid_d", "collar_l",
                                                                                         "collar_d")) else ""),
                            source=caller_source())
        made = _maker_holes(s.screw, s.hole_d, (s.cbore_d, s.cbore_h))
        if s.shape == "block":
            self._block(s, made)
        else:
            self._flange(s, made)

    def _block(self, s, made):
        L, W, h = _plain(s.length), _plain(s.width), _plain(s.centre_h)
        self.ears = Box(W, L, _plain(s.ear_h))
        self.middle = Box(_plain(s.body_w), L, _plain(s.height))
        y0 = -L / 2
        if s.lid_l is not None:  # a fixed unit: its lid and lock nut on +y, its collar on -y (the screw's side)
            self.lid = Cylinder(_plain(s.lid_d) / 2, _plain(s.lid_l)).at(0 * mm, L / 2, h, axis="+y")
            self.collar = Cylinder(_plain(s.collar_d) / 2, _plain(s.collar_l)).at(0 * mm, -L / 2, h, axis="-y")
            y0 = -L / 2 - _plain(s.collar_l)
        self.shoulder_frame = Datum.frame(at=(0 * mm, y0, h), normal="-y")
        self.bore = Holes(_plain(s.bore)).through(self.shoulder_frame)  # through the collar, housing and lid
        u = _plain(s.pitch) / 2
        along = [-_plain(s.pitch_along) / 2, _plain(s.pitch_along) / 2] if s.holes == 4 else [0 * mm]
        self.ear_top = Datum.frame(at=(0 * mm, 0 * mm, _plain(s.ear_h)), normal="+z")
        at = [xyz(x=x, y=y) for x in (-u, u) for y in along]
        self.holes = Holes(made, at=at).through(self.ear_top)
        bare = _bare_cbore(s.screw, s.cbore_d, s.cbore_h)
        if bare is not None:  # a spec of your own naming no screw: the counterbore is its own blind hole
            self.counterbores = Holes(*bare, at=at).through(self.ear_top)
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, h), normal="+y")
        self.port("base", self.ears.bottom, hardware=s)
        self.port("axis", self.axis_frame)
        self.port("shoulder", self.shoulder_frame)
        self.port("screws", self.holes, **_screw_hardware(s.screw))

    def _flange(self, s, made):
        t, A, B = _plain(s.flange_t), _plain(s.flange_d), _plain(s.width)
        L = _plain(s.length)
        self.flange = Cylinder(A / 2, t)  # a B square with its corners turned to A: the disc less what is past B
        for i, (x, y) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
            setattr(self, f"side_frame_{i}", Datum.frame(at=(x * (B + A) / 2, y * (B + A) / 2, t), normal="+z"))
            setattr(self, f"side_{i}", Extrude(Sketch.rect(A, A).on(getattr(self, f"side_frame_{i}")), t, cut=True))
        self.spigot = Cylinder(_plain(s.pilot) / 2, L - t).at(0 * mm, 0 * mm, -(L - t))
        self.bore = Holes(_plain(s.bore)).through(self.flange.top)
        r = _plain(s.pitch) / 2 * 0.5 ** 0.5  # on the diagonals: a PCD as wide as the square
        at = [xyz(x=x, y=y) for x in (-r, r) for y in (-r, r)]
        self.holes = Holes(made, at=at).through(self.flange.top)
        bare = _bare_cbore(s.screw, s.cbore_d, s.cbore_h)
        if bare is not None:  # a spec of your own naming no screw: the counterbore is its own blind hole
            self.counterbores = Holes(*bare, at=at).through(self.flange.top)
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, -(L - t) / 2), normal="+z")
        self.shoulder_frame = Datum.frame(at=(0 * mm, 0 * mm, -(L - t)), normal="-z")
        self.port("base", self.flange.bottom, hardware=s)
        # the spigot stands on the flange face by design: it pilots into the mounting plate's bore
        self.allow("port-obstructed", on=self.flange.bottom, reason="the spigot pilots into the mounting plate's bore, "
                   "which the plate is bored for")
        self.port("axis", self.axis_frame)
        self.port("shoulder", self.shoulder_frame)
        self.port("screws", self.holes, **_screw_hardware(s.screw))
