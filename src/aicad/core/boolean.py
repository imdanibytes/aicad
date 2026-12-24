"""Booleans between parts (spec §3.1 as amended, M2d §1): `Cut` and `Tool`.
Pure Python: this records intent; `aicad.kernel.boolean` cuts.

- `Cut(target, by=tool)`, recorded in an `Assembly`'s `build()` and
  assigned to `self.<name>` as every node is: subtract the placed body of
  `tool` (a direct child part, a `Tool`, each instance of a part pattern,
  or a list of them, applied in list order) from the direct child
  `target`. The tools are unchanged ("keep tools"). The cut is the
  assembly's: the target's own `build()` never sees it and its own cache
  entry is unchanged. Every face the cut makes on the target is tagged
  `Tag(<the Cut>, "cut_by", key=<the tool's name in the assembly>)`:
  `box.side.cut_by[front]`, `box.c1.cut_by[front]`, and `box.c1.faces`
  (every key).
- `Tool`: a part kind (`"tool"`) whose body only cuts: no process, no
  material, no mass, no lints, left out of export and render. `approach`
  (a class attribute) is the direction, in its own axes, along which it
  leaves its seat (a plug pulled out), or None.
- `meeting(a, b)`: where two direct children meet, the
  overlap of their own placed bodies (or, if they only touch, the faces
  they share), recorded in the assembly and evaluated after both are
  placed. It changes no geometry. Its regions (`m`, `m.slabs(n)[1::2]`,
  `m.half(toward=b)`) are lazy selections a `Cut` takes as `by=`; a `rule`
  run on its `RegionInfo` may refuse it (`bad-joinery`). `aicad.kits.wood`
  records its joints as meetings and cuts, nothing else (`KitCall`)."""
import math
from collections.abc import Callable
from dataclasses import dataclass, field

from aicad.core.directions import DIRECTIONS, direction
from aicad.core.graph import EncapsulationError, Feature, ModelError, Ref
from aicad.core.part import Assembly, Part, PartPattern, _recording
from aicad.core.part_class import _class_source
from aicad.core.units import Quantity, mm, to_mm, value_text
from aicad.errors import caller_source

# The `Tool` refusal of `fits` and `gap` (spec M2d §1), after the tool's path; `no_interference` checks a tool's
# envelope (round 2 revisions).
TOOL_CHECK = "is a Tool: it carries no material; whether it reaches its seat is the opening-too-small lint"


class Tool(Part):
    """A body that only cuts (spec M2d §1): a USB plug's clearance envelope,
    a screw's clearance and head. Built and cached as any part; an
    `Assembly` holds it as a child, places it (`.at()`, `.on()`,
    `joint()`) and cuts with it (`Cut(target, by=self.plug)`). It has no
    process or material (setting either is `bad-feature-args`), no mass,
    no lints and no BOM line; `fits` and `gap` refuse it, and
    `no_interference` checks its envelope; export and render leave it out. `approach`: the direction, in its
    own axes, along which it leaves its seat (`"+x"` ... `"-z"` or a
    non-zero `(x, y, z)`), or None. `bought = False` on a class: a cutter
    that stands for no part (a weld cope's envelope), left out of the fab
    pack's BOM."""

    approach: "str | tuple | None" = None
    bought = True

    @property
    def kind(self) -> str:
        return "tool"

    def record(self) -> "Tool":
        if not self._recorded:
            _check_tool_class(type(self), self.path)
        return super().record()


def _check_tool_class(cls: type, path: str) -> None:
    """A `Tool` class sets no process or material, and its `approach` is a
    direction or None: `bad-feature-args` at the class line otherwise."""
    source = _class_source(cls)
    for name in ("process", "material"):
        value = getattr(cls, name, None)
        if value is not None:
            raise ModelError(
                f"a Tool carries no material, so it takes no {name} ({name} = {value_text(value)}); "
                f"remove it: the parts it cuts have their own",
                path=path, code="bad-feature-args", source=source,
            )
    if cls.approach is not None:
        try:
            direction(cls.approach, "approach", source)
        except ModelError as err:
            err.path = path
            raise


def approach_of(tool: Tool) -> tuple[float, float, float] | None:
    """`tool`'s `approach` as a unit vector in its own axes, or None."""
    value = type(tool).approach
    return None if value is None else direction(value, "approach", None)


