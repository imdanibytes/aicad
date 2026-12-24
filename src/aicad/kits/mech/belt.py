"""Belts (G2b spec §2): `mech.Belt`, a GT2 belt declared by its wraps and its ends, never drawn. A belt is a child
part of its assembly (`process = "none"`, material `gt2_belt`): the kernel solves its path at the pitch line from its
wraps' `belt` ports and its clamps' frames once the assembly has placed its other children, and builds its body, the
band (`aicad.kits.mech.kernel.belts`). Pure Python.

    self.y_belt = mech.Belt(
        [(self.y_pulley, "ccw"), (self.y_idler, "ccw")],     # in order along the belt, each wrap's sense
        ends=(self.gantry.clamp_a, self.gantry.clamp_b),      # an open belt clamped at the carriage
        width=6 * mm, tensioner=self.idler_slide)
    yield from mech.belt_ok(self.y_belt, slide=y_slide)

A wrap is a `Pulley` (loaded: its teeth carry the drive), an `Idler`, a `BallBearing`, a list or part pattern of them
(a stack: a smooth idler), or `mech.IdlerStack([...])`. Its sense, "ccw" or "cw", is as the belt goes round it seen from
the belt plane's side its normal points to: the first wrap's `belt` axis, turned so its largest component is
positive (from +z for a belt in a horizontal plane; from +x or +y for one standing up)."""
from dataclasses import dataclass

from aicad.core.part import Part, PartPattern, Port
from aicad.core.units import mm, require, value_text
from aicad.errors import AicadError, caller_source
from aicad.flexible import Flexible
from aicad.kits.mech.swing import Swing
from aicad.structure.loading import Loading

SENSES = {"ccw": 1, "cw": -1}


class BeltError(AicadError):
    """A belt that cannot be solved (G2b spec §7): fewer than two wraps, crossing spans, a wrap off the belt's plane,
    ends that are not clamp frames, a closed loop with clamps; at the belt's line, naming the fix."""

    code = "bad-belt"


@dataclass(frozen=True)
class WrapSpec:
    """What the solver and `belt_ok` read of a wrap (mm): `kind` "pulley", "idler" or "bearing" (a stack), `teeth`
    (None: smooth), `od` (the tips' or the rim's), `pd` (a toothed wrap's pitch diameter), `face` (between its
    flanges), `flanged`, `flange_h` (above the OD, or None), `loaded` (a pulley: it drives), `label`."""

    kind: str
    teeth: int | None
    od: float
    pd: float | None
    face: float
    flanged: bool
    flange_h: float | None
    loaded: bool
    label: str
    profile: str | None = None  # a pulley's or idler's belt profile ("GT2", "HTD 8M"); a bearing's None


@dataclass(frozen=True, eq=False)
class BeltWrap:
    """One wrap of a belt: its `parts` (one, or a bearing stack's), its `sense` (+1 ccw, -1 cw), its `spec`."""

    parts: tuple
    sense: int
    spec: WrapSpec

    @property
    def part(self) -> Part:
        return self.parts[0]


class IdlerStack:
    """`mech.IdlerStack([self.b1, self.b2])`: a stack of `BallBearing` child parts (F623, F695 ...) on one axis that a belt
    runs on as a smooth idler: its OD the bearings', its face their widths together, flanged when the stack's two
    outer bearings are (the stack's mid-plane is where the belt runs)."""

    def __init__(self, stack):
        source = caller_source()
        parts = _bearings(stack, source)
        if parts is None:
            raise BeltError(f"mech.IdlerStack takes BallBearing child parts or a part pattern of them (a stack on one axis), "
                            f"got {value_text(stack)}", source=source)
        self.parts = parts

    def __repr__(self) -> str:
        return f"IdlerStack({', '.join(p.path for p in self.parts)})"


def _bearings(item, source) -> tuple | None:
    from aicad.kits.mech.catalogue.rotary import BallBearing

    items = list(item.instances) if isinstance(item, PartPattern) else (
        list(item) if isinstance(item, (list, tuple)) else [item])
    if items and all(isinstance(p, BallBearing) for p in items):
        return tuple(items)
    return None


