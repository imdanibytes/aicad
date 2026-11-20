"""The project profile: the project's default process and material, the
FDM printer's settings, the fit allowances and the materials.

`project.toml` sections:
- `[project]`: `process = "<kind>"` (one of `aicad.process.processes()`) and
  `material = "<name>"`, the defaults for every part that does not set
  its own `process` / `material` (nor inherit one from an ancestor).
- `[fdm]`: the FDM printer's settings (nozzle, layer height, min wall, max
  overhang, max round top, print direction, build volume, walls (a count, 3),
  infill (0 to 1, 0.4) and safety (a factor, or { short, sustained }; E1)). `[printer]` is
  its old name, still read; both at once is `bad-profile`.
- `[sls]`: its settings; it has no keys yet.
- `[cnc]` (R2): `shop = "send-out"` (the default: a job shop, Hubs' feasible column the CNC lints' error line) or
  `"self"` (the machine cuts its own parts: the recommended column is), a part's own `shop` overriding it
  (`aicad.process.shop_of`); `cutter = "6mm"`, the cutter's diameter the inside-corner lint holds a corner's radius
  to (1.25 x its radius, Hubs' worked example), else unset; `tolerance = "ISO 2768-m"` (F1), the general tolerance
  the fab pack's hole tables head states, passed through as written.
- `[cast]` (the vise example): a sand casting's design rules, each typical (`aicad.kits.cast.cast_rules` gives the sources):
  `min_wall = "4mm"` (grey iron 3 to 6mm), `draft = "1deg"` (the least draft a pattern draws with), `fillet = "3mm"`
  (the least inside-corner radius, aicad's choice), `allowance = "3mm"` (the machining stock on a machined face, 2 to
  4mm), `shrinkage = 0.01` (the pattern maker's contraction allowance, a fraction from 0 to 0.05: the fab pack's
  pattern STEP is the casting scaled up by it) and `pull_direction = [0, 0, 1]`, the direction the pattern is drawn
  from the mould, in each part's own axes (a part's class `pull_direction` overrides it, as `print_direction` does
  for FDM).
- `[mould]` (the tire example): a moulded elastomer's rules, each typical (`aicad.kits.mould.mould_rules` gives the sources):
  `min_wall = "1mm"`, `draft = "0.5deg"` (the least draft a rubber part strips with), `fillet = "0.5mm"` (the least
  inside-corner radius), `pull_direction = [0, 0, 1]`, the way a two-plate mould opens, in each part's own axes (a
  part's class `mould = Mould.segmented(...)` or `Mould.two_plate(...)` overrides it: `aicad.kits.mould.mould`), `shrinkage =
  0.025` (the mould's contraction allowance, a fraction from 0 to 0.05: liquid silicone's 2.5%; ABS's is about 0.005:
  the fab pack's mould pieces are cut round the part scaled up by it), `sink = 0.6` (a rib or boss wall thicker than
  this times the wall it stands on sinks the face opposite: `mould-sink`) and `shutoff = "3deg"` (the draft of a
  stepped parting surface's risers, the shut-offs, in the fab pack's mould pieces).
- `[sheet]` (the PC case): sheet metal, cut flat and bent on a press brake (`aicad.kits.sheet.sheet_rules` gives the sources):
  `radius = "1mm"`, a `Flange`'s inside bend radius when it gives none (else the sheet's thickness), read while a
  part records; `k_factor = 0.33`, the neutral layer's place as a share of the thickness (0.2 to 0.5; else DIN
  6935's figure from each bend's radius over its thickness); `sheet_size = ["1250mm", "2500mm"]`, the stock sheet
  the flat patterns are nested on; `brake_length = "1250mm"`, the longest bend the press brake makes.
- `[cut]` (profile cutting from plate; `aicad.kits.cut.cut_rules` gives the sources): `method = "laser"` ("waterjet" or
  "plasma"), what the cut lints read the least hole and the thickest plate for; `kerf = "0.2mm"` (else the method's
  typical), which `cut.md` names (the shop offsets its path by half of it) and no hole may be narrower than;
  `thickest = { steel = "12mm" }`, the thickest plate the shop cuts, by material name or family (steel, stainless,
  aluminium, brass), over the method's typical.
- `[sewn]` (sewn textile, `aicad.kits.sewn`): `roll_width = "1524mm"` (60in, typical), the width of the fabric
  roll the panels are cut from: `sewn-width` warns of a panel wider, and `sewn.md` buys the length of roll each takes.
- `[wood]` (the table): solid wood's seasonal movement (`aicad.kits.wood.wood_rules` gives the sources): `rh = ["30%",
  "65%"]`, the indoor relative humidity's range over the year (a heated home's dry winter to a humid summer,
  typical), `temperature = 21` (°C), and `made = "8%"`, the moisture content the wood is worked at (kiln-dried
  furniture stock): a board shrinks from `made` to the driest season's equilibrium moisture content and swells to
  the dampest's. `stock = [{ quarter = "5/4", width = "200mm", length = "3m", species = "white_oak" }, ...]`, the
  rough boards the yard sells that the cut list lays the blanks out on (`aicad.kits.wood.wood_layout`): each a quarter (4/4 to
  16/4), a width and a length, and optionally the species (a material name) it is sold in, else any; unset, 150, 200
  and 250mm wide by 2.4, 3.0 and 3.6m in every quarter (`wood_rules.STOCK_SOLD`, typical).
- `[timber]` (the shed): `longest = "4.8m"`, the longest length the timber cut list buys (`framing_rules.lay_out`), a
  length that is easy to carry home; unset, any length the timber card sells. A piece longer than it is still bought,
  on the shortest length sold that holds it, and the pack says so.
- `[board]` (sheet goods: the shed's deck, cladding and sheathing): `sheets = [["2440mm", "1220mm"], ["2400mm",
  "1200mm"]]`, the sheet sizes the cut list nests on and buys (`aicad.kits.wood.guillotine.nest`; each the length and width,
  either order); unset, each product's own (the timber card's plywood and OSB sheets), else those two. `kerf = "3mm"`,
  the saw's kerf between pieces on a sheet.
- `[drawing]` (M9c): `projection = "first"` (the default, ISO 5456-2's first angle) or `"third"`, the projection
  every drawing is laid out in and its title block's symbol; `sheet = "A3"` (A4, A3 or A2), the sheet every part
  drawing is on unless one is asked for (else each is chosen); `formats = ["svg", "pdf"]` (any of svg, pdf, png,
  dxf), the files `aicad drawing` and the fab pack's `drawings/` write unless `--format` names them (else svg, pdf
  and png, and the pack adds dxf); each value in any case (`"Third"`, `"a3"`, `"SVG"`). Read by
  `kernel.drawing_export`, never while a part records, and left out of the checks' cache keys (`cache.NOT_CHECKED`).
- `[fits]`: the catalog's fit allowances, shared by every process, and
  `gear_backlash`, each gear's tooth thinning at the pitch circle (summed
  per mesh; default 0.1mm, 0.05mm for `cnc`: `gear_backlash_for()`, G1) and
  `hole`, the printed-hole allowance the hole vocabulary adds on FDM (default
  0.2mm; M6a), `thread`, a printed thread's clearance per side (default
  0.2mm; G2a) and `nut`, the play a nut trap's pocket (`hole.nut_trap`)
  adds to the nut's across-flats on every process (default 0.3mm; D1).
- `[materials.<name>]`: a named material, with its `density`; it
  overrides a built-in material (`aicad.process.MATERIALS`) of that name.
  An analysis kit's material properties (`aicad.analysis.kits.MaterialProperty`,
  `material_properties()`) are keys of it too, each parsed by its kit and kept
  in `material_props` (material -> key -> value); given alone, without a
  density, for a built-in material.
- `[cache]` (M6c): `max_size = "2GB"`, the size cap of the project's build
  cache, `<root>/.aicad/cache` (`aicad.store_gc.parse_size`; `$AICAD_CACHE_MAX`
  wins when set). Not a `Profile` field: the cap decides what is kept, never
  a result, so changing it misses no cache entry (`cache_max_size` reads it).
- `[material]`: the anonymous default material, whose one key is
  `density = "1.24g/cm3"` (g/cm³; `g/cm³` also reads; default PLA's 1.24),
  used by a part with no material named anywhere.

The default process: `[project] process`, else `"fdm"` when the file has an
`[fdm]` or `[printer]` section (projects written before processes existed
keep their lints), else `"none"`; no `project.toml` at all is `"none"`.

Pure Python: never imports OCP or `aicad.kernel`. Loaded from an optional
`project.toml` next to the user's part files; missing FDM keys fall back
to defaults that suit a generic 0.4 mm FDM printer. `find_root(start)`
finds the project root (the directory holding `project.toml`); it lives
here, not in `aicad.project`, so the pure client can find it too."""
import math
import os
import re
import tomllib
from contextlib import contextmanager
from dataclasses import dataclass, field, fields
from functools import partial
from pathlib import Path

