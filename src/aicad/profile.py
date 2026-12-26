"""The project profile: the project's default process and material, the
fit allowances, the drawings' settings, the materials, and each kit's
settings section.

`project.toml` sections, the core's (`aicad.settings.CORE`):
- `[project]`: `process = "<kind>"` (one of `aicad.process.processes()`) and
  `material = "<name>"`, the defaults for every part that does not set
  its own `process` / `material` (nor inherit one from an ancestor);
  `kits = [...]`, the project's own kits (imported first, so their
  sections and material properties read as the built-in kits' do).
- `[surroundings]`: what the design stands in where a sim says nothing else (`aicad.core.surroundings`): `planet`,
  `altitude = "3km"`, `temperature = -20` (°C), `gas`, `pressure = "60kPa"`, `gravity = 3.7` (m/s²); an override of the same name
  (`-o surroundings.altitude=3km`) goes over it. In force where a check measures: `surroundings()`.
- `[drawing]` (M9c): `projection = "first"` (the default, ISO 5456-2's first angle) or `"third"`, the projection
  every drawing is laid out in and its title block's symbol; `sheet = "A3"` (A4, A3 or A2), the sheet every part
  drawing is on unless one is asked for (else each is chosen); `formats = ["svg", "pdf"]` (any of svg, pdf, png,
  dxf), the files `aicad drawing` and the fab pack's `drawings/` write unless `--format` names them (else svg, pdf
  and png, and the pack adds dxf); each value in any case (`"Third"`, `"a3"`, `"SVG"`). Read by
  `kernel.drawing_export`, never while a part records, and left out of the checks' cache keys (`unchecked()`).
- `[fits]`: the catalog's fit allowances, shared by every process, and
  `gear_backlash`, each gear's tooth thinning at the pitch circle (summed
  per mesh; default 0.1mm, or the project's process's own, `Process.gear_backlash`: 0.05mm for `cnc`:
  `gear_backlash_for()`, G1) and
  `hole`, the printed-hole allowance the hole vocabulary adds on FDM (default
  0.2mm; M6a), `thread`, a printed thread's clearance per side (default
  0.2mm; G2a) and `nut`, the play a nut trap's pocket (`hole.nut_trap`)
  adds to the nut's across-flats on every process (default 0.3mm; D1).
- `[materials.<name>]`: a material of the project's own, or its values of a
  registered one (`aicad.materials`) of that name: any declared material
  property (`aicad.materials.properties()`, the core's and each kit's) by its
  name, and `extends = "<material>"` (the material it takes any value it lacks
  from). Kept in `materials` (name -> an `aicad.materials.Material` of family
  `project`, each value sourced to its line), which joins the registry for the
  project's builds (`aicad.process.project_materials`). `density` is
  `"1.2g/cm3"`; a property a kit parses (`Property.parse`: the analysis kits'
  expansion, conductivity, ...) is parsed by it and kept apart, in
  `material_props` (material -> key -> value: the check cache keys on it per
  check); any other is a number in its unit, or the number and its unit as a
  string (`modulus = 3500` or `modulus = "3500 MPa"`); a
  `yield_strength` may be `[low, likely, high]`. A new material needs a
  density or `extends`; one of the registry's needs neither.
- `[material]`: the anonymous default material, whose one key is
  `density = "1.24g/cm3"` (g/cm³; `g/cm³` also reads; default PLA's 1.24),
  used by a part with no material named anywhere.
- `[cache]` (M6c): `max_size = "2GB"`, the size cap of the project's build
  cache, `<root>/.aicad/cache` (`aicad.store_gc.parse_size`; `$AICAD_CACHE_MAX`
  wins when set). Not a `Profile` field: the cap decides what is kept, never
  a result, so changing it misses no cache entry (`cache_max_size` reads it).
- `[catalog]`: the parts catalog's project source (`aicad.library`), `local`, checked here and read there.
- `[tasks]`: the project's named builds (`aicad.tasks`), checked here (`aicad.tasks.tasks_from`) and read there. Not a
  `Profile` field: a task decides what runs, never a result, so changing it misses no cache entry.

Every other section is a kit's (open core spec §4.4): an `aicad.settings.Settings` class the kit declares
(`Kit(settings=...)`: the fdm kit's `[fdm]` and `[sls]`, the machining kit's `[cnc]`, the cast, mould, sheet, cut,
sewn and wood kits' `[cast]`, `[mould]`, `[sheet]`, `[cut]`, `[sewn]`, `[wood]`, the framing kit's `[timber]` and
`[board]`), read by its generic reader and given by `profile.settings("cnc")` (its defaults where the file has no
table); `aicad help project` shows each.

The default process: `[project] process`, else the process whose kit makes it the default where its section is given
(`Process.default_when_given`: the fdm kit's `fdm`, where the file has an `[fdm]` section, so projects written before
processes existed keep their lints), else `"none"`; no `project.toml` at all is `"none"`.

Pure Python: never imports OCP or `aicad.kernel`. Loaded from an optional
`project.toml` next to the user's part files. `find_root(start)`
finds the project root (the directory holding `project.toml`); it lives
here, not in `aicad.project`, so the pure client can find it too."""
import math
import os
import re
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field, fields, replace
from functools import partial
from pathlib import Path