def wrap_spec(item, source) -> tuple[tuple, WrapSpec]:
    """`(parts, spec)` of a wrap given as a `Pulley`, an `Idler` part, a `BallBearing` (or a list or pattern of them),
    or a `mech.IdlerStack`; else `bad-belt`."""
    from aicad.kits.mech.catalogue.drives import Idler as IdlerPart, Pulley

    if isinstance(item, Pulley):
        s = item.spec
        flange_h = (s.flange_d.value - s.od.value) / 2 if s.flanged else None
        return (item,), WrapSpec("pulley", s.teeth, s.od.value, s.pd.value, s.face.value, s.flanged, flange_h, True,
                                 f"{item.path} ({s.teeth}T pulley)", s.profile)
    if isinstance(item, IdlerPart):
        s = item.spec
        teeth = f"{s.teeth}T" if s.teeth else f"smooth Ø{s.od.value:g}"
        pd = s.teeth * s.pitch.value / 3.141592653589793 if s.teeth else None
        flange_h = (s.flange_d.value - s.od.value) / 2 if s.flanged else None
        return (item,), WrapSpec("idler", s.teeth, s.od.value, pd, s.face.value, s.flanged, flange_h, False,
                                 f"{item.path} ({teeth} idler)", s.profile)
    parts = item.parts if isinstance(item, IdlerStack) else _bearings(item, source)
    if parts is None:
        raise BeltError(f"a belt wraps a Pulley, an Idler, a BallBearing or a stack of them (mech.IdlerStack([...])), got "
                        f"{value_text(item)}", source=source)
    specs = [p.spec for p in parts]
    od = specs[0].od.value
    if any(abs(s.od.value - od) > 1e-9 for s in specs):
        raise BeltError(f"a bearing stack runs the belt on one OD: {', '.join(p.path for p in parts)} differ",
                        source=source)
    flanged = specs[0].flange_d is not None and specs[-1].flange_d is not None and len(specs) > 1
    flange_h = (specs[0].flange_d.value - od) / 2 if specs[0].flange_d is not None else None
    face = sum(s.width.value for s in specs)
    names = ", ".join(p.path for p in parts)
    return tuple(parts), WrapSpec("bearing", None, od, None, face, flanged, flange_h, False,
                                  f"{names} (a smooth Ø{od:g} bearing idler)")


def _end(port, what: str, source) -> Port:
    from aicad.core.features import Holes

    if isinstance(port, Port) and port.kind in ("frame", "datum"):
        return port
    if isinstance(port, Port) and isinstance(port.ref, Holes) and port.ref.spec is not None \
            and port.ref.spec.purpose == "belt_clamp":
        return port
    raise BeltError(f"a belt's {what} is a clamp's frame: a port on a hole.belt_clamp slot (self.port(\"clamp_a\", "
                    f"self.clamp_a)) or a Datum.frame port at the pitch line, its u along the belt toward the next "
                    f"wrap; got {value_text(port)}", source=source)


