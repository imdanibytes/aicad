"""Pivot and joint hardware as parts (hardware spec §2): `ShoulderBolt`, `ChicagoScrew`, `SolidRivet`, `BlindRivet`,
`Sleeve`, and `Pivot`, which places a fastener's whole stack along an axis: head, washers, the layers it passes (yours,
not drawn by it), spacer sleeves, washers, nut. Its screws, nuts and washers are `aicad.parts.fastener_parts`'
`Screw`, `Nut` and `Washer`, of any standard `aicad.fastener` makes. Each part's axis is its own z, its head's
bearing face (or a nut's, a washer's) at z = 0. Its grip is checked by `grip_ok(part)` / `grips_ok(self)`
(`aicad.parts.grip_rules`, read from the build by `kernel.grip`). Pure Python."""
from dataclasses import dataclass

from aicad.checks import Declaration, Measured, declares, short_name
from aicad.core.datums import Datum
from aicad.core.features import Cylinder, Holes
from aicad.core.part import Assembly, Part
from aicad.core.units import Length, Quantity, SignedLength, mm, value_text
from aicad.core.graph import ModelError
from aicad.errors import caller_source
from aicad.parts import grip_rules as gr
from aicad.cards._core import plain
from aicad.parts.bought import PartError, check_size
from aicad import fastener
from aicad.catalog import Bolt
from aicad.fastener import FastenerError
from aicad.parts.nut_data import NutSpec, WasherSpec
from aicad.parts.fastener_data import (SLEEVES, BlindRivetSpec, ChicagoScrewSpec, RivetSpec, ShoulderBoltSpec,
                                       SleeveSpec, any_spec, blind_rivet, chicago_screw, rivet, shoulder_bolt, sleeve)
from aicad.parts.fastener_parts import Nut, Screw, Washer, _Fastener, _Hardware
from aicad.thread import thread_of

MAX_NUT_WASHERS = 4  # Pivot(nut_washers="auto")'s most washers packed under a nut
SEAT = 0.05  # mm: between the items of a stack Pivot lays out (touching faces are left 0.05mm apart, so no check
# reads two solids that share a face as overlapping; a grip read from the build counts them)


class ShoulderBolt(_Fastener):
    """A shoulder bolt (`ShoulderBolt("ISO 7379 10 M8", length=40*mm)`, `length` its shoulder's): the socket head
    below z = 0, the shoulder to `length`, its thread beyond. Ports `head` (n −z), `axis` (n +z) and `seat` (the
    shoulder's end, n +z: where its nut seats)."""

    traits = frozenset({"threaded"})  # `aicad.traits`: in a tapped hole of its thread, a thread relation
    modelled = False  # its thread drawn at its major diameter, the drawing's
    spec: ShoulderBoltSpec = shoulder_bolt("ISO 7379 10 M8")
    length: Length = 40 * mm

    def __init__(self, name=None, length=None, **params):
        super().__init__(name, length, lookup=shoulder_bolt, **params)
        self._stock()

    def build(self):
        s = self.spec
        self.socket_head = Cylinder(plain(s.dk) / 2, plain(s.k)).at(0 * mm, 0 * mm, -plain(s.k))
        self.shoulder = Cylinder(plain(s.shoulder) / 2, self.length).at(0 * mm, 0 * mm, 0 * mm)
        self.thread = Cylinder(s.thread.d / 2, plain(s.thread_length)).at(0 * mm, 0 * mm, self.length)
        self.ports_on_axis()
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, self.length), normal="+z")
        self.port("seat", self.seat_frame)

    def thread_spec(self):
        """Its thread (`ThreadSpec`), past its shoulder."""
        return thread_of(self.spec.thread)

    def thread_span(self) -> tuple[float, float]:
        """Where its thread runs along its own z (mm): from its shoulder's end to its tip."""
        return self.length.value, self.length.value + self.spec.thread_length.value


class ChicagoScrew(_Fastener):
    """A Chicago screw (`ChicagoScrew("CHICAGO M5", length=12*mm)`, `length` its post's): the barrel's head below
    z = 0, its post to `length`, the screw's head on the post's end. One BOM row (a barrel and its screw). Ports
    `head` (n −z) and `axis` (n +z)."""

    spec: ChicagoScrewSpec = chicago_screw("CHICAGO M5")
    length: Length = 12 * mm

    def __init__(self, name=None, length=None, **params):
        super().__init__(name, length, lookup=chicago_screw, **params)
        self._stock()

    def build(self):
        s = self.spec
        h = plain(s.head_h)
        self.barrel_head = Cylinder(plain(s.head_d) / 2, h).at(0 * mm, 0 * mm, -h)
        self.post = Cylinder(plain(s.barrel) / 2, self.length).at(0 * mm, 0 * mm, 0 * mm)
        self.screw_head = Cylinder(plain(s.head_d) / 2, h).at(0 * mm, 0 * mm, self.length)
        self.ports_on_axis()


