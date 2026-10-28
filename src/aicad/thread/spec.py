"""Thread specs (G2a spec §2.1): a screw thread as a value. ISO 68-1's basic metric profile with ISO 262's coarse
pitches, ISO 2904's trapezoidal one; the form a process prints (on FDM the basic profile moved by `[fits] thread`
per side and the size floor; elsewhere the basic profile and the tolerance class to put on the drawing); ISO 4032's
hex nut for a printed nut's outline. Every number carries its source. Pure Python: never imports OCP or
aicad.kernel."""
import math
import re
from dataclasses import dataclass

from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, deg, mm, value_text
from aicad.errors import AicadError, caller_source
from aicad.process import PROCESSES
from aicad.profile import Profile, active_profile, thread_clearance_for

ISO_68_1 = ("ISO 68-1 basic profile: H = 0.866P, d2 = d - 0.6495P, D1 = d - 1.0825P, crest P/8 (Wikipedia, ISO metric "
            "screw thread: https://en.wikipedia.org/wiki/ISO_metric_screw_thread)")
ISO_262 = ("ISO 261/262 coarse pitches (Wikipedia, ISO metric screw thread; Optimas: "
           "https://optimas.com/technical-resources/tapping-sizes/); M2 and M2.5 as aicad's catalog has them "
           "(Machinery's Handbook, AmesWeb)")
ISO_2904 = ("ISO 2904 trapezoidal (Tr): 30deg, depth P/2, d2 = d - P/2 (Wikipedia, Trapezoidal thread forms: "
            "https://en.wikipedia.org/wiki/Trapezoidal_thread_forms; bd_warehouse's TrapezoidalThread)")
ISO_228_1 = ("ISO 228-1 pipe threads (G, parallel, the BSPP of hose taps and fittings): the Whitworth form, 55deg, "
             "H = 0.960491P, depth h = 0.640327P, d2 = d - h, crests and roots rounded r = 0.137329P (drawn flat at "
             "the basic depth here); external classes A and B and the internal thread have no fundamental deviation "
             "(Wikipedia, British Standard Pipe: https://en.wikipedia.org/wiki/British_Standard_Pipe; the sizes and tap "
             "drills from memory: the cloud network blocks the standard)")
ISO_2904_D3 = ("ISO 2904 trapezoidal: the screw's minor diameter d3 = d - 2 h3, h3 = P/2 + a_c, the crest clearance "
               "a_c 0.15mm at P 1.5, 0.25mm at P 2 to 5, 0.5mm at P 6 to 12, 1mm at P 14 to 44 (Tr16x4: 11.5mm)")
ISO_724_D3 = ("ISO 724 / ISO 68-1: an external metric thread's minor diameter d3 = d - 1.22687P (the root radius "
              "H/6 below the basic D1), for its stress area")
ISO_4032 = ("ISO 4032 hex nuts: s (across flats) and m max (height), the standard's table for M3 to M20 (aicad's "
            "catalog holds the same rows for M3 to M6)")
FDM_FLOOR = ("printed threads below M5 do not hold (Hubs: https://www.hubs.com/knowledge-base/how-assemble-3d-printed-"
             "parts-threaded-fasteners/); M6 and up print reliably (JLC3DP: https://jlc3dp.com/help/article/"
             "3D-Printing-Design-Guideline)")
CLEARANCE = ("[fits] thread: a printed thread's clearance per side, 0.2mm by default, the external thread moved in by "
             "it and the internal one out (the G2a research's measured zero-overlap window; BOSL2's practice)")
SMALL = {2: 0.4, 2.5: 0.45}  # below M3: the sizes aicad's catalog has (M2, M2.5), mm
COARSE = {3: 0.5, 4: 0.7, 5: 0.8, 6: 1.0, 8: 1.25, 10: 1.5, 12: 1.75, 16: 2.0, 20: 2.5}  # ISO 262, mm
NUTS = {3: (5.5, 2.4), 4: (7.0, 3.2), 5: (8.0, 4.7), 6: (10.0, 5.2), 8: (13.0, 6.8), 10: (16.0, 8.4),
        12: (18.0, 10.8), 16: (24.0, 14.8), 20: (30.0, 18.0)}  # ISO 4032: (s, m max), mm
