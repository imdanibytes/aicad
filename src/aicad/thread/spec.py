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
from aicad.process import process_kinds, processes
from aicad.profile import Profile, active_profile, thread_clearance_for
from aicad.run_context import note_inherited
from aicad.fastener import thread_sizes as fastener_threads
from aicad import fastener

ISO_68_1 = ("ISO 68-1 basic profile: H = 0.866P, d2 = d - 0.6495P, D1 = d - 1.0825P, crest P/8 (Wikipedia, ISO metric "
            "screw thread: https://en.wikipedia.org/wiki/ISO_metric_screw_thread)")
ISO_262 = "ISO 261/262 coarse and fine pitches (aicad.fastener's table: aicad help fasteners)"
ASME_B1_1 = ("ASME B1.1 unified inch threads (UNC, UNF): ISO 68-1's 60deg basic profile at the inch pitch, classes "
             "2A and 2B (aicad.fastener's table of sizes and threads per inch: aicad help fasteners)")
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
ISO_7_1 = ("ISO 7-1 sealing pipe threads (R external taper, Rc internal taper, Rp internal parallel; R mates Rc or "
           "Rp): the Whitworth form of ISO 228-1, 55deg, depth 0.640327P, taper 1:16 on diameter, the diameters at the "
           "gauge plane G's (read: ISO 7-1:1994's Table 1 sample, https://cdn.standards.iteh.ai/samples/20819/"
           "7860e4c71b9647f68baf76cd62d6e320/ISO-7-1-1994.pdf, and Wikipedia's British Standard Pipe); the basic gauge "
           "lengths (read: Wikipedia; machiningdoctor.com's BSPT pages, https://www.machiningdoctor.com/threadinfo-"
           "bspt?tid=4505 and on); an R's least useful thread, the gauge length + the fitting allowance, 2.75 turns to "
           "1 1/2 and 3.25 at 2 (read for R3/4, R1 1/2 and R2 there; the other sizes' 2.75 from memory of ISO 7-1's "
           "table); the Rc and Rp tap drills machiningdoctor's (read; Rc's the drill for tapping without a taper "
           "reamer), Rp1 1/2's 45.0mm Wikipedia's (machiningdoctor's page did not load)")
ASME_B1_20_1 = ("ASME B1.20.1 NPT: 60deg, taper 1:16 on diameter, thread height 0.8P; per size the pipe's OD, E0 (the "
                "pitch diameter at the small end), L1 (hand-tight engagement) and L2 (effective thread length) (read: "
                "Chicago Tube's ASME table, https://www.chicagotube.com/products-2/valves-fittings/asme-standard-taper-"
                "pipe-thread-dimensions/, 1/8 to 2; 1/16's E0 and L1 TorqBolt's table, https://torqbolt.com/npt-"
                "threads-national-tapered-pipe-threads-dimensions-specifications, its L2 the standard's formula "
                "(0.8D + 6.8)p, from memory, which every read row obeys); the drills for tapping without a taper "
                "reamer (read: the LBL tap chart, https://bl831.als.lbl.gov/~gmeigs/scripting_help/NPT_tap_size.htm; "
                "1/4 to 2 also Wikipedia's National pipe thread)")
ASME_B1_20_7 = ("ASME B1.20.7 NH (the US garden hose thread, GHT): parallel, the American National 60deg form (ISO 68-1's "
                "basic profile); 3/4-11.5 NH: basic major 1.0725in (the internal thread's least), class 2A's allowance "
                "0.010in (its major at most 1.0625in and pitch diameter 1.006in, against 2B's least 1.016in), 2B's "
                "least minor 0.9595in, taken as the tap drill (read: the Autodesk Fusion forum's table from B1.20.7, "
                "https://forums.autodesk.com/t5/fusion-design-validate-document/garden-hose-threads/m-p/10734181; the "
                "1.0625in OD also JME's chart, https://www.jmesales.com/content/docs/thread.pdf); the fire-hose NH sizes "
                "are not in aicad (no source read)")
ISO_4032 = "ISO 4032 hex nuts: s (across flats) and m max (height) (aicad.fastener's table: aicad help fasteners)"
FDM_FLOOR = ("printed threads below M5 do not hold (Hubs: https://www.hubs.com/knowledge-base/how-assemble-3d-printed-"
             "parts-threaded-fasteners/); M6 and up print reliably (JLC3DP: https://jlc3dp.com/help/article/"
             "3D-Printing-Design-Guideline)")
CLEARANCE = ("[fits] thread: a printed thread's clearance per side, 0.2mm by default, the external thread moved in by "
             "it and the internal one out (the G2a research's measured zero-overlap window; BOSL2's practice)")
