"""Manufacturing processes and materials, per part (spec §3.1, §4.4).

A part declares how it is made and what it is made of with two plain class
attributes, `process` and `material` (`Part.process = None` and
`Part.material = None` by default):

    class Lid(Part):
        process = "fdm"
        material = "petg"

Neither is a param: they are not overridable from the command line.

**Effective value.** A part's effective process is its own `process`, else
the nearest ancestor's, else the project default (`[project] process` in
`project.toml`, i.e. `Profile.process`). The same goes for `material`
(`[project] material`, `Profile.material`); with no material named
anywhere, the part is the project's anonymous material, `"default"`,
whose density is `[material] density` (`Profile.density`, default PLA's).

**Processes** are a registry, the one every process is wired through
(`processes()`, kind -> `Process`): the core has `none`, and each other
process is a kit's, declared on its `Kit(processes=...)` (`aicad.kit.process_section`
merges them in, one kit per kind; open core spec §4.3). Each entry names its
settings section in `project.toml` (`aicad.profile` reads it), the body
lints its parts get and the kernel module that implements them
(`aicad.kernel.lint` runs them), whether its parts are machined or printed,
the file the fab pack writes for each part and the module that writes the
pack's own folder for them (`aicad.kernel.fab_export`), whether its drawings
carry the general tolerance, and its colour in the assembly STEP.

**Materials** are the registry's (`aicad.materials`: the core's and each
kit's, each with its density) plus the project's own `[materials.<name>]`
(`Profile.materials`, `Profile.material_props`), laid over the registry for
the project's builds (`project_materials`): a new material, or the project's
values of a registered one of the same name.

An unknown process on a part is `unknown-process`, an unknown material
`unknown-material`; both stop the build, at the line of the class that set
the attribute.

**Print direction** (L1 spec §7). A part class may also set
`print_direction = (0, 0, -1)`, the direction its layers stack in, in its
own axes: its own, else the nearest ancestor's, else the profile's
`[fdm] print_direction`, or that of its own printing process's section
(`print_direction_of`). An ancestor's value, like
the profile's, is read in each part's own axes, not turned through its
placement. The print lints,
`max_overhang()`, the hole teardrop rule, the hole checks and
`export --each`'s pose read it. A value that is not three numbers, not all
zero, is `bad-profile` at the class line that set it.

**Pull direction** (casting): a `cast` part's class may set `pull_direction`, the way its pattern is drawn from the
mould, in its own axes: its own, else an ancestor's, else `[cast] pull_direction` (`pull_direction_of`). Its faces
`machined()` marks, and its `Holes`, are machined after casting: the casting lints leave them out.

**Mould** (moulding, the tire example): a `mould` part's class may set `mould = Mould.segmented(...)` or
`Mould.two_plate(...)` (`aicad.kits.formed.mould`), the pieces its mould opens into: its own, else an ancestor's, else a two-plate
mould drawn along `[mould] pull_direction` (`aicad.kits.formed.mould.mould_of`). Faces `Part.cored()` names are a core's (a tire's bladder):
the moulding lints read no draft or way out for them.

**Shop** (R2): `shop_of` reads a part's `shop` ("send-out" or "self", inherited), else `[cnc] shop`: the CNC lints'
error line (`aicad.kits.machining.cnc_rules`).

**Mechanical data and service temperature** (E1): `mechanical_of` reads a material's stiffness and strength (`aicad.structure.data`); `service_temp_of` a part's `service_temp` (°C, a class attribute, inherited; 25°C by default), `bad-profile` when it is not a number from -50 to 300.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad import materials as registry
from aicad.materials import Material, Value
from aicad.core.graph import Node
from aicad.core.units import Quantity, is_number
from aicad.core.vec import cross as _cross, dot as _dot, face_axes, unit as _unit
from aicad.errors import AicadError, _plain
from aicad.kit import KitError, every_kit, loading, ready, want
from aicad.core.named import Names
from aicad.run_context import note_inherited
from aicad.core.part_fields import optional


@dataclass(frozen=True)
class CutterReach:
    """How a cutter reaches into a part, a machining kit's rules (`Process.reach`) that the core's reading of a body's
    reach and setups grades by (`aicad.kernel.cnc_brep.read(node, reach)`): `ratio`, how deep a pocket may be for its
    width (a pocket deeper than `ratio` x its width is too deep); `holder` (mm), how wide a step must be for the
    cutter's holder to follow it in (a narrower one the tool reaches through, so it counts in the depth below it)."""

    ratio: float
    holder: float


@dataclass(frozen=True)
class HoleRules:
    """How a process makes a spec hole beyond its nominal sizes (`Process.holes`, read by `aicad.hole.spec.HoleSpec.
    resolve` and the hole kernel), each False by default (a drilled, machined or bought part: the standard's sizes):

    - `allowance`: each segment gains `[fits] hole` (a bore its printed fit's allowance; a nut pocket's and a belt
      slot's play are every process's); without it a bore is drawn with its ISO 286 class, and a pilot is noted as a
      tap drill or a thread-forming screw's hole (the `_build` hint to give a bare hole a spec reads it too).
    - `teardrop`: across an axis near horizontal along the part's print direction (`print_direction_of`), a plain
      round bore is cut as a teardrop, a D turns its flat toward the print direction, a nut trap's hex a flat toward
      it, a slotted nut trap's slot is read along it (`Holes(..., teardrop=False)` keeps a bore round).
    - `roof`: a nut trap's `roof="bridge"` is a one-layer bridge where its pocket prints as a ceiling; without it
      the roof is open."""

    allowance: bool = False
    teardrop: bool = False
    roof: bool = False


@dataclass(frozen=True)
class ThreadRules:
    """How a process makes a thread (`Process.threads`, read by `aicad.thread.spec.ThreadSpec.form`, a tapped hole's
    resolution and `threads_mate`), each False by default (a cut or rolled thread: its basic outline, a tolerance
    class on the drawing, a tapped hole cosmetic unless `modelled=True`):

    - `modelled`: a tapped hole is modelled (its thread cut in the body) unless `modelled=False`, which is refused
      (`bad-hole`: a print cannot take a tap drill and its thread as metadata).
    - `printed`: the outline is moved `[fits] thread` a side (in on a screw, out on a nut) and carries no class; a
      metric thread under M5 is refused and M5 warned (printed threads under M6 hold poorly), a sealing pipe thread
      refused (it seals on its flanks); `threads_mate` reads `[fits] thread` on its printed side."""

    modelled: bool = False
    printed: bool = False


