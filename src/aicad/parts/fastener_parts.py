"""The standard fasteners as parts (fasteners spec §2.3): `Screw`, `Nut` and `Washer`, built from any spec
`aicad.fastener` makes (or a designation it reads). Each part's axis is its own z; a screw's head bears at z = 0 (a
set screw's top face is there), its shank along +z; a nut's and a washer's bearing face is z = 0, its body along +z.
Every part is bought (`process = "none"`), one BOM row by its designation. Pure Python."""
import math

from aicad.catalog import Bolt
from aicad.core.datums import Datum
from aicad.core.features import Box, Cylinder, Extrude, Holes, Revolve
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, mm, value_text
from aicad.errors import caller_source
from aicad import hole, thread
from aicad.fastener import FastenerError, check_length, designation as screw_designation, nut as nut_spec
from aicad.fastener import parse as parse_designation
from aicad.fastener import washer as washer_spec
from aicad.fastener.stud import parse_stud
from aicad.parts.nut_data import NutSpec, StudSpec, WasherSpec
from aicad.parts import grip_rules as gr
from aicad.parts.bought import PartError, check_size

# a cross recess's diameter m by its size (ISO 4757 type H), mm: typical, the recess gauges' (no table read)
CROSS_M = {0: 1.9, 1: 3.1, 2: 4.9, 3: 6.9, 4: 9.4}
# a hexalobular socket's A (points) and B (lobes) by its size (ISO 10664), mm: typical, the drivers' (no table read)
LOBES = {6: (1.75, 1.27), 8: (2.40, 1.75), 10: (2.80, 2.05), 15: (3.35, 2.40), 20: (3.95, 2.85), 25: (4.50, 3.25),
         27: (5.07, 3.65), 30: (5.60, 4.05), 40: (6.75, 4.85), 45: (7.93, 5.64), 50: (8.95, 6.45), 55: (11.35, 8.05)}
CHAMFER = math.tan(math.radians(30))  # a hex head's or nut's 30deg chamfer at its bearing circle


def _frame(part: Part, name: str, z: float, normal: str) -> Datum:
    """A frame on the part's axis at z (mm), assigned to the part as `name` (a datum is named before it is used)."""
    frame = Datum.frame(at=(0 * mm, 0 * mm, z * mm), normal=normal)
    setattr(part, name, frame)
    return frame


def _axis(part: Part) -> Datum:
    """The part's own z axis, the datum its turned bodies revolve on (`part.shank_axis`)."""
    if part.shank_axis is None:
        part.shank_axis = Datum.axial("+z")
    return part.shank_axis


def _hex_prism(part: Part, name: str, s: float, z0: float, h: float) -> Extrude:
    frame = _frame(part, f"{name}_frame", z0, "+z")
    return Extrude(Sketch.polygon(6, across_flats=s * mm).on(frame), h * mm)