# ISO 228-1: size -> (threads per inch, major diameter mm, tap drill mm)
PIPE = {"1/16": (28, 7.723, 6.8), "1/8": (28, 9.728, 8.8), "1/4": (19, 13.157, 11.8), "3/8": (19, 16.662, 15.25),
        "1/2": (14, 20.955, 19.0), "5/8": (14, 22.911, 21.0), "3/4": (14, 26.441, 24.5), "7/8": (14, 30.201, 28.25),
        "1": (11, 33.249, 30.75), "1 1/4": (11, 41.910, 39.5), "1 1/2": (11, 47.803, 45.25), "2": (11, 59.614, 57.0)}
# ISO 7-1: size -> (threads per inch, major diameter at the gauge plane mm, basic gauge length mm, fitting allowance
# in turns, Rc tap drill mm (tapping without a taper reamer), Rp tap drill mm)
ISO7 = {"1/16": (28, 7.723, 4.0, 2.75, 6.4, 6.6), "1/8": (28, 9.728, 4.0, 2.75, 8.4, 8.6),
        "1/4": (19, 13.157, 6.0, 2.75, 11.2, 11.5), "3/8": (19, 16.662, 6.4, 2.75, 14.75, 15.0),
        "1/2": (14, 20.955, 8.2, 2.75, 18.25, 18.5), "3/4": (14, 26.441, 9.5, 2.75, 23.75, 24.0),
        "1": (11, 33.249, 10.4, 2.75, 30.0, 30.2), "1 1/4": (11, 41.910, 12.7, 2.75, 38.5, 39.0),
        "1 1/2": (11, 47.803, 12.7, 2.75, 44.5, 45.0), "2": (11, 59.614, 15.9, 3.25, 56.0, 56.4)}
# ASME B1.20.1: size -> (threads per inch, pipe OD in, E0 in, L1 in, L2 in, tap drill in (without a taper reamer),
# the drill's name)
NPT = {"1/16": (27, 0.3125, 0.27118, 0.160, 0.2611, 0.246, "D"),
       "1/8": (27, 0.405, 0.36351, 0.1615, 0.2639, 0.332, "Q"),
       "1/4": (18, 0.540, 0.47739, 0.2278, 0.4018, 7 / 16, "7/16"),
       "3/8": (18, 0.675, 0.61201, 0.240, 0.4078, 37 / 64, "37/64"),
       "1/2": (14, 0.840, 0.75843, 0.320, 0.5337, 23 / 32, "23/32"),
       "3/4": (14, 1.050, 0.96768, 0.339, 0.5457, 59 / 64, "59/64"),
       "1": (11.5, 1.315, 1.21363, 0.400, 0.6828, 1 + 5 / 32, "1 5/32"),
       "1 1/4": (11.5, 1.660, 1.55713, 0.420, 0.7068, 1.5, "1 1/2"),
       "1 1/2": (11.5, 1.900, 1.79609, 0.420, 0.7235, 1 + 47 / 64, "1 47/64"),
       "2": (11.5, 2.375, 2.26902, 0.436, 0.7565, 2 + 7 / 32, "2 7/32")}
# ASME B1.20.7: size -> (threads per inch, basic major in, class 2A's allowance in, 2B's least minor in)
NH = {"3/4": (11.5, 1.0725, 0.010, 0.9595)}
# ASME B1.1 UNF: size -> (threads per inch, class 2A's allowance in, tap drill in (a 75% thread), the drill's name),
# from memory of the standard's table and the tap charts (Machinery's Handbook): no table was read
UNF = {"1/4": (28, 0.0008, 0.213, "#3"), "5/16": (24, 0.0009, 0.272, "I"), "3/8": (24, 0.0010, 0.332, "Q"),
       "7/16": (20, 0.0011, 25 / 64, "25/64"), "1/2": (20, 0.0011, 29 / 64, "29/64"),
       "9/16": (18, 0.0012, 33 / 64, "33/64"), "5/8": (18, 0.0012, 37 / 64, "37/64"),
       "3/4": (16, 0.0014, 11 / 16, "11/16"), "7/8": (14, 0.0015, 13 / 16, "13/16"), "1": (12, 0.0018, 59 / 64, "59/64")}
