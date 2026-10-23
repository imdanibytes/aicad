"""Cable clips (W2 spec §2 to §4): `Clip(spec, on=, face=, at=, along=)`, a bought clip declared in one line on its
host's face. aicad places it on the face (`ClipFrame`, resolved by `aicad.kernel.clips` once the host is placed), draws
it as its row's envelope, cuts its mount in the host by the host's process (`MountCut`, a `Cut` whose tool is the
clip's mount, not its body: `parts.clip_rules.mount_plan`) and gives the cable its height in it (the `cable` port, the
cable's axis at the clip's seat, n along the run). Pure Python.

    self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=225*mm, z=300*mm), along="z", fix="screw")
    self.z_cable = Cable("CF10_4X05C", ends=(...), via=[self.x.chain, self.drop, self.foot])

Assigned, it registers the clip (`drop`) and its mount (`drop_mount`, the host's cut), as `wood.butt_hinge` registers
its hinges and their cuts."""
import math
from dataclasses import dataclass

from aicad.core.boolean import Cut
from aicad.core.directions import direction, direction_name
from aicad.core.features import Box, Cylinder, Extrude
from aicad.core.datums import Datum
from aicad.core.part import Assembly, Part, PartPattern, Port, _recording
from aicad.core.sketch import Sketch
from aicad.core.units import Quantity, mm, value_text
from aicad.core.xyz import PartPoint
from aicad.errors import AicadError, caller_source
from aicad.parts.clip_data import CLIPS, EDGE_JAWS, TIES, ClipSpec, TieSpec, clip


class ClipError(AicadError):
    """A clip that cannot be declared or placed (W2 spec §2): a host that is not a direct child, no planar face with
    that normal under `at`, `along` out of the face's plane, a family the host's process refuses, `fix="screw"` on a
    row with no fixing hole, a tie wider than the row takes; at the `Clip(...)` line, naming the fix."""

    code = "bad-clip"


FIXES = ("adhesive", "screw", "both")
_AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}


@dataclass(frozen=True, eq=False)
class ClipFrame:
    """Where a `Clip` sits (W2 spec §2): on its host's planar face whose outward normal is the clip's `face`, under its
    `at`, its +x along the run; resolved by the kernel once the host is placed (`kernel.clips.clip_frame`), as a
    meeting's edge frame is."""

    clip: "Clip"
    _aicad_clip_frame = True

    def __str__(self) -> str:
        c = self.clip
        return f"{c.host.path}'s {direction_name(c.face)} face at {c.at}"

    def code(self) -> str:
        return f"<{self}>"


def _spec(spec, source) -> ClipSpec:
    if isinstance(spec, ClipSpec):
        return spec
    key = spec.strip().upper() if isinstance(spec, str) else None
    if key not in CLIPS:
        raise ClipError(f"Clip {value_text(spec)}: aicad.parts has {', '.join(CLIPS)} (aicad catalog clip); a clip of "
                        f"your own is ClipSpec(name=..., family=\"adhesive_base\", footprint=(20*mm, 20*mm), "
                        f"height=4*mm, tie_max=4.8*mm, source=\"its datasheet\")", source=source)
    return CLIPS[key]


