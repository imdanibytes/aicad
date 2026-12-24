"""Springs as members (engine spec §2.4, E4): an extension spring hooked between two ports (`ExtensionSpring`, its
`ExtensionSpec` EN 13906-2's cold-coiled, close-wound round-wire spring with initial tension and a loop at each end)
and a compression spring between two (`SpringBetween`, its spec `mech.CompressionSpring`). Each is a part the kernel
draws between its ports as placed and re-solves at every pose a sweep moves either end to (`aicad.mechanism.member`):
`mech.turns_ok` sweeps its stretched or squeezed shape, `mech.springs_ok` reads its force and stresses at every pose
against its limits. Pure Python: never imports OCP or aicad.kernel.

An extension spring (EN 13906-2; Shigley's §10-11 where the standard was not read):

- rate R = G d^4 / (8 D^3 n); force F = F0 + R (L - L0) at a length L (inside its loops) past its free length L0;
  under L0 it is slack (its coils closed, nothing pulls): a limit.
- the body: close wound, L_K = (n + 1) d; L0 = L_K + 2 L_H, L_H a loop's inside length from the body (a full
  machine loop, "German": D_i; a half loop 0.65 D_i).
- the body's corrected shear stress tau_k = k 8 F D / (pi d^3), Bergstrasser's k = (w + 0.5)/(w - 0.75), against
  0.45 Rm (static; music wire, Shigley's Table 10-7: austenitic stainless 0.35 Rm).
- a loop's bending where it leaves the body's line (Wahl's curved beam at the loop's radius, D/2): sigma = F (K1 16 D
  / (pi d^3) + 4 / (pi d^2)), K1 = (4 C1^2 - C1 - 1) / (4 C1 (C1 - 1)), C1 = D / d, against 0.75 Rm (stainless 0.55);
  its torsion at the bend into the loop, tau = K2 8 F D / (pi d^3), K2 = (4 C2 - 1) / (4 C2 - 4), C2 = 2 r2 / d at a
  bend radius r2 = 2 d, against 0.40 Rm (stainless 0.30).
- the initial tension's uncorrected stress tau_0 = 8 F0 D / (pi d^3) within what a coiler puts in: Shigley's
  preferred band 231 / exp(0.105 w) +- 6.9 (4 - (w - 3) / 6.5) MPa.
- its longest length L_n: where the first stress limit is reached (or `longest=`, a maker's or a stop's, if shorter)."""
import math
from dataclasses import dataclass
from typing import ClassVar

from aicad.cards._core import Source
from aicad.core.declaration import Declaration, Measured
from aicad.core.graph import ModelError
from aicad.core.part import Part, Port, port_origin
from aicad.core.units import Quantity, is_number, mm, require, value_text
from aicad.errors import caller_source
from aicad.checks import declares
from aicad.mechanism.moving import sweep_units
from aicad.checks import check_of
from aicad import materials as registry
from aicad.kits.mech.spring import EN_10270, WIRES, CompressionSpring, SpringError
from aicad.kits.mech.swing import Follower
from aicad.mechanism import Mech, MechanismError
from aicad.mechanism.member import MemberEnd, Limit, MemberState, Hoop, Bar, line, pulls, reach_of
from aicad.run_context import checking_part as _CHECKING
from aicad.traits import has