def _profile(points) -> Sketch:
    """A half-section (r, z) as a revolve's sketch, counterclockwise."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))
    pts = points if area > 0 else points[::-1]
    return Sketch.polygon(points=[(r * mm, z * mm) for r, z in pts])


def _turned(part: Part, points) -> Revolve:
    return Revolve(_profile(points).on(_axis(part)))


def _turned_cut(part: Part, points) -> Revolve:
    return Revolve(_profile(points).on(_axis(part)), cut=True)


def _drive_cut(part: Part, spec: Bolt, top: float) -> list:
    """The drive's cut into a head whose top face is at z = `top` (cut along +z): a hex socket, a hexalobular socket,
    a cross recess or a slot. Empty when it has none."""
    form = spec.form
    if form is None or spec.drive is None:
        return []
    frame = _frame(part, "drive_frame", top, "-z")
    head_h = spec.head_h.value
    if spec.drive == "hex" and form.key:
        depth = form.depth or 0.6 * form.key
        if spec.head != "none":
            depth = min(depth, 0.8 * head_h) if spec.head not in ("flat", "oval") else min(depth, 0.9 * head_h + 0.6)
        return [Extrude(Sketch.polygon(6, across_flats=form.key * mm).on(frame), depth * mm, cut=True)]
    if spec.drive == "hexalobular" and form.recess:
        size = int(form.recess.lstrip("T"))
        a, b = LOBES.get(size, (0.35 * spec.d.value * 1.0, 0.25 * spec.d.value))
        pts = []
        for i in range(48):
            t = 2 * math.pi * i / 48
            r = (a + b) / 4 + (a - b) / 4 * math.cos(6 * t)
            pts.append((r * math.cos(t) * mm, r * math.sin(t) * mm))
        depth = min(form.depth or 0.5 * head_h, 0.7 * head_h)
        return [Extrude(Sketch.polygon(points=pts).on(frame), depth * mm, cut=True)]
    if spec.drive == "cross" and form.recess:
        m = CROSS_M.get(int(form.recess.lstrip("PH")), 0.55 * spec.head_d.value)
        m = min(m, 0.8 * spec.head_d.value)
        w = 0.2 * m
        depth = min(0.45 * m, (0.9 if spec.head in ("flat", "oval") else 0.7) * head_h +
                    (0.4 if spec.head in ("flat", "oval") else 0))
        return [Extrude(Sketch.rect(m * mm, w * mm).on(frame), depth * mm, cut=True),
                Extrude(Sketch.rect(w * mm, m * mm).on(frame), depth * mm, cut=True)]
    if spec.drive == "slot" and form.slot:
        depth = min(form.depth or 0.5 * head_h, 0.8 * head_h)
        return [Extrude(Sketch.rect((spec.head_d.value + 1) * mm, form.slot * mm).on(frame), depth * mm, cut=True)]
    return []


class _Hardware(Part):
    """What every piece of standard hardware shares: bought (`process = "none"`), steel, one BOM row by its
    designation and size (`sold_by_size`: a screw's `length` is part of its designation, not a stock length to
    cut)."""

    process = "none"
    material = "steel"
    sold_by_size = True
    hardware_kind = ""  # "fastener", "nut", "washer", "sleeve": what kernel.grip reads it as
    shank_axis = None  # its own z axis as a datum, made by the first turned body (`_axis`)

    def __init__(self, name=None, length=None, *, lookup=None, **params):
        if name is not None:
            params["spec"] = lookup(name)
        if length is not None:
            params["length"] = length
        super().__init__(**params)


class _Fastener(_Hardware):
    """A fastener whose grip is checked: `pivot` (set by `Pivot`) says the layers it passes turn on it, `play` the
    free play its stack asks for (mm)."""

    hardware_kind = "fastener"
    pivot = False
    play = 0.1

    def _stock(self):
        source = caller_source()
        lengths = self.spec.lengths
        check_size(self.length, f"{type(self).__name__}(\"{self.spec.name}\") length", source)
        if not any(abs(self.length.value - v) < 1e-6 for v in lengths):
            raise PartError(f"{type(self).__name__}(\"{self.spec.name}\") length {self.length} is not a stock length: "
                            f"{self.spec.name} comes in {', '.join(f'{v:g}' for v in lengths)}mm (grip_ok(...) names the "
                            f"one a stack takes)", source=source)

    @property
    def designation(self) -> str:
        return gr.designation(self.spec, self.length.value) + self.finish

    finish = ""

    def body_d(self) -> float:
        """The diameter it passes the layers at (mm): its shank's, a shoulder's, a post's."""
        return gr.body_d(self.spec)

    def ports_on_axis(self):
        self.head_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("head", self.head_frame, hardware=self.spec)
        self.port("axis", self.axis_frame)


def _screw_lookup(text):
    spec, _ = parse_designation(text, "screw")
    return spec