@dataclass(frozen=True)
class Process:
    """A manufacturing process, the registry's entry (`processes()`):

    - `settings`: its `project.toml` section (None: it has none), a `Settings` class its kit declares
      (`aicad.settings`, `Kit(settings=...)`), read by `aicad.profile` and given by `Profile.settings(section)`.
    - `lints`: the codes of the body lints its parts get, in the order they run; `lints_module` the kernel module
      that implements its own (`CODES`, and `lint(code)`, the part's findings of that code, which
      `aicad.kernel.lint.body_lints` runs; `TREE_LINTS`, code -> `(built, profile) -> diagnostics`, its lints over the
      whole tree, run once by `aicad.kernel.lint.lint`). A body lint reads its part alone, as its findings are kept
      until the part changes (`aicad.kernel.kept_findings`); one that reads other parts is a tree lint.
    - `lint_infos`: the `aicad.lints.LintInfo` of each lint it brings (its body lints and its tree lints: what each
      measures and its fix, `aicad help lints`), merged into `aicad.lints.lints()` by the kit's section
      (`aicad.kit.process_section`); its codes are the kit's (no other kit may take one), and allowable
      (`aicad.diagnostics.allowable()`).
    - `machined`: whether its parts are cut on a machine (a STEP in the shop frame, a hole table, a drawing; `machined`
      below); None: only a part whose own `shop = "self"` is (a bought part's process, `none`).
    - `in_house`: True for the one process (`in_house_process()`; two are refused at registration) that makes a part
      of no process (`none`) whose own `shop = "self"` (the router's spoilboard, cut on the machine: the machining
      kit's `cnc`): its colour in the assembly STEP (`aicad.kernel.xcaf`), what its supply needs
      (`aicad.kernel.supply_needs`) and its reach (`reach_of`).
    - `reach`: the `CutterReach` its parts' reach and setups are read with (`reach_of`: the shop frame's up side and
      a hole's setup, `aicad.kernel.shop_frame`), None: the in-house process's (a cast part's machined faces, a welded
      tube's bore and a timber member are cut on the shop's machine).
    - `printed`: whether its parts are built up in layers (a clip's printed host, `aicad.kits.wiring.clip_rules`; a CAM row's
      slicing note, `aicad.fab.cam`).
    - `plate`: whether the `hole-edge` lint reads its parts as plates: a round hole cut through a plate that no `Holes`
      feature lists is read against the plate's outline (`aicad.hole.kernel.hole_edge`).
    - `material_limits`: the settings of its section that a material may give its own of, each a material property of
      that name in the setting's unit (a resin's `max_ledge`; `print_limit` reads them).
    - `part_file`: the fab pack's `parts/` file for a part not machined: `"stl"` (printed, in its print pose, with a
      3MF), `"step"`, None (no file and no made row: `part_file_of`).
    - `own_axes`: its parts have no shop frame: a STEP and a blank in the part's own axes (a moulded part, as its mould
      is drawn).
    - `pack`: the kernel module that writes the fab pack's own folder for its parts (`INDEX`, `README`, `pack`:
      `aicad.kernel.fab_export`), None: none. (A kit's own folder, not a process's, is the kit's `packs`:
      `aicad.kit.process_section`.)
    - `tolerance`: whether its drawings' title block carries the general tolerance, `[cnc] tolerance`.
    - `colour`: its parts' colour in the assembly STEP (sRGB hex, `aicad.kernel.xcaf`).
    - `scopable`: the codes of `lints` that flag a feature, so `allow(code, on=)` narrows them (`aicad.diagnostics`'
      `scopable()`); every code of `lints` is allowable (`allowable()`). `errors`: the codes of its lints whose
      findings may be errors, which fail the build until allowed (`aicad.diagnostics.allowable_errors()`: the CNC
      lints' feasible lines); every other error stops the build.
    - `blank`: `"module:function"` that words a made part's blank in the BOM (`kernel.fab_bom._blank`): called as
      `(node, frame, text, material, profile)` with the size `text` read in its shop `frame` (None: in its own axes),
      it returns the whole text (a turned part's bar, a sheet part's flat); None: the size alone. `unframed` how a part
      with no shop frame is made, after its size ("printed", "moulded").
    - `part_check`: `"module:function"` called as `(part, profile)` on each part of the process before a build
      (`check_parts`), raising `bad-profile` for its process's own class settings (a mould, a board's grain).
    - `places`: the decimals its drawings print sizes to: a sawn or planed part to the millimetre, sheet metal to
      0.1mm, a machined part to 0.001mm (`kernel.drawing_auto.places_of`).
    - `features`: the feature classes its kit adds, each `("module:Class", "module:function")`: the class, and the
      kernel function that applies one, called as `(feature, body, datums, roles)` (`aicad.kernel.feature_apply`; its
      helpers `face_set`, `local_frame` read the refs) and returning the new body. A class that subclasses a core
      feature and is applied as it (a `Rib`, an `Extrude`) needs no entry. A feature class may also say how the core
      reads the faces it makes: `DERIVED_ROLES`, the roles of its faces that are derived (no nominal frame:
      `aicad.kernel.feature_apply`), and `KEEP_ENDS`, the roles whose faces' end edges a coplanar merge keeps
      (`aicad.kernel.ops`: a flange's leg and bend).
    - `drawing`: `"module:function"` called as `(root, node, parent, bom, profile)` for every part on its drawing,
      whatever its process (`drawing_hooks`, `aicad.drawing.kernel.drawing`), giving `(notes, covered)`: the notes its
      sheet carries, none for a part the hook does not note (each hook says which: its own process's parts, a casting's
      machined faces, a gear's teeth; a trait's, a `tube` part's stock and copes; a class's, a timber `Member`'s cut),
      and the feature paths they give (the `undimensioned-feature` lint asks nothing of them, and they are not
      dimensioned).
    - `view`: `"module:function"` called as `(node, profile)` for each part of the process on its drawing, giving an
      extra view (a sheet part's flat pattern): None for none, a note (text) where it has none to draw, else
      `(key, View2D, dims)`, `dims(view, first, places)` its automatic dimensions `(records, marks, notes)`.
    - `exports`: the `aicad export --format` formats it writes, each `(format, "module:function")`, the function
      called as `(result, part=, out_dir=, profile=, each=)` and returning the reply (`aicad.kernel.export`: `flat`,
      each sheet part's flat pattern).
    - `bom`: `"module:function"` called as `(root, profile)` giving the rows its parts add to the BOM's `hardware`
      (`aicad.kernel.fab_bom`: timber's nails).
    - `build`: `"module:function"`, a context manager called as `(cache)` round a build's lints
      (`aicad._build`: the CNC findings stored beside their bodies in the build cache); what it yields, when not
      None, is called as `(diagnostics, flat)` after the build's checks and returns the diagnostics (a board that
      `wood.movement_ok` names is held flat: its `wood-cup` dropped).
    - `print_pose`: whether its parts have a print pose: `aicad export --each` writes each posed along its print
      direction under `print/` and `aicad render --print` draws it so (`aicad.kernel.export`,
      `aicad.kernel.render_scene`); False (a CNC part, router probe): `export --each` writes its STEP as modelled
      under `machine/`, the file a CAM program reads, and `render --print` refuses it.
    - `turned`: its parts are turned on a lathe about their turn axis (`turn_axis_of`): a fastener hole on that axis
      is a bore, not a hole in a plate (`aicad.hole.kernel.hole_edge`).
    - `unlisted_holes`: whether `unlisted-hole` reads its parts' bores that no feature lists, beside their hole table
      (`aicad.hole.kernel.fab_holes.hole_rows`); False where its fab-pack folder lists them (a welded tube's bore and
      vents: `welds.md`).
    - `blank_only`: it makes a blank (a casting, a forging): its parts' `Holes` are drilled in the shop's machining step
      after it (`aicad.steps.steps_of`), but for those a core forms (`Part.cored()`).
    - `later`: it can work on a part another process made (`Part.machined(by=)`): its `lints_module` has `step_findings(node,
      profile, made, step)`, its findings on the faces of that `aicad.steps.ProcessStep` alone (`made`, the `aicad.kernel.made.Made`).
    - `gear_backlash`: each gear's tooth thinning where it is the project's process and `[fits] gear_backlash` is
      unset (`aicad.profile.gear_backlash_for`); None: 0.1mm, FDM's (the machining kit's cnc gives 0.05mm).
    - `holes`: a `HoleRules`, how its parts' spec holes are made beyond their nominal sizes (a printed allowance, a
      teardrop, a nut trap's bridged roof); `threads`: a `ThreadRules`, how its threads are (a tapped hole modelled,
      a printed thread's clearance and floor). The defaults: nominal, round, cosmetic, the basic outline.
    - `extruded`: its parts are printed as fused filament, extruded roads in layers: weak across the layers
      (`load-across-layers` reads its parts), a section's walls `[fdm] walls` round an `[fdm] infill`
      (`aicad.kernel.members.section_reduction`), a gear's top land at least the nozzle and its module 1mm or more
      (the mech kit), its walls held to `[fdm] min_wall` as their own (a hole's wall under a seat).
    - `house_printer`: its settings read a part no printer of its own makes, and the core's own printed readings (its
      layers, walls and nozzle: `printer_settings`); one process at most, which needs its `settings`.
    - `default_when_given`: the project's process where its `settings` section is in `project.toml` and `[project]
      process` is not (`aicad.profile.load_profile`: the fdm kit's `fdm`, for `[fdm]`, so a project written before
      processes existed keeps its lints); one process at most (two are refused at registration).
    - `tapping`: `"module:function"` called as `(d)` with a thread's diameter (mm), giving `(relief, floor)` (mm): the
      unthreaded depth a blind tapped hole is drilled past its thread, and the least wall its drill leaves under it
      (a clip's tapped hole, `aicad.kits.wiring.clip_rules`); None: the in-house process's (`tapping_of`: the shop's
      machine taps a host of any other process: the machining kit's cnc, Hubs' 0.5·D and 1.5mm).
    - `families`: `"module:function"` called as `(material)` (lower case), giving the material family a maker of this
      process may list in place of its every grade ("aluminium" for 6061, "wood" for pine), or None
      (`aicad.supply.family_of`: the machining kit's metals and woods).
    - `grow`: `"module:function"` called as `(part, profile, plane)` with a `GrowPlane` (its axes in the part's own,
      and the body's thickness where known), giving the `aicad.core.grow_types.GrowRules` a grown body of its parts
      is laid out and drawn under (grown bodies spec §5a: the least member and gap, corner radii, taper, directions,
      hollows, sizes and allowables, from its own settings and the part's material; `grow_rules_of`). Beyond its
      own section's settings, what it reads does not depend on the plane: the part's cache key is made from what it
      reads for one (`Grow.read_profile`), and a body that read more is not stored. None: its parts
      cannot be grown (`grow-process`)."""

    kind: str
    description: str
    settings: str | None
    lints: tuple[str, ...] = ()
    lints_module: str | None = None
    lint_infos: tuple = ()
    machined: bool | None = False
    in_house: bool = False
    printed: bool = False
    material_limits: tuple = ()
    plate: bool = False
    part_file: str | None = None
    own_axes: bool = False
    pack: str | None = None
    tolerance: bool = False
    colour: str = "#9A9A9A"  # grey, a bought part's (decision 15: machined blue, printed orange, bought grey)
    scopable: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    blank: str | None = None
    unframed: str = "printed"
    part_check: str | None = None
    places: int = 3  # the decimals its drawings print sizes to (drawings, round two: timber and wood 0, sheet 1)
    features: tuple = ()
    drawing: str | None = None
    view: str | None = None
    exports: tuple = ()
    bom: str | None = None
    build: str | None = None
    print_pose: bool = True
    turned: bool = False
    unlisted_holes: bool = True
    blank_only: bool = False
    later: bool = False
    reach: CutterReach | None = None
    gear_backlash: Quantity | None = None
    holes: HoleRules = HoleRules()
    threads: ThreadRules = ThreadRules()
    extruded: bool = False
    house_printer: bool = False
    default_when_given: bool = False
    tapping: str | None = None
    families: str | None = None
    grow: str | None = None