# per wire: the allowed static stresses, of Rm, in the body's corrected shear, a loop's bending and its torsion at its
# bend (Shigley's Table 10-7: cold-drawn and music wire 45%, 75%, 40%; austenitic stainless 35%, 55%, 30%)
ALLOWED = {"music_wire": (0.45, 0.75, 0.40), "stainless_302": (0.35, 0.55, 0.30)}
PUSH = 0.5  # a compression spring at its shortest: of Rm (`spring.STATIC`)
LOOPS = {"full": 1.0, "half": 0.65}  # a loop's inside length L_H, of the coil's inside diameter D_i
GAP = 1e-3  # mm: a drawn loop ends this short of the coil, so its solids never overlap (a boolean reads them apart)
BEND_RADIUS = 2.0  # r2 / d: the bend from the body into a loop
INDEX = (4.0, 20.0)  # EN 13906-2's spring index w = D/d
EN_13906_2 = Source("EN 13906-2:2013, cylindrical helical extension springs", "rate G d^4 / (8 D^3 n); F = F0 + R (L - "
                    "L0); close wound body L_K = (n + 1) d; a German (full) loop's inside length 0.8 to 1.1 D_i, a half "
                    "loop's 0.55 to 0.8 D_i; the body's corrected stress against 0.45 Rm; an index of 4 to 20", "typical",
                    note="aicad's reading: the standard's text was not opened here (2026-11-14); the rate and the force "
                         "line are the textbook ones (Shigley 10-39 to 10-44 agree), the loop lengths taken at 1.0 and "
                         "0.65 D_i, the middles of the ranges remembered; Bergstrasser's k as for compression springs")
SHIGLEY_HOOKS = Source("Shigley's Mechanical Engineering Design, 10th ed., §10-11 (extension springs)", "a loop's "
                       "bending sigma_A = F (K_A 16 D / (pi d^3) + 4 / (pi d^2)), K_A = (4 C1^2 - C1 - 1)/(4 C1 (C1 - 1)), "
                       "C1 = 2 r1 / d; its torsion tau_B = K_B 8 F D / (pi d^3), K_B = (4 C2 - 1)/(4 C2 - 4), C2 = 2 r2 "
                       "/ d; static limits (Table 10-7) 45% Sut in the body's torsion, 40% at the end, 75% in "
                       "bending (cold-drawn and music wire; austenitic stainless 35%, 30%, 55%); initial tension's preferred band 231/exp(0.105 C) +- 6.9 (4 - (C - 3)/6.5) MPa",
                       "typical", note="taken for EN 13906-2's loop formulas, which were not read; r1 the coil's "
                                       "radius (a machine loop), r2 = 2d (Shigley's least, C2 = 4)")


def _number(value, what: str, source, *, least: float = 0.0) -> float:
    if not is_number(value) or value < least:
        raise SpringError(f"{what}: expected a number, at least {least:g}, got {value_text(value)}", source=source)
    return float(value)