TAPER = 1 / 16  # ISO 7-1 and ASME B1.20.1: the taper on diameter
INCH = 25.4  # mm
NPT_DEPTH = 0.8  # h/P, ASME B1.20.1's thread height
WHITWORTH_DEPTH = 0.640327  # h/P, the Whitworth form's basic depth
FLOOR_D = 5.0  # mm: a metric thread under this is refused on FDM
RELIABLE_D = 6.0  # mm: from this up a printed metric thread is reliable; M5 warns
FOOT = 0.05  # mm: the outline runs this far into the core or bore, so the boolean overlaps (bd_warehouse)
HANDS = ("right", "left")
_HAND_SUFFIX = re.compile(r"(.+?)[\s-]*(?:LH|RH)", re.IGNORECASE)
_CLASS_SUFFIX = re.compile(r"(.+?)[\s-]+\d[a-zA-Z]")
_METRIC = re.compile(r"M(\d+(?:\.\d+)?)(?:\s*[xX×]\s*(\d+(?:\.\d+)?))?")
_PIPE = re.compile(r"G\s*(\d+(?:\s+\d+)?(?:/\d+)?)")
_SIZE = r"(\d+(?:\s+\d+)?(?:/\d+)?)"
_ISO7 = re.compile(r"(Rc|Rp|R)\s*" + _SIZE)
_NPT = re.compile(_SIZE + r"(?:\s*-\s*(\d+(?:\.\d+)?))?(?:\s*NPT)?")
_NH = re.compile(_SIZE + r"(?:\s*-\s*(\d+(?:\.\d+)?))?(?:\s*NH)?")
WHITWORTH = ("pipe", "iso7")  # the families of the 55deg Whitworth form
SIXTY = ("metric", "nh", "unified")  # the families of ISO 68-1's basic profile (NH's and UN's American form the same)
SCREWS = ("metric", "unified")  # the families screws come in: a print holds none below M5's diameter
SEALING = ("iso7", "npt")  # the sealing pipe threads: never printed
CALLS = {"iso7": "pipe"}  # a family's constructor, where it is not the family's own name
_UNIFIED = re.compile(r"(\d+-\d+/\d+|\d+/\d+|#?\d+)\s*-\s*(\d+)(?:\s*(UNC|UNF|UNEF|UN))?", re.IGNORECASE)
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