# The core's own process, `none`; every other is a kit's (`Kit(processes=...)`, merged in by `aicad.kit.process_section`, the
# registry's process section), in the kits' load order, `none` last. Read it through `processes()`.
CORE = {  # the core's processes: a kit's kind is none of them
    "none": Process("none", "no process: only the lints that are not about a process", None, ("hole-edge",),
                    machined=None, scopable=("hole-edge",)),
}
PROCESSES: dict = Names("process", CORE)
# the core's `aicad export --format` formats: a kit's (`Process.exports`) is none of them (refused at registration)
EXPORT_FORMATS = ("stl", "3mf", "step", "fab")


def processes() -> dict:
    """kind -> its `Process`, every loaded kit's and the core's `none`: the one way the registry is read. One read
    by a kind it lacks loads the installed kit that has it; going over it gives the loaded kits'."""
    ready()
    return PROCESSES


def known(kind: object) -> bool:
    """Whether `kind` is a process: one already registered (the core's `none` among them) answers without loading the
    kits. While the built-in kits load (a `Profile` made as a kit's module imports: a class default read off the active
    profile) the registry is not whole, so any other string is let through, not refused here: it is checked against
    the whole registry once they have loaded, wherever a part's process is read (`process_of`, strict: the part's own,
    an owner's or the profile's `[project] process`; `check_parts` reads every part's before a build), a typo there
    (`"shet"`) `unknown-process` naming it and the kinds. Otherwise it is looked up in `processes()`."""
    if not isinstance(kind, str):
        return False
    return kind in PROCESSES or loading() or kind in processes()