@dataclass(frozen=True, init=False)
class ExtensionSpec:
    """`ExtensionSpec(d, D, active, *, initial=None, initial_stress=None, free=None, loops="full",
    material="music_wire", longest=None)`: an extension spring of round wire `d`, mean coil diameter `D`, `active`
    coils, close wound, pulling `initial` (a force, F0) before it stretches (or `initial_stress`, tau_0 MPa, its
    uncorrected stress), a loop at each end (`loops`: "full", a German machine loop, or "half"), its free length L0
    inside the loops `free` (default L_K + 2 L_H) and wire `material` ("music_wire", EN 10270-1 DH; "stainless_302",
    EN 10270-3 1.4310). `longest` a maker's or a stop's longest length, if shorter than its stresses allow. `rate`,
    `force(L)`, `stress(L)`, `hook_bending(L)`, `hook_torsion(L)`, `longest`, `limits(L)`; `checks()` its own."""

    kind: ClassVar[str] = "spring"

    d: Quantity
    D: Quantity
    active: float
    initial: Quantity
    free: Quantity
    loops: str
    material: str
    stop: Quantity | None

    def __init__(self, d, D, active, *, initial=None, initial_stress=None, free=None, loops: str = "full",
                 material: str = "music_wire", longest=None):
        source = caller_source()
        d = require(d, "length", "ExtensionSpec d", source)
        D = require(D, "length", "ExtensionSpec D", source)
        active = _number(active, "ExtensionSpec active coils", source, least=1.0)
        if material not in WIRES:
            raise SpringError(f"spring wire is one of {', '.join(WIRES)}, got {value_text(material)}", source=source)
        if loops not in LOOPS:
            raise SpringError(f"an extension spring's loops are {' or '.join(map(repr, LOOPS))}, got "
                              f"{value_text(loops)}", source=source)
        if not 0 < d.value < D.value:
            raise SpringError(f"a spring's wire ({d}) is thinner than its mean diameter ({D})", source=source)
        if (initial is None) == (initial_stress is None):
            raise SpringError("ExtensionSpec takes its initial tension as a force (initial=6*N) or its uncorrected "
                              "stress (initial_stress=110, MPa): one of them", source=source)
        if initial is None:
            tau = _number(initial_stress, "ExtensionSpec initial_stress (MPa)", source)
            initial = math.pi * d.value ** 3 * tau / (8 * D.value) * Quantity(1.0, "force")
        initial = require(initial, "force", "ExtensionSpec initial", source)
        if initial.value < 0:
            raise SpringError(f"an extension spring's initial tension is 0N or more, got {initial}", source=source)
        body = (active + 1) * d.value
        hooks = 2 * LOOPS[loops] * (D.value - d.value)
        if free is None:
            free = (body + hooks) * mm
        free = require(free, "length", "ExtensionSpec free", source)
        if not free.value > body:
            raise SpringError(f"the free length {free} (inside its loops) is not over its close-wound body's "
                              f"{body:g}mm ((n + 1) d): more room for its loops, or fewer coils", source=source)
        if longest is not None:
            longest = require(longest, "length", "ExtensionSpec longest", source)
            if not longest.value > free.value:
                raise SpringError(f"longest {longest} is not past the free length {free}", source=source)
        for k, v in (("d", d), ("D", D), ("active", active), ("initial", initial), ("free", free), ("loops", loops),
                     ("material", material), ("stop", longest)):
            object.__setattr__(self, k, v)

    # --- its values ---------------------------------------------------------------------------------------------

    @property
    def index(self) -> float:
        return self.D.value / self.d.value

    @property
    def outside_d(self) -> Quantity:
        return self.D + self.d

    @property
    def inside_d(self) -> Quantity:
        return self.D - self.d

    @property
    def body(self) -> Quantity:
        """L_K: the close-wound body's length, (n + 1) d."""
        return (self.active + 1) * self.d

    @property
    def loop(self) -> Quantity:
        """L_H: a loop's inside length from the body ((L0 - L_K) / 2)."""
        return (self.free - self.body) / 2

    @property
    def loop_bore(self) -> Quantity:
        """A loop's inside diameter as drawn, L_H - d: its ring ends where the coil starts (a pin goes through it)."""
        return self.loop - self.d

    @property
    def allowed(self) -> tuple:
        """The allowed static stresses (MPa): the body's corrected shear, a loop's bending, its torsion (`ALLOWED`
        of its wire's Rm)."""
        return tuple(f * self.Rm for f in ALLOWED[self.material])

    @property
    def G(self) -> float:
        return WIRES[self.material][0]

    @property
    def Rm(self) -> float:
        """The wire's least tensile strength (MPa) at its diameter (`EN_10270`)."""
        _, _, a, b, _ = WIRES[self.material]
        return a - b * math.log(self.d.value)

    @property
    def rate(self) -> Quantity:
        """G d^4 / (8 D^3 n), N/mm."""
        return self.G * self.d.value ** 4 / (8 * self.D.value ** 3 * self.active) * Quantity(1.0, "stiffness")

    @property
    def k(self) -> float:
        """Bergstrasser's stress correction (w + 0.5)/(w - 0.75)."""
        w = self.index
        return (w + 0.5) / (w - 0.75)

    def _f(self, L: float) -> float:
        return 0.0 if L < self.free.value else self.initial.value + self.rate.value * (L - self.free.value)

    def force(self, length) -> Quantity:
        """Its pull (N) at `length` inside its loops: F0 + R (L - L0) past L0, 0 under it (slack)."""
        L = require(length, "length", "ExtensionSpec.force length", caller_source())
        return self._f(L.value) * Quantity(1.0, "force")

    def length_at(self, force) -> Quantity:
        """The length (mm) at which it pulls `force` (at least F0)."""
        F = require(force, "force", "ExtensionSpec.length_at force", caller_source())
        return (self.free.value + max(F.value - self.initial.value, 0.0) / self.rate.value) * mm

    def _per_newton(self) -> tuple:
        """MPa per N: the body's corrected shear, a loop's bending, its torsion at the bend."""
        d, D = self.d.value, self.D.value
        c1 = D / d
        k1 = (4 * c1 * c1 - c1 - 1) / (4 * c1 * (c1 - 1))
        c2 = 2 * BEND_RADIUS
        k2 = (4 * c2 - 1) / (4 * c2 - 4)
        return (self.k * 8 * D / (math.pi * d ** 3), k1 * 16 * D / (math.pi * d ** 3) + 4 / (math.pi * d ** 2),
                k2 * 8 * D / (math.pi * d ** 3))

    def stress(self, length) -> float:
        """The body's corrected shear stress (MPa) at `length`."""
        return self._per_newton()[0] * self.force(length).value

    def hook_bending(self, length) -> float:
        """A loop's bending stress (MPa) at `length`."""
        return self._per_newton()[1] * self.force(length).value

    def hook_torsion(self, length) -> float:
        """A loop's torsion stress at its bend (MPa) at `length`."""
        return self._per_newton()[2] * self.force(length).value

    @property
    def initial_stress(self) -> float:
        """tau_0 = 8 F0 D / (pi d^3), MPa (uncorrected, as coilers quote it)."""
        return 8 * self.initial.value * self.D.value / (math.pi * self.d.value ** 3)

    @property
    def initial_band(self) -> tuple:
        """The preferred band of tau_0 (MPa) at its index (`SHIGLEY_HOOKS`)."""
        w = self.index
        mid, half = 231.0 / math.exp(0.105 * w), 6.9 * (4 - (w - 3) / 6.5)
        return mid - abs(half), mid + abs(half)

    @property
    def strongest(self) -> float:
        """The pull (N) at which its first stress limit is reached."""
        return min(top / per for top, per in zip(self.allowed, self._per_newton()))

    @property
    def longest(self) -> Quantity:
        """L_n: the length at which its first stress limit is reached, or `longest=` if shorter."""
        by_stress = self.free.value + (self.strongest - self.initial.value) / self.rate.value
        return min(by_stress, self.stop.value if self.stop is not None else math.inf) * mm

    @property
    def name(self) -> str:
        return (f"extension spring d {self.d.value:g} x D {self.D.value:g} x {self.active:g} coils, L0 "
                f"{self.free.value:.4g}mm, F0 {self.initial.value:.3g}N, {self.material}")

    def __str__(self) -> str:
        return self.name

    # --- a pose's limits ----------------------------------------------------------------------------------------

    def limits(self, length: float) -> tuple:
        """Each `Limit` at `length` (mm inside its loops): stretched past L0 (never slack), the body's corrected
        shear, a loop's bending and torsion against their parts of Rm, within L_n."""
        L, L0, rm = float(length), self.free.value, self.Rm
        F = self._f(L)
        body, bend, twist = (per * F for per in self._per_newton())
        (a_body, a_bend, a_twist), (f_body, f_bend, f_twist) = self.allowed, ALLOWED[self.material]
        wire = f"{self.material} at Ø{self.d.value:g}, Rm {rm:.0f}MPa"
        return (
            Limit("stretched", L >= L0 - 1e-9, f"{L:.2f}mm", f">= {L0:.2f}mm (L0: never slack)",
                  fix="anchor its ends further apart, or a shorter spring", note=EN_13906_2.title),
            Limit("body stress", body <= a_body + 1e-9, f"{body:.0f}MPa at {F:.1f}N",
                  f"<= {a_body:.0f}MPa ({f_body:.2f} Rm, {wire})", fix="a thicker wire, more coils or a shorter stretch",
                  note=EN_13906_2.title),
            Limit("loop bending", bend <= a_bend + 1e-9, f"{bend:.0f}MPa", f"<= {a_bend:.0f}MPa ({f_bend:.2f} Rm)",
                  fix="a thicker wire or a smaller index", note=SHIGLEY_HOOKS.title),
            Limit("loop torsion", twist <= a_twist + 1e-9, f"{twist:.0f}MPa", f"<= {a_twist:.0f}MPa ({f_twist:.2f} Rm)",
                  fix="a thicker wire or a smaller index", note=SHIGLEY_HOOKS.title),
            Limit("longest", L <= self.longest.value + 1e-9, f"{L:.2f}mm", f"<= {self.longest.value:.2f}mm (L_n)",
                  fix="anchor its ends closer together, or a longer spring"),
        )

    def checks(self, *, name: str | None = None):
        """The spec's own: its index (4 to 20) and its initial tension within what a coiler puts in."""
        label = name or f"extension spring {self.d.value:g} x {self.D.value:g}"
        w = self.index
        yield check_of(f"{label}: index", INDEX[0] - 1e-9 <= w <= INDEX[1] + 1e-9, measured=f"{w:.1f}",
                       expected="4 to 20", fix="a thicker or thinner wire for the coil (EN 13906-2)")
        lo, hi = self.initial_band
        tau = self.initial_stress
        yield check_of(f"{label}: initial tension", tau <= hi + 1e-9, measured=f"{tau:.0f}MPa ({self.initial.value:.2f}N)",
                       expected=f"<= {hi:.0f}MPa (the preferred band {max(lo, 0):.0f} to {hi:.0f}MPa at index {w:.1f})",
                       fix="less initial tension, or a larger index", note=SHIGLEY_HOOKS.title)

    def state(self, a: MemberEnd, b: MemberEnd, pin: float = 0.0) -> MemberState:
        """Hooked on pins of diameter `pin` (mm; 0: `a` and `b` are where its loops bear) at `a` and `b`: its
        shape (its body a rod of its outside diameter, each loop a ring round its pin, its inside from where it bears
        on the pin to `GAP` short of the body: L_H - d across, the solids apart), pull and limits. Its loops sit on
        their ends' parts by design (`MemberState.seats`); its body does not."""
        gap, u = line(a, b)
        L = gap + pin
        F = self._f(L)
        d, D = self.d.value, self.D.value
        r = (D + d) / 2
        hook = min(self.loop.value, max(L / 2 - GAP, 0.0))  # very slack, its loops drawn short to stay apart
        inner = (hook - d) / 2
        pa = tuple(p - pin / 2 * c for p, c in zip(a.point, u))  # where each loop bears on its pin
        pb = tuple(p + pin / 2 * c for p, c in zip(b.point, u))
        mid = tuple((p + q) / 2 for p, q in zip(pa, pb))
        half = max(L - 2 * (hook + GAP), 0.0) / 2  # slack, its body as long as the room between its loops (a bow)
        shape = [Bar(tuple(m - half * c for m, c in zip(mid, u)), tuple(m + half * c for m, c in zip(mid, u)), r)]
        for end, at, s in ((a, pa, 1.0), (b, pb, -1.0)):
            shape.append(Hoop(tuple(p + s * inner * c for p, c in zip(at, u)), _across(end.n, u), inner, inner + d, d))
        on_a, on_b = pulls(F, u)
        return MemberState(tuple(shape), on_a, on_b, L, self.limits(L), reach=reach_of(shape, a.point, b.point),
                           force=F, seats=((1,), (2,)))