class SolidRivet(_Fastener):
    """A solid round head rivet (`SolidRivet("DIN 660 5", length=12*mm)`), as bought, before setting: its head below
    z = 0 (a cylinder `dk` x `k`), its shank to `length`. Ports `head` (n −z) and `axis` (n +z)."""

    spec: RivetSpec = rivet("DIN 660 5")
    length: Length = 12 * mm

    def __init__(self, name=None, length=None, **params):
        super().__init__(name, length, lookup=rivet, **params)
        self._stock()

    def build(self):
        s = self.spec
        self.rivet_head = Cylinder(plain(s.dk) / 2, plain(s.k)).at(0 * mm, 0 * mm, -plain(s.k))
        self.shank = Cylinder(plain(s.d) / 2, self.length).at(0 * mm, 0 * mm, 0 * mm)
        self.ports_on_axis()


class BlindRivet(_Fastener):
    """An open end blind rivet (`BlindRivet("ISO 15977 4.8", length=10*mm)`), before setting: its head below z = 0,
    its body to `length` (its mandrel not drawn). Ports `head` (n −z) and `axis` (n +z)."""

    spec: BlindRivetSpec = blind_rivet("ISO 15977 4.8")
    length: Length = 10 * mm
    material = "aluminium_6061"  # its body: ISO 15977's AlA is AlMg 2.5, the nearest aicad has

    def __init__(self, name=None, length=None, **params):
        super().__init__(name, length, lookup=blind_rivet, **params)
        self._stock()

    def build(self):
        s = self.spec
        self.rivet_head = Cylinder(plain(s.dk) / 2, plain(s.k)).at(0 * mm, 0 * mm, -plain(s.k))
        self.body = Cylinder(plain(s.d) / 2, self.length).at(0 * mm, 0 * mm, 0 * mm)
        self.ports_on_axis()


class Sleeve(_Hardware):
    """A spacer sleeve (`Sleeve("TUBE 12x1.5", length=53.4*mm)`): a steel tube cut to `length`, from z = 0, its bore
    through. Ports `bottom` (n −z, its hardware the spec) and `top` (n +z)."""

    hardware_kind = "sleeve"
    spec: SleeveSpec = sleeve("TUBE 12x1.5")
    length: Length = 10 * mm

    def __init__(self, name=None, length=None, **params):
        super().__init__(name, length, lookup=sleeve, **params)
        check_size(self.length, f"Sleeve(\"{self.spec.name}\") length", caller_source())
        if self.length.value <= 0:
            raise PartError(f"Sleeve(\"{self.spec.name}\") length is {self.length}: a sleeve's length is positive",
                            source=caller_source())

    @property
    def designation(self) -> str:
        s = self.spec
        return (f"spacer sleeve, steel tube {s.od.value:g} x {s.wall.value:g} (EN 10305-1), cut "
                f"{round(self.length.value, 2):g}mm")

    def build(self):
        s = self.spec
        self.tube = Cylinder(plain(s.od) / 2, self.length)
        self.bore = Holes(s.bore * mm).through(self.tube.top)
        self.port("bottom", self.tube.bottom, hardware=s)
        self.port("top", self.tube.top)


FASTENERS = {Bolt: Screw, ShoulderBoltSpec: ShoulderBolt, ChicagoScrewSpec: ChicagoScrew,
             RivetSpec: SolidRivet, BlindRivetSpec: BlindRivet}


# --- Pivot ----------------------------------------------------------------------------------------------------------

def _washer_over(d: float, standard) -> WasherSpec:
    """The washer of `standard` (a name, "ISO 7089") whose bore is the smallest that clears a `d` body."""
    try:
        fam = fastener.family(standard)
    except FastenerError as err:
        raise PartError(f"Pivot washer: {err.message}") from None
    if fam.kind != "washer":
        raise PartError(f"Pivot washer is a washer standard (\"ISO 7089\", \"ISO 7093-1\"), got {standard!r}")
    for size in sorted(fam.sizes, key=fastener.threads_sort):
        w = fastener.washer_of(fam, size)
        if w.d1.value > d + 1e-9:
            return w
    raise PartError(f"no {fam.standard} washer clears a Ø{d:g}mm body: give washer=fastener.washer(...)")


