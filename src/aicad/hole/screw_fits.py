"""`screw_fits(...)` (M6a spec §4): a screw through clearance holes into tapped holes, inserts or a nut, its
declaration `ScrewFits` and the checks of its holes and heads made when it is declared. Measured on the placed
assembly (`aicad.hole.kernel.hole_checks`); `aicad.checks` and `aicad` re-export it.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, fields, is_dataclass

from aicad.checks import declares
from aicad.core.declaration import Declaration, Measured
from aicad.core.graph import ModelError
from aicad.core.part import PartPattern, Port
from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import caller_source


@dataclass(frozen=True, eq=False)
class ScrewFits(Declaration):
    """`screw_fits(...)`'s declaration (M6a spec §4), measured on the placed assembly (`kernel.hole_checks`)."""

    measured_by = Measured("aicad.hole.kernel.hole_checks:run_screw_fits")
    scope = "joint"
    reads_world = False

    screw: object = None
    length: Quantity | None = None
    through: object = None
    into: object = None
    # E1 (spec §4): the pull along the screws and the force across them, each in total (shared evenly), and whether it
    # is "sustained" or "short" (its safety factor and creep); None checks the fit alone
    load: Quantity | None = None
    shear: Quantity | None = None
    kind: str = "sustained"
    torque: Quantity | None = None  # R2 (spec §2): the tightening torque, a face-to-face joint's preload in tip_ok

    def default_name(self) -> str:
        from aicad.hole.checks import size_name

        return f"screw_fits({size_name(self.screw)}x{self.length.value:g})"

    def facet_reads(self) -> tuple:
        """Its plies' `strength` at their temperatures, where it is loaded."""
        return (("strength", None),) if self.load is not None or self.shear is not None else ()

    def warn_flags(self) -> frozenset:
        """What its warning (`short-engagement`) flags: the into= holes, so `allow("short-engagement",
        on=self.taps, ...)` in the part that owns them (or `on=` that part, from its assembly) covers these screws
        only (R2, T10 I1)."""
        into = self.into if isinstance(self.into, (list, tuple)) else [self.into]
        return frozenset(h for h in into if h is not None)