def _across(n, u) -> tuple:
    """`n` less its part along `u`, a unit vector (a loop's axis: its pin's, square to the spring); any square to `u`
    where `n` lies along it."""
    along = sum(a * b for a, b in zip(n, u))
    v = tuple(a - along * b for a, b in zip(n, u))
    size = math.sqrt(sum(c * c for c in v))
    if size < 1e-6:
        x = (1.0, 0.0, 0.0) if abs(u[0]) < 0.9 else (0.0, 1.0, 0.0)
        along = sum(a * b for a, b in zip(x, u))
        v = tuple(a - along * b for a, b in zip(x, u))
        size = math.sqrt(sum(c * c for c in v))
    return tuple(c / size for c in v)


def compression_limits(spec: CompressionSpring, length: float) -> tuple:
    """A `mech.CompressionSpring`'s limits at `length` (mm): its shortest working length (L_c + S_a), its corrected
    stress against 0.5 Rm, and still preloaded (under L0). The same rules as its `checks`, at one length."""
    L = float(length)
    tau = spec.stress(L * mm)
    return (
        Limit("shortest", L >= spec.shortest.value - 1e-9, f"{L:.2f}mm", f">= {spec.shortest.value:.2f}mm (L_c + S_a)",
              fix="fewer coils, a thinner wire, or more room"),
        Limit("stress", tau <= PUSH * spec.Rm + 1e-9, f"{tau:.0f}MPa at {spec.force(L * mm).value:.1f}N",
              f"<= {PUSH * spec.Rm:.0f}MPa (0.5 Rm, {spec.material} at Ø{spec.d.value:g})",
              fix="a thicker wire or a larger coil", note=EN_10270.title),
        Limit("preload", L < spec.free.value - 1e-9, f"{L:.2f}mm", f"< {spec.free.value:g}mm (L0)",
              fix="a longer free length: it would rattle"),
    )


