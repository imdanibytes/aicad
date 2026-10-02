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
  leaves its seat (a plug pulled out), or None."""
from aicad.core.directions import direction
from aicad.core.graph import EncapsulationError, Feature, ModelError, Ref
from aicad.core.part import Assembly, Part, PartPattern, _class_source, _recording
from aicad.core.units import Quantity, mm, to_mm, value_text
from aicad.errors import caller_source

# The `Tool` refusal of `fits`, `no_interference` and `gap` (spec M2d §1), after the tool's path.
TOOL_CHECK = "is a Tool: it carries no material; whether it reaches its seat is the opening-too-small lint"


class Tool(Part):
    """A body that only cuts (spec M2d §1): a USB plug's clearance envelope,
    a screw's clearance and head. Built and cached as any part; an
    `Assembly` holds it as a child, places it (`.at()`, `.on()`,
    `joint()`) and cuts with it (`Cut(target, by=self.plug)`). It has no
    process or material (setting either is `bad-feature-args`), no mass,
    no lints and no BOM line; `fits`, `no_interference` and `gap` refuse
    it; export and render leave it out. `approach`: the direction, in its
    own axes, along which it leaves its seat (`"+x"` ... `"-z"` or a
    non-zero `(x, y, z)`), or None."""

    approach: "str | tuple | None" = None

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


def _direct(assembly: Part, part: Part, what: str, source: str | None) -> Part:
    """`part`, refused unless it is a direct child of `assembly`."""
    if part._owner is assembly:
        return part
    if part._owner is None:
        raise ModelError(f"{what} {part.path} is not assigned yet; assign it to self.<name> first",
                         path=assembly.path, code="unassigned-feature", source=source)
    holder = _is_inside(part, assembly)
    if holder is not None:
        raise EncapsulationError(
            f"Cut takes direct children of {assembly.path}; {_relative(assembly, part)} is inside {holder.name}: "
            f"put the Cut in {holder.name}'s build()", path=assembly.path, source=source,
        )
    raise EncapsulationError(f"Cut takes direct children of {assembly.path}; {part.path} is not one",
                             path=assembly.path, source=source)


def _no_body(part: Part) -> bool:
    return isinstance(part, Assembly)


class Cut(Feature):
    """`Cut(target, by=tool, clearance=0*mm)` (spec M2d §1): in an
    `Assembly`'s `build()`, subtract each tool's placed body (after every
    cut applied to that tool) from the direct child `target`. `by` is a
    direct child part, a `Tool`, a part pattern (each instance, in index
    order) or a list of them (applied in list order). `clearance` grows a
    region tool (M2d Task 2); on a part or tool it must be 0. Its one
    role, `faces`, is every face it made on the target; `cut_by[key]` the
    faces one tool made (`key` the tool's name: `front`, `posts[2]`)."""

    ROLES = ("faces",)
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
        if gap != 0:
            raise ModelError(
                f"Cut clearance={value_text(clearance)} grows a region (a meeting or its slabs); "
                f"a part or Tool cuts with its own shape: model the clearance in the tool, or leave clearance out",
                path=assembly.path, code="bad-feature-args", source=source,
            )
        self.target = target
        self.tools = tuple(tools)
        self.clearance = float(gap)
        self._kit = None  # the kit call that made it (M2d Task 2), else None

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
    def _tools(assembly: Part, target: Part, by: object, source: str | None) -> list[Part]:
        items = list(by) if isinstance(by, (list, tuple)) else [by]
        if not items:
            raise ModelError(f"Cut by= is empty; give a part, a Tool or a part pattern",
                             path=assembly.path, code="bad-feature-args", source=source)
        tools: list[Part] = []
        for item in items:
            if isinstance(item, PartPattern):
                if item._owner is None:
                    raise ModelError(f"Cut by {item.path}: assign the pattern to self.<name> first",
                                     path=assembly.path, code="unassigned-feature", source=source)
                parts = list(item.instances)
            elif isinstance(item, Part):
                parts = [item]
            else:
                raise ModelError(
                    f"Cut by= takes a direct child part, a Tool, a part pattern or a list of them, "
                    f"got {value_text(item)}", path=assembly.path, code="bad-feature-args", source=source,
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
        """Each tool's key: its name in the assembly (`front`, `posts[2]`)."""
        return [t.name for t in self.tools]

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