# How the anonymous material (`[material] density`) reads in the tree,
# `inspect` and `measure`.
ANONYMOUS = "default"


class UnknownProcessError(AicadError):
    """A part's `process` is not one of the registry's (`processes()`)."""

    code = "unknown-process"


class UnknownMaterialError(AicadError):
    """A part's `material` is neither built in nor defined in `project.toml`."""

    code = "unknown-material"


def process_kinds() -> str:
    """Every process kind, in the registry's order (an unknown process's message)."""
    every_kit()
    return ", ".join(processes())


def later_kinds() -> str:
    """Every process that works on a part already made (`Process.later`), for a refusal's words."""
    every_kit()
    return ", ".join(k for k, p in processes().items() if p.later)


def tapping_of(kind: str) -> tuple[float, float]:
    """`(relief, floor)` (mm) for a blind tapped hole in a part of process `kind`: its own `Process.tapping`, else the
    in-house process's (the shop's machine taps it), else `(0, 0)`, called with the thread's diameter (`Process`
    says what each is). Answers a function of the diameter."""
    from aicad.kit import function

    own = processes().get(kind) if isinstance(kind, str) else None
    hook = own.tapping if own is not None and own.tapping is not None else None
    if hook is None:
        house = in_house_process()
        hook = house.tapping if house is not None else None
    return function(hook) if hook is not None else (lambda d: (0.0, 0.0))


def is_printed(kind: str) -> bool:
    """Whether a part of process `kind` is built up in layers (`Process.printed`); an unknown kind is not."""
    entry = processes().get(kind) if isinstance(kind, str) else None
    return entry is not None and entry.printed


@dataclass(frozen=True)
class ResolvedValue:
    """A part's effective `value` and where it comes from: `"own"` (the
    part's class sets it), an ancestor's path, or `"project"` (the project
    default in `project.toml`, or aicad's own default without one).
    `density` is set for a material. `value` is a string (a process or a
    material), or a tuple of three floats (a print direction)."""

    value: object
    origin: str
    density: Quantity | None = None

    @property
    def inherited(self) -> bool:
        return self.origin != "own"

    def to_dict(self) -> dict:
        out = {"value": self.value, "inherited": self.inherited, "from": self.origin}
        if self.density is not None:
            out["density"] = _plain(self.density)
        return out


def declared_value(part, attr: str):
    """`(value, part)` of the nearest part, from `part` up through its
    owners, whose `attr` is not None; `(None, None)` if none sets it. A child or a feature that happens to have the
    name is no declaration. The one reader of what a part inherits, so the read is noted as `part.<attr>`
    (`aicad.profile.note_inherited`): the part's cache key holds it."""
    note_inherited(attr)
    node = part
    while node is not None:
        value = getattr(node, attr, None)
        if value is not None and not isinstance(value, Node):
            return value, node
        node = node.__dict__.get("_owner")
    return None, None


def _shown(value) -> str:
    """`'laser'` for a string; `(expected a string, got int)` for anything
    else, never a repr (which may carry an address)."""
    return repr(value) if isinstance(value, str) else f"(expected a string, got {type(value).__name__})"


def _temp_shown(value) -> str:
    """A service_temp as its refusal shows it: a string, a number (a bool, NaN) by its repr; anything else by its type,
    never a repr (which may carry an address)."""
    if isinstance(value, (str, int, float)):
        return repr(value)
    return f"(expected a number, got {type(value).__name__})"


def value_origin(part, where) -> str:
    return "own" if where is part else where.path


def setter_source(part, attr: str) -> str | None:
    """The class line of the class in `part`'s MRO that set `attr`; for a class of the aicad package (a kit's
    ready-made part, `ButtHinge`'s `process = "none"`), the part's own place, `source_of` (fix round 2)."""
    from aicad.core.part import source_of  # when called: this module stays free of the core model

    for klass in type(part).__mro__:
        if attr in vars(klass):
            in_aicad = klass.__module__ == "aicad" or klass.__module__.startswith("aicad.")
            return (None if in_aicad else getattr(klass, "_source", None)) or source_of(part)
    return source_of(part)