def _sleeve_over(d: float) -> SleeveSpec:
    found = sorted((s for s in SLEEVES.values() if s.bore > d + 0.3), key=lambda s: (s.bore, s.od.value))
    if not found:
        raise PartError(f"no spacer sleeve in aicad.parts clears a Ø{d:g}mm body: give sleeve=SleeveSpec(...)")
    return found[0]


def _spans(layers, source) -> tuple:
    out = []
    try:
        for a, b in layers:
            a, b = (x.value if isinstance(x, Quantity) else float(x) for x in (a, b))
            out.append((float(a), float(b)))
    except (TypeError, ValueError):
        raise ModelError(f"Pivot layers are the (z0, z1) spans of the layers it passes along its axis, head side "
                         f"first, like [(0*mm, 5*mm), (8*mm, 13*mm)], got {value_text(layers)}",
                         code="bad-feature-args", source=source) from None
    if not out or any(b <= a for a, b in out) or any(c < b for (_, b), (c, _) in zip(out, out[1:])):
        raise ModelError(f"Pivot layers {value_text(layers)}: each span (z0, z1) with z0 < z1, in order along the "
                         f"axis and not overlapping", code="bad-feature-args", source=source)
    return tuple(out)


@dataclass(frozen=True)
class _Item:
    kind: str  # "washer", "sleeve", "nut"
    z0: float
    spec: object
    length: float = 0.0