from aicad import materials as registry
from aicad.materials import Material, Value
from aicad.core.surroundings import Surroundings, SurroundingsError
from aicad.core.units import Quantity, is_number, mm
from aicad.process import ANONYMOUS, PROCESSES, known, process_kinds, processes
# `aicad.settings`' names, imported under private ones: `aicad.profile` gives neither
from aicad.settings import PROJECT_FILE, ProfileError as _ProfileError, read_toml
from aicad.settings import (CORE as _CORE_SECTIONS, Settings, declared, defaults, expected_quantity, import_project_kits,
                            parse_quantity, read_quantity, refused, sections,
                            unchecked, unknown_section, unnoted)
from aicad.store_gc import SizeError, parse_size
from aicad.tasks import tasks_from
from aicad.run_context import active_case, profile_reads as _reads, active_profile as _active


@dataclass(frozen=True)
class Profile:
    """A project's profile: its default `process` (`"none"` by default) and
    `material` (None: the anonymous one, of `density`), its named
    `materials` (name -> its `aicad.materials.Material`), the fit allowances, the drawings' settings,
    and the kits' settings sections given (`sections`: section -> its
    `aicad.settings.Settings`), read through `settings(section)`.

    `sections` takes each section's object, or a mapping of its fields'
    values (`Profile(sections={"cnc": {"shop": "self"}})`), checked as the
    class checks them; a section at its defaults is dropped, so a profile
    equals another of the same settings however it was made."""

    fits: dict = field(default_factory=lambda: {"clearance": 0.3 * mm, "close": 0.15 * mm, "press": -0.1 * mm})
    # `[fits] gear_backlash` (a length >= 0), or None for the process's default (`gear_backlash_for`); not in
    # `fits`, whose keys are `fit()` modes
    gear_backlash: Quantity | None = None
    # `[fits] hole` (M6a): the printed-hole allowance a spec-made hole (`aicad.hole`) adds on FDM to every circle,
    # D and countersink mouth (CNC Kitchen: printed holes come out ~0.25mm small); 0mm for a slicer that
    # compensates holes itself. Not in `fits`, whose keys are fit() modes.
    hole_allowance: Quantity = 0.2 * mm
    # `[fits] thread` (G2a): a printed thread's clearance per side, a radial shift: an external thread moves in by it,
    # an internal one out (`aicad.thread`; the G2a research's measured zero-overlap window, BOSL2's practice). Not in
    # `fits`, whose keys are fit() modes.
    thread_clearance: Quantity = 0.2 * mm
    # `[fits] nut` (D1): the play a nut pocket (`hole.nut_trap`) adds to the ISO 4032 nut's across-flats, in all, on
    # every process (BOSL2's 2·$slop, NopSCADlib, the research's 0.3 to 0.4mm). Not in `fits`, whose keys are fit()
    # modes.
    nut_allowance: Quantity = 0.3 * mm
    surroundings: Surroundings = Surroundings()  # `[surroundings]`, and an override's over it
    density: Quantity = Quantity(1.24, "density")  # g/cm³, `[material] density`; PLA
    # M9c: `[drawing] projection` ("first" or "third"), `sheet` (A4, A3, A2, or None: chosen) and `formats` (a tuple of
    # svg, pdf, png, dxf, or None: the command's and the pack's own defaults)
    drawing_projection: str = "first"
    drawing_sheet: str | None = None
    drawing_formats: tuple | None = None
    process: str = "none"  # `[project] process`, one of `processes()`
    material: str | None = None  # `[project] material`
    # `[materials.<name>]`: name -> `aicad.materials.Material` (its density, extends and every property no kit parses)
    materials: dict = field(default_factory=dict)
    # `[materials.<name>]`'s analysis kits' keys (`aicad.analysis.kits.material_properties`): material -> key -> value
    material_props: dict = field(default_factory=dict)
    # the kits' sections given (`aicad.settings`): section -> its Settings, those at their defaults left out
    sections: dict = field(default_factory=dict)

    def __post_init__(self):
        get = partial(object.__getattribute__, self)  # not a read the cache records
        process, material = get("process"), get("material")
        if not known(process):
            raise _ProfileError(_unknown_process(process), path="project.process")
        if material is not None and not _known_material(material, get("materials")):
            raise _ProfileError(_unknown_material(material, get("materials")), path="project.material")
        problem = _bad_gear_backlash(get("gear_backlash"))
        if problem is not None:
            raise _ProfileError(problem, path="fits.gear_backlash")
        problem = _bad_hole_allowance(get("hole_allowance"))
        if problem is not None:
            raise _ProfileError(problem, path="fits.hole")
        problem = _bad_thread_clearance(get("thread_clearance"))
        if problem is not None:
            raise _ProfileError(problem, path="fits.thread")
        problem = _bad_nut_allowance(get("nut_allowance"))
        if problem is not None:
            raise _ProfileError(problem, path="fits.nut")
        bad = [n for n, m in get("materials").items() if not isinstance(m, Material) or m.name != n]
        if bad:
            raise _ProfileError(f"materials is a dict of name -> its aicad.materials.Material, of that name (as "
                                f"[materials.{bad[0]}] reads), got {get('materials')[bad[0]]!r}",
                                path=f"materials.{bad[0]}")
        for key, problem in (("projection", _bad_projection(get("drawing_projection"))),
                             ("sheet", _bad_sheet(get("drawing_sheet"))),
                             ("formats", _bad_formats(get("drawing_formats")))):
            if problem is not None:
                raise _ProfileError(problem, path=f"drawing.{key}")
        with unnoted():  # made, compared with the defaults: no part's reads
            object.__setattr__(self, "sections", _given(get("sections")))

    def __getattribute__(self, name):
        # Note which field was read, for the build cache (`recording_reads`).
        # Reads that bypass attribute access (`vars(profile)`,
        # `profile.__dict__`, `object.__getattribute__`) are not seen: left
        # as is on purpose, and unsupported in part code. A kit section's
        # field is noted by its settings object, as `section.key`.
        if name in _FIELDS:
            reads = _reads.get()
            if reads is not None:
                reads.add(name)
        return object.__getattribute__(self, name)

    def settings(self, section: str) -> Settings:
        """The kit section `section`'s settings (`aicad.settings`): the project's, else its defaults. An unknown
        section is `bad-profile`."""
        given = object.__getattribute__(self, "sections").get(section)
        return given if given is not None else defaults(section)

    def with_settings(self, section: str, **values) -> "Profile":
        """This profile with `values` set in the kit section `section` (its other fields as they are)."""
        with unnoted():  # copied: no part's reads
            changed = replace(self.settings(section), **values)
            return replace(self, sections={**object.__getattribute__(self, "sections"), section: changed})


