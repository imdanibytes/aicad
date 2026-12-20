# Writing a kit

Everything outside aicad's core is a kit: mechanisms, CNC, wood, welding, sheet metal, the analyses. A kit adds a way
of making things (a process and its lints), `project.toml` sections, materials, part traits, catalogue rows or
analyses, and the core reads them from one registry. It never names a kit. So you can add resin printing, pottery
or a new analysis with no edit to aicad. `aicad help kits` prints a short form of this page.
[Back to the guide](README.md)

## The declaration

A kit is a Python package (or one module) that ends with one declaration, registered on import:

```python fragment
from aicad.kit import Kit, register

KIT = register(Kit(name="resin", module=__name__, summary="resin printing: ...", processes=PROCESSES))  # and the other sections
```

- `name`: the kit's name, as `aicad help` shows it ("resin kit"). One kit has a name.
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
| `packs` | modules that write the kit's own fab-pack folders (`pack_of(result)`) | `aicad.kit.process_section` |
| `warnings` | codes its checks warn with, which `allow()` takes | `aicad.kit.process_section` |
| `stops` | codes its refusals and failed checks stop a build with, which `allow()` refuses | `aicad.kit.process_section` |
| `settings` | `project.toml` sections (`aicad.settings.Settings` classes) | `aicad.kit.settings_section` |
| `properties`, `models`, `materials`, `material_values` | material properties, the property sets its checks need, materials, and values for another owner's material | `aicad.kit.material_section` |
| `traits` | part traits (`aicad.traits.Trait`) and the capabilities the core's checks read them by | `aicad.kit.trait_section` |
| `rows`, `rank`, `kinds` | catalogue rows (`"module:ITEMS"`), where they rank in a search, and new row kinds | `aicad.kit.catalog_section` |
| `facets`, `solvers`, `readers`, `codes`, `tables`, ... | analyses (`aicad help analyses`) | `aicad.analysis.kits` |

Keep the declaration and what it imports light: no OCP and no `aicad.kernel`. Name the heavy code (lints, packs,
hooks) as `"module"` or `"module:function"` strings. They are imported on first use.

## Where a kit is found