class Pivot(Assembly):
    """A fastener's whole stack along its own z (`Pivot("ISO 4014 M8", layers=[(0*mm, 25.4*mm), (28.4*mm,
    53.8*mm)])`): the `layers` it passes (the (z0, z1) spans of your parts along the axis, head side first: not drawn
    here) and, round them, a washer under the head, a washer in each gap between two layers that holds one (or, for a
    gap listed in `sleeves`, a washer at each end and a spacer sleeve between, cut to fill it), `nut_washers` washers
    after the last layer and the nut ("auto", the default: the fewest, 1 to 4, with which a stock length passes the
    grip rules; a part-threaded pivot bolt needs its thread to start between the last turning layer and the nut, a
    window as wide as the washers under the nut). Every item sits 0.05mm off the next (SEAT). `fastener` names a hex bolt (ISO
    4014/4017, or any screw `aicad.fastener` makes), a shoulder bolt (ISO 7379: its nut seats on the shoulder's end, so the stack is free by the shoulder's
    excess), a Chicago screw (its screw's head on the post's end) or a rivet (no nut, no washers unless given).

    `length` (a stock length) or None: the shortest that passes the grip rules (`aicad.parts.grip_rules`), refused
    when none does. `nut` its standard ("ISO 7040" nyloc, "ISO 4032"), `washer` its standard ("ISO 7089", "ISO
    7093") or None for none, `sleeve` the tube (None: the smallest that clears the fastener). `play` the free play a
    shoulder or a post leaves (default 0.1mm). The fastener is `self.bolt`, its nut `self.nut`, the washers
    `washer_head`, `washer_<gap>`/`washer_<gap>a`/`washer_<gap>b` and `washer_nut_<i>`, the sleeves `sleeve_<gap>`
    (gaps counted from 1). Place it like a part, its z along the pivot's axis (`.at(x, y, z, axis="+y")`); put it in
    a `mech.LinkPin`'s `bolt=` to move it with its link. `grips_ok(self)` checks it as built."""

    play: SignedLength = 0.1 * mm

    def __init__(self, fastener="ISO 4014 M8", *, layers, length=None, nut="ISO 7040", washer="auto", sleeves=(),
                 sleeve=None, nut_washers="auto", head_washer=True, **params):
        source = caller_source()
        super().__init__(**params)
        spec = any_spec(fastener) if isinstance(fastener, str) else fastener
        if type(spec) not in FASTENERS:
            raise ModelError(f"Pivot fastener is a hex bolt, shoulder bolt, Chicago screw or rivet (a name like "
                             f"\"ISO 4014 M8\" or its spec), got {value_text(fastener)}", code="bad-feature-args",
                             source=source)
        self.fastener = spec
        self.layers = _spans(layers, source)
        if nut_washers != "auto" and (not isinstance(nut_washers, int) or nut_washers < 0):
            raise ModelError(f"Pivot nut_washers is a count, 0 or more, or \"auto\", got {value_text(nut_washers)}",
                             code="bad-feature-args", source=source)
        gaps = len(self.layers) - 1
        bad = [g for g in sleeves if not isinstance(g, int) or not 1 <= g <= gaps]
        if bad:
            raise ModelError(f"Pivot sleeves are the gaps that take one, counted from 1 between layer 1 and 2 (this "
                             f"stack has {gaps}), got {value_text(tuple(sleeves))}", code="bad-feature-args",
                             source=source)
        kind = gr.kind_of(spec)
        body = gr.body_d(spec)
        std = "ISO 7089" if washer == "auto" and kind in ("hex", "shoulder") else None if washer == "auto" else washer
        self.washer_spec = None if std is None else (std if isinstance(std, WasherSpec) else _washer_over(body, std))
        self.nut_spec = None
        if kind in ("hex", "shoulder"):
            self.nut_spec = nut if isinstance(nut, NutSpec) else nut_of(nut, spec)
        self.sleeves = tuple(sleeves)
        self.sleeve_spec = sleeve if isinstance(sleeve, SleeveSpec) else (  # looked up only for a stack that has one
            None if sleeve is None and not self.sleeves else _sleeve_over(body) if sleeve is None
            else sleeve_named(sleeve))
        self.head_washer = bool(head_washer) and self.washer_spec is not None
        given = None if length is None else (length.value if isinstance(length, Quantity) else float(length))
        counts = ((nut_washers,) if nut_washers != "auto" else
                  range(1, MAX_NUT_WASHERS + 1) if kind == "hex" and self.washer_spec is not None else (0,))
        for count in counts:  # "auto": the fewest washers under the nut with which a stock length fits
            self.nut_washers = count if kind == "hex" else 0
            self.items, self.head_z, top = self._layout()
            stack = self._stack(top)
            fit = gr.fits(spec, stack, pivot=True) if given is None else (
                given if gr.meets(spec, given, stack, pivot=True) else None)
            if fit is not None:
                break
        else:
            if nut_washers == "auto" and len(counts) > 1:  # none fits: lay it out with one, and say why
                self.nut_washers = 1
                self.items, self.head_z, top = self._layout()
                stack = self._stack(top)
        if given is not None:
            fit = given  # a length you give is built as given; grip_ok() says whether it fits
        if fit is None:
            why = gr.judge(spec, spec.lengths[-1], stack, True).message if spec.lengths else \
                gr.none_fits(spec, stack, True)
            raise PartError(f"Pivot({spec.name}): {why}", source=source)
        self.length = fit * mm
        if kind == "shoulder":  # its nut seats on the shoulder's end
            self.items = tuple(i if i.kind != "nut" else _Item("nut", self.head_z + self.length.value, i.spec)
                               for i in self.items)

    def _layout(self):
        """`(items, head face z, the far face of the stack before the nut)`: the washers, sleeves and nut along z."""
        L = self.layers
        h = self.washer_spec.h.value if self.washer_spec is not None else 0.0
        items = []
        z_head = L[0][0] - SEAT
        if self.head_washer:
            z_head -= h
            items.append(_Item("washer", z_head, self.washer_spec))
            z_head -= SEAT
        for g, ((_, a), (b, _)) in enumerate(zip(L, L[1:]), start=1):
            if g in self.sleeves:
                w = h if self.washer_spec is not None else 0.0
                lo, hi = a + SEAT, b - SEAT
                if self.washer_spec is not None:
                    items.append(_Item("washer", lo, self.washer_spec))
                    items.append(_Item("washer", hi - w, self.washer_spec))
                    lo, hi = lo + w + SEAT, hi - w - SEAT
                cut = int((hi - lo) * 10 + 1e-9) / 10  # cut to 0.1mm, centred in its room
                if cut <= 0:
                    raise PartError(f"Pivot gap {g} ({b - a:g}mm) has no room for a sleeve between its washers")
                items.append(_Item("sleeve", (lo + hi - cut) / 2, self.sleeve_spec, cut))
            elif self.washer_spec is not None and b - a >= h + 2 * SEAT:
                items.append(_Item("washer", (a + b - h) / 2, self.washer_spec))
        top = L[-1][1]
        for _ in range(self.nut_washers if self.washer_spec is not None else 0):
            items.append(_Item("washer", top + SEAT, self.washer_spec))
            top += SEAT + h
        if self.nut_spec is not None:
            items.append(_Item("nut", top + SEAT, self.nut_spec))
        return tuple(items), z_head, top

    def _stack(self, top: float) -> gr.GripStack:
        """The stack as `kernel.grip` reads it from the build, from the head face."""
        z = self.head_z
        nut_item = next((i for i in self.items if i.kind == "nut"), None)
        last = max([self.layers[-1][1]] + [i.z0 + (i.length or i.spec.h.value) for i in self.items
                                           if i.kind in ("washer", "sleeve") and i.z0 < top]) - z
        if gr.kind_of(self.fastener) == "hex":
            return gr.GripStack(nut=nut_item.z0 - z, nut_h=nut_item.spec.height.value, last=top - z,
                            turning=self.layers[-1][1] - z, play=self.play.value)
        return gr.GripStack(nut=None, nut_h=0.0 if nut_item is None else nut_item.spec.height.value, last=last,
                        turning=self.layers[-1][1] - z, play=self.play.value)

    def build(self):
        cls = FASTENERS[type(self.fastener)]
        bolt = cls(spec=self.fastener, length=self.length).at(0 * mm, 0 * mm, self.head_z * mm)
        bolt.pivot = True
        bolt.play = self.play.value
        self.bolt = bolt
        gaps: dict = {}
        nuts = 0
        for item in self.items:
            if item.kind == "nut":
                self.nut = Nut(spec=item.spec).at(0 * mm, 0 * mm, item.z0 * mm)
                continue
            if item.kind == "sleeve":
                g = self._gap_of(item.z0)
                setattr(self, f"sleeve_{g}", Sleeve(spec=item.spec, length=item.length * mm)
                        .at(0 * mm, 0 * mm, item.z0 * mm))
                continue
            if item.z0 < self.layers[0][0]:
                name = "washer_head"
            elif item.z0 > self.layers[-1][1]:
                nuts += 1
                name = f"washer_nut_{nuts}"
            else:
                g = self._gap_of(item.z0)
                gaps[g] = gaps.get(g, 0) + 1
                name = f"washer_{g}" if g not in self.sleeves else f"washer_{g}{'ab'[gaps[g] - 1]}"
            setattr(self, name, Washer(spec=item.spec).at(0 * mm, 0 * mm, item.z0 * mm))
        self.port("axis", self.bolt.axis)
        self.port("head", self.bolt.head)

    def _gap_of(self, z: float) -> int:
        return next(g for g, ((_, a), (b, _)) in enumerate(zip(self.layers, self.layers[1:]), start=1)
                    if a - 1e-9 <= z <= b + 1e-9)