# ISO 228-1: size -> (threads per inch, major diameter mm, tap drill mm)
PIPE = {"1/16": (28, 7.723, 6.8), "1/8": (28, 9.728, 8.8), "1/4": (19, 13.157, 11.8), "3/8": (19, 16.662, 15.25),
        "1/2": (14, 20.955, 19.0), "5/8": (14, 22.911, 21.0), "3/4": (14, 26.441, 24.5), "7/8": (14, 30.201, 28.25),
        "1": (11, 33.249, 30.75), "1 1/4": (11, 41.910, 39.5), "1 1/2": (11, 47.803, 45.25), "2": (11, 59.614, 57.0)}
WHITWORTH_DEPTH = 0.640327  # h/P, the Whitworth form's basic depth
FLOOR_D = 5.0  # mm: a metric thread under this is refused on FDM
RELIABLE_D = 6.0  # mm: from this up a printed metric thread is reliable; M5 warns
FOOT = 0.05  # mm: the outline runs this far into the core or bore, so the boolean overlaps (bd_warehouse)
HANDS = ("right", "left")
_HAND_SUFFIX = re.compile(r"(.+?)[\s-]*(?:LH|RH)", re.IGNORECASE)
_CLASS_SUFFIX = re.compile(r"(.+?)[\s-]+\d[a-zA-Z]")
_METRIC = re.compile(r"M(\d+(?:\.\d+)?)(?:\s*[xX×]\s*(\d+(?:\.\d+)?))?")
_PIPE = re.compile(r"G\s*(\d+(?:\s+\d+)?(?:/\d+)?)")
_TRAPEZOIDAL = re.compile(r"Tr\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)")


class ThreadError(AicadError):
    """A thread refused at its line (G2a spec §5): an unknown designation, a size below the FDM floor, or a profile
    that does not fit its stock (`bad-thread`)."""

    code = "bad-thread"


def _hand(hand: object, source: str | None) -> str:
    if hand not in HANDS:
        raise ThreadError(f'hand is "right" or "left", got {value_text(hand)}', source=source)
    return hand


def _num(x: float) -> str:
    """A number in a designation, with every digit it was given."""
    return f"{x:.10g}"


def _process(process: object, source: str | None) -> str:
    if not isinstance(process, str) or process not in PROCESSES:
        raise ThreadError(f"unknown process {value_text(process)} (processes: {', '.join(PROCESSES)})",
                          source=source)
    return process


def _name_hint(name: object, pattern: re.Pattern) -> str:
    """What to say beside a refused designation that carries a hand or a tolerance class: where those go."""
    if not isinstance(name, str):
        return ""
    text = name.strip()
    m = _HAND_SUFFIX.fullmatch(text)
    if m is not None and pattern.fullmatch(m.group(1)):
        left = "left" if text[-2:].upper() == "LH" else "right"
        return f' (the hand is not part of the name: give hand="{left}")'
    m = _CLASS_SUFFIX.fullmatch(text)
    if m is not None and pattern.fullmatch(m.group(1)):
        return (" (tolerance classes are not parsed from the name: aicad takes the class from the process, "
                "ThreadForm.tolerance; leave it off)")
    return ""


def _clip(points, r_min: float) -> list:
    """The polygon `points` cut to u >= r_min (Sutherland-Hodgman against one line)."""
    out = []
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        if p[0] >= r_min:
            out.append(p)
        if (p[0] >= r_min) != (q[0] >= r_min):
            t = (r_min - p[0]) / (q[0] - p[0])
            out.append((r_min, p[1] + t * (q[1] - p[1])))
    return out


def _area_centroid_u(points) -> tuple[float, float]:
    """The shoelace area of a polygon and its centroid's u."""
    a = cu = 0.0
    for i, (u0, v0) in enumerate(points):
        u1, v1 = points[(i + 1) % len(points)]
        cross = u0 * v1 - u1 * v0
        a += cross
        cu += (u0 + u1) * cross
    return abs(a) / 2, cu / (3 * a)