@declares
def screw_fits(screw, length: Quantity, *, through, into, load=None, shear=None, kind: str | None = None,
               torque=None, name: str | None = None) -> ScrewFits:
    """A screw of `length` (a socket head's under its head, ISO 4762; a flat head's overall, ISO 10642) through
    `through`, a `hole.clearance` `Holes` of one direct child, into `into`, a `hole.insert`, `hole.pilot` or
    `hole.tapped` `Holes` of another (M6a spec §4), or a `hole.nut_trap` (D1), or several parts' holes of one kind
    (a list of Holes, `into=[n.thread for n in self.nuts]`, or a part pattern, `into=self.nuts`, each part's
    one such Holes; a hole-pattern port, a T-nut's `screws`, is its Holes): each through hole is coaxial with its
    nearest into hole within 0.2mm, in the assembly's pose (into holes no through hole lies over are left: a plate
    screwed to one of a pattern's taps; a through hole with no coaxial into hole fails, naming it); the screw engages at least the minimum (an insert's length
    less 1mm, a pilot's 2·d, a tapped hole's 1·d) past the grip, read from the build; and it does not bottom out in a
    blind hole. A failure names the stock length that fits every pair. Both holes are for the screw's diameter (a
    maker's stated hole, `hole.clearance(M6, d=6.6*mm)` on a bought part, any screw thinner than it whose head is
    at least 1mm wider than it (assumed, `aicad.parts.bought.HEAD_MARGIN`), R1), a tapped
    `into` hole for its thread (one made from a `ThreadSpec` of another pitch, a left hand or a trapezoidal thread is
    refused, G2a), and a seated `through` hole for its head (a socket head stands proud of a countersink; a head
    no narrower than a counterbore rests on the face): else `bad-check-args`. The holes may be a part
    pattern instance's (`self.lids[0].screws`). Into a `hole.nut_trap` (D1):
    the screw must reach one pitch past the nut's far face and, into a blind trap, not past its bore's end; the trap may
    be drilled either way round (the nut is pulled toward the head). `load` (E1, spec §4) the pull along the screws and
    `shear` the force across them, each a force in total, shared evenly, `kind` "sustained" (the default) or "short"
    (given only with a load):
    when the fit passes, each screw is rated against what the printed parts hold (pull-out, its head's bearing, slip or
    the shank's bearing; `aicad help structure`) and the check fails on a rating over 1; a fastener with no data warns
    `capacity-unknown`. `torque` (R2, spec §2) the torque the screws are tightened to: their preload F = T/(K·d), K
    0.2 to 0.3, in the record, and in `tip_ok` the joint's preload (closed below its decompression moment; without it
    the joint's band runs from closed to zero preload). No torque table for screws into tapped aluminium is sourced:
    state yours."""
    from aicad.catalog import Bolt
    from aicad.core.features import Holes

    source = caller_source()
    if not isinstance(screw, Bolt):
        raise ModelError(f"screw_fits: expected a screw like M3_FLAT, got {value_text(screw)}", code="bad-check-args",
                         source=source)
    length = require(length, "length", "screw_fits length", source)
    if not length.value > 0:
        raise ModelError(f"screw_fits length must be positive, got {length}", code="bad-check-args", source=source)
    purposes_of = {"through": ("clearance",), "into": ("insert", "pilot", "tapped", "nut_trap", "clinch_thread")}
    through = _port_holes(through)  # a hole-pattern port (a bracket's screws_a) is its Holes
    group = _into_group(into, purposes_of["into"], source)  # several parts' holes, paired by position
    into = group[0] if len(group) == 1 else group
    for what, holes, purposes in (("through", through, purposes_of["through"]),
                                  *(("into", h, purposes_of["into"]) for h in group)):
        if not isinstance(holes, Holes) or holes.spec is None or holes.spec.purpose not in purposes:
            raise ModelError(f"screw_fits {what}= takes a Holes made from "
                             f"{' or '.join('hole.' + p for p in purposes)}"
                             + (", a list of them, or a pattern of parts each with one" if what == "into" else "")
                             + f", got {_holes_text(holes)}", code="bad-check-args", source=source)
        item = holes.spec.item
        bolt = item.bolt if holes.spec.purpose in ("insert", "clinch_thread") else item
        if holes.spec.fit == "stated":  # R1: a maker's hole of a stated diameter passes any screw thinner than it
            # a hole whose maker names its screw (`named=True`) passes that screw's diameter at no clearance
            named = getattr(holes.spec, "named", False) and screw.d.value <= holes.spec.bore_d.value + 1e-9 \
                and screw.d.value <= bolt.d.value + 1e-9
            if not (screw.d.value < holes.spec.bore_d.value or named):
                raise ModelError(f"screw_fits: {screw.name} ({value_text(screw.d)}) does not pass through "
                                 f"{holes.path}, the maker's {value_text(holes.spec.bore_d)} hole for {bolt.name}: "
                                 f"use {bolt.name}, or another screw thinner than {value_text(holes.spec.bore_d)}",
                                 code="bad-check-args", source=source)
            if not screw.head_d.value >= holes.spec.bore_d.value + _head_margin() - 1e-9:
                raise ModelError(_head_passes(screw, bolt, holes), code="bad-check-args", source=source)
        elif bolt.d != screw.d:
            raise ModelError(f"screw_fits: the {what} hole is for {bolt.name}, not {screw.name}",
                             code="bad-check-args", source=source)
        if what == "through" and holes.spec.seat is not None and bolt.head != screw.head:
            raise ModelError(_head_mismatch(screw, bolt, holes), code="bad-check-args", source=source)
        if what == "through" and holes.spec.seat == "counterbore":  # (fuzz B5): the head must enter it
            seat = next(s.d for s in holes.spec.segments if s.role == "seat")
            if not screw.head_d.value < seat.value - 1e-9:
                raise ModelError(_head_over_counterbore(screw, bolt, holes, seat), code="bad-check-args",
                                 source=source)
        if what == "into" and holes.spec.purpose == "tapped" and _other_thread(item, screw):
            raise ModelError(_thread_mismatch(screw, item), code="bad-check-args", source=source)
    forces = []
    for what, value in (("load", load), ("shear", shear)):
        if value is None:
            forces.append(None)
            continue
        value = require(value, "force", f"screw_fits {what}", source)
        if value.value < 0:
            raise ModelError(f"screw_fits {what}= is a force of 0 or more in total, shared by the screws (load is the "
                             f"pull along them), got {value}", code="bad-check-args", source=source)
        forces.append(value)
    if kind is not None and kind not in ("sustained", "short"):
        raise ModelError(f"screw_fits kind= is \"sustained\" (a belt's tension, a weight: creep and a safety factor "
                         f"of 4) or \"short\" (a push, a drive's peak: 2.5), got {value_text(kind)}",
                         code="bad-check-args", source=source)
    if isinstance(into, tuple):
        _one_kind(into, forces, source)
    if torque is not None:
        torque = require(torque, "torque", "screw_fits torque (the tightening torque: torque=0.5*N*m)", source)
        if not torque.value > 0:
            raise ModelError(f"screw_fits torque= is the torque the screws are tightened to, over 0, got {torque}",
                             code="bad-check-args", source=source)
    if kind is not None and load is None and shear is None:
        raise ModelError(f"screw_fits kind={value_text(kind)} rates a load, and there is none: give load= or shear= with it "
                         f"(alone it checks the fit only)", code="bad-check-args", source=source)
    return ScrewFits(screw, length, through, into, *forces, kind or "sustained", torque, name=name, source=source)