def process_of(part, profile, *, strict: bool = True) -> ResolvedValue:
    """`part`'s effective process under `profile`. With `strict`, an unknown
    kind raises `unknown-process` (the profile's too: one made while the kits
    loaded was let through, `known`); without, it is returned as is."""
    # built around, not made: no process's rules apply to it. A class attribute, read without recording the part
    # (a part whose build failed is still asked its process, for the tree)
    if optional(type(part), "reference"):
        return ResolvedValue("none", "reference")
    value, where = declared_value(part, "process")
    if where is None:
        if strict and profile.process not in processes():
            raise UnknownProcessError(f"unknown process {_shown(profile.process)} (kinds: {process_kinds()})",
                                      path="project.process")
        return ResolvedValue(profile.process, "project")
    if strict and (not isinstance(value, str) or value not in processes()):
        raise UnknownProcessError(
            f"unknown process {_shown(value)} (kinds: {process_kinds()})",
            path=where.path, source=setter_source(where, "process"),
        )
    return ResolvedValue(value, value_origin(part, where))


def project_materials(profile) -> tuple:
    """The project's own materials (`[materials.<name>]`) as `aicad.materials`' lookups take them (`project=`): each of
    `profile.materials`, with the analysis kits' keys given for it (`profile.material_props`) among its values (a
    registered material given those keys alone, a `Material` of them alone)."""
    own, props = profile.materials, profile.material_props
    if not props:
        return tuple(own.values())
    out = []
    for name in dict.fromkeys((*own, *props)):
        base = own.get(name) or Material(name, registry.PROJECT)
        given = {k: Value(float(v), registry.prop(k).unit, registry.project_source(name, k))
                 for k, v in props.get(name, {}).items()}
        out.append(Material(name, base.family, base.extends, {**base.values, **given}))
    return tuple(out)


def active_project() -> tuple:
    """The running build's project materials (`project_materials` of `aicad.profile.active_profile()`, set for a
    build's whole run): what a kit's reader given no profile reads the registry with (`project=`)."""
    from aicad.profile import active_profile

    return project_materials(active_profile())


def material_value(part, profile, prop: str) -> "registry.Value | None":
    """`part`'s material's value of the property `prop` (`aicad.materials.value`), under the part's process, the
    project's own materials laid over the registry (`project_materials`); None where it has none."""
    name = material_of(part, profile, strict=False).value
    kind = process_of(part, profile, strict=False).value
    return registry.value(name, prop, kind, project_materials(profile))


def material_density(name: str, profile) -> Quantity | None:
    """The density of the material `name`: the project's (its own, or along its `extends`), else the registry's
    (`aicad.materials.density`), else the anonymous material's for `"default"`, else None."""
    found = registry.density(name, tuple(profile.materials.values()))
    if found is not None:
        return Quantity(found, "density")
    if name == ANONYMOUS:
        return profile.density
    return None


def material_names(profile) -> list[str]:
    """Every material a part may name: the registry's, the project's and the anonymous one, sorted."""
    return sorted(set(registry.names()) | set(profile.materials) | {ANONYMOUS})


def _own_density(part, name: str) -> Quantity | None:
    """R1: the density a bought part carries for a material of its own (a `Spindle` or an `Extrusion` of a spec of
    your own: its mass over its body), from its class's `own_density(name)`; None when it has none. The part carries
    it, so no global registry is written (and two specs of one name keep their own)."""
    own = optional(type(part), "own_density")
    return own(part, name) if callable(own) else None


def material_of(part, profile, *, strict: bool = True) -> ResolvedValue:
    """`part`'s effective material under `profile`, with its density (the
    project's, the built-in, or one the part carries itself: `_own_density`). No
    material named anywhere is the project's anonymous material (name None,
    `profile.density`), shown as `"default"`. With `strict`, an unknown
    name raises `unknown-material`; without, it comes back with no density."""
    value, where = declared_value(part, "material")
    if where is None:
        name = profile.material
        if name is None:
            return ResolvedValue(ANONYMOUS, "project", profile.density)
        return ResolvedValue(name, "project", material_density(name, profile))
    density = material_density(value, profile) if isinstance(value, str) else None
    if density is None and isinstance(value, str):
        density = _own_density(where, value)
    if density is None and strict:
        raise UnknownMaterialError(
            f"unknown material {_shown(value)} (materials: {', '.join(material_names(profile))}; "
            f"define others in project.toml as [materials.<name>] density = \"1.2g/cm3\")",
            path=where.path, source=setter_source(where, "material"),
        )
    return ResolvedValue(value, value_origin(part, where), density)


def heat_capacity(part, profile) -> float | None:
    """What warms a m³ of `part` by a degree, J/K: None where its material gives no specific heat, or no density."""
    material = material_of(part, profile)
    heat = registry.value(material.value, "specific_heat", project=project_materials(profile))
    if heat is None or material.density is None:
        return None
    return heat.number * material.density.value * 1000.0  # g/cm³ to kg/m³


UP = (0.0, 0.0, 1.0)  # a direction no registered process's settings give: the part's own +z
SEND_OUT = "send-out"  # the shop of a part where no registered process is the shop's own


def _direction_ok(value: object) -> bool:
    return (isinstance(value, (tuple, list)) and len(value) == 3
            and all(is_number(v) for v in value) and any(value))


def _shown_direction(value) -> str:
    """`(0, 0, 0)` for a tuple or list of plain numbers; else `_shown`'s
    type name, never a repr (which may carry an address)."""
    if isinstance(value, (tuple, list)) and all(isinstance(v, (int, float)) for v in value):
        return "(" + ", ".join(repr(v) for v in value) + ")"
    return f"(expected three numbers, got {type(value).__name__})"


def print_setting(part, profile, key: str):
    """The printer's setting `key` (`min_wall`, `max_overhang`, `print_direction`) that `part` is read with: its own
    process's section's where that process prints and its section declares `key` (a resin part's `[sla] min_wall`),
    or its material's own where the process lets one give it (`Process.material_limits`), else the house printer's
    (`house_printer`: `[fdm]`'s), whatever the process."""
    return print_limit(part, profile, key)[0]