def _given(given) -> dict:
    """`Profile.sections` as held: each section's Settings (a mapping of its values made into it, checked), those at
    their defaults left out, in the registry's order."""
    if not given:
        return {}
    if not isinstance(given, Mapping):
        raise _ProfileError(f"sections is a mapping of section -> settings, got {given!r}", path="sections")
    out = {}
    every = sections()
    for name in given:
        if name not in every:
            raise _ProfileError(unknown_section(), path=name)
    for name, cls in every.items():
        if name not in given:
            continue
        value = given[name]
        if isinstance(value, Mapping):
            value = cls(**value)
        elif type(value) is not cls:
            value = _remade(value, cls, name)
        if value != defaults(name):
            out[name] = value
    return out


def _remade(value, cls, name: str) -> Settings:
    """`value`, the settings of an earlier class of section `name` (its kit's module reloaded, `aicad.kit.register`
    replacing the kit: the same section, the same class name), made again as `cls`, the section's class now, from
    its fields' values (checked as `cls` checks them); anything else is refused."""
    if not (isinstance(value, Settings) and type(value).section == name
            and type(value).__qualname__ == cls.__qualname__ and set(declared(type(value))) <= set(declared(cls))):
        raise _ProfileError(f"expected [{name}]'s settings ({cls.__module__}.{cls.__qualname__}) or a mapping of its "
                            f"fields, got {value!r}", path=name)
    with unnoted():
        return cls(**{key: object.__getattribute__(value, key) for key in declared(type(value))})


_FIELDS = frozenset(f.name for f in fields(Profile)) - {"sections"}