- **A project's own kit:** `project.toml`'s `[project] kits = ["resin_kit"]`. Each is a module or package in the
  project folder, imported when the profile loads, before the sections are read. Its `[sla]` section therefore reads
  like a built-in one. The project folder is on `sys.path` only while the kits import (and while a build loads the
  project's parts). So make a kit with more than one file a package, and name its modules by their full names
  (`"resin_kit.lints"`): a package's submodules import later through the package. `aicad help` run inside the project
  (or with `--root DIR`) and the MCP server started there load the project, so they show the kit too. The build cache
  keys every file of a project kit's package, so after an edit the next build sees the change, with no
  `aicad cache --clear`.
- **Built in:** one file, `src/aicad/builtin_kits/<name>.kit`, holding the module's name.
- **Installed:** a package's `aicad.kits` entry point, `<name> = "<module>"`. Each installed kit is loaded with the
  built-in ones. In the package's `pyproject.toml`:

  ```toml
  [project.entry-points."aicad.kits"]
  resin = "resin_kit"
  ```

## A process

`Process(kind, description, settings, lints=..., ...)` (`from aicad.process import Process`). `kind` is what a part's
`process = "sla"` names, and `settings` names the kit's section (or None). Its plain fields say how the core treats
its parts: `machined`, `printed`, `plate` (whether `hole-edge` reads its parts as plates), `part_file` (`"stl"`,
`"step"` or None: the fab pack's file), `colour`, `places`, `print_pose` and `extruded`. The hooks are strings the
core calls:

- `lints` and `lints_module`: the body lints its parts get, and the module that implements the kit's own (below).
  `lint_infos`: an `aicad.lints.LintInfo(code, level, processes, measures, fix)` for each, which `aicad help lints`
  prints. `scopable`: the codes that `allow(code, on=...)` narrows to a feature.
- `pack`: a module with `INDEX` (its file name), `README` (`((file, what it holds), ...)`) and
  `pack(root, bom, out, profile) -> (text or None, listed in the README, gaps)`. It writes one file of the fab pack.
- `features`, `drawing`, `view`, `blank`, `bom`, `exports`, `build`, `part_check`, `tapping`, `families`: each is
  documented in `aicad.process.Process`'s docstring with what it is called with.

## A settings section

A frozen dataclass of `aicad.settings.Settings`. `section` names it, `help` is its line in `aicad help project`, and
each field is a `setting(default, shown, help, unit=, check=, read=, values=)`:

```python fragment
@dataclass(frozen=True)
class SlaSettings(Settings):
    section: ClassVar[str] = "sla"
    help: ClassVar[str] = "resin printing (SLA/MSLA), read by the resin kit's lints on sla parts"

    min_wall: Quantity = setting(0.6 * mm, '"0.6mm"', "sla-thin-wall: a thinner wall warns",
                                 unit="length", check=bad_length)
```

aicad reads the table. An unknown key or a bad value is `bad-profile`, naming `sla.key`. The kit's code reads the
section as `profile.settings("sla")`. The core's own sections (`[project]`, `[fits]`, `[drawing]`, `[materials]`,
`[material]`, `[cache]`, `[catalog]`) cannot be taken.

## Materials, traits, catalogue rows

- `materials=(Material("resin_standard", "plastic", values={"density": Value(1.18, DENSITY_UNIT, source)}),)` (from
  `aicad.materials`). Each value cites an `aicad.core.sources.Source`. The project then takes
  `material = "resin_standard"`, and `aicad measure "mass(base)"` uses its density. A property that only the kit's
  checks read is a `Property(name, unit, means, owner=<kit name>, ...)`. A set of properties a check needs is a `Model`.
- `traits=(Trait(name, means, provides, capabilities),)`: a role a part declares in `Part.traits`. The core's checks
  read a trait by its capabilities (`aicad help traits`), never by its name.
- `rows=("my_kit.data:ITEMS",)`: catalogue rows, each a frozen dataclass with a `kind` and a `name`. `aicad catalog`
  finds them.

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
- `profile`: the project's profile (`profile.settings("sla")`, `profile.material`).

The helpers a kit's lints need are public, in `aicad.kernel.lint_common`:

- `diag(level, code, part, message, source=None, **fields)`: a finding at the part. `level` is
  `aicad.diagnostics.WARNING`, `ERROR` or `INFO`. `fields` are the `Diagnostic`'s `measured`, `expected`
  (`aicad.core.units.Bound(">=", limit)`), `location` and so on.
- `face_diag(level, code, part, message, sources, faces, **fields)`: a finding read off `faces`, with its source line
  and its flags taken from them. So `allow("sla-thin-wall", on=self.hollow)` covers it.
- `flags_of(sources, *faces)`: those flags alone, for a `Diagnostic` you build yourself.
- `tight_bounds(shape)`: the exact bounds `(xmin, ymin, zmin, xmax, ymax, zmax)`. It has no tolerance gap.
- `mm_text(x)`: a length for a message ("0.4mm").

Two more are elsewhere. `aicad.kernel.print_lints.thin_walls(shape, limit)` yields `(thickness, face_a, face_b,
midpoint)` for each wall under `limit` mm: between opposite flat faces, and between any two faces facing away from
each other read by rays (a pin, a tube's wall, a hole's sliver to an edge). `aicad.kernel.common.findings_lint(findings,
code)` makes the lint for one code when one pass over the part finds every code.

## A worked example: resin printing

This is a project kit, a package beside `project.toml`, with one part, a hollow figurine base:

```
project.toml
parts/base.py
resin_kit/__init__.py    the Kit
resin_kit/process.py     the sla process and its lint infos (light)
resin_kit/settings.py    [sla]
resin_kit/materials.py   resin_standard
resin_kit/lints.py       the lints (imports OCP)
resin_kit/pack.py        the fab pack's resin.md
resin_kit/help.toml      aicad help resin
resin_kit/help.py        its page
```

`project.toml`:

```toml
[project]
kits = ["resin_kit"]
process = "sla"
material = "resin_standard"

[sla]
min_wall = "0.6mm"
build_volume = ["145mm", "145mm", "185mm"]
```

`resin_kit/__init__.py`:

```python fragment
"""Resin printing (SLA/MSLA): process = "sla", its [sla] section, its lints and a standard resin."""
from aicad.kit import Kit, register

from resin_kit.materials import MATERIALS
from resin_kit.process import PROCESSES
from resin_kit.settings import SETTINGS

KIT = register(Kit(
    name="resin", module=__name__,
    summary="resin printing: the sla process, [sla], sla-cupping, sla-thin-wall, sla-build-volume, a standard resin",
    processes=PROCESSES, settings=SETTINGS, materials=MATERIALS))
```

`resin_kit/settings.py`:

```python fragment
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, mm
from aicad.settings import Settings, bad_length, read_lengths, setting


@dataclass(frozen=True)
class SlaSettings(Settings):
    """`[sla]`: the resin printer and its design rules."""

    section: ClassVar[str] = "sla"
    help: ClassVar[str] = "resin printing (SLA/MSLA), read by the resin kit's lints on sla parts"

    min_wall: Quantity = setting(0.6 * mm, '"0.6mm"', "sla-thin-wall: a thinner wall warns",
                                 unit="length", check=bad_length)
    build_volume: tuple = setting((145 * mm, 145 * mm, 185 * mm), '["145mm", "145mm", "185mm"]',
                                  "sla-build-volume, axis by axis",
                                  read=lambda raw, filename, key: read_lengths(raw, 3, filename, key))


SETTINGS = (SlaSettings,)
```

`resin_kit/materials.py`:

```python fragment
from aicad.core.sources import Source
from aicad.materials import DENSITY_UNIT, Material, Value

TYPICAL = Source("typical cured acrylate photopolymer", "about 1.18g/cm3 cured", "typical",
                 note="check your resin's data sheet")

MATERIALS = (Material("resin_standard", "plastic", values={"density": Value(1.18, DENSITY_UNIT, TYPICAL)}),)
```

`resin_kit/process.py`:

```python fragment
"""The sla process: light (no OCP, no aicad.kernel); its lints and pack are modules named by string."""
from aicad.lints import LintInfo
from aicad.process import Process

LINT_INFOS = (
    LintInfo("sla-cupping", "warning", ("sla",),
             "a closed hollow inside the body: it traps uncured resin and cups against the vat film",
             "drill a drain hole into the hollow near the build plate"),
    LintInfo("sla-thin-wall", "warning", ("sla",),
             "a wall between opposite flat faces thinner than [sla] min_wall",
             "thicken it, or allow('sla-thin-wall', on=..., reason=...) for a supported wall"),
    LintInfo("sla-build-volume", "warning", ("sla",),
             "the body's bounds against [sla] build_volume, axis by axis",
             "split the part, or print it on a larger printer"),
)

SLA = Process(
    "sla", "resin printing (SLA/MSLA)", "sla",
    lints=("sla-cupping", "sla-thin-wall", "sla-build-volume", "hole-edge"),
    lints_module="resin_kit.lints", lint_infos=LINT_INFOS, scopable=("sla-thin-wall", "hole-edge"),
    printed=True, plate=True, part_file="stl", colour="#7A7F87", pack="resin_kit.pack")

PROCESSES = (SLA,)
```

`resin_kit/lints.py`. A closed hollow is a solid with more than one shell, because a drain hole joins the inner
shell to the outer one:

```python fragment
"""The resin lints: CODES and lint(code), each lint (shape, part, names, sources, profile) -> diagnostics."""
from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer

from aicad.core.units import Bound, mm
from aicad.diagnostics import WARNING
from aicad.kernel.lint_common import diag, face_diag, mm_text, tight_bounds
from aicad.kernel.print_lints import thin_walls

CODES = ("sla-cupping", "sla-thin-wall", "sla-build-volume")


def _sub(shape, kind) -> list:
    found, explorer = [], TopExp_Explorer(shape, kind)
    while explorer.More():
        found.append(explorer.Current())
        explorer.Next()
    return found


def _volume(box) -> float:
    return (box[3] - box[0]) * (box[4] - box[1]) * (box[5] - box[2])


def _cupping(shape, part, names, sources, profile) -> list:
    out = []
    for solid in _sub(shape, TopAbs_SOLID):
        shells = _sub(solid, TopAbs_SHELL)
        outer = max(shells, key=lambda s: _volume(tight_bounds(s)))
        for shell in shells:
            if shell.IsSame(outer):
                continue
            x0, y0, z0, x1, y1, z1 = tight_bounds(shell)
            out.append(diag(WARNING, "sla-cupping", part,
                            f"a closed hollow ({mm_text(x1 - x0)} x {mm_text(y1 - y0)} x {mm_text(z1 - z0)}) with "
                            f"no way out: it traps resin and cups on every peel; fix: drill a drain hole into it",
                            location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))
    return out


def _thin(shape, part, names, sources, profile) -> list:
    limit = profile.settings("sla").min_wall
    return [face_diag(WARNING, "sla-thin-wall", part,
                      f"wall between {names(a)} and {names(b)} is {mm_text(t)}, under [sla] min_wall {limit}; "
                      f"fix: thicken it", sources, (a, b),
                      measured=t * mm, expected=Bound(">=", limit), location=tuple(mid))
            for t, a, b, mid in thin_walls(shape, limit.value)]


def _build_volume(shape, part, names, sources, profile) -> list:
    limit = profile.settings("sla").build_volume
    x0, y0, z0, x1, y1, z1 = tight_bounds(shape)
    over = [axis for axis, size, most in zip("xyz", (x1 - x0, y1 - y0, z1 - z0), limit) if size > most.value + 1e-6]
    if not over:
        return []
    return [diag(WARNING, "sla-build-volume", part,
                 f"the body is larger than [sla] build_volume along {', '.join(over)}; fix: split it")]


_LINTS = {"sla-cupping": _cupping, "sla-thin-wall": _thin, "sla-build-volume": _build_volume}


def lint(code: str):
    return _LINTS[code]
```

`resin_kit/pack.py`:

```python fragment
"""The fab pack's resin.md (Process.pack)."""
INDEX = "resin.md"
README = (("resin.md", "each resin part's file and the wash and post-cure it needs"),)


def pack(root, bom, out, profile) -> tuple:
    """(resin.md's text or None, whether the README lists it, gaps)."""
    rows = [r for r in bom.rows if r.kind == "made" and r.process == "sla"]
    if not rows:
        return None, False, []
    lines = ["# Resin parts", "", "| id | part | qty | resin | file |", "|---|---|---|---|---|"]
    lines += [f"| {r.id} | {r.designation} | {r.qty:g} | {r.material} | {r.file} |" for r in rows]
    lines += ["", "After printing: wash in IPA, dry, post-cure as the resin's maker says."]
    return "\n".join(lines) + "\n", True, []
```

`resin_kit/help.toml` (format: `aicad.help.kit_files`), with `resin_kit/help.py` defining `resin_text()`, which returns the
page:

```toml
format = 1
prefix = "resin_kit"
imports = "import resin_kit"

[[topic]]
name = "resin"
page = "resin_kit.help:resin_text"
summary = "resin printing: process = \"sla\", [sla], sla-cupping, sla-thin-wall, sla-build-volume"
```

`parts/base.py` is a 40 x 40 x 12mm `Box` hollowed by a cut `Extrude` to a `wall` of 2mm, with a
`Holes(drain_d, ...).through(self.body.bottom)` drain. What it gives:

| run | result |
|---|---|
| `aicad build parts/base.py` | ok (an info, `hole-stops-at-wall`: the drain stops in the hollow, as meant) |
| `-o base.drain_d=0mm` (sealed) | `sla-cupping`: "a closed hollow (36mm x 36mm x 8mm) with no way out ..." |
| `-o base.wall=0.4mm` | 6 x `sla-thin-wall`, each naming its two faces and pointing at the hollow's line |
| `-o base.width=160mm` | `sla-build-volume` along x |
| `aicad export parts/base.py --format fab` | the pack, with `parts/P01-base.stl` and `resin.md` |
| `aicad help resin`, `aicad help project`, `aicad help lints` (in the project) | the kit's page, `[sla]` and its lints |

## Testing a kit

A kit's tests register it for a block with `aicad.kit.registered(KIT)` (taken out after), or build a project that
lists it. `tests/kits_toy/pottery` in the aicad repository is a kit that uses every section.
