"""`HoleSpec` (M6a spec §1, §3): what a hole is for, its cross-sections from the surface down (`Segment`s) at their
nominal (standard) sizes, the checks it brings and a source per number. `resolve(process, profile)` gives the sizes
a part of that process builds, applying the process once: on FDM a segment's allowance (`[fits] hole`, a bore fit's
own, or none for an as-printed pilot); under any other process the nominal sizes. `explain()` says how each number
came about.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.units import Quantity, mm, value_text
from aicad.core.hole_base import HoleError, HoleSpecBase  # noqa: F401  (HoleError re-exported)
from aicad.errors import caller_source
from aicad.process import HoleRules, house_printer, print_setting, printer_settings, process_kinds, processes
from aicad.profile import Profile, active_profile
from aicad.run_context import note_inherited


# What FDM adds to a segment, by its `allowance`: "hole" the profile's `[fits] hole`; "none" nothing (an as-printed
# value measured on prints: a pilot); a bore fit its own allowance on the diameter, added to the shaft (QIDI's knob
# guide: press 0.05mm a side, snug 0.1 to 0.15mm a side, slide 0.3 to 0.4mm on the diameter). "nut" (D1) is the
# profile's `[fits] nut`, a nut pocket's play, added on every process. "clamp" (G2b) is `[fits] clearance`, a belt
# clamp slot's play across the belt, added on every process.
BORE_FITS = {"press": 0.1 * mm, "snug": 0.25 * mm, "slide": 0.4 * mm}
ALLOWANCES = ("hole", "none", *BORE_FITS, "nut", "clamp")
# A machined bore's fit, named for the drawing (ISO 286): metadata only.
MACHINED_FITS = {"press": "press: give the interference on the drawing", "snug": "H7", "slide": "H7"}
SHAPES = ("circle", "d", "cone", "hex", "rect")
CHECK_KINDS = ("insert wall", "pilot wall", "under seat", "panel")
TEARDROP_WITHIN = 1.0  # deg: on FDM, a plain round bore whose axis is this close to horizontal is a teardrop
TEARDROP_CLIP = 1.2  # its point is clipped flat this many radii above its centre


def mm_text(x: float) -> str:
    """`7.32mm`: a length in mm, to 1e-6mm."""
    return f"{round(x, 6):g}mm"


@dataclass(frozen=True)
class Segment:
    """One cross-section of a hole, from the surface down, at its nominal size: a `"circle"` of diameter `d`; a `"d"`, a
    circle of `d` cut by a flat facing +v of the drilled face (or `flat_toward`, `"+u"`, `"-u"`, `"+v"`, `"-v"` of the
    face or `"+x"` to `"-z"` of the part), `flat` from the far side (as `Sketch.d_shape`); a
    `"cone"` from `d` (its mouth) to `d_end` over `length`, `angle` included; or a `"hex"`, a hexagon `d` across its
    flats (a nut's pocket, D1; the kernel turns it); or a `"rect"`, a belt clamp's slot `d` wide across the belt (G2b:
    its length the spec's `clamp_length`). `length` None runs to the hole's depth (the last segment only).
    `role` is the face role it cuts (`"wall"`; `"seat"` for a counterbore or countersink; `"pocket"` for a nut trap's
    hex), `allowance` what FDM adds (`ALLOWANCES`), `label` and `note` (the nominal size's derivation) what `explain()`
    says."""

    shape: str
    d: Quantity
    length: Quantity | None
    role: str = "wall"
    flat: Quantity | None = None
    d_end: Quantity | None = None
    angle: Quantity | None = None
    allowance: str = "hole"
    flat_toward: str | None = None
    label: str = field(default="bore", compare=False)
    note: str = field(default="", compare=False)

    def __post_init__(self):
        if self.shape not in SHAPES:
            raise HoleError(f"Segment shape is one of {', '.join(SHAPES)}, got {value_text(self.shape)}",
                            source=caller_source())
        if self.allowance not in ALLOWANCES:
            raise HoleError(f"Segment allowance is one of {', '.join(ALLOWANCES)}, got {value_text(self.allowance)}",
                            source=caller_source())


@dataclass(frozen=True)
class CheckSpec:
    """A check a spec-made `Holes` brings (M6a spec §4): `kind` (`CHECK_KINDS`), the least and most it allows
    (`minimum` None for `"under seat"`: the profile's `min_wall`) and `why`, the rule's source in a few words."""

    kind: str
    minimum: Quantity | None = None
    maximum: Quantity | None = None
    why: str = ""

    def __post_init__(self):
        if self.kind not in CHECK_KINDS:
            raise HoleError(f"CheckSpec check kind is one of {', '.join(CHECK_KINDS)}, got {value_text(self.kind)}",
                            source=caller_source())


@dataclass(frozen=True)
class ResolvedSegment:
    """A `Segment` at the size a process builds: lengths in mm, `angle` in deg."""

    shape: str
    d: float
    length: float | None
    role: str = "wall"
    flat: float | None = None
    d_end: float | None = None
    angle: float | None = None
    flat_toward: str | None = None


@dataclass(frozen=True)
class Resolved:
    """A `HoleSpec` for one process: its `segments`; `teardrop` True for a plain round bore where the process cuts
    teardrops (`HoleRules.teardrop`, FDM's: the kernel cuts it as a teardrop when its axis lies horizontal; a D there
    turns flat up and clips a teardrop at its flat, `kernel.holes.hole_outline`); `max_overhang` the printer's (deg),
    at which its sides rise (None where the process cuts none); `fit_class` a machined bore's ISO 286 class; `lines`, the explanation; `thread` a
    modelled tapped hole's internal `ThreadForm` (G2a: the kernel cuts it after the bore), else None; `rules` the
    process's `HoleRules` (`aicad.process.Process.holes`), which the kernel reads for a teardrop's point and a nut
    trap's bridge."""

    process: str
    segments: tuple[ResolvedSegment, ...]
    teardrop: bool
    max_overhang: float | None
    fit_class: str | None
    lines: tuple[str, ...]
    thread: object = None
    # a slotted clearance hole's `(free length mm, along)` (`hole.clearance(..., slot=, along=)`)
    slot: tuple | None = None
    rules: HoleRules = HoleRules()


@dataclass(frozen=True)
class HoleSpec(HoleSpecBase):
    """A hole and what it is for (M6a spec §1), made by `hole.clearance`, `hole.tapped`, `hole.pilot`, `hole.insert`,
    `hole.bore`, `hole.panel`, `hole.nut_trap` (D1) or `mech.belt_clamp` (G2b: `teeth`, `clamp_length`, `along`,
    `teeth_on`); `Holes(spec, at=...).through(face)` cuts it. a slotted clearance hole's
    `slot_length` and `slot_along` (`hole.clearance(M4, slot=4*mm, along="x")`). `purpose` names the
    constructor; `item` the screw, insert, shaft, bearing, diameter or panel part; `fit` the fit's canonical name;
    `segments` from the surface down, nominal; `thread` a tapped hole's designation (a cosmetic thread); `checks` the
    checks it brings; `sources` a citation per number; `seat`, `recess` a seated clearance hole's; `call` how it was
    made (`str(spec)`); `thread_spec` a tapped hole's `ThreadSpec` when given one (else the bolt's thread,
    `thread.thread_of`), `modelled` its choice (None: modelled on FDM only, G2a). A nut trap's (D1): `slot` the side its
    drop-in slot leaves by (`"+u"`, `"-u"`, `"+v"`, `"-v"` of the drilled face) or None, `roof` `"bridge"` (a one-layer
    bridge over the bore where the pocket's floor prints as a ceiling) or None, `inset` how far below the face a slotted
    trap's pocket starts (None: at the face)."""

    purpose: str
    item: object
    fit: str | None
    segments: tuple[Segment, ...]
    thread: str | None = None
    checks: tuple[CheckSpec, ...] = ()
    sources: tuple[str, ...] = ()
    seat: str | None = None
    recess: Quantity | None = None
    call: str = field(default="", compare=False)
    thread_spec: object = None
    modelled: bool | None = None
    slot: str | None = None
    roof: str | None = None
    inset: Quantity | None = None
    # G2b, a belt clamp's (`mech.belt_clamp`): the teeth moulded in (None: a plain slot), the slot's length, the
    # drilled face's axis it runs along ("u" or "v"), the wall its ridges stand on ("+u", "-u", "+v", "-v")
    teeth: int | None = None
    clamp_length: Quantity | None = None
    along: str | None = None
    teeth_on: str | None = None
    # R2: a tapped hole's thread length from its mouth (`hole.tapped(..., thread_length=)`), None: the hole's whole depth
    thread_length: Quantity | None = None
    # a maker's stated hole whose drawing names its screw (`hole.clearance(M2, d=2*mm, named=True)`)
    named: bool = False
    # a slotted clearance hole (`hole.clearance(M4, slot=4*mm, along="x")`): the free length its
    # screw's centre may sit anywhere along (each segment drawn as a slot of its own diameter's width, this much
    # longer than wide), and the direction in the drilled face it runs along ("+u", "+v" of the face or "+x", "+y",
    # "+z" of the part, as it lies in the face)
    slot_length: Quantity | None = None
    slot_along: str | None = None
    # hardware spec §3: a bore's ISO 286 class where it is no machining default (`hole.dowel`'s reamed H7, its slip
    # bore's F7): the drawing's class on a part not printed, in place of MACHINED_FITS' by `fit`
    iso_fit: str | None = None
    # hardware spec §5: the least and most thread a screw engages in a pilot (a thread-forming screw's, by its plastic)
    # or a clinch fastener's thread (`hole.clinch_thread`), None: the purpose's own rule (`hole.checks.min_engagement`);
    # a forming pilot's plastic (EJOT PT's table) and the nominal wall its boss stands on (`mould-boss-sink`)
    engagement: Quantity | None = None
    engage_most: Quantity | None = None
    plastic: str | None = None
    wall: Quantity | None = None

    def __str__(self) -> str:
        return self.call or f"hole.{self.purpose}({self.item})"

    @property
    def depth(self) -> Quantity | None:
        """The hole's own depth, seat included: its segments' lengths when the last has one (an insert's blind
        hole); None (through) otherwise."""
        if self.segments[-1].length is None:
            return None
        return sum((s.length for s in self.segments), 0 * mm)

    @property
    def seat_length(self) -> Quantity:
        """How deep its seat goes (a counterbore's depth, a countersink's cone); 0mm without one."""
        return sum((s.length for s in self.segments if s.role == "seat"), 0 * mm)

    @property
    def bore_d(self) -> Quantity:
        """Its deepest segment's nominal diameter: the bore the screw or shaft passes."""
        return self.segments[-1].d

    def resolve(self, process: str, profile: Profile | None = None) -> Resolved:
        """The sizes a part of `process` builds (M6a spec §3), the allowances read from `profile` (default: the
        active one), as the process's `HoleRules` and `ThreadRules` say (`aicad.process.Process.holes`, `.threads`):
        each segment plus its allowance where it has `allowance` (FDM), else the nominal sizes. A tapped hole is
        modelled where the process's threads are `modelled` (FDM) and wherever `modelled=True` (`_resolve_modelled`),
        and `modelled=False` there is refused (`bad-hole`)."""
        kinds = processes()
        if not isinstance(process, str) or process not in kinds:
            raise HoleError(f"unknown process {value_text(process)} (processes: {process_kinds()})",
                            source=caller_source())
        p = profile if profile is not None else active_profile()
        made = kinds[process]
        rules, threads = made.holes, made.threads
        if self.purpose == "tapped" and (self.modelled if self.modelled is not None else threads.modelled):
            return self._resolve_modelled(process, p, threads.printed)
        if threads.modelled and self.purpose == "tapped":
            raise HoleError(_tapped_where_modelled(self.item, self))
        segments, lines = [], [f"{self} under {process}:"]
        for s in self.segments:
            if s.allowance == "nut":  # D1: a nut pocket's play, on every process
                add, why = p.nut_allowance.value, "[fits] nut (a nut pocket's play, every process)"
            elif s.allowance == "clamp":  # G2b: a belt clamp's slot, its play across the belt on every process
                add, why = p.fits["clearance"].value, "[fits] clearance (a belt slot's play, every process)"
            else:
                add, why = _printed_allowance(s, p) if rules.allowance else (0.0, f"{process}: nominal, no allowance")
            r = ResolvedSegment(s.shape, s.d.value + add, None if s.length is None else s.length.value, s.role,
                                None if s.flat is None else s.flat.value + add,
                                None if s.d_end is None else s.d_end.value + add,
                                None if s.angle is None else s.angle.value, s.flat_toward)
            segments.append(r)
            lines.append(_line(s, r, add, why))
        depth = self.depth
        lines.append(f"  depth: {'through' if depth is None else mm_text(depth.value) + ', blind'}")
        fit_class = (self.iso_fit or MACHINED_FITS.get(self.fit)) if self.purpose == "bore" and not rules.allowance \
            else None
        if fit_class is not None:
            lines.append(f"  fit: {fit_class} (ISO 286)")
        if self.thread is not None:
            lines.append(f"  thread: {self.thread} (cosmetic: the tap drill is modelled, not the thread)")
        if self.purpose == "pilot" and self.plastic is not None:
            lines.append(f"  engagement: at least {mm_text(self.engagement.value)} (EJOT PT in {self.plastic})"
                         + (f"; the boss stands on a {mm_text(self.wall.value)} wall (mould-boss-sink)"
                            if self.wall is not None else ""))
        elif self.purpose == "pilot" and not rules.allowance and getattr(self.item, "kind", None) != "wood_screw":
            lines.append(f"  note: a pilot is sized for a print; on a {process} part this is a tap drill (machine) or "
                         f"a thread-forming screw's hole; hole.tapped({_who(self.item)}) records the thread")
        lines += [f"  check {c.kind}: {_bounds(c)}" for c in self.checks]
        slot = None
        if self.slot_length is not None:
            slot = (self.slot_length.value, self.slot_along)
            lines.append(f"  slot: {mm_text(slot[0])} free along {self.slot_along} (each segment a slot its own "
                         f"width wide, {mm_text(slot[0])} longer than wide: the screw sits anywhere over the "
                         f"{mm_text(slot[0])}, +/-{mm_text(slot[0] / 2)} from the hole's centre)"
                         + ("; never a teardrop" if rules.teardrop else ""))
        teardrop = rules.teardrop and len(segments) == 1 and segments[0].shape == "circle" and slot is None
        if teardrop:
            lines.append("  across a horizontal axis on FDM: cut as a teardrop (Holes(..., teardrop=False) keeps it "
                         "round)")
        elif rules.teardrop and len(segments) == 1 and segments[0].shape == "d" and segments[0].flat_toward is None:
            lines.append("  across a horizontal axis on FDM: its flat turned toward the print direction, the round part "
                         "rising in a teardrop's sides to it (Holes(..., teardrop=False) keeps a plain D, flat on +v)")
        if self.purpose == "nut_trap":
            down = ("the pocket's floor prints as a ceiling (the hole drilled up the print direction), or a buried "
                    "pocket's top does (drilled down it)")
            roof = "open" if not self.roof else (f"a one-layer bridge over the bore where {down}" if rules.roof else
                                                 f"open under {process} (roof='bridge' is printed: FDM only)")
            lines.append(f"  roof: {roof}")
            if self.slot:
                lines.append(f"  hex: two flats along the slot ({self.slot}), whatever the print direction (the nut "
                             "slides in along them)")
            else:
                lines.append("  hex: a flat toward the print direction across a horizontal FDM axis (a short "
                             "bridge), else two flats along the face's u")
            if self.slot:
                lines.append(f"  slot: toward {self.slot} out of the part, the pocket's across-flats wide, "
                             f"inset {mm_text(self.inset.value)}")
        lines += ["  sources:", *(f"    {source}" for source in self.sources)]
        return Resolved(process, tuple(segments), teardrop,
                        printer_settings(p).max_overhang.value if rules.teardrop else None, fit_class, tuple(lines),
                        slot=slot, rules=rules)

    def _resolve_modelled(self, process: str, p: Profile, printed: bool) -> Resolved:
        """A modelled tapped hole (G2a spec §2.2): one round bore at the thread's internal root (D1, plus
        `[fits] thread` a side where the process's threads are `printed`, FDM's), never a teardrop; the thread itself
        is `Resolved.thread`, which the kernel cuts after the bore (`kernel.threads.tapped_threads`)."""
        from aicad.thread.spec import CLEARANCE, FLOOR_D, SCREWS, ThreadError, thread_of

        spec = self.thread_spec if self.thread_spec is not None else thread_of(self.item)
        if printed and spec.family in SCREWS and spec.major_d.value < FLOOR_D - 1e-9:
            raise ThreadError(_floor_where_printed(self.item, spec))
        form = spec.form(external=False, process=process, profile=p)
        bore = ResolvedSegment("circle", 2 * form.root_r, None, "wall")
        lines = [f"{self} under {process}:"]
        minor = mm_text(spec.minor_d.value)
        if form.clearance:
            lines.append(f"  bore: the internal minor diameter {minor} + 2 x [fits] thread {mm_text(form.clearance)} "
                         f"= {mm_text(2 * form.root_r)}")
            lines.append(f"  thread: {spec.label} modelled, its basic profile, [fits] thread "
                         f"{mm_text(form.clearance)} a side (FDM)")
        else:
            lines.append(f"  bore: the internal minor diameter {minor} (basic)")
            lines.append(f"  thread: {spec.label} modelled, its basic profile, class {form.tolerance} on the drawing")
        lines.append(f"  countersinks: 90deg to {mm_text(2 * (form.crest_r + spec.pitch.value))} at each open end "
                     f"(the thread starts 0.01mm inside the faces, OCCT-043)")
        depth = self.depth
        lines.append(f"  depth: {'through' if depth is None else mm_text(depth.value) + ', blind'}")
        lines += ["  sources:", *(f"    {s}" for s in (spec.source, *((CLEARANCE,) if printed else ())))]
        return Resolved(process, (bore,), False, None, None, tuple(lines), thread=form,
                        rules=processes()[process].holes)

    def note_profile_reads(self) -> None:
        """Read the profile fields this spec's evaluation uses (`note_profile_reads`, by its purpose)."""
        note_profile_reads(thread=self.purpose == "tapped", nut=self.purpose == "nut_trap",
                           clamp=self.purpose == "belt_clamp")

    def read_profile(self, part, profile: Profile) -> None:
        """Read the direction `part` is printed in, by its own process's printer: its teardrops point up it."""
        print_setting(part, profile, "print_direction")

    def explain(self, *, process: str, profile: Profile | None = None) -> str:
        """The resolution as text (M6a spec §1): each segment's nominal size and its derivation, what `process`
        adds and why, the depth, the fit or thread, the checks and the sources. A refusal is returned as text."""
        from aicad.thread.spec import ThreadError

        try:
            return "\n".join(self.resolve(process, profile).lines)
        except (HoleError, ThreadError) as err:
            return f"{self} under {process}: refused ({err.code}): {err.message}"


def note_profile_reads(profile: Profile | None = None, *, thread: bool = False, nut: bool = False,
                       clamp: bool = False) -> None:
    """Read the profile fields a spec hole's evaluation uses (`[fits] hole`, `max_overhang`, the process; with
    `thread`, a tapped hole's, `[fits] thread`; with `nut`, a nut trap's, `[fits] nut` and the layer height, its
    bridge's; with `clamp`, a belt clamp's, `[fits] clearance`, G2b), so a part recording one holds them in its cache
    key (`aicad.cache`): its geometry depends on them. The direction it is printed in is read for the part
    (`HoleSpec.read_profile`): its own printer's."""
    p = profile if profile is not None else active_profile()
    p.hole_allowance, p.process  # noqa: B018 (the reads are the point)
    if house_printer() is not None:
        printer_settings(p).max_overhang  # noqa: B018
        if nut:
            printer_settings(p).layer_height  # noqa: B018
    note_inherited("process")
    note_inherited("print_direction")
    if thread:
        p.thread_clearance  # noqa: B018
    if nut:
        p.nut_allowance  # noqa: B018
    if clamp:
        p.fits  # noqa: B018


def _printed_allowance(s: Segment, p: Profile) -> tuple[float, str]:
    if s.allowance == "hole":
        if p.hole_allowance.value == 0:
            return 0.0, "no FDM hole allowance ([fits] hole = 0)"
        return p.hole_allowance.value, "FDM hole allowance ([fits] hole)"
    if s.allowance in BORE_FITS:
        return BORE_FITS[s.allowance].value, f"FDM {s.allowance} fit"
    return 0.0, "as printed, no allowance"


def _line(s: Segment, r: ResolvedSegment, add: float, why: str) -> str:
    """One segment's line: `  countersink mouth (M3_FLAT, ISO 10642, 90deg): head 6.72mm + recess 2 x 0.2mm x
    tan(45deg) = 7.12mm, + FDM hole allowance ([fits] hole) 0.2mm = 7.32mm; to 3.6mm at 90deg, 1.86mm deep`."""
    nominal = f"{s.note} = {mm_text(s.d.value)}" if s.note else mm_text(s.d.value)
    text = f"  {s.label}: {nominal}" + (f", + {why} {mm_text(add)} = {mm_text(r.d)}" if add else f" ({why})")
    if s.flat is not None:
        text += f"; across the flat {mm_text(s.flat.value)}" + (f" + {mm_text(add)} = {mm_text(r.flat)}" if add else "")
        if s.flat_toward is not None:
            text += f"; the flat faces {s.flat_toward}" + (" of the part" if s.flat_toward[1] in "xyz" else
                                                           " of the drilled face")
    if s.shape == "hex":  # after-probe P3: the width a wall beside the pocket has to clear
        text += f" across flats, {mm_text(round(r.d * 2 / 3 ** 0.5, 2))} across corners"
    if s.shape == "cone":
        text += f"; to {mm_text(r.d_end)} at {s.angle.value:g}deg, {mm_text(s.length.value)} deep"
    elif s.length is not None:
        text += f", {mm_text(s.length.value)} deep"
    return text


def _bounds(c: CheckSpec) -> str:
    if c.minimum is None:
        return "the profile's min_wall"
    if c.maximum is None:
        return f">= {c.minimum} ({c.why})"
    return f"{c.minimum} to {c.maximum} ({c.why})"


def _who(item) -> str:
    """How the user imports `item` (`M3`), else its own name."""
    from aicad.catalog import import_name

    return import_name(item) or item.name


def _insert_for(item) -> str:
    """The catalog's heat-set insert of `item`'s diameter as the user writes it (`hole.insert(M3_HEATSET)`), else
    how to make one."""
    from aicad.catalog import Insert, import_name
    from aicad.catalog.data import ITEMS

    insert = next((i for i in ITEMS if isinstance(i, Insert) and i.bolt.d == item.d), None)
    return f"hole.insert({import_name(insert) or insert.name})" if insert is not None else \
        "a heat-set insert of your own, hole.insert(Insert(...))"


def _screw_name(item) -> str:
    """How the user imports `item` (`M3`); for a `ThreadSpec`, the catalog bolt of its diameter and pitch, else
    its designation."""
    from aicad.catalog import Bolt, import_name
    from aicad.catalog.data import ITEMS

    name = import_name(item)
    if name is None and not isinstance(item, Bolt):
        twin = next((b for b in ITEMS if isinstance(b, Bolt) and b.d == item.d and b.pitch == item.pitch
                     and b.head == "socket"), None)
        name = import_name(twin) if twin is not None else None
    return name or item.name


def _tapped_where_modelled(item, spec: HoleSpec) -> str:
    """The refusal of `hole.tapped(..., modelled=False)` where the process models its threads (`ThreadRules.modelled`,
    FDM's; G2a: a tapped hole is modelled there unless `modelled=False`), naming the insert of the item's diameter when the catalog has one."""
    return (f"{spec} is cosmetic: a print cannot take a tap drill and a thread as metadata; leave modelled out (a "
            f"printed thread) or use {_insert_for(item)} or hole.pilot({_screw_name(item)}, kind='machine')")


def _floor_where_printed(item, thread) -> str:
    """The refusal of a hole tapped for a screw below M5's diameter where the process prints its threads (`ThreadRules.printed`,
    FDM's; G2a spec §2.1, `bad-thread`), naming the insert of its
    diameter when the catalog has one and the machine-screw pilot."""
    return (f"{thread.label}: printed threads below M5 do not hold; use {_insert_for(item)} or a pilot, "
            f"hole.pilot({_screw_name(item)}, kind='machine')")