class Screw(_Fastener):
    """Any standard screw or bolt (`Screw("ISO 4762 M8", length=30*mm)`, `Screw("ISO 4017 M8x40")` with its length
    in its name, `Screw(fastener.screw("M6", head="button"), 16*mm)`, `Screw("1/4-20 x 3/4 SHCS")`): its head below
    z = 0 (its bearing face there; a set screw's top face; a flat or oval head's top face, its cone below it, as its
    length is overall), its shank along +z to `length` (a stock length of its standard). Its drive is cut in its head
    (a hex or hexalobular socket, a cross recess, a slot), its point chamfered. `thread=True` models its thread
    (`Thread`, a true helix) over its threaded length (ISO's `b`, or all of it, less a run-out under the head);
    without, the shank is its major diameter and its thread is the drawing's. Ports `head` (n −z, its hardware the
    spec) and `axis` (n +z); `thread_start` a frame where its thread starts. Its grip: `grip_ok(self.bolt)`."""

    spec: Bolt = None
    length: Length = 30 * mm
    modelled = False  # thread=True: its thread modelled (a plain attribute, not a parameter)
    traits = frozenset({"threaded"})  # `aicad.traits`: in a tapped hole of its thread, a thread relation

    def __init__(self, name=None, length=None, *, thread: bool = False, **params):
        source = caller_source()
        if isinstance(name, str):
            try:
                spec, given = parse_designation(name, "screw")
            except FastenerError as err:
                raise PartError(f"Screw({name!r}): {err.message}", source=source) from None
            params["spec"] = spec
            if length is None and given is not None:
                length = given
        elif name is not None:
            params["spec"] = name
        if length is not None:
            params["length"] = length
        if params.get("spec") is None:
            raise PartError("Screw takes a screw: a designation (\"ISO 4762 M8\") or a spec (fastener.screw(...)), "
                            "with its length", source=source)
        super().__init__(**params)
        self.modelled = bool(thread)
        if not isinstance(self.spec, Bolt):
            raise PartError(f"Screw takes a screw spec (fastener.screw(...), M8), got {value_text(self.spec)}",
                            source=source)
        check_size(self.length, f"Screw(\"{self.spec.name}\") length", source)
        if self.spec.lengths:
            try:
                check_length(self.spec, self.length.value)
            except FastenerError as err:
                raise PartError(f"Screw: {err.message} (grip_ok(...) names the one a stack takes)",
                                source=source) from None
        elif not self.length.value > 0:
            raise PartError(f"Screw length must be positive, got {self.length}", source=source)
        if self.modelled:
            room, least = self.length.value - self._shank_start(), self.thread_spec().least_length(bevel=True)
            if room < least - 1e-9:
                raise PartError(f"Screw(\"{self.spec.name}\", {self.length}, thread=True): its {max(room, 0.0):.3g}mm "
                                f"shank is too short to model a thread on (two pitches and its two lead-ins, "
                                f"{least:.3g}mm): a longer screw, or leave thread=True out", source=source)

    @property
    def finish(self) -> str:
        form = self.spec.form
        grade = form.grade if form is not None else "8.8"
        return f", {'property class ' if grade[0].isdigit() else ''}{grade}"

    @property
    def designation(self) -> str:
        return screw_designation(self.spec, self.length.value) + self.finish

    def build(self):
        s = self.spec
        form = s.form
        d, L = s.d.value, self.length.value
        r = d / 2
        k = s.head_h.value
        dk = s.head_d.value
        head = s.head
        angled = head in ("flat", "oval")
        tip = self._tip()
        thread_len = self._modelled_length()
        plain_end = L if thread_len is None else L - thread_len
        pts = []
        if head == "socket":
            c = 0.06 * dk
            pts = [(0.0, -k), (dk / 2 - c, -k), (dk / 2, -k + c), (dk / 2, 0.0)]
        elif head in ("cheese",):
            c = 0.05 * dk
            pts = [(0.0, -k), (dk / 2 - c, -k), (dk / 2, -k + c), (dk / 2, 0.0)]
        elif head in ("button", "pan"):
            # a dome: the head's edge 30% of its height, rising to its top at the axis
            edge = 0.3 * k if head == "button" else 0.7 * k
            pts = [(0.0, -k)]
            for i in range(1, 9):
                t = i / 9
                rr = dk / 2 * math.sin(t * math.pi / 2)
                pts.append((rr, -k + (k - edge) * (1 - math.cos(t * math.pi / 2))))
            pts.append((dk / 2, -edge))
            pts.append((dk / 2, 0.0))
            collar = form.collar if form is not None else None
            if collar:
                ch = max(0.15 * k, 0.4)
                pts[-1] = (dk / 2, -ch)
                pts += [(collar / 2, -ch), (collar / 2, 0.0)]
        elif angled:
            half = s.head_angle.value / 2
            cone = (dk / 2 - r) / math.tan(math.radians(half))
            rim = max(k - cone, 0.0)
            pts = [(0.0, 0.0)]
            if head == "oval" and form is not None and form.oval:
                o = form.oval
                pts = [(dk / 2 * math.sin(i / 8 * math.pi / 2), -o * math.cos(i / 8 * math.pi / 2)) for i in range(8)]
            pts += [(dk / 2, 0.0)] if rim <= 1e-6 else [(dk / 2, 0.0), (dk / 2, rim)]
            pts.append((r, k))
        elif head == "none":
            pts = [(0.0, 0.0), (r - tip, 0.0), (r, tip)]
        if head == "hex":
            af, kk = form.af, k
            self.hexhead = _hex_prism(self, "hexhead", af, -kk, kk)
            e = 2 * af / math.sqrt(3)
            dw = form.dw or 0.95 * af
            self.head_chamfer = _turned_cut(self, [(dw / 2, -kk), (e / 2 + 1, -kk), (e / 2 + 1, -kk + (e / 2 + 1 - dw / 2) *
                                                                                CHAMFER)])
            pts = [(0.0, -0.01), (r, -0.01)]
        if head in ("socket", "cheese", "button", "pan"):
            pts.append((r, 0.0))  # the bearing face, square to the shank (else the shank tapers from the head's rim)
        # the shank: plain to `plain_end`, its tip chamfered unless the thread ends it
        if thread_len is None:
            if s.head == "none" or (form is not None and form.point in ("flat", "cup", "cone", "dog")):
                pts += self._point(r, L, tip)
            else:
                pts += [(r, L - tip), (r - tip, L), (0.0, L)]
        else:
            pts += [(r, plain_end), (0.0, plain_end)]
        self.body = _turned(self, _dedupe(pts))
        for i, cut in enumerate(_drive_cut(self, s, -k if head not in ("none", "flat", "oval") else
                                           (-(form.oval or 0.0) if head == "oval" and form is not None else 0.0))):
            setattr(self, f"drive_{i}" if i else "drive", cut)
        if thread_len is not None:
            self.threads = thread.Thread(self.thread_spec(), thread_len * mm, bevel=True).at(0 * mm, 0 * mm, plain_end * mm)
        self.ports_on_axis()
        self.thread_start = Datum.frame(at=(0 * mm, 0 * mm, self.thread_span()[0] * mm), normal="+z")

    def _shank_start(self) -> float:
        """Where its shank starts along its z (mm): its length is under its head, a countersunk head's overall (its
        cone inside [0, L])."""
        return self.spec.head_h.value if self.spec.head in ("flat", "oval") else 0.0

    def _tip(self) -> float:
        r = self.spec.d.value / 2
        p = self.spec.pitch.value if self.spec.pitch is not None else 0.2 * r
        return min(0.6 * p + 0.05, 0.3 * r)

    def _modelled_length(self) -> float | None:
        """Its modelled thread's length (mm): ISO's `b`, or all of it less a run-out under the head (less of one on a
        shank too short for it: `__init__` holds every shank to the least thread); None unmodelled."""
        if not self.modelled:
            return None
        s, L, z0 = self.spec, self.length.value, self._shank_start()
        p = s.pitch.value if s.pitch is not None else 0.1 * s.d.value
        b = s.b(L)
        run_out = 2.5 * p if s.head != "none" else self._tip()  # a set screw threaded from its chamfer
        thread_len = min(L - z0 - run_out, b) if b is not None else L - z0 - run_out
        return max(thread_len, self.thread_spec().least_length(bevel=True))

    def thread_spec(self):
        """Its thread (`ThreadSpec`), modelled or not; None for a screw with no pitch (no machine thread)."""
        return None if self.spec.pitch is None else thread.thread_of(self.spec)

    def thread_span(self) -> tuple[float, float]:
        """Where its thread runs along its own z (mm), to its end: its modelled `Thread`'s span, else the drawing's
        (ISO's `b` from the end, or the whole shank)."""
        L = self.length.value
        modelled = self._modelled_length()
        if modelled is not None:
            return L - modelled, L
        b, z0 = self.spec.b(L), self._shank_start()
        return L - (b if b is not None and b < L - z0 else L - z0), L

    def _point(self, r: float, L: float, tip: float) -> list:
        form = self.spec.form
        point = form.point if form is not None else None
        if point == "cone":
            return [(r, L - r), (0.0, L)]
        if point == "dog" and form.point_d:
            pr = form.point_d / 2
            z = form.point_z or 0.5 * r
            return [(r, L - z - (r - pr)), (pr, L - z), (pr, L - 0.1), (pr - 0.1, L), (0.0, L)]
        if point == "cup" and form.point_d:
            pr = form.point_d / 2
            return [(r, L - (r - pr)), (pr, L), (0.6 * pr, L), (0.0, L - 0.3 * pr)]
        if point == "flat" and form.point_d:
            pr = form.point_d / 2
            return [(r, L - (r - pr)), (pr, L), (0.0, L)]
        return [(r, L - tip), (r - tip, L), (0.0, L)]