def _tie(value, spec: ClipSpec, source) -> TieSpec | None:
    """The tie a tie-based row takes: `value` (a name or a `TieSpec`), else the row's own, else the widest catalogue
    tie within its G (W2 spec §2; a bundle that needs another is `cables_ok`'s tie rule). None for a clip that holds
    the cable itself (a one-piece clip, a P-clip, a clamp ring)."""
    if spec.seat == "bore":
        if value is not None:
            raise ClipError(f"Clip {spec.name} holds its cable in its opening: it takes no tie (leave tie= out)",
                            source=source)
        return None
    if spec.loop is not None and spec.bundle is not None:  # its own tie, moulded on (a fir tree's T50S)
        if value is not None:
            given = value if isinstance(value, TieSpec) else TIES.get(value.strip().upper()) \
                if isinstance(value, str) else None
            wide = given.width.value if given is not None else 0.0
            takes = _rows(families=(spec.family,), not_=(spec.name,), where=lambda c: c.seat == "rests" and not (
                c.loop is not None and c.bundle is not None) and (c.tie_max is None or c.tie_max.value >= wide - 1e-9))
            other = f"a mount that takes {'it' if given is not None else 'one'} ({takes[0].name})" if takes else \
                "a ClipSpec of your own that takes it"
            raise ClipError(f"Clip {spec.name} comes with its own tie ({spec.tie_max.value:g}mm, "
                            f"{spec.loop.value:g}N): leave tie= out, or {other}", source=source)
        return None
    if value is None:
        value = spec.tie
    if value is None:
        g = spec.tie_max.value if spec.tie_max is not None else math.inf
        fits = sorted((t for t in TIES.values() if t.width.value <= g + 1e-9), key=lambda t: -t.width.value)
        if not fits:
            raise ClipError(f"no catalogue tie fits {spec.name}'s {g:g}mm: a tie of your own (TieSpec(name=..., "
                            f"width=..., thickness=..., source=...)) as tie=", source=source)
        return fits[0]
    if isinstance(value, TieSpec):
        found = value
    else:
        key = value.strip().upper() if isinstance(value, str) else None
        if key not in TIES:
            raise ClipError(f"tie {value_text(value)}: aicad.parts has {', '.join(TIES)} (aicad catalog tie); a tie of "
                            f"your own is TieSpec(name=..., width=3.6*mm, thickness=1.2*mm, source=\"its datasheet\")",
                            source=source)
        found = TIES[key]
    if spec.tie_max is not None and found.width.value > spec.tie_max.value + 1e-9:
        narrower = [t.name for t in TIES.values() if t.width.value <= spec.tie_max.value + 1e-9]
        wider = _rows(families=(spec.family,), not_=(spec.name,),
                      where=lambda c: c.tie_max is not None and c.tie_max.value >= found.width.value - 1e-9)
        fixes = " or ".join([*narrower[:1], *(c.name for c in wider[:1])]) or "a tie of your own"
        raise ClipError(f"{found.name} ({found.width.value:g}mm) is wider than {spec.name}'s {spec.tie_max.value:g}mm "
                        f"({spec.tie_max.source.title}): {fixes}", source=source)
    return found


def _rows(**kw) -> list:
    """The catalogue rows a refusal at a `Clip` line names (`clip_rules.rows_for`, the helper every refusal uses): the
    host's wall is not built yet there (`Case.wall` None), so a row is chosen by its fixing, its tie and its windows,
    and the mount rule checks its mount where it sits (`cables_ok`'s mount, with that case's own offers)."""
    from aicad.parts.clip_rules import Case, rows_for

    return rows_for(Case(process="", wall=None), **kw)


def _fix(value, spec: ClipSpec, source) -> str | None:
    family = spec.family
    if value is None:
        return {"adhesive_base": "adhesive", "adhesive_clip": "adhesive", "screw_base": "screw",
                "p_clip": "screw"}.get(family)
    if value not in FIXES:
        raise ClipError(f"fix is one of {', '.join(FIXES)} (how a base is fixed), got {value_text(value)}",
                        source=source)
    if family not in ("adhesive_base", "adhesive_clip", "screw_base", "p_clip"):
        raise ClipError(f"Clip {spec.name} is a {family} clip: its mount is its family's, so it takes no fix= (leave it "
                        f"out)", source=source)
    if value in ("screw", "both") and spec.fixing is None:
        takes = (_rows(families=(spec.family,), fix=value) or _rows(families=("adhesive_base",), fix=value)
                 or _rows(fix=value))  # its own family's first, then an adhesive base with a hole
        sizes = {}  # two sizes to choose from, not two of one size (MB3A and its SolidTack twin)
        for c in takes:
            sizes.setdefault(c.footprint[0].value * c.footprint[1].value if c.footprint else c.name, c.name)
        others = f"a row with one ({', '.join(list(sizes.values())[:2])})" if takes else "a ClipSpec of your own"
        raise ClipError(f"Clip {spec.name} has no fixing hole for fix=\"{value}\": fix=\"adhesive\", or {others}",
                        source=source)
    if value in ("adhesive", "both") and spec.adhesive is None:
        raise ClipError(f"Clip {spec.name} has no adhesive (a screw base): fix=\"screw\"", source=source)
    return value