def _relative(assembly: Part, part: Part) -> str:
    prefix = f"{assembly.path}."
    return part.path[len(prefix):] if part.path.startswith(prefix) else part.path


def _is_inside(part: Part, ancestor: Part) -> Part | None:
    """The direct child of `ancestor` that holds `part` deeper down, or None."""
    owner = part._owner
    while owner is not None and owner._owner is not None:
        if owner._owner is ancestor:
            return owner
        owner = owner._owner
    return None


def _direct(assembly: Part, part: Part, what: str, source: str | None, *, node: str = "Cut") -> Part:
    """`part`, refused unless it is a direct child of `assembly` (`node`:
    how the message names the caller, `Cut` or `meeting`)."""
    if part._owner is assembly:
        return part
    if part._owner is None:
        raise ModelError(f"{what} {part.path} is not assigned yet; assign it to self.<name> first",
                         path=assembly.path, code="unassigned-feature", source=source)
    holder = _is_inside(part, assembly)
    if holder is not None:
        raise EncapsulationError(
            f"{node} takes direct children of {assembly.path}; {_relative(assembly, part)} is inside "
            f"{holder.name}: put the {node} in {holder.name}'s build()", path=assembly.path, source=source,
        )
    raise EncapsulationError(f"{node} takes direct children of {assembly.path}; {part.path} is not one",
                             path=assembly.path, source=source)


def _no_body(part: Part) -> bool:
    return isinstance(part, Assembly)