def _dedupe(points) -> list:
    out = []
    for p in points:
        if not out or abs(out[-1][0] - p[0]) > 1e-6 or abs(out[-1][1] - p[1]) > 1e-6:
            out.append(p)
    if len(out) > 2 and abs(out[0][0] - out[-1][0]) < 1e-6 and abs(out[0][1] - out[-1][1]) < 1e-6:
        out.pop()
    return out


class Stud(_Hardware):
    """A stud (#64.2: `Stud("DIN 835 M8x40")`, `Stud(fastener.stud("DIN 835 M10x1.25"), 60*mm)`): its metal end
    below z = 0, `spec.metal_end` long (DIN 835's 2d), screwed into a tapped hole until its shoulder meets the face at
    z = 0; its nut end along +z to `length` (DIN's l, a stock length of its standard), threaded `spec.b(length)` from
    its tip. Each end chamfered; the threads are the drawing's (cosmetic). Ports `face` (n −z at the shoulder, its
    hardware the spec: `joint(self.block.stud_hole, self.stud.face)`), `tip` (n +z at the nut end) and `axis`. Its nut
    is `Nut(spec.nut)` (ISO 4032) on the flange it holds."""

    hardware_kind = "fastener"
    spec: StudSpec = None
    length: Length = 40 * mm

    def __init__(self, name=None, length=None, **params):
        source = caller_source()
        if isinstance(name, str):
            try:
                spec, given = parse_stud(name)
            except FastenerError as err:
                raise PartError(f"Stud({name!r}): {err.message}", source=source) from None
            params["spec"] = spec
            if length is None and given is not None:
                length = given
        elif name is not None:
            params["spec"] = name
        if length is not None:
            params["length"] = length
        if not isinstance(params.get("spec"), StudSpec):
            raise PartError(f"Stud takes a stud: a designation (\"DIN 835 M8x40\") or a spec (fastener.stud(...)), "
                            f"got {value_text(params.get('spec'))}", source=source)
        super().__init__(**params)
        check_size(self.length, f"Stud(\"{self.spec.name}\") length", source)
        if not any(abs(self.length.value - v) < 1e-6 for v in self.spec.lengths):
            raise PartError(f"Stud: {self.spec.designation()} comes in "
                            f"{', '.join(f'{v:g}' for v in self.spec.lengths)}mm, not {self.length}", source=source)

    @property
    def designation(self) -> str:
        return self.spec.designation(self.length.value)

    def build(self):
        s = self.spec
        r, e, L = s.d.value / 2, s.metal_end.value, self.length.value
        c = min(0.6 * s.pitch.value + 0.05, 0.3 * r)  # each end's chamfer, as a screw's point
        self.body = _turned(self, [(0.0, -e), (r - c, -e), (r, -e + c), (r, L - c), (r - c, L), (0.0, L)])
        self.port("face", _frame(self, "face_frame", 0.0, "-z"), hardware=s)
        self.port("tip", _frame(self, "tip_frame", L, "+z"))
        self.port("axis", _frame(self, "axis_frame", 0.0, "+z"))