def _in_plane(at: PartPoint, n, source) -> None:
    """Refuse an `at` that leaves out a coordinate in the face's plane (only the one along its normal may be left out,
    as L1's `bad-point`): it would sit at 0 there."""
    missing = [axis for axis, c, k in zip("xyz", at.coords, n) if c is None and abs(abs(k) - 1) > 1e-9]
    if missing:
        given = [f"{axis}={c:g}*mm" for axis, c in zip("xyz", at.coords) if c is not None]
        fill = [f"{axis}=..." for axis in missing]
        raise ClipError(f"at={at} leaves out {' and '.join(missing)}, which {'lies' if len(missing) == 1 else 'lie'} in "
                        f"the {direction_name(n)} face's plane: give {'it' if len(missing) == 1 else 'them'} "
                        f"(at=xyz({', '.join(given + fill)}); only the coordinate along the face's normal may be left "
                        f"out)", source=source)


def _along(value, n, source) -> tuple:
    try:
        a = _AXES[value] if isinstance(value, str) and value in _AXES else direction(value, "Clip along", source)
    except AicadError:
        raise ClipError(f"along is the axis the cable runs on, in the host's axes and the face's plane (\"x\", \"y\", "
                        f"\"z\" or a vector), got {value_text(value)}", source=source) from None
    if abs(sum(x * y for x, y in zip(a, n))) > 1e-6:
        inplane = [k for k, v in _AXES.items() if abs(sum(x * y for x, y in zip(v, n))) < 1e-9]
        words = (f"\"{inplane[0]}\" or \"{inplane[1]}\"" if len(inplane) == 2 else "a vector in its plane")
        raise ClipError(f"along={value_text(value)} is out of the {direction_name(n)} face's plane: the cable runs "
                        f"along the face, {words}", source=source)
    return a