@dataclass(frozen=True)
class ThreadForm:
    """A thread as a process prints it (G2a spec §2.1): the basic outline moved by the clearance (in for an
    external thread, out for an internal one, on FDM), in the axial half-plane (u the radius, v along the axis,
    centred on v = 0). `root_r` is the core's radius (external) or the bore's (internal); the outline's foot runs
    `FOOT` below it. `tolerance` names the class to put on a drawing (not FDM); `warning` the M5 note."""

    spec: "ThreadSpec"
    external: bool
    crest_r: float
    root_r: float
    clearance: float
    points: tuple
    tolerance: str | None
    warning: str | None

    @property
    def v_span(self) -> tuple[float, float]:
        vs = [v for _, v in self.points]
        return min(vs), max(vs)

    @property
    def sketch(self) -> Sketch:
        """The outline as a `Sketch.path`: foot, lower flank, crest, upper flank (keys `flank_lo`, `crest`,
        `flank_hi`, `foot`), counterclockwise."""
        (u0, v0), *rest = self.points
        path = Sketch.path(start=(u0 * mm, v0 * mm))
        for (u, v), key in zip(rest, ("flank_lo", "crest", "flank_hi")):
            path = path.line_to((u * mm, v * mm), key=key)
        return path.close(key="foot")

    def swept(self, r_min: float) -> tuple[float, float]:
        """The area (mm²) and centroid radius (mm) of the outline's part at u >= r_min: what the thread adds
        beyond its core, or cuts beyond its bore (the kernel's analytic guard, by Pappus)."""
        if r_min >= self.crest_r - 1e-12:
            raise ThreadError(f"{self.spec.label}: no part of the outline lies at radius {r_min:g}mm or more (its "
                              f"crest is at {self.crest_r:g}mm)", source=caller_source())
        return _area_centroid_u(_clip(list(self.points), r_min))


@dataclass(frozen=True)
class NutHex:
    """A hex nut's outline for a printed nut: `Sketch.polygon(6, across_flats=n.across_flats)`, `n.thickness`
    high (ISO 4032)."""

    across_flats: Quantity
    thickness: Quantity
    source: str