class Cut(Feature):
    """`Cut(target, by=tool, clearance=0*mm)` (spec M2d §1): in an
    `Assembly`'s `build()`, subtract each tool's placed body (after every
    cut applied to that tool) from the direct child `target`. `by` is a
    direct child part, a `Tool`, a part pattern (each instance, in index
    order) or a list of them (applied in list order). `clearance` grows a
    region tool; on a part or tool it must be 0. Its one
    role, `faces`, is every face it made on the target; `cut_by[key]` the
    faces one tool made (`key` the tool's name: `front`, `posts[2]`)."""

    ROLES = ("faces",)
    _makes_body = False
    ALIASES = {"faces": ("cut_by", None)}

    def __init__(self, target: Part, *, by: object, clearance: Quantity = 0 * mm):
        super().__init__()
        source = self._source
        assembly = _recording.get()
        if not isinstance(assembly, Assembly):
            raise ModelError(
                "Cut joins parts, so it belongs in an Assembly's build(); inside a part, cut with "
                "Extrude(cut=True)",
                path=assembly.path if assembly is not None else None, code="bad-feature-args", source=source,
            )
        target = self._target(assembly, target, source)
        tools = self._tools(assembly, target, by, source)
        gap = to_mm(clearance, "Cut clearance", source)
        if gap < 0:
            raise ModelError(
                f"Cut clearance={value_text(clearance)} is negative; a clearance grows a region by that much on "
                f"every face: give 0mm or more", path=assembly.path, code="bad-feature-args", source=source,
            )
        if gap != 0 and not all(isinstance(t, RegionRef) for t in tools):
            raise ModelError(
                f"Cut clearance={value_text(clearance)} grows a region (a meeting or its slabs); "
                f"a part or Tool cuts with its own shape: model the clearance in the tool, or leave clearance out",
                path=assembly.path, code="bad-feature-args", source=source,
            )
        self.target = target
        self.tools = tuple(tools)
        self.clearance = float(gap)
        self._kit = None  # the kit call that made it, else None
        # a kit's cut by parts that may not reach the target (a weld bead by the tabs welded near it): a part
        # tool that overlaps none of it is passed over, not refused `no-effect`
        self._may_miss = False

    @staticmethod
    def _target(assembly: Part, target: object, source: str | None) -> Part:
        if isinstance(target, PartPattern):
            names = ", ".join(i.name for i in target.instances) if target.instances else f"{target.count}"
            raise ModelError(
                f"Cut target {target.path} is a pattern of {target.count} instances ({names}); "
                f"cut each instance: Cut(self.{target.name}[0], by=...)",
                path=assembly.path, code="bad-feature-args", source=source,
            )
        if not isinstance(target, Part):
            raise ModelError(
                f"Cut target must be a direct child part like self.side, got {value_text(target)}",
                path=assembly.path, code="bad-feature-args", source=source,
            )
        _direct(assembly, target, "Cut target", source)
        if isinstance(target, Tool):
            raise ModelError(f"Cut target {target.path}: a Tool only cuts; it cannot be cut",
                             path=assembly.path, code="bad-feature-args", source=source)
        if _no_body(target):
            raise ModelError(
                f"Cut target {target.path} is an Assembly, which has no body to cut; cut one of its "
                f"parts in {target.name}'s build()", path=assembly.path, code="bad-feature-args", source=source,
            )
        return target

    @staticmethod
    def _tools(assembly: Part, target: Part, by: object, source: str | None) -> list:
        items = list(by) if isinstance(by, (list, tuple)) else [by]
        if not items:
            raise ModelError("Cut by= is empty; give a part, a Tool or a part pattern",
                             path=assembly.path, code="bad-feature-args", source=source)
        tools: list = []
        for item in items:
            if isinstance(item, (Meeting, RegionPattern, RegionRef)):
                region = _region_of(item)
                if region.meeting._assembly is not assembly:
                    raise EncapsulationError(
                        f"Cut takes regions of {assembly.path}'s own meetings; {region.path} is a region of "
                        f"{region.meeting._assembly.path}'s meeting: put the Cut in "
                        f"{region.meeting._assembly._name or region.meeting._assembly.path}'s build()",
                        path=assembly.path, source=source,
                    )
                if any(other._assembly is not assembly for other in region.also):
                    raise EncapsulationError(f"Cut takes regions made from {assembly.path}'s own meetings; "
                                             f"{region.path} reads another assembly's", path=assembly.path,
                                             source=source)
                if any(isinstance(t, RegionRef) and t.code() == region.code() for t in tools):
                    raise ModelError(f"Cut by= names {region.code()} twice",
                                     path=assembly.path, code="bad-feature-args", source=source)
                tools.append(region)
                continue
            if isinstance(item, PartPattern):
                if item._owner is None:
                    raise ModelError(f"Cut by {item.path}: assign the pattern to self.<name> first",
                                     path=assembly.path, code="unassigned-feature", source=source)
                parts = list(item.instances)
            elif isinstance(item, Part):
                parts = [item]
            else:
                raise ModelError(
                    f"Cut by= takes a direct child part, a Tool, a part pattern, a meeting's region or a list of "
                    f"them, got {value_text(item)}", path=assembly.path, code="bad-feature-args", source=source,
                )
            for part in parts:
                _direct(assembly, part, "Cut tool", source)
                if part is target:
                    raise ModelError(f"{target.path} cannot cut itself: by= names it",
                                     path=assembly.path, code="bad-feature-args", source=source)
                if _no_body(part):
                    raise ModelError(
                        f"Cut tool {part.path} is an Assembly, which has no body to cut with; cut with a part "
                        f"or a Tool that is a direct child of {assembly.path}",
                        path=assembly.path, code="bad-feature-args", source=source,
                    )
                if any(t is part for t in tools):
                    raise ModelError(f"Cut by= names {part.path} twice",
                                     path=assembly.path, code="bad-feature-args", source=source)
                tools.append(part)
        return tools

    @property
    def keys(self) -> list[str]:
        """Each tool's key: its name in the assembly (`front`, `posts[2]`),
        or a region's (`fl_meeting`, `fl_meeting.slabs`, `m.half`)."""
        return [t.name for t in self.tools]

    @property
    def parts(self) -> list[Part]:
        """The tools that are parts (not a meeting's regions)."""
        return [t for t in self.tools if isinstance(t, Part)]

    @property
    def regions(self) -> list["RegionRef"]:
        """The tools that are a meeting's regions."""
        return [t for t in self.tools if isinstance(t, RegionRef)]

    def code(self, counts: dict | None = None) -> str:
        """The cut in core spelling, valid as code in its assembly's
        `build()`: `self.fl_front = Cut(self.front, by=self.fl_meeting.slabs(5)[1::2])`.
        `counts` (`{meeting path: {pattern key: n}}`, from an evaluated
        build) writes a default slab count as evaluated."""
        tools = [t.code(counts) if isinstance(t, RegionRef) else f"self.{t.name}" for t in self.tools]
        by = tools[0] if len(tools) == 1 else f"[{', '.join(tools)}]"
        clearance = f", clearance={_number(self.clearance)} * mm" if self.clearance else ""
        return f"self.{self.name} = Cut(self.{self.target.name}, by={by}{clearance})"

    def by_text(self) -> str:
        """How `by` reads: `front`, or `[front, back]`."""
        keys = self.keys
        return keys[0] if len(keys) == 1 else f"[{', '.join(keys)}]"

    def cut_by(self, key: str | None = None) -> Ref:
        """The faces tool `key` made (every tool's: None)."""
        return Ref(self, "cut_by", key=key)

    def role_names(self) -> list[str]:
        return ["faces", *(f"cut_by[{k}]" for k in self.keys)] if self.__dict__.get("tools") else ["faces"]

    def __str__(self) -> str:
        return self.path