def field_names() -> tuple:
    """Every field a profile has, as `recording_reads` notes them: its own (`process`, `fits`, ...) and each kit
    section's (`fdm.nozzle`, `cnc.cutter`, ...), the registry's sections in order."""
    from aicad.settings import keys

    return (*sorted(_FIELDS), *(f"{s}.{k}" for s, cls in sections().items() for k in keys(cls)))


def held_names(profile: Profile) -> tuple:
    """The fields of `profile` that are not a section's defaults: its own, and each setting of a section the project
    gives another value (a default is its kit's source, keyed itself). The same whichever kits happen to be loaded."""
    from aicad.settings import keys

    own = object.__getattribute__
    return (*sorted(_FIELDS), *(f"{section}.{key}" for section, given in own(profile, "sections").items()
                                for key in keys(type(given)) if own(given, key) != own(defaults(section), key)))


def read_value(profile: Profile, name: str):
    """The value of `profile`'s field `name` (as `field_names` gives it), not noted as a read; a section no kit
    registers any longer (a test's kit, gone) is None."""
    section, dot, key = name.partition(".")
    if not dot:
        return object.__getattribute__(profile, name)
    if section not in sections():
        return None
    return object.__getattribute__(profile.settings(section), key)


def not_checked() -> frozenset:
    """The fields only the fab pack and the drawings read, never a check, a lint or a part's build: the drawings'
    and each kit section's `checked=False` settings (`[cnc] tolerance`). The checks' cache keys leave them out
    (`aicad.cache.check_dump`), so a new drawing projection replays every check."""
    return frozenset({"drawing_projection", "drawing_sheet", "drawing_formats",
                      *(n for cls in sections().values() for n in unchecked(cls))})


@contextmanager
def recording_reads():
    """Inside the `with` block, collect the name of every `Profile` field
    read (of any profile: `active_profile()`'s, or one passed to a catalog
    helper) into the yielded set, a kit section's as `section.key`. Blocks nest: an inner block collects its
    own reads, which the outer one does not see. `Part.record()` wraps each
    part's `build()` in one, so a part's cache key holds only the fields
    its own recording read."""
    reads: set[str] = set()
    token = _reads.set(reads)
    try:
        yield reads
    finally:
        _reads.reset(token)


def active_profile() -> Profile:
    """The profile of the running `aicad.build()` (set for its whole run:
    recording, evaluation, lints and checks), or `Profile()` outside one.
    Catalog helpers such as `clearance()` and `fit()` default to it."""
    profile = _active.get()
    return profile if profile is not None else Profile()


@contextmanager
def using(profile: Profile):
    """Make `profile` the active profile inside the `with` block."""
    token = _active.set(profile)
    try:
        yield profile
    finally:
        _active.reset(token)


def surroundings() -> Surroundings:
    """What the design stands in as a check measures it: what the sim it is measured in says, over the run's and the project's."""
    case, own = active_case.get(), active_profile().surroundings
    return own if case is None else case.standing(own)


def gravity_here() -> float:
    """What pulls on everything where the check measuring now is, m/s²."""
    return surroundings().pull


_SURROUNDINGS = "surroundings"
_SAID_IN = {"altitude": "length", "pressure": "stress"}  # those written with a unit
_WORDED = {"temperature": re.compile(r"(\S+?)\s*(?:degC|°C|C)?"), "gravity": re.compile(r"(\S+?)\s*(?:m/s2|m/s²|m/s\*\*2)?")}


def read_surroundings(raw: dict, filename: str) -> Surroundings:
    """`{"altitude": "3km", "gas": "helium"}`, as project.toml or overrides say it."""
    said = {}
    for key, value in raw.items():
        where = f"{_SURROUNDINGS}.{key}"
        if key not in (keys := [f.name for f in fields(Surroundings)]):
            raise refused(filename, where, f"unknown key (keys: {', '.join(keys)})")
        if key in _SAID_IN:
            said[key] = parse_quantity(value)
            if said[key] is None:
                raise refused(filename, where, expected_quantity(value, _SAID_IN[key]))
        elif key in _WORDED and isinstance(value, str) and (match := _WORDED[key].fullmatch(value.strip())):
            said[key] = float(match[1]) if re.fullmatch(_NUMBER, match[1]) else value
        else:
            said[key] = value
        try:
            Surroundings(**{key: said[key]})
        except SurroundingsError as err:
            raise refused(filename, where, str(err).removeprefix("Surroundings: ")) from None
    return Surroundings(**said)