@dataclass(frozen=True)
class ThreadSpec:
    """A screw thread (G2a spec §2.1): `thread.metric("M10")`, `thread.trapezoidal("Tr10x2")`, `thread.pipe("G3/4")`.
    `family` is `"metric"` (ISO 68-1, 60deg), `"trapezoidal"` (ISO 2904, 30deg) or `"pipe"` (ISO 228-1, the 55deg
    Whitworth form). Its dimensions are the basic profile's; `form()` gives what a process prints."""

    designation: str
    family: str
    major_d: Quantity
    pitch: Quantity
    hand: str = "right"
    source: str = ""

    @property
    def d(self) -> Quantity:
        """The major diameter (a `Bolt`'s `d`, so a hole check reads either)."""
        return self.major_d

    @property
    def name(self) -> str:
        return self.designation

    @property
    def label(self) -> str:
        return self.designation + (" LH" if self.hand == "left" else "")

    @property
    def thread_angle(self) -> Quantity:
        return {"metric": 60.0, "pipe": 55.0}.get(self.family, 30.0) * deg

    @property
    def flank_angle(self) -> Quantity:
        """Half the thread angle: each flank's angle from the radial line (30deg metric, 15deg Tr)."""
        return self.thread_angle / 2

    @property
    def depth(self) -> Quantity:
        """The basic thread depth: 5H/8 (metric, H = 0.866P), P/2 (Tr), 0.640327P (pipe, Whitworth)."""
        p = self.pitch.value
        if self.family == "pipe":
            return WHITWORTH_DEPTH * p * mm
        return (5 / 8 * math.sqrt(3) / 2 * p if self.family == "metric" else p / 2) * mm

    @property
    def pitch_d(self) -> Quantity:
        """d2: d - 0.6495P (metric, d - 3H/4), d - P/2 (Tr), d - 0.640327P (pipe)."""
        d, p = self.major_d.value, self.pitch.value
        if self.family == "pipe":
            return (d - WHITWORTH_DEPTH * p) * mm
        return (d - 3 / 4 * math.sqrt(3) / 2 * p if self.family == "metric" else d - p / 2) * mm

    @property
    def minor_d(self) -> Quantity:
        """The basic minor diameter (an internal thread's D1): d - 1.0825P (metric, d - 5H/4), d - P (Tr)."""
        return self.major_d - 2 * self.depth

    @property
    def crest_clearance(self) -> Quantity:
        """A trapezoidal thread's a_c (ISO 2904): 0.15mm at P 1.5, 0.25mm at P 2 to 5, 0.5mm at P 6 to 12, 1mm at P 14
        and over; 0mm for the other families."""
        if self.family != "trapezoidal":
            return 0 * mm
        p = self.pitch.value
        return (0.15 if p <= 1.5 else 0.25 if p <= 5 else 0.5 if p <= 12 else 1.0) * mm

    @property
    def screw_minor_d(self) -> Quantity:
        """The external thread's minor diameter, d3, which its root's stress reads: d - P - 2a_c (Tr, ISO 2904:
        Tr16x4 11.5mm), d - 1.22687P (metric, ISO 724: M10 8.160mm), the basic minor diameter for a pipe thread."""
        d, p = self.major_d.value, self.pitch.value
        if self.family == "trapezoidal":
            return (d - p - 2 * self.crest_clearance.value) * mm
        if self.family == "metric":
            return (d - 1.22687 * p) * mm
        return self.minor_d

    @property
    def tap_drill(self) -> Quantity:
        """The drill a machined internal thread is tapped in: d - P (metric and Tr, the usual rule), ISO 228-1's
        table for a pipe thread (G3/4 24.5mm)."""
        if self.family == "pipe":
            return PIPE[self.designation[1:]][2] * mm
        return self.major_d - self.pitch

    def half_width(self, rho: float) -> float:
        """Half the basic tooth's axial width at basic radius `rho` (mm): P/4 at the pitch radius, narrowing
        outward along the flanks."""
        return self.pitch.value / 4 - (rho - self.pitch_d.value / 2) * math.tan(math.radians(self.flank_angle.value))

    def foot_width(self) -> float:
        """The axial width of the outline at its foot (the basic tooth at `FOOT` below the root), mm."""
        return 2 * self.half_width(self.major_d.value / 2 - self.depth.value - FOOT)

    def min_pitch(self) -> float:
        """The smallest pitch (mm, rounded up to 0.01mm) at which the outline's foot is narrower than the pitch,
        so that adjacent turns of the sweep do not overlap."""
        t = math.tan(math.radians(self.flank_angle.value))
        # the foot's depth below the pitch radius, in P
        c = {"metric": math.sqrt(3) / 8, "pipe": WHITWORTH_DEPTH / 2}.get(self.family, 1 / 4)
        return math.ceil(2 * FOOT * t / (0.5 - 2 * c * t) * 100 - 1e-9) / 100

    def check_foot(self, source: str | None = None) -> None:
        """Refuse a pitch so fine that the foot reaches the next turn (`bad-thread`)."""
        if self.foot_width() >= self.pitch.value - 1e-12:
            raise ThreadError(f"{self.designation}: the pitch is too fine to draw: the {FOOT:g}mm foot would reach "
                              f"the next turn (the outline is {self.foot_width():.3f}mm wide at its foot on a "
                              f"{self.pitch.value:g}mm pitch); use a pitch of {self.min_pitch():g}mm or more",
                              source=source)

    def clearance(self, process: str = "fdm", profile: Profile | None = None) -> Quantity:
        """The clearance per side `form()` applies: `[fits] thread` on FDM, else 0mm."""
        return thread_clearance_for(profile) if _process(process, caller_source()) == "fdm" else 0 * mm

    def form(self, external: bool = True, process: str = "fdm", profile: Profile | None = None) -> ThreadForm:
        """The thread a `process` part gets (G2a spec §2.1): on FDM the basic outline moved `[fits] thread` in
        (external) or out (internal), a metric thread below M5 refused (`bad-thread`) and M5 warned; elsewhere the
        basic outline and the tolerance class for the drawing (6g/6H metric, 7e/7H Tr, typical)."""
        source = caller_source()
        self.check_foot(source)
        p = profile if profile is not None else active_profile()
        fdm = _process(process, source) == "fdm"
        d = self.major_d.value
        if fdm and self.family == "metric" and d < FLOOR_D - 1e-9:
            raise ThreadError(f"{self.label}: printed threads below M5 do not hold; use hole.insert(...) or a pilot "
                              f"(hole.pilot(...)) for a screw into a print, and buy the screw", source=source)
        c = self.clearance(process, p).value
        shift = -c if external else c
        big = d / 2
        foot = big - self.depth.value - FOOT
        if external and foot - c <= 0:
            raise ThreadError(f"{self.label}: a clearance of {c:g}mm ([fits] thread) leaves no core: the outline's "
                              f"foot would reach the axis; use under {foot:g}mm", source=source)
        points = ((foot + shift, -self.half_width(foot)), (big + shift, -self.half_width(big)),
                  (big + shift, self.half_width(big)), (foot + shift, self.half_width(foot)))
        if fdm:
            tolerance = None
        elif self.family == "metric":
            tolerance = "6g" if external else "6H"
        elif self.family == "pipe":
            tolerance = "A" if external else None  # ISO 228-1: class A (or B) outside, one class inside
        else:
            tolerance = "7e" if external else "7H"
        warning = (f"{self.label} prints, but M6 and up print reliably ({FDM_FLOOR})"
                   if fdm and self.family == "metric" and d < RELIABLE_D - 1e-9 else None)
        return ThreadForm(self, external, big + shift, big - self.depth.value + shift, c, points, tolerance, warning)

    def profile(self, external: bool = True, process: str = "fdm", profile: Profile | None = None) -> Sketch:
        """`form(...).sketch`: the outline for a `HelicalSweep`."""
        return self.form(external, process, profile).sketch

    def to_plain(self) -> dict:
        return {"designation": self.designation, "family": self.family, "major_d": self.major_d.to_plain(),
                "pitch": self.pitch.to_plain(), "hand": self.hand}