def _printed(process: object, source: str | None) -> bool:
    """Whether a `process` part's threads are printed (`aicad.process.ThreadRules.printed`: FDM's); an unknown process
    is `bad-thread` naming the kinds."""
    kinds = processes()
    if not isinstance(process, str) or process not in kinds:
        raise ThreadError(f"unknown process {value_text(process)} (processes: {process_kinds()})", source=source)
    return kinds[process].threads.printed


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
    """A screw thread (G2a spec §2.1): `thread.metric("M10")`, `thread.trapezoidal("Tr10x2")`, `thread.pipe("G3/4")`,
    `thread.pipe("R3/4")`, `thread.npt("3/4")`, `thread.nh("3/4")`. `family` is `"metric"` (ISO 68-1, 60deg),
    `"trapezoidal"` (ISO 2904, 30deg), `"pipe"` (ISO 228-1, the 55deg Whitworth form), `"iso7"` (ISO 7-1's sealing R,
    Rc and Rp: Whitworth), `"npt"` (ASME B1.20.1, 60deg, height 0.8P) or `"nh"` (ASME B1.20.7's hose thread, ISO
    68-1's 60deg basic profile). Its dimensions are the basic profile's; `form()` gives what a process prints.

    A taper (R, Rc, NPT) has `taper` 1/16 (on diameter; 0 for a parallel thread), and its diameters are the gauge
    plane's: `major_d`, `pitch_d` and `minor_d` there (ISO 7-1's gauge plane; NPT's hand-tight plane, E1), which lies
    `gauge_length` from the small end (ISO 7-1's basic gauge length; NPT's L1). `useful_length` is an external
    taper's least thread (ISO 7-1: the gauge length and the fitting allowance; NPT: L2, the effective thread).
    `sides` is `"external"` (R), `"internal"` (Rc, Rp) or `"both"`; `drill` the tap drill a table gives (None: the
    d - P rule); `size` the nominal size (`"3/4"`)."""

    designation: str
    family: str
    major_d: Quantity
    pitch: Quantity
    hand: str = "right"
    source: str = ""
    taper: float = 0.0
    gauge_length: Quantity | None = None
    useful_length: Quantity | None = None
    drill: Quantity | None = None
    sides: str = "both"
    size: str = ""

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
    def tapered(self) -> bool:
        return self.taper > 0

    @property
    def spelled(self) -> str:
        """Its designation as a call reads it back: a gauge keeps its mark (`"#1-64 UNC"`: 1in is `"1-8 UNC"`)."""
        return f"#{self.designation}" if self.size.startswith("#") else self.designation

    @property
    def call(self) -> str:
        """How it is made: `thread.pipe("R3/4")`, `thread.npt("3/4-14 NPT")`."""
        hand = ', hand="left"' if self.hand == "left" else ""
        return f'thread.{CALLS.get(self.family, self.family)}("{self.spelled}"{hand})'

    def least_length(self, bevel: bool = False) -> float:
        """The shortest `Thread` of it (mm): two pitches, and with `bevel` its two 45deg lead-ins."""
        return 2 * self.pitch.value + (2 * self.depth.value if bevel else 0.0)

    @property
    def thread_angle(self) -> Quantity:
        return (55.0 if self.family in WHITWORTH else 30.0 if self.family == "trapezoidal" else 60.0) * deg

    @property
    def flank_angle(self) -> Quantity:
        """Half the thread angle: each flank's angle from the radial line (30deg metric, 15deg Tr)."""
        return self.thread_angle / 2

    @property
    def depth(self) -> Quantity:
        """The basic thread depth: 5H/8 (metric and NH, H = 0.866P), P/2 (Tr), 0.640327P (G, R, Rc, Rp: Whitworth),
        0.8P (NPT)."""
        p = self.pitch.value
        if self.family in WHITWORTH:
            return WHITWORTH_DEPTH * p * mm
        if self.family == "npt":
            return NPT_DEPTH * p * mm
        return (5 / 8 * math.sqrt(3) / 2 * p if self.family in SIXTY else p / 2) * mm

    @property
    def pitch_d(self) -> Quantity:
        """d2: d - 0.6495P (metric and NH, d - 3H/4), d - P/2 (Tr), d - h (Whitworth and NPT: the pitch line halves
        the height); a taper's at its gauge plane."""
        d, p = self.major_d.value, self.pitch.value
        if self.family in WHITWORTH or self.family == "npt":
            return self.major_d - self.depth
        return (d - 3 / 4 * math.sqrt(3) / 2 * p if self.family in SIXTY else d - p / 2) * mm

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
    def small_d(self) -> Quantity:
        """A taper's major diameter at its small end (the pipe's end): `gauge_length` short of the gauge plane, 1:16;
        a parallel thread's major diameter."""
        if not self.tapered:
            return self.major_d
        return self.major_d - self.gauge_length * self.taper

    @property
    def e0(self) -> Quantity:
        """The pitch diameter at the small end (NPT's E0; an R's at its pipe end)."""
        return self.pitch_d - (self.gauge_length * self.taper if self.tapered else 0 * mm)

    def major_at(self, s: float) -> float:
        """A taper's major diameter (mm) `s` mm from its small end, toward its large end, 1:16."""
        return self.small_d.value + s * self.taper

    @property
    def tap_drill(self) -> Quantity:
        """The drill a machined internal thread is tapped in: d - P (metric and Tr, the usual rule), ISO 228-1's
        table for a G thread (G3/4 24.5mm), ISO 7-1's Rc and Rp and NPT's tables (Rc and NPT: the drill for tapping
        without a taper reamer), NH's least minor diameter."""
        if self.drill is not None:
            return self.drill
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
        c = (math.sqrt(3) / 8 if self.family in SIXTY else WHITWORTH_DEPTH / 2 if self.family in WHITWORTH else
             NPT_DEPTH / 2 if self.family == "npt" else 1 / 4)
        return math.ceil(2 * FOOT * t / (0.5 - 2 * c * t) * 100 - 1e-9) / 100

    def check_foot(self, source: str | None = None) -> None:
        """Refuse a pitch so fine that the foot reaches the next turn (`bad-thread`). An NPT is never swept (a taper
        is drawn as its cone, its tapped hole cosmetic), and its 0.8P height leaves no room for a foot, so it passes."""
        if self.family == "npt":
            return
        if self.foot_width() >= self.pitch.value - 1e-12:
            raise ThreadError(f"{self.designation}: the pitch is too fine to draw: the {FOOT:g}mm foot would reach "
                              f"the next turn (the outline is {self.foot_width():.3f}mm wide at its foot on a "
                              f"{self.pitch.value:g}mm pitch); use a pitch of {self.min_pitch():g}mm or more",
                              source=source)

    def clearance(self, *, process: str, profile: Profile | None = None) -> Quantity:
        """The clearance per side `form()` applies to a `process` part's thread: `[fits] thread` where its threads are
        printed (FDM: `aicad.process.ThreadRules.printed`), else 0mm."""
        return thread_clearance_for(profile) if _printed(process, caller_source()) else 0 * mm

    def form(self, external: bool = True, *, process: str, profile: Profile | None = None) -> ThreadForm:
        """The thread a `process` part gets (G2a spec §2.1): where its threads are printed (FDM:
        `aicad.process.ThreadRules.printed`) the basic outline moved `[fits] thread` in (external) or out (internal), a
        screw's thread below M5's diameter refused (`bad-thread`) and M5 warned; elsewhere the basic outline and the tolerance
        class for the drawing (6g/6H metric, 7e/7H Tr, typical)."""
        source = caller_source()
        self.check_foot(source)
        p = profile if profile is not None else active_profile()
        printed = _printed(process, source)
        d = self.major_d.value
        if printed and self.family in SEALING:
            what = "a taper" if self.tapered else "an Rp, the parallel socket of a sealing R"
            raise ThreadError(f"{self.label} is a sealing pipe thread ({what}): it seals metal to metal on its "
                              f"flanks and sealant, which a print does not hold, so aicad does not print it; on a "
                              f"print use a G thread sealed by an O-ring or a flat gasket "
                              f'(thread.pipe("G{self.size}"), aicad help fluid), or a brass threaded insert, or make '
                              f'the part machined (process = "cnc")', source=source)
        if printed and self.family in SCREWS and d < FLOOR_D - 1e-9:
            raise ThreadError(f"{self.label}: printed threads below M5 do not hold; use hole.insert(...) or a pilot "
                              f"(hole.pilot(...)) for a screw into a print, and buy the screw", source=source)
        c = self.clearance(process=process, profile=p).value
        shift = -c if external else c
        big = d / 2
        foot = big - self.depth.value - FOOT
        if external and foot - c <= 0:
            raise ThreadError(f"{self.label}: a clearance of {c:g}mm ([fits] thread) leaves no core: the outline's "
                              f"foot would reach the axis; use under {foot:g}mm", source=source)
        points = ((foot + shift, -self.half_width(foot)), (big + shift, -self.half_width(big)),
                  (big + shift, self.half_width(big)), (foot + shift, self.half_width(foot)))
        if printed:
            tolerance = None
        elif self.family == "metric":
            tolerance = "6g" if external else "6H"
        elif self.family == "pipe":
            tolerance = "A" if external else None  # ISO 228-1: class A (or B) outside, one class inside
        elif self.family in SEALING:
            tolerance = None  # ISO 7-1 and ASME B1.20.1: no class, gauged at the gauge plane (+/- 1 turn)
        elif self.family in ("nh", "unified"):
            tolerance = "2A" if external else "2B"  # ASME B1.20.7's and B1.1's usual class pair
        else:
            tolerance = "7e" if external else "7H"
        warning = (f"{self.label} prints, but M6 and up print reliably ({FDM_FLOOR})"
                   if printed and self.family in SCREWS and d < RELIABLE_D - 1e-9 else None)
        return ThreadForm(self, external, big + shift, big - self.depth.value + shift, c, points, tolerance, warning)

    def profile(self, external: bool = True, *, process: str, profile: Profile | None = None) -> Sketch:
        """`form(...).sketch`: the outline for a `HelicalSweep`, for a `process` part (`thread.metric("M8").profile(
        process="cnc")`)."""
        return self.form(external, process=process, profile=profile).sketch

    def to_plain(self) -> dict:
        out = {"designation": self.designation, "family": self.family, "major_d": self.major_d.to_plain(),
               "pitch": self.pitch.to_plain(), "hand": self.hand}
        if self.tapered:
            out.update(taper=self.taper, gauge_length=self.gauge_length.to_plain(),
                       useful_length=self.useful_length.to_plain())
        return out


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
        size = f"M{d:g}"
        try:
            pitch = fastener_threads.coarse_pitch(size)
        except AicadError:
            sizes = ", ".join(fastener_threads.metric_sizes())
            fine = 1 if d >= 3 else max(0.05, math.floor(d / 4 / 0.05 + 1e-9) * 0.05)
            raise ThreadError(f"M{d:g} has no coarse pitch in ISO 261 ({sizes}): give it, "
                              f'thread.metric("M{d:g}x{fine:g}")', source=source) from None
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
    """A pipe thread: ISO 228-1's parallel `"G3/4"` (BSPP: hose taps and fittings, sealed by a gasket or an O-ring;
    the 55deg Whitworth form), G1/16 to G2; ISO 7-1's sealing threads of the same form and gauge-plane diameters,
    `"R3/4"` (external, taper 1:16 on diameter), `"Rc3/4"` (internal taper) and `"Rp3/4"` (internal parallel), each
    mating an R, R1/16 to R2. An NPT (`"3/4-14 NPT"`) or NH (`"3/4-11.5 NH"`) name is `thread.npt` or
    `thread.nh`'s."""
    source = caller_source()
    _hand(hand, source)
    text = name.strip() if isinstance(name, str) else None
    if text is not None and text.upper().endswith("NPT"):
        return _npt(text, hand, source)
    if text is not None and text.upper().endswith("NH"):
        return _nh(text, hand, source)
    m = None if text is None else _ISO7.fullmatch(text)
    if m is not None:
        return _iso7(m.group(1), " ".join(m.group(2).split()), name, hand, source)
    m = None if text is None else _PIPE.fullmatch(text)
    size = None if m is None else " ".join(m.group(1).split())
    if size not in PIPE:
        sizes = ", ".join(f"G{k}" for k in PIPE)
        raise ThreadError(f"a pipe thread is named like \"G3/4\" (ISO 228-1: {sizes}), \"R3/4\", \"Rc3/4\" or "
                          f"\"Rp3/4\" (ISO 7-1: R1/16 to R2) or \"3/4-14 NPT\", got {value_text(name)}"
                          f"{_name_hint(name, _PIPE)}", source=source)
    tpi, d, _ = PIPE[size]
    spec = ThreadSpec(f"G{size}", "pipe", d * mm, round(25.4 / tpi, 6) * mm, hand, ISO_228_1, size=size)
    spec.check_foot(source)
    return spec