def split_overrides(profile: Profile, overrides: "Mapping[str, str] | None") -> tuple:
    """`(profile, overrides)`: those of the surroundings (`surroundings.altitude=3km`) laid on the profile, the params' left."""
    mine = {k.partition(".")[2]: v for k, v in (overrides or {}).items() if k.partition(".")[0] == _SURROUNDINGS and "." in k}
    if not mine:
        return profile, overrides
    with unnoted():
        laid = replace(profile, surroundings=read_surroundings(mine, "-o").over(profile.surroundings))
    return laid, {k: v for k, v in overrides.items() if k.partition(".")[0] != _SURROUNDINGS}


_DRAWING_KEYS = ("projection", "sheet", "formats")
PROJECTIONS = ("first", "third")
DRAWING_SHEETS = ("A4", "A3", "A2", "A1", "A0")  # aicad.drawing.sheet.ORDER and LARGE (a test keeps them one)
DRAWING_FORMATS = ("svg", "pdf", "png", "dxf")  # kernel.drawing_export.FORMATS (likewise)
_PROJECT_KEYS = ("process", "material", "kits")
_CACHE_KEYS = ("max_size",)
_CATALOG_KEYS = ("local",)  # the parts catalog's (`aicad.library`): the folders its project source reads
_MATERIAL_KEYS = ("density",)  # `[material]`'s
_EXTENDS = "extends"  # `[materials.<name>] extends`: the material it takes any value it lacks from
_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_DENSITY = re.compile(rf"({_NUMBER})\s*g/cm(?:3|³)")


def _bad_gear_backlash(backlash: object) -> str | None:
    """Why `backlash` is not a gear backlash (None, or a length of 0mm or more), or None."""
    if backlash is None:
        return None
    if not isinstance(backlash, Quantity) or backlash.dim != "length":
        return f"expected a length like 0.1mm, got {backlash!r}"
    if backlash.value >= 0 and math.isfinite(backlash.value):
        return None
    return f"a gear's backlash is 0mm or more (0.1mm suits FDM), got {backlash}"


def _bad_hole_allowance(allowance: object) -> str | None:
    """Why `allowance` is not a printed-hole allowance (a length of 0mm or more), or None."""
    if not isinstance(allowance, Quantity) or allowance.dim != "length":
        return f"expected a length like 0.2mm, got {allowance!r}"
    if allowance.value >= 0 and math.isfinite(allowance.value):
        return None
    return f"the printed-hole allowance is 0mm or more (0.2mm suits FDM; 0mm when the slicer compensates holes), " \
           f"got {allowance}"


def _bad_thread_clearance(clearance: object) -> str | None:
    """Why `clearance` is not a printed thread's clearance (a length of 0mm or more), or None."""
    if not isinstance(clearance, Quantity) or clearance.dim != "length":
        return f"expected a length like 0.2mm, got {clearance!r}"
    if clearance.value >= 0 and math.isfinite(clearance.value):
        return None
    return f"a printed thread's clearance is 0mm or more (0.2mm suits FDM), got {clearance}"


def _bad_nut_allowance(allowance: object) -> str | None:
    """Why `allowance` is not a nut pocket's play (a length of 0mm or more), or None."""
    if not isinstance(allowance, Quantity) or allowance.dim != "length":
        return f"expected a length like 0.3mm, got {allowance!r}"
    if allowance.value >= 0 and math.isfinite(allowance.value):
        return None
    return f"a nut pocket's play is 0mm or more (0.3mm suits FDM), got {allowance}"


def _bad_projection(projection: object) -> str | None:
    if projection in PROJECTIONS:
        return None
    return f"projection is \"first\" (ISO 5456-2's first angle, the default) or \"third\", got {projection!r}"


def _bad_sheet(sheet: object) -> str | None:
    if sheet is None or sheet in DRAWING_SHEETS:
        return None
    return f"sheet is one of {', '.join(DRAWING_SHEETS)} (landscape, ISO 5457), got {sheet!r}"


def _bad_formats(formats: object) -> str | None:
    if formats is None:
        return None
    if (isinstance(formats, (list, tuple)) and formats and all(isinstance(f, str) for f in formats)
            and all(f in DRAWING_FORMATS for f in formats) and len(set(formats)) == len(formats)):
        return None
    return (f"formats is a list of {', '.join(DRAWING_FORMATS)}, each once (as [\"svg\", \"pdf\"]), got "
            f"{list(formats) if isinstance(formats, tuple) else formats!r}")


def _unknown_process(kind: object) -> str:
    return f"unknown process {kind!r} (kinds: {process_kinds()})"