class Nut(_Hardware):
    """Any standard nut (`Nut("ISO 7040 M8")` a nyloc, `Nut("ISO 4032 M8")`, `Nut("M8 flange nut")`, `Nut("DIN 1587
    M10")` a cap nut, `Nut("3/8-16 nyloc")`, or its spec): its bearing face at z = 0, its height along +z, its
    thread's bore through (a cap nut's to its dome); `thread=True` models the thread, tapped (a true helix; a nyloc's
    over its hex, its insert's bore plain). Ports `face` (n −z, its
    hardware the spec) and `axis` (n +z)."""

    hardware_kind = "nut"
    spec: NutSpec = None
    modelled = False  # thread=True: its bore tapped (a plain attribute, not a parameter)
    traits = frozenset({"nut"})  # `aicad.traits`: a threaded part coaxial in it, a thread relation

    def __init__(self, name=None, *, thread: bool = False, **params):
        source = caller_source()
        if isinstance(name, str):
            try:
                params["spec"] = nut_spec(name)
            except FastenerError as err:
                raise PartError(f"Nut({name!r}): {err.message}", source=source) from None
        elif name is not None:
            params["spec"] = name
        if params.get("spec") is None:
            params["spec"] = nut_spec("ISO 7040 M8")
        super().__init__(**params)
        self.modelled = bool(thread)
        if not isinstance(self.spec, NutSpec):
            raise PartError(f"Nut takes a nut spec (fastener.nut(...)), got {value_text(self.spec)}", source=source)

    @property
    def designation(self) -> str:
        return self.spec.designation

    def thread_spec(self):
        """Its thread (`ThreadSpec`), tapped or not."""
        return thread.thread_of(self.spec.thread)

    def thread_span(self) -> tuple[float, float]:
        """Where its thread runs along its own z (mm): from its bearing face over its thread's least height `m`."""
        return 0.0, self.spec.m.value

    def thread_end(self) -> object:
        """What a thread relation names of it: its tapped bore (`thread=True`), else itself."""
        bore = vars(self).get("bore")
        return bore if isinstance(bore, Holes) and bore.spec is not None and bore.spec.purpose == "tapped" else self

    def build(self):
        s = self.spec
        af, m, h = s.s.value, s.m.value, s.height.value
        d = s.thread.d.value
        e = 2 * af / math.sqrt(3)
        dw = min(s.dw.value, 0.98 * af)
        style = s.style
        if style in ("square", "square_thin"):
            self.nutbody = Box(af * mm, af * mm, h * mm).at(0 * mm, 0 * mm, h / 2 * mm)
            top = self.nutbody.top
        else:
            hex_h = m if style in ("nyloc", "cap") else h
            if style == "nyloc" and h - hex_h < 0.3:  # a table that gives only the overall height (ASME B18.16.6):
                hex_h = 0.75 * h  # the insert's collar drawn as its top quarter, typical
            z_hex = 0.0
            if style == "flange":
                c = max(0.18 * h, 0.8)
                self.flange = _turned(self, [(0.0, 0.0), (s.dc.value / 2, 0.0), (s.dc.value / 2, 0.4 * c),
                                       (0.5 * (af / 2 + s.dc.value / 2), c), (0.0, c)])
            self.nutbody = _hex_prism(self, "body", af, z_hex, hex_h)
            self.chamfer_top = _turned_cut(self, [(dw / 2, hex_h), (e / 2 + 1, hex_h),
                                            (e / 2 + 1, hex_h - (e / 2 + 1 - dw / 2) * CHAMFER)])
            if style != "flange":
                self.chamfer_bottom = _turned_cut(self, [(dw / 2, 0.0), (e / 2 + 1, (e / 2 + 1 - dw / 2) * CHAMFER),
                                                   (e / 2 + 1, 0.0)])
            top = self.nutbody.end
            if style == "nyloc":
                rc = 0.47 * dw
                self.collar = _turned(self, [(0.0, hex_h - 0.01), (rc, hex_h - 0.01), (rc, h - 0.3 * (h - hex_h)),
                                       (0.85 * rc, h), (0.0, h)])
            if style == "cap":
                rd = min(0.48 * af, 0.5 * (h - hex_h) + 0.5 * af)
                rise = h - hex_h
                pts = [(0.0, hex_h - 0.01), (rd, hex_h - 0.01)]
                for i in range(1, 8):
                    t = i / 8 * math.pi / 2
                    pts.append((rd * math.cos(t), hex_h + rise * math.sin(t)))
                pts.append((0.0, h))
                self.dome = _turned(self, pts)
        depth = min(0.8 * h, h - 1.0) if style == "cap" else None
        if self.modelled:  # tapped from its bearing face: a nyloc's thread ends where its insert starts
            threaded = hole.tapped(self.thread_spec(), modelled=True,
                                   thread_length=hex_h * mm if style == "nyloc" else None)
            self.bore = Holes(threaded, None if depth is None else depth * mm).through(
                _frame(self, "bore_frame", 0.0, "-z"))
        elif style == "cap":
            frame = _frame(self, "bore_frame", 0.0, "-z")
            self.bore = Extrude(Sketch.circle(d / 2 * mm).on(frame), depth * mm, cut=True)
        else:
            self.bore = Holes(d * mm).through(top)
        if style == "nyloc":  # the insert's bore, drawn at the thread's d (it grips the thread's flanks)
            frame = _frame(self, "collar_frame", h, "+z")
            self.collar_bore = Extrude(Sketch.circle(d / 2 * mm).on(frame), (h - hex_h) * mm, cut=True)
        self.face_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("face", self.face_frame, hardware=s)
        self.port("axis", self.axis_frame)