def _iso7(kind: str, size: str, name, hand: str, source) -> ThreadSpec:
    """ISO 7-1's `kind` (R, Rc, Rp) of `size`."""
    if size not in ISO7:
        sizes = ", ".join(f"{kind}{k}" for k in ISO7)
        raise ThreadError(f"a sealing pipe thread is named like \"{kind}3/4\" (ISO 7-1: {sizes}), got "
                          f"{value_text(name)}", source=source)
    tpi, d, gauge, turns, rc, rp = ISO7[size]
    pitch = round(INCH / tpi, 6)
    useful = round(gauge + turns * pitch, 1)  # ISO 7-1's least useful thread for the basic gauge length
    spec = ThreadSpec(f"{kind}{size}", "iso7", d * mm, pitch * mm, hand, ISO_7_1,
                      taper=0.0 if kind == "Rp" else TAPER, gauge_length=gauge * mm, useful_length=useful * mm,
                      drill=None if kind == "R" else (rc if kind == "Rc" else rp) * mm,
                      sides="external" if kind == "R" else "internal", size=size)
    spec.check_foot(source)
    return spec


def _tpi_text(tpi: float) -> str:
    return f"{tpi:g}"


def _npt(name, hand: str, source) -> ThreadSpec:
    m = _NPT.fullmatch(name.strip()) if isinstance(name, str) else None
    size = None if m is None else " ".join(m.group(1).split())
    if size not in NPT:
        sizes = ", ".join(f"{k}-{_tpi_text(v[0])}" for k, v in NPT.items())
        raise ThreadError(f'an NPT thread is named like "3/4-14 NPT" or "3/4" (ASME B1.20.1: {sizes} NPT), got '
                          f"{value_text(name)}", source=source)
    tpi, _, e0, l1, l2, drill, _ = NPT[size]
    if m.group(2) is not None and float(m.group(2)) != tpi:
        raise ThreadError(f"{size} NPT has {_tpi_text(tpi)} threads per inch (ASME B1.20.1), not {m.group(2)}: "
                          f'"{size}-{_tpi_text(tpi)} NPT"', source=source)
    pitch = INCH / tpi
    # the hand-tight plane's diameters: E1 = E0 + L1/16, the major a thread height over it
    major = (e0 + l1 * TAPER) * INCH + NPT_DEPTH * pitch
    spec = ThreadSpec(f"{size}-{_tpi_text(tpi)} NPT", "npt", round(major, 6) * mm, round(pitch, 6) * mm, hand,
                      ASME_B1_20_1, taper=TAPER, gauge_length=round(l1 * INCH, 6) * mm,
                      useful_length=round(l2 * INCH, 6) * mm, drill=round(drill * INCH, 6) * mm, size=size)
    spec.check_foot(source)
    return spec