class Belt(Part):
    """`mech.Belt(wraps, *, ends=None, closed=False, width=6*mm, tensioner=None, lockable=True, tension=None,
    profile="GT2")` (G2b spec §2): a GT2 belt (or `profile="HTD 8M"`, an 8mm-pitch curvilinear belt 20 to 85mm wide:
    a cam belt; its pulleys `htd8m_pulley` specs, its idlers `htd8m_idler`) round `wraps` (`[(wrap, "ccw" | "cw"), ...]`, in order along the belt), either open, from
    `ends[0]` to `ends[1]` (its clamps' ports, the carriage's), or `closed` (a loop). `width` 6 or 9mm. `tensioner`
    the `Slide` that moves one of its idlers (the travel `belt_ok` checks), or the `Swing` that turns one about a pivot
    off its axis (#58.2: an automotive tensioner's roller on its eccentric hub, turned about the hub's bolt), its
    take-up the change in the belt's path over the swing's range; `lockable=False` when it is a free spring.
    Assign it in an Assembly's `build()`: it is a child part, its body the band the kernel builds along its path; never
    swept against its own wraps or its clamps' parts, and `no_interference` with them fails (its teeth sit in a
    pulley's grooves). `tension` (E1) the span tension it is set to (a force), else Gates' general for its width: what
    `holds` and belt_ok's frame rule load the frame with. Errors are `bad-belt`, at this line."""

    traits = frozenset({"belt"})  # `aicad.traits`

    process = "none"
    material = "gt2_belt"
    solved_by_owner = True  # the kernel builds its body after its assembly's placements (`BeltBody.draw`)
    flexible = Flexible("aicad.kits.mech.kernel.belts:BeltBody", rests="aicad.kits.mech.belt:rests_on")  # a sweep re-solves its band at each pose (`aicad.flexible`)
    loading = Loading("aicad.kits.mech.kernel.belts:pull", line=True)  # its tension, which `holds_ok` adds up

    def __init__(self, wraps, *, ends=None, closed=False, width=6 * mm, tensioner=None, lockable=True,
                 tension=None, profile="GT2"):
        from aicad.kits.mech.slide import Slide
        from aicad.kits.mech.catalogue.drive_data import PITCH, belt_spec

        source = caller_source()
        super().__init__()
        if not isinstance(wraps, (list, tuple)) or len(wraps) < 2:
            raise BeltError(f"a belt wraps two pulleys or idlers at least, in order along the belt: [(self.pulley, "
                            f"\"ccw\"), (self.idler, \"ccw\")], got {value_text(wraps)}", source=source)
        made = []
        for item in wraps:
            if not isinstance(item, tuple) or len(item) != 2 or item[1] not in SENSES:
                raise BeltError(f"a belt's wrap is (part, \"ccw\" or \"cw\"), the sense the belt goes round it, got "
                                f"{value_text(item)}", source=source)
            parts, spec = wrap_spec(item[0], source)
            made.append(BeltWrap(parts, SENSES[item[1]], spec))
        if not any(w.spec.teeth for w in made):
            raise BeltError("a belt is driven by a toothed pulley: name its Pulley among the wraps", source=source)
        if closed and ends is not None:
            raise BeltError("a closed loop has no clamps: give ends= for an open belt clamped at the carriage, or "
                            "closed=True for a loop between shafts, not both", source=source)
        if not closed and ends is None:
            raise BeltError("give ends=(clamp_a, clamp_b) for an open belt clamped at the carriage, or closed=True "
                            "for a loop", source=source)
        if ends is not None:
            if not isinstance(ends, (list, tuple)) or len(ends) != 2:
                raise BeltError(f"ends is (clamp_a, clamp_b), two ports, got {value_text(ends)}", source=source)
            ends = tuple(_end(p, f"end {i}", source) for i, p in enumerate(ends))
        if profile not in PITCH:
            raise BeltError(f"profile is one of {', '.join(map(repr, PITCH))}, got {value_text(profile)}",
                            source=source)
        spec = belt_spec(profile, require(width, "length", "Belt width", source))
        for w in made:
            if w.spec.teeth and w.spec.profile != profile:
                raise BeltError(f"{w.spec.label} is a {w.spec.profile} wrap on a {profile} belt: a toothed wrap meshes "
                                f"with its own profile's belt (its spec's profile=)", source=source)
        if profile != "GT2":
            object.__setattr__(self, "material", "htd_belt")
        if tensioner is not None:
            if not isinstance(tensioner, (Slide, Swing)) or not any(p in tensioner.moving for w in made for p in
                                                                    w.parts):
                raise BeltError(f"tensioner is the mech.Slide that moves one of this belt's idlers, or the mech.Swing "
                                f"that turns one about a pivot off its axis (an eccentric's roller: its part or a "
                                f"carried part), got {value_text(tensioner)}", source=source)
            if isinstance(tensioner, Swing) and tensioner.lo is None:
                raise BeltError(f"tensioner {tensioner!r} has range=None (a swing tied to another motion): a "
                                f"tensioner's swing has its own range, how far its eccentric turns", source=source)
        if tension is not None:
            tension = require(tension, "force", "Belt tension", source)
            if not tension.value > 0:
                raise BeltError(f"tension is the belt's span tension, a force over 0 (Gates' general for a "
                                f"{spec.width.value:g}mm {spec.profile} is {spec.t_general}), got {tension}", source=source)
        for name, value in (("_wraps", tuple(made)), ("_ends", ends), ("_closed", bool(closed)), ("_spec", spec),
                            ("_tensioner", tensioner), ("_lockable", bool(lockable)), ("_tension", tension),
                            ("_belt_source", source)):
            object.__setattr__(self, name, value)

    def build(self):
        """Nothing: the band is built by the kernel, after the assembly's placements."""

    @property
    def wraps(self) -> tuple:
        return self._wraps

    @property
    def ends(self) -> tuple | None:
        return self._ends

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def spec(self):
        return self._spec

    @property
    def tensioner(self):
        return self._tensioner

    @property
    def lockable(self) -> bool:
        return self._lockable

    @property
    def tension(self):
        """The span tension it is set to (E1, `tension=`), or None: Gates' general for its width."""
        return self._tension

    @property
    def source(self) -> str | None:
        return self._belt_source

    @property
    def wrap_parts(self) -> tuple:
        return tuple(p for w in self._wraps for p in w.parts)

    @property
    def holders(self) -> tuple:
        """What moves it: its wraps' parts and what holds each clamp (`aicad.flexible.holders`)."""
        return (*self.wrap_parts, *self.clamp_owners)

    @property
    def end_owners(self) -> tuple:
        return tuple(dict.fromkeys(p.owner for p in self._ends)) if self._ends else ()

    @property
    def clamp_owners(self) -> tuple:
        """What holds each clamp (W1 feasibility): its port's own part, a forwarded port followed down to
        it (`port_origin`), or the assembly a frame port is declared on. A sweep moves the clamps as these move;
        `end_owners` (the ports' owners as given: a forwarding assembly) stays what a slide names."""
        from aicad.core.part import port_origin

        return tuple(dict.fromkeys(port_origin(p).owner for p in self._ends)) if self._ends else ()


def span_tension(belt) -> float:
    """The span tension `belt` is set to (N): its own, else Gates' general for its width."""
    return (belt.spec.t_general if belt.tension is None else belt.tension).value


def rests_on(belt, top) -> tuple:
    """What `belt` is never swept against: its wraps, and the parts its clamps sit on: its ports' owners as given and
    what a forwarded port follows down to (`clamp_owners`), parts only. A clamp on a frame port an assembly owns leaves
    out none of that assembly's parts (skipping them all passed a wall the head carries across the run)."""
    clamps = (p for p in (*belt.end_owners, *belt.clamp_owners) if getattr(p, "kind", None) != "assembly")
    return (*belt.wrap_parts, *clamps)