def cuts_of(part: Part) -> list[Cut]:
    """The cuts of `part`'s parent applied to `part`, in recording order."""
    owner = part._owner
    if owner is None:
        return []
    features = owner.__dict__.get("_features", ())
    return [f for f in features if isinstance(f, Cut) and f.target is part]


# --- meetings and their regions -----------------------------------------------------------


def _number(value: float) -> str:
    """`value` as code: `9`, `4.5`, `0.15`."""
    return f"{round(float(value), 9) + 0.0:g}"


@dataclass(frozen=True)
class RegionInfo:
    """What a meeting's rule sees (spec M2d §2), in `a`'s own axes, mm:
    `kind` (`"overlap"` or `"contact"`), the region's `extents` along x, y
    and z, `along` (the axis of its longest extent, a direction name such
    as `"+z"`), `depth` (its extent along `a`'s thinnest own-box axis),
    `a_thickness` and `b_thickness` (each part's thinnest own-box extent,
    in its own axes), `a_faces` (the faces of `a`'s own box the region
    lies on, `"+x"` ... `"-z"`), `corner` (the region's face `a`'s rest
    touches and the one `b`'s rest touches are one each and adjacent: an
    L), `meet` (`"corner"`, `"tee"` when either rest touches two opposite
    faces, `"other"`, or `"contact"`), `volume` (mm3; 0 for a contact)
    and `area` (a contact's shared area, else the region's surface; mm2);
    `up`, the assembly's +z in `a`'s axes (`"+z"`), or "" when it is along
    none of them (round 2 revisions: a hinged lid's rule reads it)."""

    kind: str
    extents: tuple[float, float, float]
    along: str
    depth: float
    a_thickness: float
    b_thickness: float
    a_faces: tuple[str, ...]
    corner: bool
    volume: float
    area: float
    meet: str = "other"
    a_rest: tuple[str, ...] = ()
    b_rest: tuple[str, ...] = ()
    a_extents: tuple[float, float, float] = (0.0, 0.0, 0.0)
    b_extents: tuple[float, float, float] = (0.0, 0.0, 0.0)
    square: bool = True
    angle: float = 0.0
    # the assembly's +z (up) in `a`'s own axes, as a direction name (`"+z"`), or "" when it is along none of them
    up: str = ""


@dataclass(eq=False)
class KitCall:
    """One kit call (spec M2d §2), recorded once in the assembly that
    assigned it: `call` (`"wood.finger_joint"`), `reason`, `source` (the
    call's line), `args` (`{"a": "front", "b": "left", ...}`, plain
    values), and, once assigned, `name` (`fl`), `path` (`box.fl`) and
    `made` (the names of the nodes it registered, in order)."""

    call: str
    reason: str | None
    source: str | None
    args: dict
    name: str | None = None
    path: str | None = None
    made: list = field(default_factory=list)

    def __str__(self) -> str:
        return self.name or self.call


_AXES = ("x", "y", "z")


def _refuse(meeting: "Meeting", message: str, source: str | None) -> ModelError:
    """`bad-feature-args` for a meeting's region arguments, at `source`."""
    path = meeting.path if meeting._owner is not None else (
        meeting._assembly.path if meeting._assembly is not None else None)
    return ModelError(message, path=path, code="bad-feature-args", source=source)