from aicad.analysis.kits import material_properties
from aicad.core.units import MPa, N, Quantity, bar, cm, deg, inch, kN, kPa, m, mm, psi, um
from aicad.errors import AicadError
from aicad.process import ANONYMOUS, MATERIALS, known, process_kinds, processes
from aicad.store_gc import SizeError, parse_size
from aicad.run_context import profile_reads as _reads, active_profile as _active

# every length unit the DSL names (the shed: `-o length=3.6m`); simulation mode: a force, pressure or torque param's
# units too (`-o inlet=3bar`, `-o load=0.8kN`, `-o drive=0.4Nm`)
_UNIT = {"mm": mm, "cm": cm, "m": m, "um": um, "µm": um, "in": inch, "deg": deg, "N": N, "kN": kN, "MPa": MPa,
         "kPa": kPa, "bar": bar, "psi": psi, "Nm": N * m, "N*m": N * m, "N·m": N * m}
_NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_VALUE = re.compile(rf"({_NUMBER})\s*({'|'.join(re.escape(u) for u in sorted(_UNIT, key=len, reverse=True))})")
# A number followed only by a (possibly unknown) unit word: its number is
# reused in the "like ..." example. Anything else gets the default example.
_NUMBER_AND_WORD = re.compile(rf"({_NUMBER})\s*[A-Za-z]*")


@dataclass(frozen=True)
class Profile:
    """A project's profile: its default `process` (`"none"` by default) and
    `material` (None: the anonymous one, of `density`), its named
    `materials` (name -> density), the FDM printer's settings and the fit
    allowances.

    The FDM fields default to a generic 0.4 mm FDM printer. They are what
    the FDM lints use on a part whose process is `"fdm"`, and what the
    `min_wall()` / `max_overhang()` checks use, under any process, when
    called without an argument."""

    nozzle: Quantity = 0.4 * mm
    layer_height: Quantity = 0.2 * mm
    min_wall: Quantity = 0.8 * mm
    max_overhang: Quantity = 45 * deg
    # The widest round top (a horizontal hole's roof: its diameter) or round
    # underside rising from the plate (a bottom edge's round: its radius) that
    # prints without support, measured across its downward-facing part: a
    # curved face steeper than `max_overhang` is not flagged when it is this
    # wide or narrower. A round underside is exempt only when it reaches the
    # plate (its lowest steep point within the first layer) and its steep
    # part lies within its radius of the plate; anything off the plate or
    # higher is flagged at any width (`aicad.kernel.print_lints.overhangs`).
    # `layer_height` (> 0, at most the nozzle) is also the overhang lint's
    # plate: a flat face within the first layer is skipped.
    max_round_top: Quantity = 5 * mm
    print_direction: tuple = (0, 0, 1)
    build_volume: tuple = (220 * mm, 220 * mm, 250 * mm)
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
    # E1: `[fdm] walls`, the perimeters a slicer lays round every section (a count), `[fdm] infill`, the core's density
    # (0 to 1), and `[fdm] safety`, the safety factors (short, sustained) or None for E1's design choices (2.5, 4):
    # `aicad.structure` reads them (the walls-plus-infill section, the allowable)
    walls: int = 3
    infill: float = 0.4
    safety: tuple | None = None
    density: Quantity = Quantity(1.24, "density")  # g/cm³, `[material] density`; PLA
    # R2: `[cnc] shop` ("send-out" or "self") and `[cnc] cutter` (the cutter's diameter, or None), the CNC lints'
    cnc_shop: str = "send-out"
    cnc_cutter: Quantity | None = None
    # F1: `[cnc] tolerance`, the general tolerance the fab pack's hole tables state, passed through as written
    cnc_tolerance: str = "ISO 2768-m"
    # `[cast]`: the casting lints' minimum wall, least draft, least inside-corner radius, the machining stock on a
    # machined face and the pull direction (`aicad.kits.cast.cast_rules`)
    cast_min_wall: Quantity = 4 * mm
    cast_draft: Quantity = 1 * deg
    cast_fillet: Quantity = 3 * mm
    cast_allowance: Quantity = 3 * mm
    cast_shrinkage: float = 0.01
    cast_pull: tuple = (0, 0, 1)
    # `[mould]`: the moulding lints' least wall, least draft, least inside-corner radius and a two-plate mould's pull
    # direction (`aicad.kits.mould.mould_rules`)
    mould_min_wall: Quantity = 1 * mm
    mould_draft: Quantity = 0.5 * deg
    mould_fillet: Quantity = 0.5 * mm
    mould_pull: tuple = (0, 0, 1)
    mould_shrinkage: float = 0.025
    mould_sink: float = 0.6
    mould_shutoff: Quantity = 3 * deg
    # `[sheet]` (the PC case): a Flange's default inside radius (None: the sheet's thickness), the K-factor (None: DIN
    # 6935's, by each bend's r/t), the stock sheet and the press brake's longest bend (`aicad.kits.sheet.sheet_rules`)
    sheet_radius: Quantity | None = None
    sheet_k_factor: float | None = None
    sheet_size: tuple = (1250 * mm, 2500 * mm)
    sheet_brake: Quantity = 1250 * mm
    # `[cut]` (profile cutting): the method ("laser", "waterjet", "plasma"), its kerf (None: the method's typical) and
    # the thickest plate the shop cuts, `(name, Quantity)` pairs by material or family (`aicad.kits.cut.cut_rules`)
    cut_method: str = "laser"
    cut_kerf: Quantity | None = None
    cut_thickest: tuple = ()
    # round two (spec 2026-10-28): the press brake's punches (`aicad.kits.sheet.sheet_rules.PUNCHES`), its force, and the gap
    # nested parts keep apart and from the sheet's edge
    sheet_tooling: tuple = ("straight", "gooseneck")
    sheet_brake_force: Quantity = 400 * kN
    sheet_nest_gap: Quantity = 5 * mm
    # `[wood]` (the table): the indoor humidity's seasonal range (%), the temperature (°C) and the moisture content the
    # wood is worked at (%) (`aicad.kits.wood.wood_rules`)
    wood_rh: tuple = (30.0, 65.0)
    wood_temperature: float = 21.0
    wood_made: float = 8.0
    # the boards sold: `(quarter, width, length, species or None)` each, widths and lengths Quantities (None: the
    # defaults, `wood_rules.STOCK_WIDTHS` by `STOCK_LENGTHS` in every quarter)
    wood_stock: tuple | None = None
    # `[timber]` (the shed): the longest length the cut list buys (None: any length sold)
    timber_longest: Quantity | None = None
    # `[board]` (sheet goods): the sheet sizes sold, `(length, width)` pairs (None: each product's own, else
    # `board_rules.SHEETS`), and the saw's kerf (`aicad.kits.framing.board_rules`)
    board_sheets: tuple | None = None
    board_kerf: Quantity = 3 * mm
    # `[sewn]` (sewn textile): the fabric roll's width (`aicad.kits.sewn.ROLL_WIDTH`, 60in, typical)
    sewn_roll: Quantity = 1524 * mm
    # M9c: `[drawing] projection` ("first" or "third"), `sheet` (A4, A3, A2, or None: chosen) and `formats` (a tuple of
    # svg, pdf, png, dxf, or None: the command's and the pack's own defaults)
    drawing_projection: str = "first"
    drawing_sheet: str | None = None
    drawing_formats: tuple | None = None
    process: str = "none"  # `[project] process`, one of `processes()`
    material: str | None = None  # `[project] material`
    materials: dict = field(default_factory=dict)  # `[materials.<name>] density`
    # `[materials.<name>]`'s analysis kits' keys (`aicad.analysis.kits.material_properties`): material -> key -> value
    material_props: dict = field(default_factory=dict)

    def __post_init__(self):
        get = partial(object.__getattribute__, self)  # not a read the cache records
        process, material = get("process"), get("material")
        if not known(process):
            raise ProfileError(_unknown_process(process), path="project.process")
        if material is not None and not _known_material(material, get("materials")):
            raise ProfileError(_unknown_material(material, get("materials")), path="project.material")
        problem = _bad_layer_height(get("layer_height"), get("nozzle"))
        if problem is not None:
            raise ProfileError(problem, path="fdm.layer_height")
        problem = _bad_gear_backlash(get("gear_backlash"))
        if problem is not None:
            raise ProfileError(problem, path="fits.gear_backlash")
        problem = _bad_hole_allowance(get("hole_allowance"))
        if problem is not None:
            raise ProfileError(problem, path="fits.hole")
        problem = _bad_thread_clearance(get("thread_clearance"))
        if problem is not None:
            raise ProfileError(problem, path="fits.thread")
        problem = _bad_nut_allowance(get("nut_allowance"))
        if problem is not None:
            raise ProfileError(problem, path="fits.nut")
        for key, problem in (("walls", _bad_walls(get("walls"))), ("infill", _bad_infill(get("infill"))),
                             ("safety", _bad_safety(get("safety")))):
            if problem is not None:
                raise ProfileError(problem, path=f"fdm.{key}")
        # each process's settings (`aicad.process`), whichever kits are loaded yet: a Profile is made while a kit imports
        for section, problems in _CHECKS.items():
            for key, problem in problems(get):
                if problem is not None:
                    raise ProfileError(problem, path=f"{section}.{key}")
        for key, problem in (("projection", _bad_projection(get("drawing_projection"))),
                             ("sheet", _bad_sheet(get("drawing_sheet"))),
                             ("formats", _bad_formats(get("drawing_formats")))):
            if problem is not None:
                raise ProfileError(problem, path=f"drawing.{key}")

    def __getattribute__(self, name):
        # Note which field was read, for the build cache (`recording_reads`).
        # Reads that bypass attribute access (`vars(profile)`,
        # `profile.__dict__`, `object.__getattribute__`) are not seen: left
        # as is on purpose, and unsupported in part code.
        if name in _FIELDS:
            reads = _reads.get()
            if reads is not None:
                reads.add(name)
        return object.__getattribute__(self, name)