def print_limit(part, profile, key: str) -> tuple:
    """`(value, where project.toml gives it)` of `print_setting`: `"[sla] max_ledge"`, `"[materials.blu] max_ledge"`."""
    process = processes().get(process_of(part, profile, strict=False).value)
    if process not in _printers(key):
        return getattr(printer_settings(profile), key), f"[{house_printer().settings}] {key}"
    own = getattr(profile.settings(process.settings), key)
    if key in process.material_limits:
        project = project_materials(profile)
        name = material_of(part, profile, strict=False).value
        given = registry.where(name, key, process.kind, project)
        if given is not None:
            number = registry.value(name, key, process.kind, project).number
            return (Quantity(number, own.dim) if isinstance(own, Quantity) else type(own)(number),
                    f"[materials.{given[0]}] {key}")
    return own, f"[{process.settings}] {key}"


def _declaring(key: str) -> list:
    """The processes whose own section declares the setting `key`, in the registry's order."""
    from aicad.settings import declared, settings_class

    return [p for p in processes().values() if p.settings is not None and key in declared(settings_class(p.settings))]


def _printers(key: str) -> list:
    """The printing processes whose own section declares the setting `key`."""
    return [p for p in _declaring(key) if p.printed]


def house_printer() -> Process | None:
    """The printing process whose settings a part no printer of its own makes is read with, and the one the core's own
    printed readings take (its layers, walls and nozzle): the `Process.house_printer` (the fdm kit's `fdm`), else None."""
    want("process flag", "house_printer")
    return next((p for p in processes().values() if p.house_printer), None)


def printer_settings(profile):
    """The house printer's settings (`house_printer`: `[fdm]`) in `profile`; `bad-kit` where there is none."""
    found = house_printer()
    if found is None:
        raise KitError("no registered process is the shop's printer (Process.house_printer), so no printer's settings are "
                       "known: register a kit whose process is (the fdm kit)")
    return profile.settings(found.settings)


def shop_settings(profile):
    """The in-house process's settings (`in_house_process`: the machining kit's `[cnc]`) in `profile`; `bad-kit` where
    no registered process is the shop's."""
    made = in_house_process()
    if made is None or made.settings is None:
        raise KitError("no registered process is the shop's own (Process.in_house), so its settings are not known: "
                       "register a kit whose process is (the machining kit)")
    return profile.settings(made.settings)


def print_direction_of(part, profile) -> ResolvedValue:
    """`part`'s effective print direction (L1 spec §7): its class's `print_direction`, else its nearest ancestor's,
    else its printer's (`print_setting`: `[fdm] print_direction`, or its own process's section's), as a tuple of three floats in the part's own axes: an ancestor's is
    read in each part's own axes, as the profile's is, not turned through its placement. A value that is not three
    numbers, not all zero, is `bad-profile` at the class line that set it."""
    value, where = declared_value(part, "print_direction")
    if where is None:
        given = print_setting(part, profile, "print_direction") if _printers("print_direction") else UP
        return ResolvedValue(tuple(float(c) for c in given), "project")
    if not _direction_ok(value):
        raise AicadError(f"print_direction must be three numbers, not all zero, in the part's own axes, like "
                         f"(0, 0, -1), got {_shown_direction(value)}", path=where.path,
                         source=setter_source(where, "print_direction"), code="bad-profile")
    return ResolvedValue(tuple(float(c) for c in value), value_origin(part, where))


def pull_direction_of(part, profile) -> ResolvedValue:
    """`part`'s effective pull direction (a casting's): its class's `pull_direction`, else its nearest ancestor's, else
    its own process's section's (`[cast] pull_direction`), as three floats in the part's own axes, read as
    `print_direction_of` reads a print direction; +z for a process whose section has none. A bad value is
    `bad-profile` at the class line that set it."""
    value, where = declared_value(part, "pull_direction")
    if where is None:
        process = processes().get(process_of(part, profile, strict=False).value)
        given = profile.settings(process.settings).pull_direction if process in _declaring("pull_direction") else UP
        return ResolvedValue(tuple(float(c) for c in given), "project")
    if not _direction_ok(value):
        raise AicadError(f"pull_direction must be three numbers, not all zero, in the part's own axes, like "
                         f"(0, 0, 1), got {_shown_direction(value)}", path=where.path,
                         source=setter_source(where, "pull_direction"), code="bad-profile")
    return ResolvedValue(tuple(float(c) for c in value), value_origin(part, where))


def allowance_of(part, profile) -> float:
    """What `part`'s own process leaves on a face for a later step that gives no figure of its own (mm): its section's
    `allowance` (`[cast] allowance`), 0 for a process whose section has none."""
    process = processes().get(process_of(part, profile, strict=False).value)
    return float(profile.settings(process.settings).allowance.value) if process in _declaring("allowance") else 0.0


def turn_axis_of(part, profile) -> ResolvedValue:
    """`part`'s effective turn axis (a turned or gear part's, or a wound part's winding axis, through its own origin): its class's `turn_axis`, else its
    nearest ancestor's, else +z, as three floats in the part's own axes; a bad value is `bad-profile` at the class
    line that set it."""
    value, where = declared_value(part, "turn_axis")
    if where is None:
        return ResolvedValue((0.0, 0.0, 1.0), "project")
    if not _direction_ok(value):
        raise AicadError(f"turn_axis must be three numbers, not all zero, in the part's own axes, like (0, 0, 1), got "
                         f"{_shown_direction(value)}", path=where.path, source=setter_source(where, "turn_axis"),
                         code="bad-profile")
    return ResolvedValue(tuple(float(c) for c in value), value_origin(part, where))


def mechanical_of(part, profile):
    """`(name, data)`: `part`'s effective material and its stiffness and strength (`aicad.structure.data.Printed` or
    `Metal`, built from the registry's values), or `(name, None)` when aicad has none for it (E1). A material printed
    under more than one process is read under the part's own (`aicad.structure.data.per_process`); one printed
    under one only (each today: the fdm kit's coupons) is read under it whatever the part's process. The project's
    own materials join the registry (`project_materials`)."""
    from aicad.structure.data import material

    name = material_of(part, profile).value
    if not isinstance(name, str):
        return name, None
    project = project_materials(profile)
    printed = registry.processes_of(name, "modulus", project)
    return name, material(name, process_of(part, profile, strict=False).value if len(printed) > 1 else None, project)