class Meeting(Feature):
    """`meeting(a, b, rule=None)` (spec M2d §2): where two direct children
    of an `Assembly` meet. Evaluated after both are placed, from their own
    placed bodies (before any cut of the assembly): their overlap when its
    volume exceeds 1e-6mm3 (`"overlap"`), else the faces they share when
    that area exceeds 1e-6mm2 (`"contact"`), else `reference-cardinality`
    naming how far apart they are. Its axes are `a`'s placed axes. It
    changes no geometry; measure it as `box.m.volume`, `.area`, `.center`,
    `bbox(box.m)`. `rule(info)` (a `RegionInfo`) returning a string
    refuses it: `bad-joinery`, at the rule owner's line.

    Regions, lazy, for `Cut(..., by=)`: the meeting itself (the whole
    overlap), `slabs(...)[i]` or `[a:b:c]`, and `half(toward=part)`. A
    contact cannot be cut by or sliced."""
    ROLES = ()
    _makes_body = False

    def __init__(self, a: Part, b: Part, *, rule: Callable | None = None):
        super().__init__()
        source = self._source
        assembly = _recording.get()
        if not isinstance(assembly, Assembly):
            raise ModelError(
                "meeting() is where two parts of an Assembly meet, so it belongs in an Assembly's build()",
                path=assembly.path if assembly is not None else None, code="bad-feature-args", source=source,
            )
        for which, part in (("a", a), ("b", b)):
            if not isinstance(part, Part) or isinstance(part, PartPattern):
                raise ModelError(f"meeting() {which} must be a direct child part like self.front, got "
                                 f"{value_text(part) if not isinstance(part, PartPattern) else part.path}",
                                 path=assembly.path, code="bad-feature-args", source=source)
            _direct(assembly, part, "meeting part", source, node="meeting")
            if isinstance(part, Tool) or isinstance(part, Assembly):
                kind = "a Tool, which only cuts" if isinstance(part, Tool) else "an Assembly, which has no body"
                raise ModelError(f"meeting() {which}={part.name} is {kind}; a meeting is between two parts",
                                 path=assembly.path, code="bad-feature-args", source=source)
        if a is b:
            raise ModelError(f"meeting({a.name}, {b.name}): a part cannot meet itself; name two different parts",
                             path=assembly.path, code="bad-feature-args", source=source)
        if rule is not None and not callable(rule):
            raise ModelError(f"meeting() rule= takes a function of a RegionInfo returning a string or None, got "
                             f"{value_text(rule)}", path=assembly.path, code="bad-feature-args", source=source)
        self.a, self.b, self.rule = a, b, rule
        self._assembly = assembly
        self._kit = None  # the kit call that made it, else None

    def __str__(self) -> str:
        return self.path

    def call_text(self) -> str:
        """`meeting(front, left)`."""
        return f"meeting({self.a.name}, {self.b.name})"

    def code(self) -> str:
        """`self.fl_meeting = meeting(self.front, self.left)`."""
        return f"self.{self.name} = meeting(self.{self.a.name}, self.{self.b.name})"

    def rule_path(self) -> str:
        """Where a rule's refusal points: the kit call (`box.fl`), else the meeting."""
        return self._kit.path if self._kit is not None and self._kit.path else self.path

    def slabs(self, count: int | None = None, *, pitch: Quantity | None = None, along: str | None = None,
              odd: bool = False) -> "RegionPattern":
        """The region cut into `count` equal slabs along `along` (spec M2d
        §2): `along` defaults to the axis of the region's longest extent
        (`"+x"` ... `"-z"`, in `a`'s axes; a minus starts slab 0 at the far
        end); `"edge"` is the axis of a corner's edge, the one along which
        both parts' rests run (a finger joint's fingers stack along it; only
        a corner has one); `pitch` to its smallest extent; `count` to `max(1,
        round(L / pitch))`, and with `odd=True` an even count becomes the
        nearer odd number to `L / pitch` (a tie goes up), at least 3. Slab
        `i` lies between `i·L/n` and `(i+1)·L/n`. Index it: `[1::2]`."""
        source = caller_source()
        if count is not None and (isinstance(count, bool) or not isinstance(count, int) or count < 1):
            raise _refuse(self, f"slabs(count={value_text(count)}): count must be a whole number of at least 1",
                          source)
        if count is not None and pitch is not None:
            raise _refuse(self, f"slabs({count}, pitch={value_text(pitch)}): give a count or a pitch, not both",
                          source)
        gap = None
        if pitch is not None:
            gap = to_mm(pitch, "slabs pitch", source)
            if not gap > 0:
                raise _refuse(self, f"slabs(pitch={value_text(pitch)}): pitch must be more than 0mm", source)
        if along is not None and along not in DIRECTIONS and along != "edge":
            names = ", ".join(f'"{d}"' for d in DIRECTIONS)
            raise _refuse(self, f"slabs(along={value_text(along)}): along is one of {names} (in "
                                f"{self.a.name if self.a is not None else 'a'}'s axes), or \"edge\" (a corner's "
                                f"edge)", source)
        if not isinstance(odd, bool):
            raise _refuse(self, f"slabs(odd={value_text(odd)}): odd is True or False", source)
        if odd and count is not None and count % 2 == 0:
            raise _refuse(self, f"slabs({count}, odd=True): {count} is even; give an odd count, or leave count "
                                f"out for the nearest odd one", source)
        return RegionPattern(self, count, gap, along, odd, source)

    def half(self, toward: Part) -> "RegionRef":
        """Half of the overlap box, split by the diagonal plane through the
        edge where the box's face touched by `a`'s rest meets the face
        touched by `b`'s rest (and along that edge): the half next to
        `toward`'s rest (`toward` is `a` or `b`). A mitre: `Cut(a,
        by=m.half(toward=b))`, `Cut(b, by=m.half(toward=a))`. Only a corner
        (an L) has one; a tee is `bad-feature-args`."""
        source = caller_source()
        if toward is not self.a and toward is not self.b:
            name = toward.name if isinstance(toward, Part) else value_text(toward)
            raise _refuse(self, f"half(toward={name}): toward is one of the meeting's parts, "
                                f"{self.a.name} or {self.b.name}", source)
        return RegionRef(self, "half", toward=toward, source=source)

    def made(self, maker: Callable, label: str, key: str, *, also=()) -> "RegionRef":
        """A region a kit makes from the evaluated meeting (wood round two: a dovetail's tails, a routed
        mortise, a drawbore's peg hole): `maker(geometry)` takes a `RegionGeometry` (this meeting's, and one for
        each meeting of `also`, evaluated first) and returns the solids, in `a`'s own axes, as plain tuples
        (`("box", lo, hi)`, `("prism", points, vector)`, `("cylinder", base, axis, radius, height)`,
        `("minus", solid, [solids])`), or a string: why the joint is refused (`bad-joinery`). `label` names its
        faces (`cut_by[dt_meeting.tails]`); `key` holds every number the solids depend on (the cache keys on it).
        Pure Python: the kernel builds the solids."""
        source = caller_source()
        if not callable(maker) or not isinstance(label, str) or not isinstance(key, str):
            raise _refuse(self, "made(maker, label, key): a function of a RegionGeometry, and two strings", source)
        others = tuple(also)
        if any(not isinstance(m, Meeting) for m in others):
            raise _refuse(self, "made(also=...) takes meetings", source)
        return RegionRef(self, "made", maker=maker, label=label, key=key, also=others, source=source)

    def frame_at(self, maker: Callable, label: str, key: str) -> "MadeFrame":
        """A frame a kit computes from the evaluated meeting, for `.on()` (a drawbore's peg, a wedge in its
        kerf): `maker(geometry)` takes this meeting's `RegionGeometry` and returns `(origin, u, v, n)` in `a`'s
        own axes (mm, unit vectors), or a string (refused, `bad-joinery`). Resolved after the meeting."""
        source = caller_source()
        return MadeFrame(self, 0, 0.0, source, maker=maker, label=label, key=key)

    def edge_frame(self, end: int = 0, inset: Quantity = 0 * mm) -> "MeetingFrame":
        """A frame on the outer edge of a contact where `b` rests on an edge
        of `a` (a lid on a back's top edge), for `.on()` (round 2 revisions:
        `wood.butt_hinge` places its hinges on it). Its origin lies on the
        contact's plane at the face of `a` that `b` is flush with (the joint
        line's outer edge), along that edge at its middle (`end=0`) or
        `inset` in from its `-` (`end=-1`) or `+` (`end=1`) end, in `a`'s
        axes; `n` points out of that face, `v` from `a` toward `b`, and `u =
        v x n` along the edge. Evaluated with the meeting: a meeting that is
        not such a contact is `bad-joinery` at the line that placed on it."""
        source = caller_source()
        if end not in (-1, 0, 1) or isinstance(end, bool):
            raise _refuse(self, f"edge_frame(end={value_text(end)}): end is -1, 0 (the middle) or 1", source)
        return MeetingFrame(self, end, to_mm(inset, "edge_frame inset", source), source)