def compression_state(spec: CompressionSpring, a: MemberEnd, b: MemberEnd, pin: float = 0.0) -> MemberState:
    """A `mech.CompressionSpring` seated between `a` and `b`: a tube from its inside to its outside diameter between
    them (its coils' envelope: a stem, a guide or its rod stands inside it, GitHub #90), pushing them apart with rate
    x (L0 - L) (never pulling: 0 past L0). Its body sits on both ends' parts by design (in a bore, on a seat:
    `MemberState.seats`)."""
    L, u = line(a, b)
    push = max(spec.rate.value * (spec.free.value - L), 0.0)
    on_a, on_b = pulls(-push, u)
    r = spec.outside_d.value / 2
    return MemberState((Bar(tuple(a.point), tuple(b.point), r, spec.inside_d.value / 2),), on_a, on_b, L,
                       compression_limits(spec, L),
                       reach=r, force=-push, seats=((0,), (0,)))


class SpringBetween(Part):
    """`mech.SpringBetween(spec, a, b, *, pin=0*mm, axis_guided=False)`: a spring between frame ports `a` and `b` of
    parts that move apart (a member: `aicad.mechanism.member`), `spec` a `mech.CompressionSpring` (seated between them,
    pushing; `axis_guided` on a rod or in a bore, so it never buckles) or a `mech.ExtensionSpec` (hooked on them,
    pulling: `mech.ExtensionSpring`). `pin` the diameter of the pins its loops hang on, its ports at their centres (0:
    the ports are where its loops bear; an extension spring's only). Bought; drawn by the kernel between its ports as
    placed, re-solved at every pose `mech.turns_ok` moves either end to; `mech.springs_ok` reads its force and limits
    at every pose, and its spec's own checks over the lengths it works between. Errors are `bad-spring`, at its
    line."""

    traits = frozenset({"member"})
    process = "none"
    solved_by_owner = True  # the kernel draws it between its ports once its owner's parts are placed
    SPECS: ClassVar[tuple] = (CompressionSpring, ExtensionSpec)

    def __init__(self, spec, a, b, *, pin=0 * mm, axis_guided: bool = False):
        source = caller_source()
        super().__init__()
        if not isinstance(spec, self.SPECS):
            raise SpringError(f"{type(self).__name__} takes a {' or a '.join('mech.' + s.__name__ for s in self.SPECS)}"
                              f", got {value_text(spec)}", source=source)
        for what, port in (("a", a), ("b", b)):
            if not (isinstance(port, Port) and port.kind == "frame"):
                raise SpringError(f"a spring's end {what} is a frame port where it is hooked or seated "
                                  f"(self.port(\"hook\", Datum.frame(at=..., normal=\"+z\")), n its pin's axis), got "
                                  f"{value_text(port)}", source=source)
        if a is b:
            raise SpringError("a spring runs between two ports: a and b are the same", source=source)
        pin = require(pin, "length", f"{type(self).__name__} pin", source)
        if pin.value < 0:
            raise SpringError(f"pin is the diameter of the pins its loops hang on, 0mm or more, got {pin}",
                              source=source)
        hooked = isinstance(spec, ExtensionSpec)
        if hooked and pin.value >= spec.loop_bore.value:
            raise SpringError(f"a {pin} pin does not go through its loops, {spec.loop_bore.value:.3g}mm inside (L_H - "
                              f"d): a thinner pin, or a spring of a larger coil", source=source)
        if not hooked and pin.value > 0:
            raise SpringError(f"pin is where an extension spring's loops hang: a compression spring sits on its ports "
                              f"(their frames on its seats), got pin={pin}", source=source)
        if not isinstance(axis_guided, bool) or (hooked and axis_guided):
            raise SpringError(f"axis_guided (True or False) is a compression spring's: on a rod or in a bore it never "
                              f"buckles (an extension spring never does), got {value_text(axis_guided)}", source=source)
        for k, v in (("_spec", spec), ("_ends", (a, b)), ("_pin", pin), ("_member_source", source),
                     ("_guided", axis_guided)):
            object.__setattr__(self, k, v)

    def build(self):
        """Nothing: the kernel draws it between its ports, after its owner's placements."""

    @property
    def material(self) -> str:
        return WIRES[self._spec.material][4]

    @property
    def spec(self):
        return self._spec

    @property
    def shortest(self) -> float | None:
        """A compression spring's shortest working length (mm), as `CoilSpring.shortest`; None for one that pulls."""
        return None if isinstance(self._spec, ExtensionSpec) else self._spec.shortest.value

    @property
    def ends(self) -> tuple:
        return self._ends

    def ports_read(self) -> tuple:
        """Its two ends, which the `unused-port` lint counts used."""
        return self._ends

    @property
    def pin(self) -> Quantity:
        return self._pin

    @property
    def source(self) -> str | None:
        return self._member_source

    @property
    def axis_guided(self) -> bool:
        return self._guided

    @property
    def seated_on(self) -> tuple:
        """The parts the whole spring sits on by design: a compression spring's seats (its body is what bears on
        them); none for an extension spring, whose loops alone are its pins' (`MemberState.seats`)."""
        return () if isinstance(self._spec, ExtensionSpec) else tuple(port_origin(p).owner for p in self._ends)

    def own_checks(self, shortest: float, longest: float, *, name: str | None = None):
        """Its spec's own checks that no one pose reads, working between `shortest` and `longest` (mm): an extension
        spring's index and initial tension; a compression spring's index, stress at solid and buckling (unless
        `axis_guided`; its shortest length, stress and preload are its limits at each pose)."""
        if isinstance(self._spec, ExtensionSpec):
            yield from self._spec.checks(name=name)
            return
        for c in self._spec.checks(shortest * mm, longest * mm, axis_guided=self._guided, name=name):
            if c.name.split(": ")[-1] in ("index", "stress at solid", "buckling"):
                yield c

    def own_grams(self) -> float:
        """Its wire's mass (g), statics' (E5): pi d^2/4 times the wire's length, its coils' (an extension spring's
        active + 1 close-wound and each loop about one coil, a full loop's, 0.65 of one a half loop's; a compression
        spring's total, its dead coils with them) round the mean diameter, times the wire's density. Its drawn body is
        the coil's envelope, which weighs several times that."""
        s = self._spec
        if isinstance(s, ExtensionSpec):
            coils = s.active + 1 + 2 * LOOPS[s.loops]
        else:
            coils = s.total
        wire = coils * math.hypot(math.pi * s.D.value, s.d.value)  # mm: each turn's helix
        density = registry.density(WIRES[s.material][4])  # g/cm3: the wire's material's (steel, stainless_302)
        return math.pi * s.d.value ** 2 / 4 * wire * density / 1000

    def solve(self, a: MemberEnd, b: MemberEnd) -> MemberState:
        """Its state between ends `a` and `b` (`aicad.mechanism.member`)."""
        if isinstance(self._spec, ExtensionSpec):
            return self._spec.state(a, b, self._pin.value)
        return compression_state(self._spec, a, b, self._pin.value)