def _port_holes(value):
    """A hole-pattern port on its part's own Holes (a T-nut's `screws`, a bracket's `screws_a`) as those Holes (batch
    the router after-probes passed the port and were refused); anything else as given (a port on Holes with no
    hole spec keeps its refusal, naming the port)."""
    from aicad.core.features import Holes

    if (isinstance(value, Port) and isinstance(value.ref, Holes) and value.ref.owner is value.owner
            and value.ref.spec is not None):
        return value.ref
    return value


def _into_group(value, purposes: tuple, source) -> tuple:
    """`screw_fits(into=)` as a tuple of Holes (router after-probes a, b and c): one Holes; a hole-pattern
    port (its Holes); a part pattern (each instance's one Holes a screw goes into: a TNut's `thread`); or a list or
    tuple of these, flattened. The kernel pairs each through hole with its nearest into hole, whichever part holds
    it. A part pattern whose parts have no such Holes, or several, is refused naming them."""
    from aicad.core.features import Holes

    if isinstance(value, (list, tuple)):
        if not value:
            raise ModelError("screw_fits into= is an empty list: give the holes the screws go into, as "
                             "into=[n.thread for n in self.nuts]", code="bad-check-args", source=source)
        return tuple(h for item in value for h in _into_group(item, purposes, source))
    if isinstance(value, PartPattern):
        parts = list(value)
        made = [f for f in parts[0].features if isinstance(f, Holes) and f.spec is not None
                and f.spec.purpose in purposes] if parts else []
        if len(made) != 1:
            what = (f"several Holes a screw goes into ({', '.join(f.name for f in made)})" if made else
                    "no Holes made from " + " or ".join("hole." + p for p in purposes))
            fix = (f"name one, into=[p.{made[0].name} for p in self.{value.name}]" if made else
                   "give the holes the screws go into, a Holes or a list of them")
            raise ModelError(f"screw_fits into={value.path}: its parts have {what}: {fix}", code="bad-check-args",
                             source=source)
        return tuple(getattr(p, made[0].name) for p in parts)
    return (_port_holes(value),)


def _one_kind(group: tuple, forces: list, source) -> None:
    """A screw_fits group's into holes are of one kind, one hole spec and depth (one engagement and one
    depth are read for every screw), and, rated under a load, of one material."""
    first = group[0]

    def said(h) -> str:
        return f"{_holes_text(h)}, " + (f"{h.depth:g}mm deep" if h.depth is not None else "through")

    for h in group[1:]:
        if h.spec != first.spec or h.depth != first.depth:
            raise ModelError(f"screw_fits into= takes holes of one kind, each screw read against the same hole: "
                             f"{said(first)}, and {said(h)}: one screw_fits per kind of hole",
                             code="bad-check-args", source=source)
    materials = {str(getattr(h.owner, "material", "")) for h in group}
    if any(f is not None for f in forces) and len(materials) > 1:
        raise ModelError(f"screw_fits load= or shear= rates every screw against one material, and these into holes' "
                         f"parts are of {', '.join(sorted(materials))}: one screw_fits per material",
                         code="bad-check-args", source=source)