@dataclass(frozen=True, eq=False)
class MeetingFrame:
    """`meeting.edge_frame(end, inset)`: a frame a child is placed `.on()`,
    resolved once the meeting is evaluated (`kernel.boolean.edge_frame`).
    `inset` in mm."""

    meeting: Meeting
    end: int
    inset: float
    source: str | None = None

    def code(self) -> str:
        """`self.h_meeting.edge_frame(end=-1, inset=75 * mm)`."""
        return f"self.{self.meeting.name}.edge_frame(end={self.end}, inset={_number(self.inset)} * mm)"

    def __str__(self) -> str:
        return f"{self.meeting.path}.edge_frame(end={self.end}, inset={_number(self.inset)}mm)"


@dataclass(frozen=True, eq=False)
class MadeFrame(MeetingFrame):
    """`meeting.frame_at(maker, label, key)`: a frame a kit computes from the evaluated meeting
    (`kernel.boolean.made_frame`)."""

    maker: Callable | None = None
    label: str = ""
    key: str = ""

    def code(self) -> str:
        """`self.db_meeting.frame_at("peg: d=10, offset=1.5")`: what it is, not code to run."""
        return f'self.{self.meeting.name}.frame_at("{self.label}: {self.key}")'

    def __str__(self) -> str:
        return f"{self.meeting.path}.frame_at({self.label})"