_FIELDS = frozenset(f.name for f in fields(Profile))


@contextmanager
def recording_reads():
    """Inside the `with` block, collect the name of every `Profile` field
    read (of any profile: `active_profile()`'s, or one passed to a catalog
    helper) into the yielded set. Blocks nest: an inner block collects its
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


_LENGTH_FIELDS = {"nozzle", "layer_height", "min_wall", "max_round_top"}
_ANGLE_FIELDS = {"max_overhang"}
_KNOWN_PRINTER_KEYS = {f.name for f in fields(Profile)} - {"fits", "gear_backlash", "hole_allowance",
                                                            "thread_clearance", "nut_allowance", "density", "process",
                                                            "material", "materials", "material_props", "cnc_shop", "cnc_cutter",
                                                            "cnc_tolerance", "drawing_projection", "drawing_sheet",
                                                            "drawing_formats", "cast_min_wall", "cast_draft",
                                                            "cast_fillet", "cast_allowance", "cast_shrinkage",
                                                            "cast_pull",
                                                            "mould_min_wall", "mould_draft", "mould_fillet",
                                                            "mould_pull", "mould_shrinkage", "mould_sink",
                                                            "mould_shutoff", "sheet_radius", "sheet_k_factor",
                                                            "sheet_size", "sheet_brake", "sheet_tooling",
                                                            "sheet_brake_force", "sheet_nest_gap", "cut_method",
                                                            "cut_kerf", "cut_thickest", "wood_rh",
                                                            "wood_temperature", "wood_made", "wood_stock",
                                                            "timber_longest",
                                                            "board_sheets", "board_kerf", "sewn_roll"}
_CNC_KEYS = ("shop", "cutter", "tolerance")
_DRAWING_KEYS = ("projection", "sheet", "formats")
_CAST_KEYS = ("min_wall", "draft", "fillet", "allowance", "shrinkage", "pull_direction")
PROJECTIONS = ("first", "third")
DRAWING_SHEETS = ("A4", "A3", "A2")  # aicad.drawing.sheet.ORDER (a test keeps them one)
DRAWING_FORMATS = ("svg", "pdf", "png", "dxf")  # kernel.drawing_export.FORMATS (likewise)
_PROJECT_KEYS = ("process", "material", "kits")
_MOULD_KEYS = ("min_wall", "draft", "fillet", "pull_direction", "shrinkage", "sink", "shutoff")
_SHEET_KEYS = ("radius", "k_factor", "sheet_size", "brake_length", "tooling", "brake_force", "nest_gap")
SHEET_PUNCHES = ("straight", "gooseneck")  # aicad.kits.sheet.sheet_rules.PUNCH_NAMES (a test keeps them one)
_CUT_KEYS = ("method", "kerf", "thickest")
_WOOD_KEYS = ("rh", "temperature", "made", "stock")
_TIMBER_KEYS = ("longest",)
_BOARD_KEYS = ("sheets", "kerf")
_SEWN_KEYS = ("roll_width",)


def _sections() -> tuple:
    """The sections: [project], each process's (`aicad.process.Process.settings`, as the registry stands; [printer]
    the old name of [fdm]), the rest."""
    return ("project", *(s for p in _process_sections() for s in ((p, "printer") if p == "fdm" else (p,))),
            "drawing", "fits", "materials", "material", "cache", "catalog")


_CACHE_KEYS = ("max_size",)
_CATALOG_KEYS = ("local",)  # the parts catalog's (`aicad.library`): the folders its project source reads
_MATERIAL_KEYS = ("density",)
_DENSITY = re.compile(rf"({_NUMBER})\s*g/cm(?:3|³)")


class ProfileError(AicadError):
    """A bad `project.toml`: the file is the error's `source` (`project.toml`,
    or `project.toml:LINE` for a TOML syntax error) and the key its `path`
    (`printer.min_wall`), as in `to_dict()`. `str()` reads
    `"<file>: <key>: <message>"`."""

    code = "bad-profile"

    def __str__(self) -> str:
        return ": ".join(part for part in (self.source, self.path, self.message) if part)


def _bad(filename: str, key: str, message: str) -> ProfileError:
    return ProfileError(message, path=key, source=filename)


def _bad_layer_height(layer_height: Quantity, nozzle: Quantity) -> str | None:
    """Why `layer_height` is not a layer height for `nozzle` (it must be
    > 0 and at most the nozzle: the overhang lint's plate, the mesh
    tolerance), or None."""
    if 0 < layer_height.value <= nozzle.value and math.isfinite(layer_height.value):
        return None
    return f"must be > 0 and at most the nozzle ({nozzle}), got {layer_height}"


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


def _bad_walls(walls: object) -> str | None:
    """Why `walls` is not a wall count (a whole number, 1 or more), or None (E1)."""
    if isinstance(walls, int) and not isinstance(walls, bool) and walls >= 1:
        return None
    return f"walls is how many perimeters the slicer lays, a whole number like 3, got {walls!r}"


def _bad_infill(infill: object) -> str | None:
    """Why `infill` is not an infill density (a number over 0, at most 1), or None (E1)."""
    if isinstance(infill, (int, float)) and not isinstance(infill, bool) and 0 < infill <= 1 and math.isfinite(infill):
        return None
    return f"infill is the core's density, a number over 0 and at most 1 like 0.4 (40%), got {infill!r}"


def _bad_safety(safety: object) -> str | None:
    """Why `safety` is not a pair of safety factors (short, sustained), each 1 or more, or None (E1)."""
    if safety is None:
        return None
    if (isinstance(safety, tuple) and len(safety) == 2
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 1 and math.isfinite(v)
                    for v in safety)):
        return None
    return (f"safety is a factor of 1 or more for both kinds of load (safety = 3), or one each (safety = {{ short = "
            f"2.5, sustained = 4 }}), got {safety!r}")


def _bad_shop(shop: object) -> str | None:
    from aicad.kits.machining.cnc_rules import shop_problem

    return shop_problem(shop)


def _bad_tolerance(tolerance: object) -> str | None:
    if isinstance(tolerance, str) and tolerance.strip():
        return None
    return "tolerance is the general tolerance the hole tables state, a string like \"ISO 2768-m\""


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


def _bad_cutter(cutter: object) -> str | None:
    if cutter is None or (isinstance(cutter, Quantity) and cutter.dim == "length" and cutter.value > 0):
        return None
    return "cutter is the cutter's diameter, a length > 0, like \"6mm\""


def _unknown_process(kind: object) -> str:
    return f"unknown process {kind!r} (kinds: {process_kinds()})"


def _known_material(name: object, materials: dict) -> bool:
    """Whether `name` is a project material (`materials`), a built-in one or
    `"default"` (the anonymous material, `[material] density`)."""
    return isinstance(name, str) and (name in materials or name in MATERIALS or name == ANONYMOUS)


def _unknown_material(name: object, materials: dict) -> str:
    names = sorted(set(MATERIALS) | set(materials) | {ANONYMOUS})
    return f"unknown material {name!r} (materials: {', '.join(names)})"


def gear_backlash_for(profile: "Profile | None" = None) -> Quantity:
    """The per-gear backlash (tooth thinning at the pitch circle, summed per
    mesh; G1 spec §2.7): `[fits] gear_backlash`, else 0.1mm (FDM: Sovol 0.1 to
    0.2 per gear, Product Design Online 0.15) or 0.05mm for CNC (typical).
    aicad has no resin process; SLS and "none" take the FDM value. Reading
    it through the profile records the read, so a part's cache key holds it."""
    p = profile if profile is not None else active_profile()
    if p.gear_backlash is not None:
        return p.gear_backlash
    return 0.05 * mm if p.process == "cnc" else 0.1 * mm