def _known_material(name: object, materials: dict) -> bool:
    """Whether `name` is a project material (`materials`), a built-in one or
    `"default"` (the anonymous material, `[material] density`)."""
    return isinstance(name, str) and (name in materials or registry.known(name) or name == ANONYMOUS)


def _unknown_material(name: object, materials: dict) -> str:
    names = sorted(set(registry.names()) | set(materials) | {ANONYMOUS})
    return f"unknown material {name!r} (materials: {', '.join(names)})"


def gear_backlash_for(profile: "Profile | None" = None) -> Quantity:
    """The per-gear backlash (tooth thinning at the pitch circle, summed per
    mesh; G1 spec §2.7): `[fits] gear_backlash`, else the project's process's
    own (`Process.gear_backlash`: 0.05mm for CNC, typical), else 0.1mm (FDM: Sovol 0.1 to
    0.2 per gear, Product Design Online 0.15).
    aicad has no resin process; SLS and "none" take the FDM value. Reading
    it through the profile records the read, so a part's cache key holds it."""
    p = profile if profile is not None else active_profile()
    if p.gear_backlash is not None:
        return p.gear_backlash
    made = PROCESSES.get(p.process)  # a profile's process is registered (read raw: a kit's module may be importing)
    own = made.gear_backlash if made is not None else None
    return own if own is not None else 0.1 * mm


def thread_clearance_for(profile: "Profile | None" = None) -> Quantity:
    """A printed thread's clearance per side, `[fits] thread` (G2a): read through the profile, so a part that uses
    it holds it in its cache key."""
    p = profile if profile is not None else active_profile()
    return p.thread_clearance


# `[fits]`'s keys besides fit()'s modes: key -> (the Profile field it sets, why a value is not one)
_FITS_ALLOWANCES = {"gear_backlash": ("gear_backlash", _bad_gear_backlash),
                    "hole": ("hole_allowance", _bad_hole_allowance),
                    "thread": ("thread_clearance", _bad_thread_clearance),
                    "nut": ("nut_allowance", _bad_nut_allowance)}