def _holes_text(value) -> str:
    """How a `screw_fits` refusal names what it was given (D1): a `Holes` by its path and how it was made
    (`case.vents (Holes(3mm), no hole spec)`), a port by its name and what it carries, else `value_text`; never a
    raw repr."""
    from aicad.core.features import Holes

    if isinstance(value, Holes):
        made = str(value.spec) if value.spec is not None else f"Holes({value_text(2 * value.r * mm)}), no hole spec"
        return f"{value.path} ({made}){screw_field_hint(value)}"
    if isinstance(value, Port):
        ref = value.ref
        if isinstance(ref, Holes) and ref.owner is value.owner:
            return (f"port {value} (a {value.kind} port on {_holes_text(ref)}; screw_fits takes the Holes itself: "
                    f"self.{value.owner.name or value.owner.path}.{ref.name})")
        return (f"port {value} (a {value.kind} port; screw_fits takes the Holes itself, a direct child's feature "
                f"like self.base.inserts)")
    return value_text(value)


def _head_margin() -> float:
    """How much wider than a maker's stated hole a screw's head must be to bear on it (mm; carry-over 1:
    `aicad.parts.bought.HEAD_MARGIN`, assumed)."""
    from aicad.parts.bought import HEAD_MARGIN  # the parts import this module

    return HEAD_MARGIN.value


def _head_passes(screw, bolt, holes) -> str:
    """Why `screw`, thinner than a maker's stated hole, cannot clamp through it (audit I12): its head is no wider
    than the hole and pulls through, or (carry-over 1) less than `HEAD_MARGIN` wider, bearing on a sliver.
    The fix: the hole's own screw, or the catalog's screws of its head that pass the hole and whose heads are at
    least that much wider than it."""
    from aicad.catalog import ITEMS, Bolt
    from aicad.parts.bought import HEAD_MARGIN

    bore, margin = holes.spec.bore_d, HEAD_MARGIN.value
    least = Quantity(bore.value + margin, "length")
    fits = sorted((b for b in ITEMS if isinstance(b, Bolt) and b.head == screw.head and b.metric
                   and b.d.value < bore.value and b.head_d.value >= least.value - 1e-9), key=lambda b: b.d.value)
    names = [b.name for b in fits]
    which = (f" ({names[0]})" if len(names) == 1 else f" ({names[0]} or {names[1]})" if len(names) == 2 else
             f" ({names[0]} to {names[-1]})" if names else "")
    over = screw.head_d.value - bore.value
    how = (f"passes through {holes.path}" if over <= 1e-9 else
           f"is only {value_text(Quantity(over, 'length'))} wider than {holes.path}")
    why = "" if over <= 1e-9 else (f": it bears on {value_text(Quantity(over / 2, 'length'))} a side and pulls "
                                   f"through (a head at least {value_text(HEAD_MARGIN)} wider, "
                                   f"{HEAD_MARGIN.source.note.split(';')[0]})")
    return (f"screw_fits: {screw.name}'s head ({value_text(screw.head_d)}) {how}, the maker's {value_text(bore)} hole "
            f"for {bolt.name}{why}: use {bolt.name}, or a screw whose head is at least {value_text(least)} across"
            f"{which}")


def _head_over_counterbore(screw, bolt, holes, seat: Quantity) -> str:
    """Why `screw` cannot seat in a counterbore no wider than its head (fuzz B5: a 6-32's 7.09mm head in a
    Keystone 728's 6.7mm counterbore rested on the face, and its grip was read from the floor it never reaches), and
    the hole's own screw, or the catalog's screws of its head that pass the hole (bearing on a maker's
    stated hole) and whose heads enter the counterbore."""
    from aicad.catalog import ITEMS, Bolt

    bore = holes.spec.bore_d
    least = bore.value + _head_margin() if holes.spec.fit == "stated" else 0.0
    fits = sorted((b for b in ITEMS if isinstance(b, Bolt) and b.head == screw.head and b.metric
                   and b.d.value < bore.value and least - 1e-9 <= b.head_d.value < seat.value - 1e-9
                   and (holes.spec.fit == "stated" or b.d == bolt.d)), key=lambda b: b.d.value)
    names = [b.name for b in fits]
    which = (f" ({names[0]})" if len(names) == 1 else f" ({names[0]} or {names[1]})" if len(names) == 2 else
             f" ({names[0]} to {names[-1]})" if names else "")
    maker = "the maker's, " if holes.spec.fit == "stated" else ""
    return (f"screw_fits: {screw.name}'s head ({value_text(screw.head_d)}) does not enter {holes.path}'s "
            f"{value_text(seat)} counterbore ({maker}for {bolt.name}): it would rest on the face, not the counterbore's "
            f"floor: use {bolt.name}, or a screw whose head is narrower than {value_text(seat)}{which}")