def thread_clearance_for(profile: "Profile | None" = None) -> Quantity:
    """A printed thread's clearance per side, `[fits] thread` (G2a): read through the profile, so a part that uses
    it holds it in its cache key."""
    p = profile if profile is not None else active_profile()
    return p.thread_clearance


def _bad_positive(value, zero: bool = False) -> str | None:
    """Why a `[cast]` or `[mould]` length is not one: more than 0mm (0mm allowed with `zero`)."""
    if not isinstance(value, Quantity) or value.dim != "length" or not math.isfinite(value.value) or \
            value.value < 0 or (value.value == 0 and not zero):
        return f"expected a length {'of 0mm or more' if zero else 'more than 0mm'}, like \"4mm\""
    return None


def _bad_k_factor(value) -> str | None:
    """Why a `[sheet] k_factor` is not one: None (DIN 6935's), or a number from 0.2 to 0.5."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not 0.2 <= value <= 0.5:
        return "expected a number from 0.2 to 0.5, like 0.33 (the neutral layer's place as a share of the thickness)"
    return None


def _bad_sheet_size(value) -> str | None:
    """Why a `[sheet] sheet_size` is not one: two lengths more than 0mm."""
    if not isinstance(value, tuple) or len(value) != 2 or any(_bad_positive(v) for v in value):
        return "expected two lengths more than 0mm, like [\"1250mm\", \"2500mm\"]"
    return None


def _bad_shrinkage(value) -> str | None:
    """Why a `[cast]` or `[mould]` shrinkage is not one: a fraction from 0 to 0.05 (grey iron's is about 0.01)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not 0 <= value <= 0.05:
        return "expected a fraction from 0 to 0.05, like 0.01 (1%: grey iron's)"
    return None


def _bad_sink(value) -> str | None:
    """Why a `[mould] sink` is not one: a ratio over 0, at most 2 (Fabcon's is 0.6)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not 0 < value <= 2:
        return "expected a ratio more than 0, at most 2, like 0.6 (a rib or boss wall over 0.6 x the wall sinks)"
    return None


def _bad_draft(value) -> str | None:
    """Why a `[cast]` or `[mould]` draft is not one: an angle from 0 to 30deg."""
    if not isinstance(value, Quantity) or value.dim != "angle" or not math.isfinite(value.value) or \
            not 0 <= value.value <= 30:
        return "expected an angle from 0deg to 30deg, like \"1deg\""
    return None


# `[fits]`'s keys besides fit()'s modes: key -> (the Profile field it sets, why a value is not one)
_FITS_ALLOWANCES = {"gear_backlash": ("gear_backlash", _bad_gear_backlash),
                    "hole": ("hole_allowance", _bad_hole_allowance),
                    "thread": ("thread_clearance", _bad_thread_clearance),
                    "nut": ("nut_allowance", _bad_nut_allowance)}


def parse_quantity(text: str) -> Quantity | None:
    """A string like `"1.2mm"`, `"1.2 mm"`, `"1e-1cm"` or `"30deg"` as a
    Quantity (units: mm, cm, m, um or µm, in, deg; and for simulation mode's load params N, kN, MPa, kPa, bar, psi,
    Nm), or None if it is not one (a bare
    number, an unknown unit, anything else)."""
    match = _VALUE.fullmatch(text.strip()) if isinstance(text, str) else None
    if match is None:
        return None
    number, unit = match.groups()
    return float(number) * _UNIT[unit]


_EXAMPLE_UNIT = {"length": "mm", "angle": "deg", "force": "N", "stress": "bar", "torque": "Nm"}


def expected_quantity(raw: object, dim: str) -> str:
    """`"expected a length like 3mm, got '3'"`: the complaint about `raw`
    where a quantity of `dim` was expected. The example reuses `raw`'s
    number when it has one."""
    unit_symbol = _EXAMPLE_UNIT.get(dim, "deg")
    example = f"1.2{unit_symbol}"
    if isinstance(raw, str):
        loose = _NUMBER_AND_WORD.fullmatch(raw.strip())
        if loose is not None:
            example = f"{loose.group(1)}{unit_symbol}"
    word = "pressure" if dim == "stress" else dim
    article = "an" if word[0] in "aeiou" else "a"
    return f"expected {article} {word} like {example}, got {raw!r}"


def _parse_quantity(raw: object, dim: str, filename: str, key: str) -> Quantity:
    """Parse a TOML string like `"1.2mm"`, `"1.2 mm"` or `"1e-1mm"` into a
    Quantity of the given dim (`"length"` or `"angle"`). Raises `bad-profile`
    naming `filename` and `key` and echoing the whole raw value."""
    quantity = parse_quantity(raw)
    if quantity is not None and quantity.dim == dim:
        return quantity
    raise _bad(filename, key, expected_quantity(raw, dim))


def _parse_lengths(raw: object, count: int, filename: str, key: str) -> tuple:
    if not isinstance(raw, list) or len(raw) != count:
        got = len(raw) if isinstance(raw, list) else raw
        raise _bad(filename, key, f"expected {count} lengths, got {got}")
    return tuple(_parse_quantity(item, "length", filename, f"{key}[{i}]") for i, item in enumerate(raw))


def _parse_direction(raw: object, filename: str, key: str) -> tuple:
    """Three numbers (not bools), not all zero."""
    if not isinstance(raw, list) or len(raw) != 3:
        got = len(raw) if isinstance(raw, list) else raw
        raise _bad(filename, key, f"expected 3 numbers, got {got}")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in raw):
        raise _bad(filename, key, f"expected 3 numbers, got {raw}")
    if not any(raw):
        raise _bad(filename, key, f"expected a non-zero direction like [0, 0, 1], got {raw}")
    return tuple(raw)


def _read_toml(path: Path, filename: str) -> dict:
    """Parse the file; a syntax error is `bad-profile` with the decoder's
    line and column (the line also in `source`, `project.toml:LINE`)."""
    with open(path, "rb") as fh:
        try:
            return tomllib.load(fh)
        except tomllib.TOMLDecodeError as err:
            line, column = getattr(err, "lineno", None), getattr(err, "colno", None)
            reason = getattr(err, "msg", None) or str(err)
            if line is None:  # older Pythons only put "(at line L, column C)" in the text
                found = re.search(r"\(at line (\d+), column (\d+)\)", str(err))
                line, column = (int(found[1]), int(found[2])) if found else (None, None)
                reason = re.sub(r"\s*\(at line \d+, column \d+\)", "", reason)
            where = f" at line {line}, column {column}" if line is not None else ""
            source = f"{filename}:{line}" if line is not None else filename
            raise ProfileError(f"invalid TOML{where}: {reason}", source=source) from None


def _project_kits(raw, root: Path, filename: str) -> None:
    """`[project] kits = ["noise_kit"]`: the project's own analysis kits (spec §2.8), modules found from the project's
    folder, each registering its `Kit` on import (its requirements loaded with it); imported before `[materials]` is read, so their material
    properties parse there as the built-in kits' do."""
    if raw is None:
        return
    if not isinstance(raw, list) or not all(isinstance(m, str) and m for m in raw):
        raise _bad(filename, "project.kits", f'expected a list of module names like kits = ["noise_kit"], got {raw!r}')
    import importlib
    import sys

    where = str(root.resolve())
    added = where not in sys.path
    if added:
        sys.path.insert(0, where)
    try:
        for module in raw:
            try:
                importlib.import_module(module)
            except Exception as err:  # builtin-ok: whatever the kit's module raises is the project's to fix
                raise _bad(filename, "project.kits", f"{module}: {type(err).__name__}: {err}") from None
    finally:
        if added:
            sys.path.remove(where)


def load_profile(path: Path | None) -> Profile:
    """Load a `Profile` from a `project.toml`-shaped file. `None` or a missing
    file returns the defaults. Raises `ProfileError` (an `AicadError`, code
    `bad-profile`) on malformed TOML, an unknown section or key (in
    section), an unknown process or material, `[fdm]` and `[printer]`
    together, a bad unit, a wrong dimension, a zero `print_direction`, or a
    `layer_height` not > 0 and at most the `nozzle`:
    the file is its `source`, the key its `path`. See the module docstring
    for the sections and the default process."""
    if path is None or not Path(path).exists():
        return Profile()

    filename = Path(path).name
    data = _read_toml(Path(path), filename)

    for section in data:
        sections = _sections()
        if section not in sections:
            raise _bad(filename, section, f"unknown section (sections: {', '.join(sections)})")
        if not isinstance(data[section], dict):
            raise _bad(filename, section, f"expected a table like [{section}], got {data[section]!r}")
    if "fdm" in data and "printer" in data:
        raise _bad(filename, "printer", "[printer] is the old name of [fdm]; keep one of them (use [fdm])")
    fdm_section = "fdm" if "fdm" in data else "printer"

    kwargs = {}
    printer = data.get(fdm_section, {})
    for key, raw in printer.items():
        where = f"{fdm_section}.{key}"
        if key not in _KNOWN_PRINTER_KEYS:
            raise _bad(filename, where, "unknown key")
        if key in _LENGTH_FIELDS:
            kwargs[key] = _parse_quantity(raw, "length", filename, where)
        elif key in _ANGLE_FIELDS:
            kwargs[key] = _parse_quantity(raw, "angle", filename, where)
        elif key == "print_direction":
            kwargs[key] = _parse_direction(raw, filename, where)
        elif key == "build_volume":
            kwargs[key] = _parse_lengths(raw, 3, filename, where)
        elif key in ("walls", "infill"):
            problem = (_bad_walls if key == "walls" else _bad_infill)(raw)
            if problem is not None:
                raise _bad(filename, where, problem)
            kwargs[key] = raw
        elif key == "safety":
            kwargs[key] = _parse_safety(raw, filename, where)

    layer_height, nozzle = kwargs.get("layer_height", Profile.layer_height), kwargs.get("nozzle", Profile.nozzle)
    problem = _bad_layer_height(layer_height, nozzle)
    if problem is not None:
        raise _bad(filename, f"{fdm_section}.layer_height", problem)

    for section, reader in _process_readers().items():  # each process's settings (`aicad.process`), [fdm]'s above
        kwargs.update(reader(data.get(section, {}), filename))

    for key, raw in data.get("cache", {}).items():  # M6c: checked here, read by cache_max_size
        if key not in _CACHE_KEYS:
            raise _bad(filename, f"cache.{key}", f"unknown key (keys: {', '.join(_CACHE_KEYS)})")
        try:
            parse_size(raw)
        except SizeError as err:
            raise _bad(filename, "cache.max_size", str(err)) from None
    for key, raw in data.get("catalog", {}).items():  # the parts catalog: checked here, read by aicad.library.scan
        if key not in _CATALOG_KEYS:
            raise _bad(filename, f"catalog.{key}", f"unknown key (keys: {', '.join(_CATALOG_KEYS)})")
        if not isinstance(raw, list) or not all(isinstance(x, str) and x.strip() for x in raw):
            raise _bad(filename, "catalog.local", f"expected a list of folders (or .py files) under the project root, "
                       f"like [\"parts\", \"lib\"], got {raw!r}")
    for key, raw in data.get("drawing", {}).items():  # M9c
        if key not in _DRAWING_KEYS:
            raise _bad(filename, f"drawing.{key}", f"unknown key (keys: {', '.join(_DRAWING_KEYS)})")
        if key == "formats" and isinstance(raw, list):
            raw = tuple(f.strip().lower() if isinstance(f, str) else f for f in raw)  # in any case
        elif key in ("projection", "sheet") and isinstance(raw, str):
            raw = raw.strip().lower() if key == "projection" else raw.strip().upper()
        problem = {"projection": _bad_projection, "sheet": _bad_sheet, "formats": _bad_formats}[key](raw)
        if problem is not None:
            raise _bad(filename, f"drawing.{key}", problem)
        kwargs[f"drawing_{key}"] = raw

    fits_raw = data.get("fits", {})
    if fits_raw:
        defaults = Profile().fits
        fits = dict(defaults)
        for key, raw in fits_raw.items():
            if key in _FITS_ALLOWANCES:
                name, bad = _FITS_ALLOWANCES[key]
                value = _parse_quantity(raw, "length", filename, f"fits.{key}")
                problem = bad(value)
                if problem is not None:
                    raise _bad(filename, f"fits.{key}", problem)
                kwargs[name] = value
                continue
            if key not in defaults:
                keys = ", ".join(sorted([*defaults, *_FITS_ALLOWANCES]))
                raise _bad(filename, f"fits.{key}", f"unknown key (keys: {keys})")
            fits[key] = _parse_quantity(raw, "length", filename, f"fits.{key}")
        kwargs["fits"] = fits

    for key, raw in data.get("material", {}).items():
        if key not in _MATERIAL_KEYS:
            raise _bad(filename, f"material.{key}", f"unknown key (keys: {', '.join(_MATERIAL_KEYS)})")
        kwargs["density"] = _parse_density(raw, filename, f"material.{key}")

    _project_kits(data.get("project", {}).get("kits"), Path(path).parent, filename)
    materials, props = {}, {}
    kit_keys = material_properties()  # the analysis kits' (`[materials.<name>] conductivity = 200`)
    for name, entry in data.get("materials", {}).items():
        where = f"materials.{name}"
        if not isinstance(entry, dict):
            raise _bad(filename, where, f'expected a table like [materials.{name}] density = "1.2g/cm3", got {entry!r}')
        for key in entry:
            if key not in _MATERIAL_KEYS and key not in kit_keys:
                raise _bad(filename, f"{where}.{key}", f"unknown key (keys: {', '.join([*_MATERIAL_KEYS, *kit_keys])})")
        for key in (k for k in entry if k in kit_keys):
            try:
                props.setdefault(name, {})[key] = kit_keys[key].parse(entry[key])
            except ValueError as err:
                raise _bad(filename, f"{where}.{key}", str(err)) from None
        if "density" not in entry and name in props and name in MATERIALS:  # a kit's keys alone, for a built-in
            continue
        if "density" not in entry:
            raise _bad(filename, where, 'missing density, like density = "1.2g/cm3"')
        materials[name] = _parse_density(entry["density"], filename, f"{where}.density")
    kwargs["materials"] = materials
    if props:
        kwargs["material_props"] = props

    project = data.get("project", {})
    for key in project:
        if key not in _PROJECT_KEYS:
            raise _bad(filename, f"project.{key}", f"unknown key (keys: {', '.join(_PROJECT_KEYS)})")
    kwargs["process"] = "fdm" if ("fdm" in data or "printer" in data) else "none"
    if "process" in project:
        raw = project["process"]
        if not isinstance(raw, str) or raw not in processes():
            raise _bad(filename, "project.process", _unknown_process(raw))
        kwargs["process"] = raw
    if "material" in project:
        raw = project["material"]
        if not _known_material(raw, materials):
            raise _bad(filename, "project.material", _unknown_material(raw, materials))
        kwargs["material"] = raw

    return Profile(**kwargs)


# --- each process's settings section (`aicad.process.Process.settings`) --------------------------------------------
# A reader takes the section's table (empty when the file has none) and returns the `Profile` fields it sets, refusing
# a bad key or value as `bad-profile`; a check takes the profile's field getter and returns `(key, problem)` pairs,
# problem None when the value is good. [fdm] is read and checked with the printer's keys, above.


def _read_sls(section: dict, filename: str) -> dict:
    for key in section:
        raise _bad(filename, f"sls.{key}", "unknown key ([sls] has no settings yet)")
    return {}


def _read_cnc(section: dict, filename: str) -> dict:  # R2
    kwargs = {}
    for key, raw in section.items():
        if key not in _CNC_KEYS:
            raise _bad(filename, f"cnc.{key}", f"unknown key (keys: {', '.join(_CNC_KEYS)})")
        if key == "shop":
            problem = _bad_shop(raw)
            if problem is not None:
                raise _bad(filename, "cnc.shop", problem)
            kwargs["cnc_shop"] = raw
        elif key == "tolerance":
            problem = _bad_tolerance(raw)
            if problem is not None:
                raise _bad(filename, "cnc.tolerance", problem)
            kwargs["cnc_tolerance"] = raw
        else:
            value = _parse_quantity(raw, "length", filename, "cnc.cutter")
            problem = _bad_cutter(value)
            if problem is not None:
                raise _bad(filename, "cnc.cutter", problem)
            kwargs["cnc_cutter"] = value
    return kwargs


def _check_cnc(get) -> tuple:
    return (("shop", _bad_shop(get("cnc_shop"))), ("cutter", _bad_cutter(get("cnc_cutter"))),
            ("tolerance", _bad_tolerance(get("cnc_tolerance"))))


def _read_cast(section: dict, filename: str) -> dict:
    kwargs = {}
    for key, raw in section.items():
        if key not in _CAST_KEYS:
            raise _bad(filename, f"cast.{key}", f"unknown key (keys: {', '.join(_CAST_KEYS)})")
        if key == "pull_direction":
            kwargs["cast_pull"] = _parse_direction(raw, filename, "cast.pull_direction")
            continue
        if key == "shrinkage":
            problem = _bad_shrinkage(raw)
            if problem is not None:
                raise _bad(filename, "cast.shrinkage", problem)
            kwargs["cast_shrinkage"] = float(raw)
            continue
        value = _parse_quantity(raw, "angle" if key == "draft" else "length", filename, f"cast.{key}")
        problem = _bad_draft(value) if key == "draft" else _bad_positive(value, zero=key != "min_wall")
        if problem is not None:
            raise _bad(filename, f"cast.{key}", problem)
        kwargs[f"cast_{key}"] = value
    return kwargs


def _check_cast(get) -> tuple:
    return (("min_wall", _bad_positive(get("cast_min_wall"))),
            ("draft", _bad_draft(get("cast_draft"))),
            ("fillet", _bad_positive(get("cast_fillet"), zero=True)),
            ("allowance", _bad_positive(get("cast_allowance"), zero=True)),
            ("shrinkage", _bad_shrinkage(get("cast_shrinkage"))))


def _read_mould(section: dict, filename: str) -> dict:
    kwargs = {}
    for key, raw in section.items():
        if key not in _MOULD_KEYS:
            raise _bad(filename, f"mould.{key}", f"unknown key (keys: {', '.join(_MOULD_KEYS)})")
        if key == "pull_direction":
            kwargs["mould_pull"] = _parse_direction(raw, filename, "mould.pull_direction")
            continue
        if key in ("shrinkage", "sink"):
            problem = (_bad_shrinkage if key == "shrinkage" else _bad_sink)(raw)
            if problem is not None:
                raise _bad(filename, f"mould.{key}", problem)
            kwargs[f"mould_{key}"] = float(raw)
            continue
        angle = key in ("draft", "shutoff")
        value = _parse_quantity(raw, "angle" if angle else "length", filename, f"mould.{key}")
        problem = _bad_draft(value) if angle else _bad_positive(value, zero=key != "min_wall")
        if problem is not None:
            raise _bad(filename, f"mould.{key}", problem)
        kwargs[f"mould_{key}"] = value
    return kwargs


def _check_mould(get) -> tuple:
    return (("min_wall", _bad_positive(get("mould_min_wall"))),
            ("draft", _bad_draft(get("mould_draft"))),
            ("fillet", _bad_positive(get("mould_fillet"), zero=True)),
            ("shrinkage", _bad_shrinkage(get("mould_shrinkage"))),
            ("sink", _bad_sink(get("mould_sink"))),
            ("shutoff", _bad_draft(get("mould_shutoff"))))


def _read_sheet(section: dict, filename: str) -> dict:
    kwargs = {}
    for key, raw in section.items():
        if key not in _SHEET_KEYS:
            raise _bad(filename, f"sheet.{key}", f"unknown key (keys: {', '.join(_SHEET_KEYS)})")
        if key == "k_factor":
            problem = _bad_k_factor(raw)
            if problem is not None:
                raise _bad(filename, "sheet.k_factor", problem)
            kwargs["sheet_k_factor"] = float(raw)
            continue
        if key == "sheet_size":
            if not isinstance(raw, list) or len(raw) != 2:
                raise _bad(filename, "sheet.sheet_size", "expected two lengths, like [\"1250mm\", \"2500mm\"]")
            value = tuple(_parse_quantity(r, "length", filename, "sheet.sheet_size") for r in raw)
            problem = _bad_sheet_size(value)
            if problem is not None:
                raise _bad(filename, "sheet.sheet_size", problem)
            kwargs["sheet_size"] = value
            continue
        if key == "tooling":
            if not isinstance(raw, list) or not raw or any(p not in SHEET_PUNCHES for p in raw):
                raise _bad(filename, "sheet.tooling", f"expected a list of the punches the shop has, from "
                                                      f"{', '.join(SHEET_PUNCHES)}, like [\"straight\"]")
            kwargs["sheet_tooling"] = tuple(dict.fromkeys(raw))
            continue
        if key == "brake_force":
            value = _parse_quantity(raw, "force", filename, "sheet.brake_force")
            problem = _bad_force(value)
            if problem is not None:
                raise _bad(filename, "sheet.brake_force", problem)
            kwargs["sheet_brake_force"] = value
            continue
        value = _parse_quantity(raw, "length", filename, f"sheet.{key}")
        problem = _bad_positive(value)
        if problem is not None:
            raise _bad(filename, f"sheet.{key}", problem)
        kwargs[{"radius": "sheet_radius", "brake_length": "sheet_brake", "nest_gap": "sheet_nest_gap"}[key]] = value
    return kwargs


def _bad_force(value) -> str | None:
    """Why a `[sheet] brake_force` is not one: a force more than 0N."""
    if not isinstance(value, Quantity) or value.dim != "force" or not math.isfinite(value.value) or value.value <= 0:
        return "expected a force more than 0N, like \"400kN\""
    return None


def _bad_tooling(value) -> str | None:
    """Why a `[sheet] tooling` is not one: a non-empty tuple of `SHEET_PUNCHES`."""
    if not isinstance(value, tuple) or not value or any(p not in SHEET_PUNCHES for p in value):
        return f"expected the punches the shop has, from {', '.join(SHEET_PUNCHES)}"
    return None


def _check_sheet(get) -> tuple:
    return (("radius", None if get("sheet_radius") is None else _bad_positive(get("sheet_radius"))),
            ("k_factor", _bad_k_factor(get("sheet_k_factor"))),
            ("sheet_size", _bad_sheet_size(get("sheet_size"))),
            ("brake_length", _bad_positive(get("sheet_brake"))),
            ("brake_force", _bad_force(get("sheet_brake_force"))),
            ("tooling", _bad_tooling(get("sheet_tooling"))),
            ("nest_gap", _bad_positive(get("sheet_nest_gap"))))


def _percent(raw) -> float | None:
    """`"30%"`, `"30 %"` or 30 as 30.0; None for anything else."""
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str) and raw.strip().endswith("%"):
        try:
            return float(raw.strip()[:-1])
        except ValueError:
            return None
    return None


