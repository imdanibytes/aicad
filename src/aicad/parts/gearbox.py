"""Gearbox hardware as parts (hardware spec §5, third bullet): `Circlip` (DIN 471/472) and the groove it sits in
(`circlip_groove`), `LipSeal` (DIN 3760 form A), `Shim` (DIN 988), `ScrewPlug` (DIN 908) and its `SealingRing` (DIN
7603 A), and a `Breather` cap. Each is bought (`process = "none"`): one BOM row by its designation, with its source.

Every part's axis is its own z. A ring, a seal or a shim lies from z = 0 up by its thickness (ports `bottom`, n -z, and
`top`, n +z). A screw-in part (a plug, a breather) has its seat at z = 0: its thread runs along +z into its tapped
hole, its collar or cap along -z (port `seat`, n -z). It has the trait `threaded` (`thread_spec()`, `thread_span()`,
as a `Screw`; `thread_least()`, its own least engagement), its thread drawn at its major diameter: in a tapped hole
of its thread it is a found thread relation (`kernel.related`), whose zone explains its overlap with the hole's wall,
and `thread-engagement` reads how much it engages.

A seal's outside is read against its bore and its bore against the journal it runs on by `mech.fits_ok` (the bore H8,
the journal h11: `aicad.kits.mech.kernel.fits_measured`). Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Cylinder, Extrude, Holes, Revolve
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.sketch import Sketch
from aicad.core.units import Length, mm, require, value_text
from aicad.errors import caller_source
from aicad.cards._core import plain
from aicad.parts.bought import PartError
from aicad.parts.gearbox_data import (BreatherSpec, CirclipSpec, LipSealSpec, ScrewPlugSpec, SealingRingSpec, ShimSpec,
                                      breather, circlip, lip_seal, screw_plug, sealing_ring, shim)
from aicad.thread import metric


SPRUNG = 0.1  # mm: how far pliers hold a circlip clear of the shaft or bore it passes (design choice)


class _Bought(Part):
    """What every piece of gearbox hardware shares: bought, steel unless it says, one BOM row by its `designation`."""

    process = "none"
    material = "steel"
    sold_by_size = True

    def __init__(self, name=None, *, lookup=None, **params):
        if name is not None:
            params["spec"] = lookup(name)
        super().__init__(**params)

    def _flat_ring(self, od, bore, h):
        """A flat ring from z = 0 to `h`, `od` across with a `bore` through; ports `bottom` and `top`."""
        self.ring = Cylinder(od / 2, h)
        self.bore = Holes(bore).through(self.ring.top)
        self.port("bottom", self.ring.bottom)
        self.port("top", self.ring.top)


class Circlip(_Bought):
    """A retaining ring (`Circlip("DIN 471 25")` on a Ø25 shaft, `Circlip("DIN 472 47")` in a Ø47 bore) as fitted in
    its groove: a flat ring `s` thick from z = 0, its inside on the groove's floor (DIN 471: d2 across, `b` wide
    outward) or its outside on it (DIN 472: d2 across, `b` wide inward); its lugs not drawn. Ports `bottom` (n -z)
    and `top` (n +z). Its groove: `circlip_groove(self, "groove", spec, z=...)` in the shaft's or bore's part. A build
    order takes it along the shaft or bore past its end, held open or closed by pliers (`sprung_tube`)."""

    traits = frozenset({"retaining-ring"})
    spec: CirclipSpec = circlip("DIN 471 25")

    def __init__(self, name=None, **params):
        super().__init__(name, lookup=circlip, **params)

    @property
    def designation(self) -> str:
        s = self.spec
        return f"{s.standard} {s.d1.value:g}x{s.s.value:g} retaining ring ({'shaft' if s.external else 'bore'}), spring steel"

    def build(self):
        s = self.spec
        d2, b, h = plain(s.d2), plain(s.b), plain(s.s)
        if s.external:
            self._flat_ring(d2 + 2 * b, d2, h)
        else:
            self._flat_ring(d2, d2 - 2 * b, h)

    def sprung_tube(self) -> tuple:
        """`(inner radius, outer radius, length)` mm along its own +z as it is held to pass its shaft (its inside
        `SPRUNG` clear of it) or its bore (its outside)."""
        s = self.spec
        b, near = s.b.value, s.d1.value / 2 + (SPRUNG if s.external else -SPRUNG)
        return (near, near + b, s.s.value) if s.external else (near - b, near, s.s.value)


class LipSeal(_Bought):
    """A rotary shaft lip seal DIN 3760 form A (`LipSeal("DIN 3760 A 25x40x7")`): a ring `b` wide from z = 0, `D`
    across, its bore the shaft's `d1` (the lip drawn at its shaft's nominal: its interference is the seal's own). Its
    lip faces -z (the oil side: place it with -z inward). Ports `bottom` (n -z, the oil side) and `top` (n +z).
    `mech.fits_ok` reads its outside against its bore (pressed in: an interference in H8) and the journal it runs on
    (h11, `self.fit(self.journal, "h11")` on the shaft)."""

    material = "nbr"
    expansion = (12e-6, 10.8e-6, 13e-6)  # its outside grows as its steel case does, under a thin rubber cover (assumed)
    spec: LipSealSpec = lip_seal("DIN 3760 A 25x40x7")

    def __init__(self, name=None, **params):
        super().__init__(name, lookup=lip_seal, **params)

    @property
    def designation(self) -> str:
        return f"{self.spec.name} lip seal, NBR, steel insert, garter spring"

    def build(self):
        s = self.spec
        self._flat_ring(plain(s.D), plain(s.d1), plain(s.b))


class Shim(_Bought):
    """A shim ring DIN 988 (`Shim("DIN 988 42x52", s=0.3*mm)`): `s` thick (one of its stock thicknesses) from
    z = 0, `d2` across to d12, `d1` through to D12 (DIN 988's own classes, typical). Ports `bottom` (n -z) and `top` (n +z)."""

    spec: ShimSpec = shim("DIN 988 42x52")
    s: Length = 0.3 * mm

    def __init__(self, name=None, s=None, **params):
        if s is not None:
            params["s"] = s
        super().__init__(name, lookup=shim, **params)
        source = caller_source()
        given = require(self.s, "length", f"Shim(\"{self.spec.name}\") s", source)
        if not any(abs(given.value - t) < 1e-6 for t in self.spec.thicknesses):
            raise PartError(f"Shim(\"{self.spec.name}\") s {value_text(given)} is not a stock thickness: DIN 988 "
                            f"rings come {', '.join(f'{t:g}' for t in self.spec.thicknesses)}mm thick (a pack of "
                            f"several makes the size between)", source=source)

    @property
    def designation(self) -> str:
        return f"{self.spec.name}x{self.s.value:g} shim ring, steel"

    def build(self):
        s = self.spec
        self._flat_ring(plain(s.d2), plain(s.d1), self.s)
        self.fit(self.ring.side, "d12")
        self.fit(self.bore, "D12")


class SealingRing(_Bought):
    """A flat sealing ring DIN 7603 form A, copper (`SealingRing("DIN 7603 A 16x20x1.5")`), from z = 0 up by `s`.
    Ports `bottom` (n -z) and `top` (n +z)."""

    material = "copper"
    spec: SealingRingSpec = sealing_ring("DIN 7603 A 16x20x1.5")

    def __init__(self, name=None, **params):
        super().__init__(name, lookup=sealing_ring, **params)

    @property
    def designation(self) -> str:
        return f"{self.spec.name} sealing ring, copper"

    def build(self):
        s = self.spec
        self._flat_ring(plain(s.d2), plain(s.d1), plain(s.s))


def _thread_body(spec, length):
    """A screw-in part's thread from its seat (z = 0) along +z, at its major diameter (the module docstring)."""
    return Cylinder(plain(spec.d) / 2, length)


class _ScrewIn(_Bought):
    """A screw-in part (a plug, a breather): its thread, unmodelled, `spec.i` along +z from its seat."""

    modelled = False  # drawn at its major diameter, its thread the drawing's

    def thread_spec(self):
        """Its thread (`ThreadSpec`): its spec's metric fine thread (`M16x1.5`)."""
        return metric(self.spec.thread)

    def thread_span(self) -> tuple[float, float]:
        """Where its thread runs along its own z (mm): from its seat to its end, `i`."""
        return 0.0, float(self.spec.i.value)

    def thread_least(self) -> float:
        """The least of its thread a tapped hole engages (mm, `thread-engagement`'s, in place of a bolt's 1·d): it
        carries no load but its seal's, so its whole thread less a two-pitch run-in under its seat (where a sealing
        ring under its collar stands it off the face)."""
        return float(self.spec.i.value - 2 * self.spec.pitch.value)


class ScrewPlug(_ScrewIn):
    """A screw plug with collar DIN 908 (`ScrewPlug("DIN 908 M16x1.5")`): its collar's bearing face at z = 0 (port
    `seat`, n -z), the thread `i` along +z, the collar `dk` x `k` below, its hexagon socket `s` in the collar's end.
    Its sealing ring (`spec.ring`, a `SealingRing`) goes under the collar: `sealing_ring(spec.ring)`."""

    traits = frozenset({"threaded"})  # `aicad.traits`: in a tapped hole of its thread, a thread relation

    spec: ScrewPlugSpec = screw_plug("DIN 908 M16x1.5")

    def __init__(self, name=None, **params):
        super().__init__(name, lookup=screw_plug, **params)

    @property
    def designation(self) -> str:
        return f"{self.spec.name} screw plug with collar, steel {self.spec.grade}"

    def build(self):
        s = self.spec
        k = plain(s.k)
        self.thread = _thread_body(s, plain(s.i))
        self.collar = Cylinder(plain(s.dk) / 2, k).at(0 * mm, 0 * mm, -k)
        self.end_frame = Datum.frame(at=(0 * mm, 0 * mm, -k), normal="-z")
        self.socket = Extrude(Sketch.polygon(6, across_flats=plain(s.s)).on(self.end_frame), min(plain(s.t), k + plain(s.i)),
                              cut=True)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("seat", self.seat_frame)
        self.port("axis", self.axis_frame)


class Breather(_ScrewIn):
    """A breather cap (`Breather("GN 552.1-31-M16x1.5-100")`, Ganter's): its seat at z = 0 (port `seat`, n -z), the
    thread `i` along +z into its tapped hole, the cap `cap_d` x `cap_h` below. Plastic; its seal comes with it."""

    traits = frozenset({"threaded"})  # `aicad.traits`: in a tapped hole of its thread, a thread relation

    material = "pa"
    spec: BreatherSpec = breather("GN 552.1-31-M16x1.5-100")

    def __init__(self, name=None, **params):
        super().__init__(name, lookup=breather, **params)

    @property
    def designation(self) -> str:
        return f"Ganter {self.spec.name} breather cap, plastic, with its NBR seal"

    def build(self):
        s = self.spec
        h = plain(s.cap_h)
        self.thread = _thread_body(s, plain(s.i))
        self.cap = Cylinder(plain(s.cap_d) / 2, h).at(0 * mm, 0 * mm, -h)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("seat", self.seat_frame)
        self.port("axis", self.axis_frame)


# --- the groove ----------------------------------------------------------------------------------------------------

def circlip_groove(part, name: str, ring, *, z, end=None):
    """Inside a part's `build()`: the groove a retaining ring sits in, turned about the part's own z axis from `z`
    up by the ring's groove width `m` (DIN 471: into the shaft, down to d2; DIN 472: into the bore, out to d2).
    `ring` a `CirclipSpec` or its name ("DIN 471 25"). `end` the z of the shaft's or bore's end beyond the groove
    (the side the ring's thrust pushes the collar towards): refused when the collar between is under the table's
    least `n`. Sets `<name>` (the cut), `<name>_at` (the groove's start flank's frame, n +z) and the port
    `<name>_seat` (a `Circlip`'s `bottom` goes there: `joint(shaft.<name>_seat, clip.bottom)`); turned, so no
    allowance. Returns the spec."""
    from aicad.core.part import _recording

    source = caller_source()
    if not isinstance(part, Part) or _recording.get() is not part:
        raise ModelError("circlip_groove(self, \"groove\", ring, z=...) goes in the build() of the part it is turned "
                         "in", code="bad-feature-args", source=source)
    if not isinstance(name, str) or not name.isidentifier():
        raise ModelError(f"circlip_groove name is a feature name like \"groove\", got {value_text(name)}",
                         path=part.path, code="bad-feature-args", source=source)
    spec = circlip(ring) if isinstance(ring, str) else ring
    if not isinstance(spec, CirclipSpec):
        raise ModelError(f"circlip_groove ring is a CirclipSpec or its name (\"DIN 471 25\"), got {value_text(ring)}",
                         path=part.path, code="bad-feature-args", source=source)
    z = require(z, "length", "circlip_groove z", source).value
    m, d1, d2, n = spec.m.value, spec.d1.value, spec.d2.value, spec.n.value
    if end is not None:
        e = require(end, "length", "circlip_groove end", source).value
        margin = (e - (z + m)) if e >= z + m - 1e-9 else (z - e)
        if margin < n - 1e-9:
            raise ModelError(f"circlip_groove {name}: the groove ({spec.name}, z {z:g} to {z + m:g}mm) is {margin:g}mm "
                             f"from the end at {e:g}mm: {spec.standard} asks at least n = {n:g}mm there, or the collar "
                             f"shears under the ring's thrust", path=part.path, code="bad-feature-args",
                             source=source)
    if spec.external:
        r0, r1 = d2 / 2, d1 / 2 + 0.5
    else:
        r0, r1 = d1 / 2 - 0.5, d2 / 2
    section = Sketch.polygon(points=[(r0 * mm, z * mm), (r1 * mm, z * mm), (r1 * mm, (z + m) * mm),
                                     (r0 * mm, (z + m) * mm)])
    axis = Datum.axial("+z")
    setattr(part, f"{name}_axis", axis)
    cut = Revolve(section.on(axis), cut=True)
    setattr(part, name, cut)
    frame = Datum.frame(at=(0 * mm, 0 * mm, z * mm), normal="+z")
    setattr(part, f"{name}_at", frame)
    part.port(f"{name}_seat", frame)
    part.__dict__.setdefault("_circlip_grooves", {})[name] = (spec, z)
    return spec


__all__ = ["Breather", "Circlip", "LipSeal", "ScrewPlug", "SealingRing", "Shim", "circlip_groove"]