def screw_field_hint(holes) -> str:
    """R1: a bare `Holes` of a bought part whose spec has a `screw` field left None (a spec of your own): the field
    to add, `"; its spec names no screw: give it one, PillowBlockSpec(..., screw=M4)"`, the example screw the hole's
    own diameter takes (ISO 273's clearances bracket it, else the largest thinner); else ""."""
    if holes.spec is not None:
        return ""
    spec = getattr(holes.owner, "spec", None)
    if not is_dataclass(spec) or "screw" not in {f.name for f in fields(spec)}:
        return ""
    if spec.screw is not None:
        return ""
    from aicad.catalog import import_name
    from aicad.hole.make import screw_for_hole

    found = screw_for_hole(2 * holes.r * mm)
    example = import_name(found) or found.name if found is not None else "<the screw it takes>"
    return f"; its spec names no screw: give it one, {type(spec).__name__}(..., screw={example})"


def _other_thread(item, screw) -> bool:
    """Whether a tapped hole's `item` (a `Bolt`, or a `ThreadSpec`: G2a) is another thread than `screw`'s, of its
    diameter: another pitch (`M6x0.75`), a left hand, or another form than a screw's 60deg (metric and unified share
    it): a trapezoidal thread."""
    from aicad.thread.spec import SIXTY

    if getattr(item, "family", "metric") not in SIXTY or getattr(item, "hand", "right") != "right":
        return True
    return item.pitch is not None and screw.pitch is not None and abs(item.pitch.value - screw.pitch.value) > 1e-9


def _thread_mismatch(screw, item) -> str:
    """Why `screw` cannot go into a hole tapped for `item`, another thread of its diameter, and the fix."""
    from aicad.catalog import import_name
    from aicad.fastener.thread_sizes import unified_of
    from aicad.hole.checks import size_name
    from aicad.hole.make import designation

    mine, imported = import_name(screw) or screw.name, import_name(screw)
    tapped = item.label if hasattr(item, "label") else designation(item)
    inch = unified_of(screw.d.value, screw.pitch.value)
    taps = ([imported] if imported else []) + (
        [f'thread.metric("{size_name(screw)}")'] if size_name(screw).startswith("M") else
        ['thread.unified("{}-{}")'.format(*inch)] if inch is not None else [])
    tap, *others = taps or [mine]
    return (f"screw_fits: the into hole is tapped {tapped}, but {mine}'s thread is {designation(screw)}: tap it "
            f"hole.tapped({tap}){''.join(f', or {t}' for t in others)}")


_SEAT_FOR = {"flat": "countersink", "oval": "countersink", "socket": "counterbore"}
_SEATED = {"countersink": "countersunk", "counterbore": "counterbored"}


def _head_mismatch(screw, bolt, holes) -> str:
    """Why a `screw` whose head differs from the one `holes` is seated for cannot be checked, and the fix: the
    seat's screw, or a seat for this one (a socket head stands proud of a countersink; a flat head's length is
    overall, not from a counterbore's floor), or no seat for a head that bears on the face (button, pan, hex)."""
    from aicad.catalog import import_name

    mine, theirs = import_name(screw) or screw.name, import_name(bolt) or bolt.name
    article = "an" if screw.head[:1] in "aeiou" else "a"
    seat = _SEAT_FOR.get(screw.head)
    own = f"hole.clearance({mine}, seat='{seat}')" if seat else f"hole.clearance({mine}), its head on the face"
    return (f"screw_fits: {mine} is {article} {screw.head} head but {holes.path} is {_SEATED[holes.spec.seat]} for "
            f"{theirs}: use {theirs}, or {own}")