def load_profile(path: Path | None) -> Profile:
    """Load a `Profile` from a `project.toml`-shaped file. `None` or a missing
    file returns the defaults. Raises `ProfileError` (an `AicadError`, code
    `bad-profile`) on malformed TOML, an unknown section or key (in
    section), an unknown process or material, a bad unit, a wrong dimension or a bad value
    (each kit section's by its `aicad.settings.Settings` class):
    the file is its `source`, the key its `path`. See the module docstring
    for the sections and the default process."""
    if path is None or not Path(path).exists():
        return Profile()

    filename = Path(path).name
    data = read_toml(Path(path), filename)
    project = data.get("project")
    if isinstance(project, dict):  # its kits first: their sections are sections
        import_project_kits(project.get("kits"), Path(path).parent, filename)

    for section in data:
        if section not in _CORE_SECTIONS and section not in sections():
            raise refused(filename, section, unknown_section())
        if not isinstance(data[section], dict):
            raise refused(filename, section, f"expected a table like [{section}], got {data[section]!r}")

    kwargs = {"sections": {section: cls.read(data[section], filename)  # each kit's section, by its Settings class
                           for section, cls in sections().items() if section in data}}

    for key, raw in data.get("cache", {}).items():  # M6c: checked here, read by cache_max_size
        if key not in _CACHE_KEYS:
            raise refused(filename, f"cache.{key}", f"unknown key (keys: {', '.join(_CACHE_KEYS)})")
        try:
            parse_size(raw)
        except SizeError as err:
            raise refused(filename, "cache.max_size", str(err)) from None
    for key, raw in data.get("catalog", {}).items():  # the parts catalog: checked here, read by aicad.library.scan
        if key not in _CATALOG_KEYS:
            raise refused(filename, f"catalog.{key}", f"unknown key (keys: {', '.join(_CATALOG_KEYS)})")
        if not isinstance(raw, list) or not all(isinstance(x, str) and x.strip() for x in raw):
            raise refused(filename, "catalog.local", f"expected a list of folders (or .py files) under the project "
                          f"root, like [\"parts\", \"lib\"], got {raw!r}")
    if "tasks" in data:  # build tasks: checked here, read by aicad.tasks.read_tasks
        tasks_from(data["tasks"], filename)
    kwargs["surroundings"] = read_surroundings(data.get(_SURROUNDINGS, {}), filename)
    for key, raw in data.get("drawing", {}).items():  # M9c
        if key not in _DRAWING_KEYS:
            raise refused(filename, f"drawing.{key}", f"unknown key (keys: {', '.join(_DRAWING_KEYS)})")
        if key == "formats" and isinstance(raw, list):
            raw = tuple(f.strip().lower() if isinstance(f, str) else f for f in raw)  # in any case
        elif key in ("projection", "sheet") and isinstance(raw, str):
            raw = raw.strip().lower() if key == "projection" else raw.strip().upper()
        problem = {"projection": _bad_projection, "sheet": _bad_sheet, "formats": _bad_formats}[key](raw)
        if problem is not None:
            raise refused(filename, f"drawing.{key}", problem)
        kwargs[f"drawing_{key}"] = raw

    fits_raw = data.get("fits", {})
    if fits_raw:
        defaults_ = Profile().fits
        fits = dict(defaults_)
        for key, raw in fits_raw.items():
            if key in _FITS_ALLOWANCES:
                name, bad = _FITS_ALLOWANCES[key]
                value = read_quantity(raw, "length", filename, f"fits.{key}")
                problem = bad(value)
                if problem is not None:
                    raise refused(filename, f"fits.{key}", problem)
                kwargs[name] = value
                continue
            if key not in defaults_:
                keys = ", ".join(sorted([*defaults_, *_FITS_ALLOWANCES]))
                raise refused(filename, f"fits.{key}", f"unknown key (keys: {keys})")
            fits[key] = read_quantity(raw, "length", filename, f"fits.{key}")
        kwargs["fits"] = fits

    for key, raw in data.get("material", {}).items():
        if key not in _MATERIAL_KEYS:
            raise refused(filename, f"material.{key}", f"unknown key (keys: {', '.join(_MATERIAL_KEYS)})")
        kwargs["density"] = _parse_density(raw, filename, f"material.{key}")

    materials, props = {}, {}
    for name, entry in data.get("materials", {}).items():
        where = f"materials.{name}"
        if not isinstance(entry, dict):
            raise refused(filename, where, f'expected a table like [materials.{name}] density = "1.2g/cm3", got '
                                           f'{entry!r}')
        every = {key: made for key in entry if (made := registry.prop(key)) is not None}
        for key in entry:
            if key not in every and key != _EXTENDS:
                raise refused(filename, f"{where}.{key}",
                              f"unknown key (keys: {_EXTENDS}, then the declared properties: {', '.join(registry.properties())})")
        for key in (k for k in every if every[k].parse is not None):  # a kit's own (`[materials.<name>] conductivity = 200`)
            try:
                props.setdefault(name, {})[key] = every[key].parse(entry[key])
            except ValueError as err:
                raise refused(filename, f"{where}.{key}", str(err)) from None
        values = {key: _material_value(name, every[key], raw, filename)
                  for key, raw in entry.items() if key in every and every[key].parse is None}
        extends = entry.get(_EXTENDS)
        if extends is not None and not isinstance(extends, str):
            raise refused(filename, f"{where}.{_EXTENDS}", f"expected a material's name, like {_EXTENDS} = \"pla\", "
                                                           f"got {extends!r}")
        if entry and not values and extends is None and registry.known(name):  # a kit's keys alone, for a built-in
            continue
        if not entry or ("density" not in values and extends is None and not registry.known(name)):
            raise refused(filename, where, 'missing density, like density = "1.2g/cm3" (or extends = "<a material>", '
                                           'whose density it takes)')
        materials[name] = Material(name, registry.PROJECT, extends=extends, values=values)
    layer = tuple(materials.values())
    for name, m in materials.items():
        if m.extends is None:
            continue
        if m.extends not in materials and not registry.known(m.extends):
            raise refused(filename, f"materials.{name}.{_EXTENDS}", _unknown_material(m.extends, materials))
        along = registry.chain(name, layer)  # the whole chain, built-ins too: it stops where it repeats
        last = registry.material(along[-1], layer)
        if last is not None and last.extends in along:
            raise refused(filename, f"materials.{name}.{_EXTENDS}",
                          f"extends itself: {' -> '.join((*along, last.extends))}")
    kwargs["materials"] = materials
    if props:
        kwargs["material_props"] = props

    project = data.get("project", {})
    for key in project:
        if key not in _PROJECT_KEYS:
            raise refused(filename, f"project.{key}", f"unknown key (keys: {', '.join(_PROJECT_KEYS)})")
    kwargs["process"] = _default_process(data)
    if "process" in project:
        raw = project["process"]
        if not isinstance(raw, str) or raw not in processes():
            raise refused(filename, "project.process", _unknown_process(raw))
        kwargs["process"] = raw
    if "material" in project:
        raw = project["material"]
        if not _known_material(raw, materials):
            raise refused(filename, "project.material", _unknown_material(raw, materials))
        kwargs["material"] = raw

    return Profile(**kwargs)