class ExtensionSpring(SpringBetween):
    """`mech.ExtensionSpring(spec, a, b, *, pin=0*mm)`: an extension spring (`mech.ExtensionSpec`) hooked between
    frame ports `a` and `b` (`mech.SpringBetween`'s, pulling)."""

    SPECS: ClassVar[tuple] = (ExtensionSpec,)


# --- the check -----------------------------------------------------------------------------------------------------

LINES = 4  # several motions: each one's line on a grid of the others at 4 intervals (both ends) and where built


@dataclass(frozen=True, eq=False)
class SpringsOk(Declaration):
    """`springs_ok(self, motions)`'s declaration: `members` (every spring among the checking assembly's units, or
    those named) read at each of `poses` (`(label, motions)`, the first as built: `aicad.kits.mech.kernel.
    springs_measured`), each of `followers` (`mech.Follower`s among the motions) solved at each on what it rides on,
    as `turns_ok`' sweep solves it."""

    measured_by = Measured("aicad.kits.mech.kernel.springs_measured:run_springs_ok")
    scope = "assembly"

    members: tuple = ()
    poses: tuple = ()
    followers: tuple = ()

    def default_name(self) -> str:
        return "springs_ok"


@declares
def springs_ok(self, motions=None, *, springs=None, steps=None, name: str | None = None) -> SpringsOk:
    """Every spring member of this assembly (`mech.ExtensionSpring`, `mech.SpringBetween`; or those in `springs=`)
    re-solved between its ports at every pose of `motions` (a motion or a list of them, as `turns_ok` takes: each
    coordinate's samples, `steps` of them; several, each on a grid of the others) and as built: its length, force and
    stresses at each, against its limits (never slack, its stresses against their parts of Rm, its longest and
    shortest length), and its spec's own (index, initial tension). The message reads every pose. In `checks()`:
    `yield mech.springs_ok(self, [self.lower, self.upper])`."""
    source = caller_source()
    if _CHECKING.get() is not self:
        raise ModelError("springs_ok(self, ...) reads the checking assembly's own springs: yield mech.springs_ok(self, "
                         "motions) in its checks()", code="bad-check-args", source=source)
    found = tuple(u for u in sweep_units(self) if has(u, "member") and isinstance(u, SpringBetween))
    if springs is not None:
        listed = tuple(springs) if isinstance(springs, (list, tuple)) else (springs,)
        for s in listed:
            if not any(s is f for f in found):
                raise ModelError(f"springs_ok springs= lists the springs (mech.ExtensionSpring, mech.SpringBetween) "
                                 f"below this assembly, got {value_text(s)}", code="bad-check-args", source=source)
        found = listed
    if not found:
        raise ModelError("springs_ok: no spring member below this assembly (mech.ExtensionSpring(spec, a, b), "
                         "mech.SpringBetween(spec, a, b))", code="bad-check-args", source=source)
    poses, followers = [("as built", ())], ()
    if motions is not None:
        listed = tuple(motions) if isinstance(motions, (list, tuple)) else (motions,)
        followers = tuple(m for m in listed if isinstance(m, Follower))
        try:
            mechanism = Mech(self, listed, source=source)
            for pose in mechanism.poses(steps=steps, lines=LINES if len(listed) > 1 else None):
                poses.append((pose.label, pose.moved.moves))
        except MechanismError as err:
            raise ModelError(f"springs_ok: {err}", code="bad-check-args", source=source) from None
    return SpringsOk(members=found, poses=tuple(poses), followers=followers, name=name, source=source)