@dataclass(frozen=True)
class RegionGeometry:
    """What a kit's region or frame maker (`Meeting.made`, `Meeting.frame_at`) reads, in the meeting's `a`'s own
    axes, mm: `info` (the rule's `RegionInfo`), `box` (the region's tight box, `(lo, hi)`), `a_box` (`a`'s own
    body's box) and `b_box` (`b`'s, as placed in `a`'s axes), `boxed` (the region fills its box), and `also` (the
    geometry of each meeting `made(also=)` names, in its own `a`'s axes)."""

    info: RegionInfo
    box: tuple
    a_box: tuple
    b_box: tuple
    boxed: bool
    also: tuple = ()


def meeting(a: Part, b: Part, *, rule: Callable | None = None) -> Meeting:
    """Where `a` and `b`, direct children of the `Assembly` being built,
    meet (spec M2d §2): a `Meeting`, assigned to `self.<name>`."""
    return Meeting(a, b, rule=rule)


def _round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def odd_count(length: float, pitch: float) -> int:
    """The odd number nearest `length / pitch` (a tie going up), at least 1,
    before `slab_count`'s floor of 3: a finger joint's gate reads it."""
    x = length / pitch
    n = max(1, _round_half_up(x))
    if n % 2 == 0:
        lo, hi = n - 1, n + 1
        n = lo if x - lo < hi - x - 1e-12 else hi
    return n


def slab_count(length: float, pitch: float, count: int | None, odd: bool) -> int:
    """The number of slabs (spec M2d §2): `count`, else `max(1, round(length
    / pitch))`, made odd with `odd` (the nearer odd number, a tie going up,
    at least 3)."""
    if count is not None:
        return count
    if odd:
        return max(odd_count(length, pitch), 3)
    return max(1, _round_half_up(length / pitch))


class RegionPattern:
    """`meeting.slabs(...)`: the slabs, lazy until the meeting is
    evaluated. `[i]` is one slab, `[a:b:c]` a selection; either is a
    `RegionRef`. As `by=` itself it is every slab."""

    def __init__(self, meeting: Meeting, count: int | None, pitch: float | None, along: str | None, odd: bool,
                 source: str | None):
        self.meeting, self.count, self.pitch, self.along, self.odd = meeting, count, pitch, along, odd
        self.source = source

    @property
    def key(self) -> str:
        """What tells two slab patterns apart: `slabs(None,None,None,True)`."""
        return f"slabs({self.count},{self.pitch},{self.along},{self.odd})"

    def __getitem__(self, index) -> "RegionRef":
        source = caller_source()
        if isinstance(index, slice):
            for part in (index.start, index.stop, index.step):
                if part is not None and (isinstance(part, bool) or not isinstance(part, int)):
                    raise _refuse(self.meeting, f"slabs[{_slice_text(index)}]: a slice of slabs takes whole numbers",
                                  source)
            if index.step == 0:
                raise _refuse(self.meeting, "slabs[::0]: a step of 0 selects nothing", source)
        elif isinstance(index, bool) or not isinstance(index, int):
            raise _refuse(self.meeting, f"slabs[{value_text(index)}]: index the slabs by a whole number ([1]) "
                                        f"or a slice ([1::2])", source)
        return RegionRef(self.meeting, "slabs", pattern=self, select=index, source=source)

    def code(self, counts: dict | None = None) -> str:
        """`slabs(5)`: the count as evaluated when `counts` has it, else as given."""
        n = self.count
        if n is None and counts is not None:
            n = counts.get(self.meeting.path, {}).get(self.key)
        args = [] if n is None else [str(n)]
        if self.pitch is not None and n is None:
            args.append(f"pitch={_number(self.pitch)} * mm")
        if self.along is not None:
            args.append(f'along="{self.along}"')
        if self.odd and n is None:
            args.append("odd=True")
        return f"slabs({', '.join(args)})"