def _bad_rh(value) -> str | None:
    """Why a `[wood] rh` is not one: two percentages from 0 to 95, the drier first or equal."""
    if not isinstance(value, tuple) or len(value) != 2 or any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 95
            for v in value) or value[0] > value[1]:
        return "expected two relative humidities from 0% to 95%, the drier first, like [\"30%\", \"65%\"]"
    return None


def _bad_wood_temperature(value) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not -10 <= value <= 50:
        return "expected a temperature in °C from -10 to 50, like 21"
    return None


def _bad_made(value) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or \
            not 4 <= value <= 20:
        return "expected a moisture content from 4% to 20%, like \"8%\" (kiln-dried furniture stock)"
    return None


_STOCK_TEXT = ("expected the boards sold, each a table of quarter (4/4 to 16/4), width and length (lengths over 0, "
               "a width up to 1m, a length up to 12m) and optionally species (a material name), like "
               "[{ quarter = \"5/4\", width = \"200mm\", length = \"3m\" }]")


def _bad_wood_stock(value) -> str | None:
    """Why a `[wood] stock` is not one: None, or one or more `(quarter, width, length, species or None)`."""
    from aicad.kits.wood.wood_rules import QUARTERS

    if value is None:
        return None

    def bad_length(q, most):
        return not isinstance(q, Quantity) or q.dim != "length" or not math.isfinite(q.value) or \
            not 0 < q.value <= most

    if not isinstance(value, tuple) or not value or any(
            not isinstance(b, tuple) or len(b) != 4 or b[0] not in [q[0] for q in QUARTERS]
            or bad_length(b[1], 1000) or bad_length(b[2], 12000)
            or not (b[3] is None or (isinstance(b[3], str) and b[3])) for b in value):
        return _STOCK_TEXT
    return None