def metric(name: str, hand: str = "right") -> ThreadSpec:
    """An ISO metric thread: `"M10"` (ISO 262's coarse pitch, 1.5mm) or `"M10x1.25"` (the pitch given)."""
    source = caller_source()
    _hand(hand, source)
    m = _METRIC.fullmatch(name.strip()) if isinstance(name, str) else None
    if m is None:
        raise ThreadError(f'a metric thread is named like "M10" or "M10x1.25", got {value_text(name)}'
                          f"{_name_hint(name, _METRIC)}", source=source)
    d = float(m.group(1))
    if m.group(2) is None:
        pitch = COARSE.get(d, SMALL.get(d))
        if pitch is None:
            sizes = ", ".join(f"M{k}" for k in COARSE)
            fine = 1 if d >= 3 else max(0.05, math.floor(d / 4 / 0.05 + 1e-9) * 0.05)
            raise ThreadError(f"M{d:g} has no coarse pitch in aicad's ISO 262 table ({sizes}): give it, "
                              f'thread.metric("M{d:g}x{fine:g}")', source=source)
    else:
        pitch = float(m.group(2))
    if not pitch > 0:
        raise ThreadError(f"{name}: the pitch must be more than 0mm", source=source)
    if pitch > d / 3:
        raise ThreadError(f"{name}: a pitch of {pitch:g}mm on {d:g}mm is not a metric thread (at most d/3)",
                          source=source)
    spec = ThreadSpec(f"M{_num(d)}x{_num(pitch)}", "metric", d * mm, pitch * mm, hand, f"{ISO_68_1}; {ISO_262}")
    spec.check_foot(source)
    return spec