def _slice_text(s: slice) -> str:
    parts = ["" if v is None else str(v) for v in (s.start, s.stop)]
    text = ":".join(parts)
    return text if s.step is None else f"{text}:{s.step}"


class RegionRef:
    """A region of a meeting, as a `Cut` tool (spec M2d §2): the whole
    overlap (`kind` `"whole"`), a selection of slabs (`"slabs"`, `pattern`
    and `select`, an index or a slice), or a half (`"half"`, `toward`).
    Evaluated with the meeting. Its key in `cut_by[...]` is the meeting's
    name, plus `.slabs` or `.half`."""

    def __init__(self, meeting: Meeting, kind: str, *, pattern: RegionPattern | None = None, select=None,
                 toward: Part | None = None, source: str | None = None, maker: Callable | None = None,
                 label: str = "", key: str = "", also: tuple = ()):
        self.meeting, self.kind, self.pattern, self.select, self.toward = meeting, kind, pattern, select, toward
        self.source = source
        # a kit's made region (`Meeting.made`): its maker, the label its faces carry, the key of its numbers, and the
        # other meetings it reads
        self.maker, self.label, self.key, self.also = maker, label, key, also

    @property
    def meetings(self) -> tuple:
        """The meetings it is made from: its own, then `also`'s."""
        return (self.meeting, *self.also)

    @property
    def name(self) -> str:
        """The key of the faces it cuts: `fl_meeting`, `fl_meeting.slabs`, `m.half`, `dt_meeting.tails`."""
        base = self.meeting.name or "<unassigned meeting>"
        tail = self.label if self.kind == "made" else self.kind
        return base if self.kind == "whole" else f"{base}.{tail}"

    @property
    def path(self) -> str:
        tail = self.label if self.kind == "made" else self.kind
        return self.meeting.path if self.kind == "whole" else f"{self.meeting.path}.{tail}"

    def selection_text(self) -> str:
        if isinstance(self.select, slice):
            return f"[{_slice_text(self.select)}]"
        return "" if self.select is None else f"[{self.select}]"

    def code(self, counts: dict | None = None) -> str:
        """In core spelling: `self.fl_meeting.slabs(5)[1::2]`, `self.m.half(toward=self.left)`."""
        base = f"self.{self.meeting.name}"
        if self.kind == "whole":
            return base
        if self.kind == "made":  # what it is (a kit's region), not code to run
            also = "".join(f", also=self.{m.name}" for m in self.also)
            return f'{base}.made("{self.label}: {self.key}"{also})'
        if self.kind == "half":
            return f"{base}.half(toward=self.{self.toward.name})"
        return f"{base}.{self.pattern.code(counts)}{self.selection_text()}"

    def __str__(self) -> str:
        return self.code()


def _region_of(item) -> RegionRef:
    if isinstance(item, Meeting):
        return RegionRef(item, "whole", source=item._source)
    if isinstance(item, RegionPattern):
        return RegionRef(item.meeting, "slabs", pattern=item, select=slice(None), source=item.source)
    return item


def opposite_faces(faces) -> bool:
    """Whether `faces` (names like "+x", "-z") hold both faces of one axis."""
    return any(f"+{ax}" in faces and f"-{ax}" in faces for ax in _AXES)


class MountCut(Cut):
    """What a mounted part (`aicad.mounting`: a cable's clip) cuts in its host: a `Cut` of the host whose tool is the
    part's mount, sized for the host's process and its wall there, not the part's body (`kernel.boolean.apply_cut`).
    The part registers it as `<name>_mount`; its faces are `<host>`'s `<mount>.cut_by[<name>]`."""

    def code(self, counts: dict | None = None) -> str:
        tool = self.tools[0]
        return f"self.{self.name} = Cut(self.{self.target.name}, by=self.{tool.name})  # {tool.name}'s mount"