class Clip(Part):
    """`Clip(spec, *, on, face, at, along, tie=None, fix=None)` (W2 spec §2): a bought clip (`spec`, a catalogue name,
    `aicad catalog clip`, or a `ClipSpec`) on `on` (a direct child part of this assembly), on its planar face whose
    outward normal is `face` (in the host's axes: "+z"), under `at` (a point in the host's axes, `xyz(...)`, the one
    along the normal left out, or a frame port: projected onto that face), the cable running along `along` ("x", "y",
    "z" or a vector in the face's plane; the sense is whichever turns the cable less). `tie` a tie-based row's tie
    (default: its own, else the widest catalogue tie within its G); `fix` a base's fixing: "adhesive" (an adhesive
    row's default), "screw" (a screw through its fixing hole, the screw aicad's clearance table picks) or "both".
    Assigned (`self.drop = Clip(...)`), it registers its mount as `drop_mount`, a cut of its host. Its `cable` port is
    the cable's axis at its seat (`via=[self.drop]` passes the cable through it, straight across its width). It moves
    with its host (a motion carrying the host carries it), has no mass and joins nothing in `holds`. Errors are
    `bad-clip`, at this line."""

    process = "none"
    spec: ClipSpec = clip("HT_MB4A")

    def __init__(self, spec="HT_MB4A", *, on, face, at, along, tie=None, fix=None):
        source = caller_source()
        spec = _spec(spec, source)
        super().__init__(spec=spec)
        assembly = _recording.get()
        if isinstance(on, PartPattern) or not isinstance(on, Part):
            got = on.path if isinstance(on, PartPattern) else value_text(on)
            raise ClipError(f"on is the part the clip sits on, a direct child part (on=self.base), got {got}",
                            source=source)
        if isinstance(on, Assembly):
            raise ClipError(f"{on.path} is an assembly: put the clip on one of its parts, in {type(on).__name__}'s "
                            f"build(), and export it (self.port(\"drop\", self.drop))", source=source)
        if not isinstance(assembly, Assembly) or on._owner is not assembly:
            holder = on._owner
            inside = f"{_below_root(on.path)} is inside {_below_root(holder.path)}" if holder is not None else \
                f"{on.path} is not assigned yet"
            where = f"declare the clip in {type(holder).__name__}'s build(), and export it" if holder is not None \
                else "assign it to self.<name> first"
            raise ClipError(f"a clip goes on a direct child of the assembly declaring it (its mount is a Cut): {inside}: "
                            f"{where}", source=source)
        try:
            n = direction(face, "Clip face", source)
        except AicadError:
            raise ClipError(f"face names the host's face by its outward normal, in the host's axes (\"+z\", \"-x\"), got "
                            f"{value_text(face)}", source=source) from None
        if not isinstance(at, (PartPoint, Port)) and not getattr(at, "_aicad_slot_port", False):
            raise ClipError(f"at is a point in the host's axes (at=xyz(x=..., y=...), the one along the face's normal "
                            f"left out) or a frame port, got {value_text(at)}", source=source)
        if isinstance(at, PartPoint):
            _in_plane(at, n, source)
        a = _along(along, n, source)
        for name, value in (("_host", on), ("_face", n), ("_at", at), ("_along", a), ("_tie", _tie(tie, spec, source)),
                            ("_fix", _fix(fix, spec, source)), ("_clip_source", source)):
            object.__setattr__(self, name, value)
        self.on(ClipFrame(self))

    def build(self):
        s = self.spec
        family = s.family
        h = s.height.value * mm if s.height is not None else 0 * mm
        if family in ("adhesive_base", "screw_base", "adhesive_clip"):
            self.body = Box(s.footprint[0].value * mm, s.footprint[1].value * mm, h)
        elif family == "push":  # its head on the face; its stem at its hole's diameter through the panel, to the
            # panel's maximum; its envelope behind only below that, so it never overlaps its host (the hole cut is at
            # least the window's middle, `clip_rules.mount_plan`, and a wall past the panel is pocketed this wide). A
            # fir tree grips the hole's wall (and fits a blind hole, its fins in it): its stem runs the whole depth
            along, wide = s.footprint[0].value, s.footprint[1].value
            lo, hi = s.hole
            stem = hi.value if lo is None else (lo.value + hi.value) / 2
            panel, (across, behind) = s.panel[1].value, (v.value for v in s.behind)
            if s.grips_wall:
                across = stem
            if abs(along - wide) < 1e-9:  # a round head (aicad's typical)
                self.head = Cylinder(along * mm / 2, h)
            else:  # its drawing's along x across
                self.head = Box(along * mm, wide * mm, h)
            self.stem = Cylinder(stem * mm / 2, panel * mm).at(0 * mm, 0 * mm, -panel * mm)
            self.behind = Cylinder(across * mm / 2, behind * mm).at(0 * mm, 0 * mm, -(panel + behind) * mm)
        elif family == "p_clip":
            w, strap = s.width.value * mm, s.strap.value * mm  # every P-clip row has a strap (its own, else STRAP)
            r = s.opening.value * mm / 2
            self.tab = Box(w, s.footprint[1].value * mm, strap)
            self.ring = Cylinder(r + strap, w).at(-w / 2, 0 * mm, strap + r, axis="+x")
            self.bore_frame = Datum.frame(at=(w / 2, 0 * mm, strap + r), normal="+x")
            self.bore = Extrude(Sketch.circle(r).on(self.bore_frame), w, cut=True)
        elif family == "edge":
            thick, deep = s.edge[1].value + EDGE_JAWS.value, s.edge_height.value
            self.body = Box(s.width.value * mm, thick * mm, h + deep * mm).at(0 * mm, 0 * mm, -deep * mm)
        elif family == "t_slot":
            if s.seat == "bore":  # a clamp ring standing on the face
                r_out, r_in = s.head.value * mm / 2, s.bundle[1].value * mm / 2
                self.ring = Cylinder(r_out, s.width.value * mm).at(-s.width.value * mm / 2, 0 * mm, r_out, axis="+x")
                self.bore_frame = Datum.frame(at=(s.width.value * mm / 2, 0 * mm, r_out), normal="+x")
                self.bore = Extrude(Sketch.circle(r_in).on(self.bore_frame), s.width.value * mm, cut=True)
            else:
                self.head = Cylinder(s.head.value * mm / 2, h)
        seat = s.axis_fixed if s.axis_fixed is not None else (s.height.value if s.height is not None else 0.0)
        self.cable_frame = Datum.frame(at=(0 * mm, 0 * mm, seat * mm), normal="+x")
        self.port("cable", self.cable_frame)

    def _after_assign(self, assembly, name: str) -> None:
        """Register its mount, `<name>_mount`, a cut of its host (`MountCut`), when its family or fixing makes one."""
        s = self.spec
        if s.family in ("push", "screw_base", "p_clip", "tie_slot") or self._fix in ("screw", "both"):
            setattr(assembly, f"{name}_mount", MountCut(self._host, by=self))

    @property
    def drawn(self) -> bool:
        """Whether it has a body: every row but a printed tie slot (its slots are its host's; a tie is listed, not
        drawn)."""
        return self.spec.family != "tie_slot"

    @property
    def material(self) -> str:
        return f"clip_{self.spec.name.lower()}"

    def own_density(self, name: str):
        """None for any material but its own; its own weighs nothing (the research records no clip masses: W2 spec
        §1, as a cable with no published weight)."""
        return Quantity(0.0, "density") if name == self.material else None

    @property
    def host(self) -> Part:
        return self._host

    @property
    def face(self) -> tuple:
        return self._face

    @property
    def at(self):
        return self._at

    @property
    def along(self) -> tuple:
        return self._along

    @property
    def tie(self) -> TieSpec | None:
        return self._tie

    @property
    def fix(self) -> str | None:
        return self._fix

    @property
    def source(self) -> str | None:
        return self._clip_source

    @property
    def width(self) -> float:
        """mm: its length along the cable, the straight the cable keeps through it (a tie slot's: its slot's)."""
        from aicad.parts.clip_rules import clip_width

        return clip_width(self.spec, self._tie)

    def axis(self, bundle: float) -> float:
        """mm: the cable's axis over the face for a bundle of `bundle` mm: its seat plus D/2 for a clip the cable
        rests on (W2 spec §4: H + D/2 on a tie base), its opening's centre for one that holds it (`clip_axis`)."""
        from aicad.parts.clip_rules import clip_axis

        return clip_axis(self.spec, bundle)