def nut_of(standard, spec) -> NutSpec:
    """The nut of `standard` ("ISO 7040", "ISO 4032") for `spec`'s thread, or a full name ("ISO 7040 M8")."""
    if not isinstance(standard, str):
        raise ModelError(f"Pivot nut is a standard (\"ISO 7040\", \"ISO 4032\") or a NutSpec, got "
                         f"{value_text(standard)}", code="bad-feature-args", source=caller_source())
    thread = spec if isinstance(spec, Bolt) else spec.thread
    try:
        fam = fastener.family(standard)
    except FastenerError:
        return fastener.nut(standard)
    size = thread.form.size if thread.form is not None else f"M{thread.d.value:g}"
    return fastener.nut_of(fam, size, thread.pitch.value)


def sleeve_named(name) -> SleeveSpec:
    return sleeve(name)


# --- the grip check -------------------------------------------------------------------------------------------------

@dataclass(frozen=True, eq=False)
class Grip(Declaration):
    """`grip_ok(fastener)`'s declaration: the fastener part (a `Screw`, `ShoulderBolt`, `ChicagoScrew`, `SolidRivet`
    or `BlindRivet` anywhere below the checking assembly) whose grip is read from the build."""

    measured_by = Measured("aicad.kernel.grip:run_grip")
    scope = "joint"

    fastener: object = None

    def default_name(self) -> str:
        return f"grip({short_name(self.fastener)})"


@declares
def grip_ok(fastener: Part, *, name: str | None = None) -> Grip:
    """Check `fastener`'s length against its grip as built (`aicad.parts.grip_rules`): read along its axis from its
    head's bearing face, its nut's face (a hex bolt's grip) and the far face of every layer, washer and sleeve it
    passes. A short or long one names the stock length that fits. In an assembly's checks(): `yield
    grip_ok(self.pivot_a.bolt)`; `grips_ok(self)` yields one for every fastener below."""
    source = caller_source()
    if not isinstance(fastener, _Fastener):
        raise ModelError(f"grip takes a fastener part (Screw, ShoulderBolt, ChicagoScrew, SolidRivet, BlindRivet, "
                         f"or a Pivot's .bolt), got {value_text(fastener)}", code="bad-check-args", source=source)
    return Grip(fastener=fastener, name=name, source=source)


@declares(many=True)
def grips_ok(assembly: Part) -> tuple:
    """A `grip` for every fastener part below `assembly` (a Pivot's bolt among them), in tree order: `yield from
    grips_ok(self)`."""
    source = caller_source()
    out = []

    def walk(p):
        for c in getattr(p, "children", {}).values():
            if isinstance(c, _Fastener):
                out.append(Grip(fastener=c, source=source))
            walk(c)

    walk(assembly)
    return tuple(out)