def _read_wood_stock(raw, filename: str) -> tuple:
    if not isinstance(raw, list) or not raw or not all(
            isinstance(b, dict) and set(b) <= {"quarter", "width", "length", "species"}
            and {"quarter", "width", "length"} <= set(b) for b in raw):
        raise _bad(filename, "wood.stock", _STOCK_TEXT)
    return tuple((b["quarter"], _parse_quantity(b["width"], "length", filename, "wood.stock"),
                  _parse_quantity(b["length"], "length", filename, "wood.stock"), b.get("species"))
                 for b in raw)


def _read_wood(section: dict, filename: str) -> dict:
    kwargs = {}
    for key, raw in section.items():
        if key not in _WOOD_KEYS:
            raise _bad(filename, f"wood.{key}", f"unknown key (keys: {', '.join(_WOOD_KEYS)})")
        if key == "stock":
            value = _read_wood_stock(raw, filename)
            problem = _bad_wood_stock(value)
            field_name = "wood_stock"
        elif key == "rh":
            value = tuple(_percent(r) for r in raw) if isinstance(raw, list) else None
            problem = _bad_rh(value)
            field_name = "wood_rh"
        elif key == "temperature":
            value = float(raw) if isinstance(raw, (int, float)) and not isinstance(raw, bool) else raw
            problem = _bad_wood_temperature(value)
            field_name = "wood_temperature"
        else:
            value = _percent(raw)
            problem = _bad_made(value)
            field_name = "wood_made"
        if problem is not None:
            raise _bad(filename, f"wood.{key}", problem)
        kwargs[field_name] = value
    return kwargs