@dataclass(frozen=True)
class MountHole:
    """A screwed clip's hole in its host (F1, spec §1.3, §3): its mouth `point` on the host's face and its unit `axis`
    into the host, both in the host's own frame (the seat `MountCut` cuts its tap from); `screw` the catalogue `Bolt`
    it takes, `drill` its hole's diameter and `depth` how deep it is drilled (mm: a tap's d - P drill, an insert's
    hole, a sheet's clearance), `host` the host's path."""

    point: tuple
    axis: tuple
    screw: object
    drill: float
    depth: float
    host: str


class MountCut(Cut):
    """A clip's mount in its host (W2 spec §2, §3): a `Cut` of the host whose tool is the clip's mount, sized by
    `parts.clip_rules.mount_plan` for the host's process and its wall at the clip, not the clip's body
    (`kernel.boolean.apply_cut`). Registered by `Clip` as `<clip>_mount`; its faces are `<host>`'s
    `<mount>.cut_by[<clip>]`."""

    @property
    def hole(self) -> MountHole | None:
        """The screw hole the mount cut (F1: what the hole tables and the BOM's clip screws read), recorded from the
        mount's plan where the kernel cut it (`kernel.clips.mount_hole`); None for a mount with no screw hole (an
        adhesive or T-slot mount, a T-nut's, a push mount's) or one not cut yet."""
        return self.__dict__.get("_hole")

    def code(self, counts: dict | None = None) -> str:
        clip_ = self.tools[0]
        return f"self.{self.name} = Cut(self.{self.target.name}, by=self.{clip_.name})  # {clip_.name}'s mount"


def is_clip(part) -> bool:
    return isinstance(part, Clip)


def clips_on(parts) -> tuple:
    """The clips whose host is one of `parts` (each a sibling of its host in the assembly that declares it), once each,
    and not among `parts` already."""
    seen = {id(p) for p in parts}
    out = []
    for p in parts:
        owner = p.__dict__.get("_owner")
        if owner is None or isinstance(p, Assembly):
            continue
        for child in owner.__dict__.get("_children", {}).values():
            if isinstance(child, Clip) and child.host is p and id(child) not in seen:
                seen.add(id(child))
                out.append(child)
    return tuple(out)


def clip_cables(clip_) -> tuple:
    """Every cable in the model through `clip_` (its `via` names it), in tree order: they share it as a bundle (W2 spec
    §5), as a chain's cables share it."""
    from aicad.parts.cables import model_cables

    return tuple(c for c in model_cables(clip_) if any(v is clip_ for v in c.via))


def clip_bundle(clip_) -> float:
    """mm: the diameter of the bundle through `clip_` (`clip_rules.bundle_d` of its cables' od), 0 with none."""
    from aicad.parts.clip_rules import bundle_d

    return bundle_d([c.spec.od.value for c in clip_cables(clip_)])


def _below_root(path: str) -> str:
    return path.split(".", 1)[-1]