def _nh(name, hand: str, source) -> ThreadSpec:
    m = _NH.fullmatch(name.strip()) if isinstance(name, str) else None
    size = None if m is None else " ".join(m.group(1).split())
    if size not in NH:
        sizes = ", ".join(f"{k}-{_tpi_text(v[0])} NH" for k, v in NH.items())
        raise ThreadError(f'a hose thread is named like "3/4-11.5 NH" or "3/4" (ASME B1.20.7: {sizes}, the garden '
                          f"hose thread; the fire-hose sizes are not in aicad), got {value_text(name)}", source=source)
    tpi, major, _, minor = NH[size]
    if m.group(2) is not None and float(m.group(2)) != tpi:
        raise ThreadError(f"{size} NH has {_tpi_text(tpi)} threads per inch (ASME B1.20.7), not {m.group(2)}: "
                          f'"{size}-{_tpi_text(tpi)} NH"', source=source)
    spec = ThreadSpec(f"{size}-{_tpi_text(tpi)} NH", "nh", round(major * INCH, 6) * mm, round(INCH / tpi, 6) * mm,
                      hand, f"{ASME_B1_20_7}; {ISO_68_1}", drill=round(minor * INCH, 6) * mm, size=size)
    spec.check_foot(source)
    return spec


def npt(name: str, hand: str = "right") -> ThreadSpec:
    """An NPT thread (ASME B1.20.1, the US taper pipe thread): `"3/4"` or `"3/4-14 NPT"`, 1/16 to 2: 60deg, taper
    1:16 on diameter, thread height 0.8P; E0 (`e0`), L1 (`gauge_length`, the hand-tight engagement, whose plane
    holds `major_d` and `pitch_d`, E1) and L2 (`useful_length`); the tap drill for tapping without a taper reamer."""
    source = caller_source()
    _hand(hand, source)
    return _npt(name, hand, source)


