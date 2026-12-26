# Writing a kit

Everything outside aicad's core is a kit: mechanisms, CNC, wood, welding, sheet metal, the analyses. A kit adds a way
of making things (a process and its lints), `project.toml` sections, materials, part traits, catalogue rows or
analyses, and the core reads them from one registry. It never names a kit. So you can add fired clay, a loom
or a new analysis with no edit to aicad. `aicad help kits` prints a short form of this page.
[Back to the guide](README.md)

## The declaration

A kit is a Python package (or one module) that ends with one declaration, registered on import:

```python fragment
from aicad.kit import Kit, register

KIT = register(Kit(name="clay", module=__name__, summary="fired clay: ...", processes=PROCESSES))  # and the other sections
```

- `name`: the kit's name, as `aicad help` shows it ("clay kit"). One kit has a name.
- `module`: always `__name__`, the package the kit's code lives in.
- `summary`: one line on what it adds.
- `requires=("mech",)`: the kits it builds on (the kits whose packages it imports). The registry loads them first and
  refuses one missing ("kit 'glaze' needs 'pottery', which is not registered") or a cycle, by name.
- `parts="my_kit.parts"`: the module the parts catalog reads the kit's part classes from, when that is not `module`.

Every other field is a section. Each section is checked and merged by its handler module, whose docstring is the
contract. A name has one owner: a process kind, a section, a material, a trait, a lint code or a catalogue kind that
another kit or the core already has is refused, naming both.

| field | what it adds | handler |
|---|---|---|
| `processes` | manufacturing processes (`aicad.process.Process`), with their lints and hooks | `aicad.kit.process_section` |
| `packs` | modules that add to the fab pack: files, BOM rows, cuts, build-order steps, gaps (`pack_of(result)` gives an `aicad.fab.pack.KitPack`) | `aicad.kit.process_section` |
| `exports` | `aicad export --format` formats of its own, each with the function that writes it | `aicad.kit.process_section` |
| `warnings` | codes its checks warn with, which `allow()` takes | `aicad.kit.process_section` |
| `stops` | codes its refusals and failed checks stop a build with, which `allow()` refuses | `aicad.kit.process_section` |
| `settings` | `project.toml` sections (`aicad.settings.Settings` classes) | `aicad.kit.settings_section` |
| `properties`, `models`, `materials`, `material_values` | material properties, the property sets its checks need, materials, and values for another owner's material | `aicad.kit.material_section` |
| `traits` | part traits (`aicad.traits.Trait`) and the capabilities the core's checks read them by | `aicad.kit.trait_section` |
| `relation_kinds`, `relation_finders`, `flows`, `frame_springs`, `part_checks`, `joins` | what two parts are to each other, what finds it, kinds of connection, the springs its parts are in a frame, the checks its features bring to a part, and the pairs its calls join | `aicad.kit.relation_section` |
| `rows`, `rank`, `kinds` | catalogue rows (`"module:ITEMS"`), where they rank in a search, and new row kinds | `aicad.kit.catalog_section` |
| `drawing_marks`, `bored_holes`, `part_fields`, `step_marks`, `step_lines`, `diagrams` | what it adds to a part's drawing, its hole table, a render's colours and its STEP file, and its own drawings of a whole model | `aicad.kit.output_section` |
| `facets`, `solvers`, `readers`, `codes`, `tables`, ... | analyses (`aicad help analyses`) | `aicad.analysis.kits` |
| `programs` | outside programs that calculate for it (`aicad.analysis.program.Program`) | `aicad.analysis.kits` |

Keep the declaration and what it imports light: no OCP and no `aicad.kernel`. Name the heavy code (lints, packs,
hooks) as `"module"` or `"module:function"` strings. They are imported on first use.

## Where a kit is found