def mechanical_at(part, profile):
    """`mechanical_of`'s `(name, data)` at `part`'s declared `service_temp`: for code that runs before a run's
    analyses solve (a build, a kit's `checks()`). A measurer reads `analysis.kernel.backbone_reader.material_at`,
    which sees a solved temperature too."""
    name, data = mechanical_of(part, profile)
    return name, None if data is None else data.at(service_temp_of(part, profile).value)


def _temp_ok(value: object) -> bool:
    return is_number(value) and -50 <= value <= 300


def service_temp_of(part, profile) -> ResolvedValue:
    """`part`'s service temperature in °C (E1 spec §1): its class's `service_temp`, else its nearest ancestor's, else
    25°C (`"project"`: aicad's default). A value that is not a number from -50 to 300 is `bad-profile` at the class
    line that set it."""
    value, where = declared_value(part, "service_temp")
    if where is None:
        return ResolvedValue(25.0, "project")
    if not _temp_ok(value):
        raise AicadError(f"service_temp is the part's temperature in use, in °C, a number like 50 (beside a stepper's "
                         f"40-60°C case), got {_temp_shown(value)}",
                         path=where.path, source=setter_source(where, "service_temp"), code="bad-profile")
    return ResolvedValue(float(value), value_origin(part, where))


def shop_of(part, profile) -> ResolvedValue:
    """`part`'s shop (R2 spec §6), for the CNC lints: its class's `shop` ("send-out" or "self": the spoilboard, cut on
    the machine as its first job), else its nearest ancestor's, else the profile's `[cnc] shop` ("send-out" by
    default). Anything else is `bad-profile` at the class line that set it."""
    value, where = declared_value(part, "shop")
    if where is None:
        return ResolvedValue(shop_settings(profile).shop if in_house_process() is not None else SEND_OUT, "project")
    from aicad.settings import declared, problem as refusal

    # the in-house process's own check of its `shop`, in its words
    problem = refusal(declared(type(shop_settings(profile)))["shop"], value)
    if problem is not None:
        raise AicadError(problem, path=where.path, source=setter_source(where, "shop"), code="bad-profile")
    return ResolvedValue(value, value_origin(part, where))


def machined(part, profile) -> bool:
    """Whether `part` is cut on a machine: its effective process is a machined one (`Process.machined`: cnc, turn, gear,
    tube and cast, whose holes and marked faces are machined: it gets a machined part's STEP, hole table and drawing), or
    its process is neither machined nor not (`none`: bought in) and a part's own `shop = "self"` (the spoilboard, cut
    on the machine as its first job) is declared on it or an owner. The profile's `[cnc] shop = "self"` makes no part
    machined: it says who machines the cnc parts, not which parts are (F1: the fab pack's files and hole tables)."""
    known = processes()[process_of(part, profile).value].machined
    if known is not None:
        return known
    value, where = declared_value(part, "shop")
    return where is not None and value == "self"


def part_file_of(part, profile) -> str | None:
    """The fab pack's `parts/` file for `part`: `"step"` (in its shop frame) for a machined part (`machined`), else its
    process's `part_file` (`"stl"` for a printed part, in its print pose; `"step"` for a sheet or moulded part), else None (no
    file and no made row)."""
    return "step" if machined(part, profile) else processes()[process_of(part, profile).value].part_file


def in_house_process() -> Process | None:
    """The process a part of no process whose own `shop = "self"` is made by (`Process.in_house`: one at most, the
    registry refuses a second), else None."""
    want("process flag", "in_house")
    return next((p for p in processes().values() if p.in_house), None)


def reach_of(part, profile) -> CutterReach:
    """The `CutterReach` `part`'s body is read with for its setups (`aicad.kernel.cnc_brep.read`): its process's own
    (`Process.reach`), else the in-house process's (`in_house_process`: the machine the shop cuts its parts on); with
    neither (no machining kit registered) `bad-kit`: a kit is missing. With no `profile` (a shop frame read with none,
    `aicad.drawing.kernel.drawing_dims.run_drawing`), a part that declares no process of its own or an owner's is read
    with the in-house process's."""
    declared = profile is not None or declared_value(part, "process")[1] is not None
    own = processes()[process_of(part, profile).value].reach if declared else None
    made = in_house_process()
    found = own if own is not None else made.reach if made is not None else None
    if found is None:
        raise KitError(f"{part.path}: no registered process says how a cutter reaches into it (Process.reach), so "
                       f"its setups cannot be read: register a kit whose process has one (the machining kit)",
                       path=part.path)
    return found


ANGLE_TOL = 1.0  # deg: a direction this near the plane lies in it; this near its normal, along it (as the layout's 1deg)


@dataclass(frozen=True)
class GrowPlane:
    """A grown body's plane as a process's `grow` hook reads it: `u`, `v`, `n` unit vectors in the part's own axes
    (right-handed, `n` the normal the body is extruded along), and `thickness` (mm), the extrusion's, None where the
    caller does not know it. `GrowRules.directions` and `along` are angles to `u`."""

    u: tuple
    v: tuple
    n: tuple
    thickness: float | None = None

    def angle(self, direction) -> float | None:
        """`direction`'s angle in the plane (degrees mod 180 to `u`), None unless it lies in the plane (within
        `ANGLE_TOL`)."""
        d = _unit(direction)
        if abs(_dot(d, self.n)) > math.sin(math.radians(ANGLE_TOL)):
            return None
        return math.degrees(math.atan2(_dot(d, self.v), _dot(d, self.u))) % 180.0

    def along_normal(self, direction) -> bool:
        """Whether `direction` lies along the normal (either way, within `ANGLE_TOL`)."""
        return abs(_dot(_unit(direction), self.n)) >= math.cos(math.radians(ANGLE_TOL))