class Washer(_Hardware):
    """Any standard washer (`Washer("ISO 7089 8")`, `Washer("M8 large washer")`, `Washer("DIN 127 B 8")` a spring
    washer, `Washer("1/4 W")`, or its spec), from z = 0 to its thickness, its bore through (a chamfered one's outer
    edge chamfered, a spring washer split). Ports `bottom` (n −z, its hardware the spec) and `top` (n +z)."""

    hardware_kind = "washer"
    spec: WasherSpec = None

    def __init__(self, name=None, **params):
        source = caller_source()
        if isinstance(name, str):
            try:
                params["spec"] = washer_spec(name)
            except FastenerError as err:
                raise PartError(f"Washer({name!r}): {err.message}", source=source) from None
        elif name is not None:
            params["spec"] = name
        if params.get("spec") is None:
            params["spec"] = washer_spec("ISO 7089 8")
        super().__init__(**params)
        if not isinstance(self.spec, WasherSpec):
            raise PartError(f"Washer takes a washer spec (fastener.washer(...)), got {value_text(self.spec)}",
                            source=source)

    @property
    def designation(self) -> str:
        return self.spec.designation

    def build(self):
        s = self.spec
        r1, r2, h = s.d1.value / 2, s.d2.value / 2, s.h.value
        if s.style == "chamfered":
            c = min(0.4 * h, 0.25 * (r2 - r1))
            pts = [(r1, 0.0), (r2, 0.0), (r2, h - c), (r2 - c, h), (r1, h)]
            self.ring = _turned(self, pts)
            self.bottom_face = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
            self.top_face = Datum.frame(at=(0 * mm, 0 * mm, h * mm), normal="+z")
            self.port("bottom", self.bottom_face, hardware=s)
            self.port("top", self.top_face)
            return
        self.ring = Cylinder(r2 * mm, h * mm)
        self.bore = Holes(2 * r1 * mm).through(self.ring.top)
        if s.style == "spring":
            w = max(0.6 * h, 0.4)
            frame = _frame(self, "split_frame", h, "+z")
            self.split = Extrude(Sketch.rect((r2 - r1 + 1) * mm, w * mm).on(frame, offset=((r1 + r2) / 2 * mm, 0 * mm)),
                                 None, cut=True)
        self.port("bottom", self.ring.bottom, hardware=s)
        self.port("top", self.ring.top)


__all__ = ["Nut", "Screw", "Washer"]