def nh(name: str, hand: str = "right") -> ThreadSpec:
    """The US garden hose thread (ASME B1.20.7, GHT): `"3/4"` or `"3/4-11.5 NH"`, parallel, the American National
    60deg form (ISO 68-1's basic profile), class 2A outside (0.010in allowance) and 2B inside. Modelled like a metric
    thread (printed too: its 2.2mm pitch prints)."""
    source = caller_source()
    _hand(hand, source)
    return _nh(name, hand, source)


TAPER_NOTE = {"iso7": "ISO 7-1's basic gauge length, the least a sealing R engages",
              "npt": "L1, the hand-tight engagement (ASME B1.20.1)"}
GAUGED = {"iso7": "gauged at the gauge plane, +/-1 turn, by ISO 7-2's plug and ring gauges",
          "npt": "gauged at the hand-tight plane, +/-1 turn, by ASME B1.20.1's L1 plug and ring gauges"}


def mate_fault(screw: ThreadSpec, nut: ThreadSpec) -> str | None:
    """Why `screw` (an external thread) does not mate `nut` (an internal one), or None: one hand, one size, and
    one thread, except ISO 7-1's R, which mates an Rc or an Rp of its size (never a G: ISO 7-1's R seals on its taper,
    a G takes a G and a gasket) and never an NPT (55deg against 60deg, and other pitches)."""
    if screw.sides == "internal":
        return (f"{screw.label} is an internal thread (ISO 7-1's {screw.designation[:2]}): the screw is an R, "
                f'thread.pipe("R{screw.size}")')
    if nut.sides == "external":
        return f'{nut.label} is an external thread: the nut is an Rc or an Rp, thread.pipe("Rc{nut.size}")'
    families = {screw.family, nut.family}
    if families == {"iso7", "npt"}:
        return (f"{screw.label} and {nut.label} do not mate: ISO 7-1 is the 55deg Whitworth form, NPT 60deg, at other "
                f"pitches; give both one standard")
    if screw.family == "iso7" and nut.family == "pipe":
        return (f"{screw.label} into {nut.label}: ISO 7-1's R mates an Rc or an Rp (it seals on its taper); a G thread "
                f'takes a G and a gasket or O-ring: make the nut thread.pipe("Rp{screw.size}") or the screw '
                f'thread.pipe("G{screw.size}")')
    if screw.family == "iso7" and nut.family == "iso7":
        if (screw.size, screw.hand) == (nut.size, nut.hand):
            return None
        return (f"the screw is {screw.label} and the nut {nut.label}: they mate only on one size and hand; give the "
                f"nut Rc{screw.size} or Rp{screw.size}")
    if (screw.designation, screw.hand) != (nut.designation, nut.hand):
        return f"the screw is {screw.label} and the nut {nut.label}: they mate only on one thread; give both {screw.label}"
    return None


def thread_of(bolt) -> ThreadSpec:
    """A `Bolt`'s thread, judged from its data and never its name: metric when they are a metric size (d in tenths of a
    mm, a pitch in 0.05mm steps, as `hole.designation` judges, which this asks), unified when ASME B1.1 lists its d at
    its pitch; any other, or a part that is no threaded bolt, is `bad-thread`."""
    from aicad.catalog import Bolt
    from aicad.hole.make import designation  # here: aicad.hole will import this package

    source = caller_source()
    name = getattr(bolt, "name", None) or value_text(bolt)
    threaded = isinstance(bolt, Bolt) and bolt.pitch is not None
    inch = fastener_threads.unified_of(bolt.d.value, bolt.pitch.value) if threaded else None
    if inch is not None:
        return unified("{}-{}".format(*inch))
    if not threaded or _METRIC.fullmatch(designation(bolt)) is None:
        raise ThreadError(f"{name} is not a metric or unified thread, the threads a screw has here (ISO 261, ASME "
                          f"B1.1); use hole.insert(...) or a pilot", source=source)
    spec = ThreadSpec(designation(bolt), "metric", bolt.d, bolt.pitch, "right", f"{ISO_68_1}; {ISO_262}")
    spec.check_foot(source)
    return spec