def trapezoidal(name: str, hand: str = "right") -> ThreadSpec:
    """An ISO 2904 trapezoidal thread, `"Tr10x2"` (30deg, depth P/2)."""
    source = caller_source()
    _hand(hand, source)
    m = _TRAPEZOIDAL.fullmatch(name.strip()) if isinstance(name, str) else None
    if m is None:
        raise ThreadError(f'a trapezoidal thread is named like "Tr10x2" (diameter x pitch), got {value_text(name)}'
                          f"{_name_hint(name, _TRAPEZOIDAL)}", source=source)
    d, pitch = float(m.group(1)), float(m.group(2))
    if not 0 < pitch < d / 2:
        raise ThreadError(f"{name}: the pitch must be more than 0mm and under half the diameter", source=source)
    spec = ThreadSpec(f"Tr{_num(d)}x{_num(pitch)}", "trapezoidal", d * mm, pitch * mm, hand, ISO_2904)
    spec.check_foot(source)
    return spec


def pipe(name: str, hand: str = "right") -> ThreadSpec:
    """An ISO 228-1 parallel pipe thread, `"G3/4"` (BSPP: hose taps and fittings; the 55deg Whitworth form). Sizes
    G1/16 to G2; tapers (ISO 7-1's R and Rp, NPT) are not in aicad."""
    source = caller_source()
    _hand(hand, source)
    m = _PIPE.fullmatch(name.strip()) if isinstance(name, str) else None
    size = None if m is None else " ".join(m.group(1).split())
    if size not in PIPE:
        sizes = ", ".join(f"G{k}" for k in PIPE)
        raise ThreadError(f"a pipe thread is named like \"G3/4\" (ISO 228-1: {sizes}), got {value_text(name)}"
                          f"{_name_hint(name, _PIPE)}", source=source)
    tpi, d, _ = PIPE[size]
    spec = ThreadSpec(f"G{size}", "pipe", d * mm, round(25.4 / tpi, 6) * mm, hand, ISO_228_1)
    spec.check_foot(source)
    return spec


def thread_of(bolt) -> ThreadSpec:
    """A catalog `Bolt`'s thread: metric when its data are a metric size (d in tenths of a mm, a pitch in 0.05mm
    steps, as `hole.designation` judges, which this asks); an inch screw, or a part that is no threaded bolt, is
    `bad-thread` (UNF, BSP and NPT are later)."""
    from aicad.catalog import Bolt
    from aicad.hole.make import designation  # here: aicad.hole will import this package

    source = caller_source()
    name = getattr(bolt, "name", None) or value_text(bolt)
    if not isinstance(bolt, Bolt) or bolt.pitch is None or _METRIC.fullmatch(designation(bolt)) is None:
        raise ThreadError(f"{name} is not a metric thread: aicad models ISO metric and trapezoidal threads "
                          f"(UNF, BSP and NPT are later); use hole.insert(...) or a pilot", source=source)
    spec = ThreadSpec(designation(bolt), "metric", bolt.d, bolt.pitch, "right", f"{ISO_68_1}; {ISO_262}")
    spec.check_foot(source)
    return spec


def nut_hex(t: ThreadSpec) -> NutHex:
    """ISO 4032's hex nut for `t` (M3 to M20): its outline across flats and its height, for a printed nut."""
    source = caller_source()
    d = t.major_d.value
    if t.family != "metric" or d not in NUTS:
        sizes = ", ".join(f"M{k}" for k in NUTS)
        raise ThreadError(f"ISO 4032 lists metric nuts ({sizes}); for {t.label} give the nut's size yourself",
                          source=source)
    s, m = NUTS[int(d)]
    return NutHex(s * mm, m * mm, ISO_4032)


def note_profile_reads(profile: Profile | None = None) -> None:
    """Read the profile fields a thread's evaluation uses (`[fits] thread`, the process), so a part recording one
    holds them in its cache key (`aicad.cache`), as a spec hole does."""
    p = profile if profile is not None else active_profile()
    p.thread_clearance, p.process  # noqa: B018 (the reads are the point)