def grow_plane(plane_normal, plane_u=None, thickness: float | None = None) -> GrowPlane:
    """The `GrowPlane` of a body grown in the plane of normal `plane_normal` (three numbers in the part's own axes),
    `u` along `plane_u` projected onto the plane, else by the face-frame rule `Datum.frame` uses with no turn (v is +z
    projected onto the plane, or +y when n is along z; u = v x n). A normal that is not three numbers, not all zero,
    or a `plane_u` along it, is `bad-feature-args`."""
    if not _direction_ok(plane_normal) or (plane_u is not None and not _direction_ok(plane_u)):
        raise AicadError(f"a grown body's plane needs a normal (and u) of three numbers, not all zero, in the part's "
                         f"own axes, got {_shown_direction(plane_normal)}", code="bad-feature-args")
    n = _unit(plane_normal)
    if plane_u is None:
        u, v = face_axes(n)
    else:
        given = _unit(plane_u)
        u = tuple(a - _dot(given, n) * b for a, b in zip(given, n))
        if math.sqrt(_dot(u, u)) < 1e-6:
            raise AicadError(f"a grown body's plane u {_shown_direction(plane_u)} lies along its normal "
                             f"{_shown_direction(plane_normal)}", code="bad-feature-args")
        u = _unit(u)
        v = _cross(n, u)
    return GrowPlane(_unit(u), _unit(v), n, None if thickness is None else float(thickness))


def _grow_refused(message: str, part, source: str | None = None):
    """The `grow-process` refusal: a part whose process gives no rules for a grown body, or whose material has no
    strength to lay one out with."""
    return AicadError(message, code="grow-process", path=part.path, source=source)


def strengths_of(part, profile) -> tuple:
    """`(tension, compression, modulus)` (MPa) a grown body of `part` is laid out with, before its margin: its
    material's (`mechanical_of`): a metal's yield both ways, a print's in-plane tensile strength and its compressive
    one; a material's own `compressive_strength`, where given (the project's `[materials.<name>]`), is its compression;
    each at the part's declared `service_temp`.
    A material with no strength data is `grow-process`, naming the keys that give it."""
    from aicad.structure.data import metal_figures

    name, data = mechanical_of(part, profile)
    own = material_value(part, profile, "compressive_strength")
    if data is None and isinstance(name, str):  # a project's own material (family `project`): its own E and yield
        data = metal_figures(name, name, project_materials(profile))
    if data is None:
        raise _grow_refused(
            f"{part.path} is grown, but its material {_shown(name)} has no stiffness or strength to lay it out with: "
            f"give modulus and yield_strength in project.toml's [materials.{name}] (MPa)", part)
    temp = service_temp_of(part, profile).value
    data = data.at(temp)
    if data.melted:
        raise _grow_refused(f"{part.path} is grown, but {name} has no strength left at its {temp:g}°C service_temp (it "
                            f"holds to {data.heat.gone}): a material for that heat, or a cooler part", part)
    tension = float(data.strength.value)
    if not hasattr(data, "yield_"):  # a print: its own compressive strength, else its tensile (`Printed.compressive`)
        return tension, float(data.compressive.value), float(data.e.value)
    return tension, tension if own is None else float(own.number) * data.k_temp.value, float(data.e.value)


def grow_rules_of(part, profile, plane_normal, *, plane_u=None, thickness: float | None = None):
    """The `aicad.core.grow_types.GrowRules` a body grown on `part` in the plane of normal `plane_normal` (in the
    part's own axes; `plane_u` its u axis, else the face-frame rule's: `grow_plane`) is laid out and drawn under: its
    effective process's `grow` hook's (`Process.grow`), given the plane and the body's `thickness` (mm) where known.
    A process with no hook (`none`, a turned part) is `grow-process`, naming it."""
    kind = process_of(part, profile).value
    hook = processes()[kind].grow
    if hook is None:
        every_kit()
        able = ", ".join(k for k, p in processes().items() if p.grow is not None)
        raise _grow_refused(
            f"{part.path} is grown, but its process {kind!r} gives no rules for a grown body (Process.grow): make it "
            f"by one that does ({able})", part, setter_source(*_where_process(part)))
    return named(hook)(part, profile, grow_plane(plane_normal, plane_u, thickness))


def _where_process(part) -> tuple:
    """`(node, "process")`: the part whose class set the effective process (`part` itself where none did)."""
    _, where = declared_value(part, "process")
    return (where if where is not None else part), "process"


def drawing_hooks() -> list:
    """Each process's drawing hook (`Process.drawing`), in the registry's order, each once: every one is asked of every
    part, and says itself which parts it notes."""
    return list(dict.fromkeys(p.drawing for p in processes().values() if p.drawing is not None))


def export_hooks() -> dict:
    """`format -> "module:function"`: the `aicad export --format` formats beyond the core's (`EXPORT_FORMATS`),
    every installed kit's in the registry's order: its processes' (`Process.exports`: the sheet kit's `flat`), then its
    own (`Kit(exports=)`). None is one of the core's (refused at registration)."""
    own = [x for kit in every_kit() for x in kit.exports]
    return dict([x for p in processes().values() for x in p.exports] + own)


def named(hook: str):
    """The function a registry entry's `"module:function"` names."""
    import importlib

    module, _, name = hook.partition(":")
    return getattr(importlib.import_module(module), name)


def check_part(part, profile) -> None:
    """`check_parts` for `part` alone: reads everything it may inherit (the check cache's node identity is made from
    what this reads, `aicad.check_cache`)."""
    process_of(part, profile)
    material_of(part, profile)
    print_direction_of(part, profile)
    service_temp_of(part, profile)
    shop_of(part, profile)
    hook = processes()[process_of(part, profile).value].part_check  # its own class settings (a mould, a grain)
    if hook is not None:
        named(hook)(part, profile)


def check_parts(root, profile) -> None:
    """Raise `unknown-process`, `unknown-material` or (a bad
    `print_direction`) `bad-profile` for the first part in `root`'s
    recorded tree (parents first) whose own or inherited value is
    unknown."""
    check_part(root, profile)
    for child in root.__dict__.get("_children", {}).values():
        check_parts(child, profile)