def _check_wood(get) -> tuple:
    return (("rh", _bad_rh(get("wood_rh"))), ("temperature", _bad_wood_temperature(get("wood_temperature"))),
            ("made", _bad_made(get("wood_made"))), ("stock", _bad_wood_stock(get("wood_stock"))))


def _bad_longest(value) -> str | None:
    """Why a `[timber] longest` is not one: a length over 0."""
    if value is None:
        return None
    if not isinstance(value, Quantity) or value.dim != "length" or not math.isfinite(value.value) or value.value <= 0:
        return "expected a length over 0, like \"4.8m\""
    return None


def _read_timber(section: dict, filename: str) -> dict:
    kwargs = {}
    for key, raw in section.items():
        if key not in _TIMBER_KEYS:
            raise _bad(filename, f"timber.{key}", f"unknown key (keys: {', '.join(_TIMBER_KEYS)})")
        value = parse_quantity(raw) if isinstance(raw, str) else raw
        problem = _bad_longest(value)
        if problem is not None:
            raise _bad(filename, "timber.longest", problem)
        kwargs["timber_longest"] = value
    return kwargs


def _check_timber(get) -> tuple:
    return (("longest", _bad_longest(get("timber_longest"))),)


def _bad_board_sheets(value) -> str | None:
    """Why a `[board] sheets` is not one: None, or one or more pairs of lengths over 0."""
    if value is None:
        return None
    if not isinstance(value, tuple) or not value or any(
            not isinstance(s, tuple) or len(s) != 2 or any(_bad_positive(v) for v in s) for s in value):
        return "expected sheet sizes, each two lengths over 0, like [[\"2440mm\", \"1220mm\"], [\"2400mm\", \"1200mm\"]]"
    return None