def nut_hex(t: ThreadSpec) -> NutHex:
    """ISO 4032's hex nut for `t` (M1.6 to M64; an inch thread's ASME B18.2.2 or machine screw nut): its outline
    across flats and its height, for a printed nut."""

    source = caller_source()
    size = (f"M{t.major_d.value:g}" if t.family == "metric" else t.size if t.family == "unified" else None)
    try:
        if size is None:
            raise fastener.FastenerError(f"{t.label} is no screw thread")
        spec = fastener.nut(size if t.family == "metric" else f"{size}-{round(INCH / t.pitch.value):g}")
    except fastener.FastenerError as err:
        sizes = ", ".join(fastener.sizes("ISO 4032"))
        raise ThreadError(f"ISO 4032 lists metric nuts ({sizes}); for {t.label} give the nut's size yourself "
                          f"({err.message})", source=source) from None
    return NutHex(spec.s.value * mm, spec.m.value * mm, f"{spec.standard} hex nuts: s and m ({spec.source})")


def unified_allowance(d: float, p: float) -> float:
    """ASME B1.1's class 2A allowance (in) on the pitch diameter of a d-inch thread at pitch p in: 0.300 of class 2A's
    pitch diameter tolerance, Td2 = 0.0015 d^(1/3) + 0.0015 sqrt(LE) + 0.015 p^(2/3) at the length of engagement
    LE = 9p (from memory of the standard's formulas: within 0.00025in of the UNF table's rows, 0.0015in at 3/4-16
    against its 0.0014)."""
    return 0.300 * (0.0015 * d ** (1 / 3) + 0.0015 * math.sqrt(9 * p) + 0.015 * p ** (2 / 3))


def unified(name: str, hand: str = "right") -> ThreadSpec:
    """A unified inch thread (ASME B1.1): `"1/4-20"` (UNC), `"1/4-28"` (UNF), `"#10-32"`, `"1-1/2-6 UNC"`: ISO 68-1's
    60deg basic profile at 25.4/tpi, modelled and printed like a metric thread; class 2A on the drawing. A UNF size
    alone (`"3/4"`, 1/4 to 1) is its fine thread (`UNF`'s rows: 3/4-16 UNF, a spin-on oil filter's), whose tap drill
    is the table's 75% thread (11/16in); another size's is d - P."""

    source = caller_source()
    _hand(hand, source)
    if isinstance(name, str) and name.strip() in UNF:
        name = f"{name.strip()}-{UNF[name.strip()][0]} UNF"
    m = _UNIFIED.fullmatch(name.strip()) if isinstance(name, str) else None
    if m is None:
        raise ThreadError(f'a unified thread is named like "1/4-20", "#10-32" or "1-1/2-6 UNC", got '
                          f"{value_text(name)}", source=source)
    size, tpi = fastener_threads.unified_size(m.group(1)), int(m.group(2))
    try:
        coarse, fines = fastener_threads.pitches(size)
    except AicadError as err:
        raise ThreadError(f"{name}: {err.message}", source=source) from None
    series = "UNC" if tpi == coarse else "UNF" if tpi in fines else None
    if series is None:
        listed = ", ".join(f"{x:g}" for x in (coarse, *fines) if x)
        raise ThreadError(f"{name}: ASME B1.1 gives {size} {listed} threads per inch", source=source)
    d = fastener_threads.d_of(size)
    row = UNF.get(size) if series == "UNF" else None
    drill = None if row is None else round(row[2] * INCH, 6) * mm
    spec = ThreadSpec(f"{size.lstrip('#')}-{tpi} {series}", "unified", round(d, 6) * mm, round(INCH / tpi, 6) * mm, hand,
                      f"{ISO_68_1}; {ASME_B1_1}", drill=drill, size=size)
    spec.check_foot(source)
    return spec


def note_profile_reads(profile: Profile | None = None) -> None:
    """Read the profile fields a thread's evaluation uses (`[fits] thread`, the process), so a part recording one
    holds them in its cache key (`aicad.cache`), as a spec hole does."""
    p = profile if profile is not None else active_profile()
    p.thread_clearance, p.process  # noqa: B018 (the reads are the point)
    note_inherited("process")