def _default_process(data: dict) -> str:
    """The project's process where `[project] process` is not given: the process whose kit says so of its section
    given (`Process.default_when_given`: the fdm kit's `fdm`, for `[fdm]`, as projects written before processes
    existed read), else `"none"`."""
    return next((p.kind for p in processes().values() if p.default_when_given and p.settings in data), "none")


def _parse_density(raw: object, filename: str, key: str) -> Quantity:
    """`"1.24g/cm3"` (or `g/cm³`) as a density Quantity in g/cm³; > 0."""
    match = _DENSITY.fullmatch(raw.strip()) if isinstance(raw, str) else None
    if match is None:
        raise refused(filename, key, f"expected a density like 1.24g/cm3, got {raw!r}")
    value = float(match.group(1))
    if not (value > 0 and math.isfinite(value)):
        raise refused(filename, key, f"must be > 0, got {raw!r}")
    return Quantity(value, "density")


def _material_value(name: str, prop, raw: object, filename: str) -> Value:
    """`[materials.<name>] <prop>` as a registry `Value`, sourced to its line: a density as `"1.2g/cm3"`; any other
    property a number in its unit, or the number and its unit as a string (`"3500 MPa"`); one that is `ranged`,
    `[low, likely, high]` too."""
    where = f"materials.{name}.{prop.name}"
    if prop.ranged and isinstance(raw, list):
        ends = [_material_value(name, prop, each, filename).number for each in raw]
        if len(ends) != 3 or ends != sorted(ends):
            raise refused(filename, where, f"expected [low, likely, high] in {prop.unit}, each no less than the one before, got "
                                           f"{raw!r}")
        return Value(ends[1], prop.unit, registry.project_source(name, prop.name), (ends[0], ends[2]))
    if prop.name == "density":
        number = _parse_density(raw, filename, where).value
    else:
        match = re.fullmatch(rf"({_NUMBER})\s*{re.escape(prop.unit)}", raw.strip()) if isinstance(raw, str) else None
        number = float(match.group(1)) if match is not None else raw
        if not is_number(number):
            unit = f" or \"{prop.example} {prop.unit}\"" if prop.unit not in ("", "1") else ""
            raise refused(filename, where, f"expected {prop.meaning}, in {prop.unit or 'no unit'}: a number like "
                                           f"{prop.example}{unit}, got {raw!r}")
        problem = prop.check(number) if prop.check is not None else None
        if problem is not None:
            raise refused(filename, where, f"{problem}, got {raw!r}")
    return Value(float(number), prop.unit, registry.project_source(name, prop.name))




def find_root(start: str | os.PathLike) -> Path:
    """The nearest ancestor of `start` (a file or directory; itself
    included) holding a `project.toml`, or `start`'s directory if none does."""
    start = Path(start).resolve()
    first = start if start.is_dir() else start.parent
    for directory in (first, *first.parents):
        if (directory / PROJECT_FILE).is_file():
            return directory
    return first


def cache_max_size(root: str | os.PathLike, strict: bool = False) -> int | None:
    """`[cache] max_size` of `root`'s project.toml in bytes, or None when unset or there is no file. A file that
    does not parse, or a bad value, is None too (the build reports a bad file itself, as `bad-profile`); with
    `strict` (`aicad cache`) a bad value or bad TOML raises `ProfileError`."""
    path = Path(root) / PROJECT_FILE
    try:
        section = read_toml(path, PROJECT_FILE).get("cache", {})
        if not isinstance(section, dict):
            raise refused(PROJECT_FILE, "cache", f"expected a table like [cache], got {section!r}")
        raw = section.get("max_size")
        if raw is None:
            return None
        try:
            return parse_size(raw)
        except SizeError as err:
            raise refused(PROJECT_FILE, "cache.max_size", str(err)) from None
    except OSError:
        return None
    except _ProfileError:
        if strict:
            raise
        return None


def find_profile(start: Path) -> Profile:
    """Walk up from `start` looking for `project.toml`, stopping at the
    filesystem root. Returns the defaults if none is found."""
    directory = Path(start).resolve()
    while True:
        candidate = directory / "project.toml"
        if candidate.exists():
            return load_profile(candidate)
        if directory.parent == directory:
            return Profile()
        directory = directory.parent