def _bad_cut_method(value) -> str | None:
    from aicad.kits.cut.cut_rules import METHODS

    if not isinstance(value, str) or value not in METHODS:
        return f"expected one of {', '.join(METHODS)}, got {value!r}" if isinstance(value, str) else \
            f"expected one of {', '.join(METHODS)}, got {type(value).__name__}"
    return None


def _bad_kerf(value) -> str | None:
    """Why a `[cut] kerf` is not one: a length over 0, at most 5mm (None: the method's typical)."""
    if value is None:
        return None
    if not isinstance(value, Quantity) or value.dim != "length" or not math.isfinite(value.value) or \
            not 0 < value.value <= 5:
        return "expected a length over 0 and at most 5mm, like \"0.2mm\""
    return None


_THICKEST_TEXT = ("expected a table of lengths over 0 by material or family, like { steel = \"12mm\", aluminium = "
                  "\"8mm\" }")


def _bad_thickest(value) -> str | None:
    """Why a `[cut] thickest` is not one: `(name, length over 0)` pairs."""
    if not isinstance(value, tuple) or any(
            not (isinstance(pair, tuple) and len(pair) == 2 and isinstance(pair[0], str)
                 and isinstance(pair[1], Quantity) and pair[1].dim == "length" and math.isfinite(pair[1].value)
                 and pair[1].value > 0) for pair in value):
        return _THICKEST_TEXT
    return None


def _read_cut(section: dict, filename: str) -> dict:
    kwargs = {}
    for key, raw in section.items():
        if key not in _CUT_KEYS:
            raise _bad(filename, f"cut.{key}", f"unknown key (keys: {', '.join(_CUT_KEYS)})")
        if key == "method":
            problem = _bad_cut_method(raw)
            if problem is not None:
                raise _bad(filename, "cut.method", problem)
            kwargs["cut_method"] = raw
        elif key == "kerf":
            value = _parse_quantity(raw, "length", filename, "cut.kerf")
            problem = _bad_kerf(value)
            if problem is not None:
                raise _bad(filename, "cut.kerf", problem)
            kwargs["cut_kerf"] = value
        else:
            if not isinstance(raw, dict):
                raise _bad(filename, "cut.thickest", _THICKEST_TEXT)
            value = tuple((str(name), _parse_quantity(v, "length", filename, f"cut.thickest.{name}"))
                          for name, v in raw.items())
            problem = _bad_thickest(value)
            if problem is not None:
                raise _bad(filename, "cut.thickest", problem)
            kwargs["cut_thickest"] = value
    return kwargs


def _check_cut(get) -> tuple:
    return (("method", _bad_cut_method(get("cut_method"))), ("kerf", _bad_kerf(get("cut_kerf"))),
            ("thickest", _bad_thickest(get("cut_thickest"))))


def _bad_roll(value) -> str | None:
    """Why a `[sewn] roll_width` is not one: a length over 0, at most 10m."""
    if not isinstance(value, Quantity) or value.dim != "length" or not math.isfinite(value.value) or \
            not 0 < value.value <= 10000:
        return "expected a length over 0 and at most 10m, like \"1524mm\" or \"60in\""
    return None


def _read_sewn(section: dict, filename: str) -> dict:
    kwargs = {}
    for key, raw in section.items():
        if key not in _SEWN_KEYS:
            raise _bad(filename, f"sewn.{key}", f"unknown key (keys: {', '.join(_SEWN_KEYS)})")
        value = _parse_quantity(raw, "length", filename, "sewn.roll_width")
        problem = _bad_roll(value)
        if problem is not None:
            raise _bad(filename, "sewn.roll_width", problem)
        kwargs["sewn_roll"] = value
    return kwargs


def _check_sewn(get) -> tuple:
    return (("roll_width", _bad_roll(get("sewn_roll"))),)


def _bad_board_kerf(value) -> str | None:
    """Why a `[board] kerf` is not one: a length from 0 to 20mm."""
    if not isinstance(value, Quantity) or value.dim != "length" or not math.isfinite(value.value) or \
            not 0 <= value.value <= 20:
        return "expected a saw kerf from 0mm to 20mm, like \"3mm\""
    return None


def _read_board(section: dict, filename: str) -> dict:
    kwargs = {}
    for key, raw in section.items():
        if key not in _BOARD_KEYS:
            raise _bad(filename, f"board.{key}", f"unknown key (keys: {', '.join(_BOARD_KEYS)})")
        if key == "sheets":
            if not isinstance(raw, list) or not raw or not all(isinstance(r, list) and len(r) == 2 for r in raw):
                raise _bad(filename, "board.sheets", _bad_board_sheets(()))
            value = tuple(tuple(_parse_quantity(v, "length", filename, "board.sheets") for v in r) for r in raw)
            problem, field_name = _bad_board_sheets(value), "board_sheets"
        else:
            value = _parse_quantity(raw, "length", filename, "board.kerf")
            problem, field_name = _bad_board_kerf(value), "board_kerf"
        if problem is not None:
            raise _bad(filename, f"board.{key}", problem)
        kwargs[field_name] = value
    return kwargs


def _check_board(get) -> tuple:
    return (("sheets", _bad_board_sheets(get("board_sheets"))), ("kerf", _bad_board_kerf(get("board_kerf"))))


# Each process section's reader and check, by section, in the registry's order (a test holds every section a process
# names, but [fdm], to a reader here)
_READERS = {"sls": _read_sls, "cnc": _read_cnc, "cast": _read_cast, "mould": _read_mould, "sheet": _read_sheet,
            "cut": _read_cut, "wood": _read_wood, "timber": _read_timber, "board": _read_board, "sewn": _read_sewn}
_CHECKS = {"cnc": _check_cnc, "cast": _check_cast, "mould": _check_mould, "sheet": _check_sheet, "cut": _check_cut,
           "wood": _check_wood, "timber": _check_timber, "board": _check_board, "sewn": _check_sewn}


def _process_sections() -> tuple:
    """Each process's settings section, in the registry's order (`aicad.process.processes()`)."""
    return tuple(dict.fromkeys(p.settings for p in processes().values() if p.settings is not None))


def _process_readers() -> dict:
    """Each process section's reader, by section, in the registry's order ([fdm]'s is read on its own)."""
    return {s: _READERS[s] for s in _process_sections() if s != "fdm"}


def _parse_safety(raw: object, filename: str, key: str) -> tuple:
    """`safety = 3` (both kinds of load) or `safety = { short = 2.5, sustained = 4 }` as (short, sustained) (E1)."""
    if isinstance(raw, dict):
        unknown = set(raw) - {"short", "sustained"}
        if unknown or len(raw) != 2:
            raise _bad(filename, key, f"expected {{ short = 2.5, sustained = 4 }}, got {raw!r}")
        value = (raw["short"], raw["sustained"])
    else:
        value = (raw, raw)
    problem = _bad_safety(value)
    if problem is not None:
        raise _bad(filename, key, problem)
    return tuple(float(v) for v in value)


def _parse_density(raw: object, filename: str, key: str) -> Quantity:
    """`"1.24g/cm3"` (or `g/cm³`) as a density Quantity in g/cm³; > 0."""
    match = _DENSITY.fullmatch(raw.strip()) if isinstance(raw, str) else None
    if match is None:
        raise _bad(filename, key, f"expected a density like 1.24g/cm3, got {raw!r}")
    value = float(match.group(1))
    if not (value > 0 and math.isfinite(value)):
        raise _bad(filename, key, f"must be > 0, got {raw!r}")
    return Quantity(value, "density")


PROJECT_FILE = "project.toml"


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
        section = _read_toml(path, PROJECT_FILE).get("cache", {})
        if not isinstance(section, dict):
            raise _bad(PROJECT_FILE, "cache", f"expected a table like [cache], got {section!r}")
        raw = section.get("max_size")
        if raw is None:
            return None
        try:
            return parse_size(raw)
        except SizeError as err:
            raise _bad(PROJECT_FILE, "cache.max_size", str(err)) from None
    except OSError:
        return None
    except ProfileError:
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