- **A project's own kit:** `project.toml`'s `[project] kits = ["clay_kit"]`. Each is a module or package in the
  project folder, imported when the profile loads, before the sections are read. Its `[fired]` section therefore reads
  like a built-in one. The project folder is on `sys.path` only while the kits import (and while a build loads the
  project's parts). So make a kit with more than one file a package, and name its modules by their full names
  (`"clay_kit.lints"`): a package's submodules import later through the package. `aicad help` run inside the project
  (or with `--root DIR`) and the MCP server started there load the project, so they show the kit too. The build cache
  keys every file of a project kit's package, so after an edit the next build sees the change, with no
  `aicad cache --clear`.
- **Built in:** one file, `src/aicad/builtin_kits/<name>.kit`, its manifest.
- **Installed:** a package's `aicad.kits` entry point, `<name> = "<module>"`, and its manifest beside the module. In the
  package's `pyproject.toml`:

  ```toml
  [project.entry-points."aicad.kits"]
  clay = "clay_kit"
  ```

## Which kits a design loads

aicad knows every installed kit by its manifest, and imports only those a design names: by importing one, by a process,
a `project.toml` section, a material, a trait or a code it owns, or because another kit requires it. So 200 installed
kits cost a build nothing, an upgrade of one the design does not use keeps its cache, and a broken kit stops only the
designs that name it. `aicad help` and the catalogue load them all.

The manifest lists the names the kit owns. Write it from the declaration, and again when that changes:

```
python -m aicad.kit manifest clay_kit
```

That writes `kit.toml` in a package, or `<module>.kit.toml` beside a one-file module. Ship it in the wheel. A kit that owns a
name its manifest leaves out is refused, saying so. One with no manifest still works: it is loaded by the first name
that nobody else has. Two installed kits may own one name; a design that reads it says which it means, by an import or
by `[project] kits`.

## What a kit may rely on

A release keeps the modules listed in `aicad/kit/public.txt`, or its changelog says what changed. Anything else in aicad may
move without notice. `python -m aicad.kit check clay_kit` lists what a kit imports beyond them, with the lines.
Pin the minor version in your package (`aicad>=0.2,<0.3`), and run your tests against the next one before widening it.

## A process

`Process(kind, description, settings, lints=..., ...)` (`from aicad.process import Process`). `kind` is what a part's
`process = "fired"` names, and `settings` names the kit's section (or None). Its plain fields say how the core treats
its parts: `machined`, `printed`, `plate` (whether `hole-edge` reads its parts as plates), `part_file` (`"stl"`,
`"step"` or None: the fab pack's file), `colour`, `places`, `print_pose`, `extruded` and `material_limits` (the
settings of its section that a material may give its own of, as the resin kit's `sla` does). The hooks are strings the
core calls:

- `lints` and `lints_module`: the body lints its parts get, and the module that implements the kit's own (below).
  `lint_infos`: an `aicad.lints.LintInfo(code, level, processes, measures, fix)` for each, which `aicad help lints`
  prints. `scopable`: the codes that `allow(code, on=...)` narrows to a feature.
- `pack`: a module with `INDEX` (its file name), `README` (`((file, what it holds), ...)`) and
  `pack(root, bom, out, profile) -> (text or None, listed in the README, gaps)`. It writes one file of the fab pack.
- `drawing`, `view`, `blank`, `bom`, `exports`, `build`, `part_check`, `tapping`, `families`: each is
  documented in `aicad.process.Process`'s docstring with what it is called with.

## A settings section

A frozen dataclass of `aicad.settings.Settings`. `section` names it, `help` is its line in `aicad help project`, and
each field is a `setting(default, shown, help, unit=, check=, read=, values=)`:

```python fragment
@dataclass(frozen=True)
class FiredSettings(Settings):
    section: ClassVar[str] = "fired"
    help: ClassVar[str] = "fired clay, read by the clay kit's lints on fired parts"

    min_wall: Quantity = setting(4 * mm, '"4mm"', "fired-thin-wall: a thinner wall warns",
                                 unit="length", check=bad_length)
```

aicad reads the table. An unknown key or a bad value is `bad-profile`, naming `fired.key`. The kit's code reads the
section as `profile.settings("fired")`. The core's own sections (`[project]`, `[fits]`, `[drawing]`, `[materials]`,
`[material]`, `[cache]`, `[catalog]`) cannot be taken.

## Materials, traits, catalogue rows

- `materials=(Material("stoneware", "ceramic", values={"density": Value(2.3, DENSITY_UNIT, source)}),)` (from
  `aicad.materials`). Each value cites an `aicad.core.sources.Source`. The project then takes
  `material = "stoneware"`, and `aicad measure "mass(base)"` uses its density. A property that only the kit's
  checks read is a `Property(name, unit, means, owner=<kit name>, ...)`. A set of properties a check needs is a `Model`.
- `traits=(Trait(name, means, provides, capabilities),)`: a role a part declares in `Part.traits`. The core's checks
  read a trait by its capabilities (`aicad help traits`), never by its name.
- `rows=("my_kit.data:ITEMS",)`: catalogue rows, each a frozen dataclass with a `kind` and a `name`. `aicad catalog`
  finds them.

## Loads and springs in a frame

`holds_ok` never asks what class a part is. A part or a check that loads the frame says so, and the check adds it up:

```python fragment
class Rope(Part):
    loading = Loading("rope_kit.kernel.pull:pull", line=True)  # aicad.strength.loading
```

- `pull(node, item, reader)` gives an `Acting`: the load case's name, whether it is `"sustained"` or `"short"`, and a
  `PointLoad` on each part it pulls. `line=True` is a line in tension: it carries nothing between the parts it touches,
  and `holds_ok` also says how far it slackens as the frame gives.
- `frame_springs=("rope_kit.kernel.springs:Springs",)`: an `aicad.strength.frame_springs.FrameSprings`, which finds the
  springs the kit's parts are between two parts on a load path. Each gives its stiffness and rates itself. Its
  `trains` are the drives that push along a line, which `stiffness_ok` reads with the nut at each position.
- A straight motion that `stiffness_ok(by=)` may move the structure along is an `aicad.mechanism.LinearMotion`, which says
  what it `carries`.

The mechanisms kit's belts, drives and rail carriages come in this way, and `tests/structure/test_published_loads.py`
has a rope and a hoist.

## A feature of its own

A kit's feature is a subclass of `aicad.core.graph.Feature`, recorded as any other. It says on its class what the core
needs of it, and the core never asks which feature it is:

```python fragment
class FootRing(Feature):
    ROLES = ("ring",)
    DERIVED_ROLES = frozenset(ROLES)                # its faces have no nominal frame
    applied_by = "clay_kit.kernel.foot:apply_foot"  # what makes it
```

- `apply_foot(feature, body, datums, roles, drilled)` gives the new body. It reads its references with
  `aicad.kernel.feature_apply`'s `local_frame` and `face_set`, and fuses a solid of its own with `join_solid`.
- `role_ref(role, key)` gives the face a path like `ring[2]` names. `inspected_by` adds to `aicad inspect`'s reply, and
  `build_seconds` is a guess at how long one takes, for a feature that is slow to build.
- `Kit(part_checks=("clay_kit.foot:foot_checks",))` brings checks to every part that has one.
- `REFERENCE` is its line in `aicad help features`.

The sheet kit's flanges and the grown kit's `Grow` come in this way, and `tests/kits_toy/pottery` has the foot ring.

## Lints

A process's `lints_module` holds `CODES` (the kit's own codes) and `lint(code)`, which returns the lint for a code.
Each lint is called on each part of the process as:

```python fragment
def my_lint(shape, part, names, sources, profile) -> list[Diagnostic]: ...
```

- `shape`: the part's body, an OCP `TopoDS_Shape`, in the part's own axes, lengths in mm.
- `part`: the part. Its `path` names the finding and `_source` is its class line.
- `names(face)`: a face's name in the model ("base.hollow.end", "base.body.bottom"), for the message.
- `sources(*faces)`: the `file:LINE` of the feature that made those faces (the latest one in the part's timeline).
  `sources.flags(*faces)` gives the flags that `allow(code, on=...)` matches a finding by, and `sources.node` is the
  built part (its features and placement), for a lint that reads more than the body.
- `profile`: the project's profile (`profile.settings("fired")`, `profile.material`).

The helpers a kit's lints need are public, in `aicad.kernel.lint_common`:

- `diag(level, code, part, message, source=None, **fields)`: a finding at the part. `level` is
  `aicad.diagnostics.WARNING`, `ERROR` or `INFO`. `fields` are the `Diagnostic`'s `measured`, `expected`
  (`aicad.core.units.Bound(">=", limit)`), `location` and so on.
- `face_diag(level, code, part, message, sources, faces, **fields)`: a finding read off `faces`, with its source line
  and its flags taken from them. So `allow("fired-thin-wall", on=self.hollow)` covers it.
- `flags_of(sources, *faces)`: those flags alone, for a `Diagnostic` you build yourself.
- `tight_bounds(shape)`: the exact bounds `(xmin, ymin, zmin, xmax, ymax, zmax)`. It has no tolerance gap.
- `mm_text(x)`: a length for a message ("0.4mm").

Two more are elsewhere. `aicad.kernel.print_lints.thin_walls(shape, limit)` yields `(thickness, face_a, face_b,
midpoint)` for each wall under `limit` mm: between opposite flat faces, and between any two faces facing away from
each other read by rays (a pin, a tube's wall, a hole's sliver to an edge). `aicad.kernel.common.findings_lint(findings,
code)` makes the lint for one code when one pass over the part finds every code.

## A worked example: fired clay

This is a project kit, a package beside `project.toml`, with one part, a hollow lamp base:

```
project.toml
parts/base.py
clay_kit/__init__.py    the Kit
clay_kit/process.py     the fired process and its lint infos (light)
clay_kit/settings.py    [fired]
clay_kit/materials.py   stoneware
clay_kit/lints.py       the lints (imports OCP)
clay_kit/pack.py        the fab pack's clay.md
clay_kit/help.toml      aicad help clay
clay_kit/help.py        its page
```

`project.toml`:

```toml
[project]
kits = ["clay_kit"]
process = "fired"
material = "stoneware"

[fired]
min_wall = "4mm"
kiln_size = ["300mm", "300mm", "350mm"]
```

`clay_kit/__init__.py`:

```python fragment
"""Fired clay: process = "fired", its [fired] section, its lints and a stoneware."""
from aicad.kit import Kit, register

from clay_kit.materials import MATERIALS
from clay_kit.process import PROCESSES
from clay_kit.settings import SETTINGS

KIT = register(Kit(
    name="clay", module=__name__,
    summary="fired clay: the fired process, [fired], fired-sealed-hollow, fired-thin-wall, fired-kiln-size, a stoneware",
    processes=PROCESSES, settings=SETTINGS, materials=MATERIALS))
```

`clay_kit/settings.py`:

```python fragment
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, mm
from aicad.settings import Settings, bad_length, read_lengths, setting


@dataclass(frozen=True)
class FiredSettings(Settings):
    """`[fired]`: the kiln and its design rules."""

    section: ClassVar[str] = "fired"
    help: ClassVar[str] = "fired clay, read by the clay kit's lints on fired parts"

    min_wall: Quantity = setting(4 * mm, '"4mm"', "fired-thin-wall: a thinner wall warns",
                                 unit="length", check=bad_length)
    kiln_size: tuple = setting((300 * mm, 300 * mm, 350 * mm), '["300mm", "300mm", "350mm"]',
                                  "fired-kiln-size, axis by axis",
                                  read=lambda raw, filename, key: read_lengths(raw, 3, filename, key))


SETTINGS = (FiredSettings,)
```

`clay_kit/materials.py`:

```python fragment
from aicad.core.sources import Source
from aicad.materials import DENSITY_UNIT, Material, Value

TYPICAL = Source("typical fired stoneware", "about 2.3g/cm3 fired", "typical",
                 note="check your clay's data sheet")

MATERIALS = (Material("stoneware", "ceramic", values={"density": Value(2.3, DENSITY_UNIT, TYPICAL)}),)
```

`clay_kit/process.py`:

```python fragment
"""The fired process: light (no OCP, no aicad.kernel); its lints and pack are modules named by string."""
from aicad.lints import LintInfo
from aicad.process import Process

LINT_INFOS = (
    LintInfo("fired-sealed-hollow", "warning", ("fired",),
             "a closed hollow inside the body: steam and air shut in it burst the piece in the kiln",
             "pierce a vent hole into the hollow where it does not show"),
    LintInfo("fired-thin-wall", "warning", ("fired",),
             "a wall between opposite flat faces thinner than [fired] min_wall",
             "thicken it, or allow('fired-thin-wall', on=..., reason=...) for a wall held at both ends"),
    LintInfo("fired-kiln-size", "warning", ("fired",),
             "the body's bounds against [fired] kiln_size, axis by axis",
             "split the part, or fire it in a larger kiln"),
)

FIRED = Process(
    "fired", "fired clay", "fired",
    lints=("fired-sealed-hollow", "fired-thin-wall", "fired-kiln-size"),
    lints_module="clay_kit.lints", lint_infos=LINT_INFOS, scopable=("fired-thin-wall",),
    part_file="step", colour="#B5651D", pack="clay_kit.pack")

PROCESSES = (FIRED,)
```

`clay_kit/lints.py`. A closed hollow is a solid with more than one shell, because a vent hole joins the inner
shell to the outer one:

```python fragment
"""The clay lints: CODES and lint(code), each lint (shape, part, names, sources, profile) -> diagnostics."""
from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer

from aicad.core.units import Bound, mm
from aicad.diagnostics import WARNING
from aicad.kernel.lint_common import diag, face_diag, mm_text, tight_bounds
from aicad.kernel.print_lints import thin_walls

CODES = ("fired-sealed-hollow", "fired-thin-wall", "fired-kiln-size")


def _sub(shape, kind) -> list:
    found, explorer = [], TopExp_Explorer(shape, kind)
    while explorer.More():
        found.append(explorer.Current())
        explorer.Next()
    return found


def _volume(box) -> float:
    return (box[3] - box[0]) * (box[4] - box[1]) * (box[5] - box[2])


def _sealed(shape, part, names, sources, profile) -> list:
    out = []
    for solid in _sub(shape, TopAbs_SOLID):
        shells = _sub(solid, TopAbs_SHELL)
        outer = max(shells, key=lambda s: _volume(tight_bounds(s)))
        for shell in shells:
            if shell.IsSame(outer):
                continue
            x0, y0, z0, x1, y1, z1 = tight_bounds(shell)
            out.append(diag(WARNING, "fired-sealed-hollow", part,
                            f"a closed hollow ({mm_text(x1 - x0)} x {mm_text(y1 - y0)} x {mm_text(z1 - z0)}) with "
                            f"no way out: it bursts in the kiln; fix: pierce a vent hole into it",
                            location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))
    return out


def _thin(shape, part, names, sources, profile) -> list:
    limit = profile.settings("fired").min_wall
    return [face_diag(WARNING, "fired-thin-wall", part,
                      f"wall between {names(a)} and {names(b)} is {mm_text(t)}, under [fired] min_wall {limit}; "
                      f"fix: thicken it", sources, (a, b),
                      measured=t * mm, expected=Bound(">=", limit), location=tuple(mid))
            for t, a, b, mid in thin_walls(shape, limit.value)]


def _kiln_size(shape, part, names, sources, profile) -> list:
    limit = profile.settings("fired").kiln_size
    x0, y0, z0, x1, y1, z1 = tight_bounds(shape)
    over = [axis for axis, size, most in zip("xyz", (x1 - x0, y1 - y0, z1 - z0), limit) if size > most.value + 1e-6]
    if not over:
        return []
    return [diag(WARNING, "fired-kiln-size", part,
                 f"the body is larger than [fired] kiln_size along {', '.join(over)}; fix: split it")]


_LINTS = {"fired-sealed-hollow": _sealed, "fired-thin-wall": _thin, "fired-kiln-size": _kiln_size}


def lint(code: str):
    return _LINTS[code]
```

`clay_kit/pack.py`:

```python fragment
"""The fab pack's clay.md (Process.pack)."""
INDEX = "clay.md"
README = (("clay.md", "each clay part's file and how it is dried and fired"),)


def pack(root, bom, out, profile) -> tuple:
    """(clay.md's text or None, whether the README lists it, gaps)."""
    rows = [r for r in bom.rows if r.kind == "made" and r.process == "fired"]
    if not rows:
        return None, False, []
    lines = ["# Clay parts", "", "| id | part | qty | clay | file |", "|---|---|---|---|---|"]
    lines += [f"| {r.id} | {r.designation} | {r.qty:g} | {r.material} | {r.file} |" for r in rows]
    lines += ["", "Dry each piece slowly, then fire it as the clay's maker says."]
    return "\n".join(lines) + "\n", True, []
```

`clay_kit/help.toml` (format: `aicad.help.kit_files`), with `clay_kit/help.py` defining `clay_text()`, which returns the
page:

```toml
format = 1
prefix = "clay_kit"
imports = "import clay_kit"

[[topic]]
name = "clay"
page = "clay_kit.help:clay_text"
summary = "fired clay: process = \"fired\", [fired], fired-sealed-hollow, fired-thin-wall, fired-kiln-size"
```

`parts/base.py` is an 80 x 80 x 40mm `Box` hollowed by a cut `Extrude` to a `wall` of 6mm, with a
`Holes(vent_d, ...).through(self.body.bottom)` vent. What it gives:

| run | result |
|---|---|
| `aicad build parts/base.py` | ok (an info, `hole-stops-at-wall`: the vent stops in the hollow, as meant) |
| `-o base.vent_d=0mm` (sealed) | `fired-sealed-hollow`: "a closed hollow (68mm x 68mm x 28mm) with no way out ..." |
| `-o base.wall=2mm` | 6 x `fired-thin-wall`, each naming its two faces and pointing at the hollow's line |
| `-o base.width=320mm` | `fired-kiln-size` along x |
| `aicad export parts/base.py --format fab` | the pack, with `parts/P01-base.step` and `clay.md` |
| `aicad help clay`, `aicad help project`, `aicad help lints` (in the project) | the kit's page, `[fired]` and its lints |

## An outside program

Some calculations are best left to a program that is already trusted with them: OpenFOAM for air, CalculiX for metal that yields, ngspice for electronic circuits. A kit hands it the question and reads the answer back into the model, always in the same way, `aicad.analysis.program`:

```python fragment
from aicad.analysis.program import Answer, Program, ProgramRun, Settled

OPTICS = Program("Beamline", "beamline", install="Ubuntu: apt install beamline", tried=("3",),
                 says=r"beamline (\d+)", failed=r"Error.*", unsettled=r"no convergence")


def light_through(lenses: str, read) -> Answer:
    def work(run: ProgramRun) -> Answer:
        (run.folder / "lenses.txt").write_text(lenses)  # what goes out
        run.do("beamline", "lenses.txt", "out.txt")
        light, lost = read(run.folder / "out.txt")  # what comes back
        return Answer(light, (Settled("the share of the light that is not accounted for:", lost, 1e-6),))
    return OPTICS.ask(work, timeout=600)
```

Beamline is made up. Declare the program in the kit, `Kit(..., programs=(OPTICS,))`, and `aicad help analyses` lists it. One kit owns a program; another that asks the same one `requires` that kit.

What `Program.ask` settles, so that no kit has to:

- **Not installed.** The check fails with `program-missing` and the program's `install` line. It is never skipped.
- **Stopped by an error.** `program-failed`, with the program's own words. `failed` is the pattern of an error it prints but still ends well after.
- **No settled answer.** `program-unsettled`, and never a pass: it ran out of time, it said so itself (`unsettled`), a number it gave is not finite, or the evidence does not hold. An `Answer` without a `Settled` is refused, so a kit has to say what shows that the program was done.
- **Which version ran.** It is in the check's record (`answer.inputs`). A version not in `tried`, those the kit's benchmarks were run on, is marked as assumed to answer alike.

The best evidence is worked out apart from the program. The overload kit adds up what holds the part and compares that with the loads the design put on it, so a load that reached a wrong face is caught even though CalculiX was content. The circuit kit adds up the currents at every junction and holds each component to its own law. The toolpath kit reads FreeCAD's G-code back as the machine would and cuts the blank with it, on none of FreeCAD's own geometry.

An analysis plugin that asks a program names it, `program = OPTICS`, beside its `reads` and `writes`. Every facet it writes then carries the program and its version, and an answer kept from one version is not replayed for another.

Test the kit twice. Stand in for the program with a hand formula, so its checks are tested on a machine without it, and hold the program itself to published answers in a test that is skipped where it is missing (`tests/overload/`, `tests/circuit/` and `tests/toolpath/` do both).

## Testing a kit

A kit's tests register it for a block with `aicad.kit.registered(KIT)` (taken out after), or build a project that
lists it. `tests/kits_toy/pottery` in the aicad repository is a kit that uses every section.
