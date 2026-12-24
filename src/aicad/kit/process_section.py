"""The process section of a kit (open core spec §4.3): what a `aicad.kit.Kit` declares about making things, checked and
merged here, the section's handler (`aicad.kit.SECTIONS`):

- `processes=(Process(...), ...)`: its manufacturing processes, merged into `aicad.process.PROCESSES` (read through
  `aicad.process.processes()`), each with its hooks; their `lint_infos` merged into `aicad.lints.LINTS` (read through
  `aicad.lints.lints()`), each info's `origin` the kit's module (`"kits.machining"`).
- `packs=("module", ...)`: the kernel modules that add to the fab pack what is not a process's: each module's
  `pack_of(result)` is None or an `aicad.fab.pack.KitPack` (its files, BOM rows, cuts, steps, notes and gaps: the cnc
  kit's `controller/`).
- `exports=(("format", "module:function"), ...)`: the `aicad export --format` formats it writes that are no process's,
  the function as a `Process.exports`' is; one that needs the build's checks says so in its `needs_checks`, the words
  an export with none is refused in.
- `warnings=("code", ...)`: the codes its checks warn with, which `allow()` takes (`aicad.diagnostics.allowable()`:
  the weld kit's `weld-acute`).
- `stops=("code", ...)`: the codes its refusals and failed checks stop a build with, which `allow()` refuses naming
  them (`aicad.diagnostics.stopping()`: the mech kit's `bad-gear`).
- `scopable=("code", ...)`: those of its `warnings` whose findings flag what they are about (its checks'
  `warn_flags()`), so `allow(code, on=)` takes them (`aicad.diagnostics.scopable()`: the mech kit's belt rules, by
  the belt).
- `pack_warnings=("code", ...)`: those of its `warnings` only the fab pack raises, so a plain build leaves an
  `allow()` of one unjudged (`aicad.diagnostics.pack_codes()`).

A process `kind` has one owner: two kits declaring one kind are refused naming both (`aicad.kit.register`, `bad-kit`),
and so is a kit declaring the core's own (`aicad.process.CORE`: `none`). So has an export format (`exports`, a kit's or its
process's): another kit's, or one of the core's (`aicad.process.EXPORT_FORMATS`: `stl`, `3mf`, `step`, `fab`), is
refused naming it. One process at most is `in_house`, and it gives its `reach` (`aicad.process.reach_of` reads a part of
no process with it): a second, in the kit or another, is refused naming both. So is a second `house_printer` (its
settings read a part no printer of its own makes) or `default_when_given` (the project's process where its section is
given), each of which needs its `settings`. So has a diagnostic code: a kit's
lint codes (its processes' `lint_infos`, and the body lints they list that the core does not implement) and its
`warnings` and `stops` are its, refused to another kit (an analysis kit's `Code` among them) naming the kit, and to the core
(`aicad.diagnostics.core_codes()`). The registries keep the kits' entries in the kits' load order (each kit's in its
declared order), the core's around them as each registry says.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import replace

from aicad import lints as _lints
from aicad.core.units import Quantity
from aicad.kit import KitError
from aicad.process import CORE, EXPORT_FORMATS, PROCESSES, CutterReach, HoleRules, Process, ThreadRules

error = KitError


def _codes(kit) -> set:
    """The diagnostic codes `kit` takes: its processes' lint infos', the body lints they list beyond the core's own
    (`aicad.lints.CORE`: `hole-edge`, the printing lints), its `warnings` and its `stops`."""
    infos = {i.code for p in kit.processes for i in p.lint_infos}
    listed = {c for p in kit.processes for c in p.lints if c not in _lints.CORE}
    return infos | listed | set(kit.warnings) | set(kit.stops)


def _exports(kit) -> list:
    return [x for thing in (*kit.processes, kit) for x in thing.exports]


def _strings(value) -> bool:
    return isinstance(value, tuple) and all(isinstance(v, str) and v for v in value)


def _pairs(value) -> bool:
    return isinstance(value, tuple) and all(isinstance(x, tuple) and len(x) == 2 and _strings(x) and ":" in x[1]
                                            for x in value)


# a `Process`'s fields by type (`_field_problem`): every field but `lint_infos`, `features`, `exports`, `places`,
# `reach` and `gear_backlash` (checked on their own)
_TEXT = ("kind", "description", "colour", "unframed")  # a string
_FLAGS = ("in_house", "printed", "plate", "own_axes", "tolerance", "print_pose", "turned", "unlisted_holes",
          "blank_only", "later", "extruded", "house_printer", "default_when_given")  # a bool
_NAMES = ("settings", "lints_module", "pack", "part_file")  # a string or None
_HOOKS = ("blank", "part_check", "drawing", "view", "bom", "build", "tapping", "families", "grow")  # a "module:function" or None
_CODES = ("lints", "scopable", "errors")  # a tuple of codes


def _field_problem(p: Process) -> str | None:
    """What is wrong with one of `p`'s fields' types, else None."""
    for name in _TEXT:
        if not isinstance(getattr(p, name), str) or not getattr(p, name):
            return f"{name} is a string"
    for name in _FLAGS:
        if not isinstance(getattr(p, name), bool):
            return f"{name} is True or False"
    if p.machined is not None and not isinstance(p.machined, bool):
        return "machined is True, False or None"
    for name in _NAMES:
        value = getattr(p, name)
        if value is not None and (not isinstance(value, str) or not value):
            return f"{name} is a string or None"
    for name in _HOOKS:
        hook = getattr(p, name)
        if hook is not None and (not isinstance(hook, str) or ":" not in hook):
            return f"{name} is a 'module:function' or None"
    for name in _CODES:
        if not _strings(getattr(p, name)):
            return f"{name} is a tuple of diagnostic codes"
    if not isinstance(p.places, int) or isinstance(p.places, bool) or p.places < 0:
        return "places is a whole number of decimals, 0 or more"
    if p.gear_backlash is not None and not (isinstance(p.gear_backlash, Quantity) and p.gear_backlash.dim == "length"
                                            and p.gear_backlash.value >= 0):
        return "gear_backlash is a length of 0mm or more, or None"
    if p.reach is not None and not isinstance(p.reach, CutterReach):
        return "reach is an aicad.process.CutterReach or None"
    for name, kind in (("holes", HoleRules), ("threads", ThreadRules)):
        rules = getattr(p, name)
        if not isinstance(rules, kind) or not all(isinstance(v, bool) for v in vars(rules).values()):
            return f"{name} is an aicad.process.{kind.__name__} of True or False fields"
    if p.in_house and p.reach is None:
        return "in_house needs its reach (an aicad.process.CutterReach): a part of shop \"self\" is cut with it"
    if p.house_printer and p.settings is None:
        return "house_printer needs its settings section: a part no printer of its own makes is read with it"
    if p.default_when_given and p.settings is None:
        return "default_when_given needs its settings section: the project's process where that section is given"
    return None


def invalid(kit) -> str | None:
    """What is wrong with `kit`'s process section on its own, else None: each process's fields by their types, a kind
    or a lint declared twice, more than one in-house process."""
    if not isinstance(kit.processes, tuple) or not all(isinstance(p, Process) for p in kit.processes):
        return "processes is a tuple of aicad.process.Process"
    kinds = [p.kind for p in kit.processes]
    twice = sorted({k for k in kinds if kinds.count(k) > 1})
    if twice:
        return f"its process {twice[0]!r} is declared twice"
    for p in kit.processes:
        if not isinstance(p.lint_infos, tuple) or not all(isinstance(i, _lints.LintInfo) for i in p.lint_infos):
            return f"process {p.kind!r}: lint_infos is a tuple of aicad.lints.LintInfo"
        flags = [i.flag for i in p.lint_infos if i.flag is not None and i.flag not in _FLAGS]
        if flags:
            return f"process {p.kind!r}: a lint's flag {flags[0]!r} is none of a Process's flags ({', '.join(_FLAGS)})"
        for name in ("features", "exports"):
            pairs = getattr(p, name)
            if not _pairs(pairs):
                return f"process {p.kind!r}: {name} is a tuple of (name, 'module:function') pairs"
        problem = _field_problem(p)
        if problem is not None:
            return f"process {p.kind!r}: {problem}"
    for flag, why in _ONE.items():
        made = [p.kind for p in kit.processes if getattr(p, flag)]
        if len(made) > 1:
            return f"its processes {made[0]!r} and {made[1]!r} are both {flag}; {why}"
    codes = [i.code for p in kit.processes for i in p.lint_infos]
    twice = sorted({c for c in codes if codes.count(c) > 1})
    if twice:
        return f"its lint {twice[0]!r} is declared twice"
    if not _pairs(kit.exports):
        return "exports is a tuple of (name, 'module:function') pairs"
    if not _strings(kit.packs):
        return "packs is a tuple of module names"
    if not _strings(kit.warnings):
        return "warnings is a tuple of diagnostic codes"
    if not _strings(kit.stops):
        return "stops is a tuple of diagnostic codes"
    both = sorted(set(kit.warnings) & set(kit.stops))
    if both:
        return f"its code {both[0]!r} is both a warning and a stop"
    if not _strings(kit.scopable):
        return "scopable is a tuple of diagnostic codes"
    stray = [c for c in kit.scopable if c not in kit.warnings]
    if stray:
        return (f"its scopable code {stray[0]!r} is none of its warnings: allow(on=) narrows a warning its checks "
                f"flag (warn_flags())")
    if not _strings(kit.pack_warnings) or not set(kit.pack_warnings) <= set(kit.warnings):
        return "pack_warnings is a tuple of its warnings, those only the fab pack raises"
    return None


def owned(kit) -> dict:
    """What `kit` takes a name of: its process kinds, its diagnostic codes, its export formats and the
    flags one process at most has (`_ONE`), each read by its flag (`aicad.kit.want("process flag", "in_house")`)."""
    return {"process": {p.kind for p in kit.processes}, "code": _codes(kit),
            "export format": {f for f, _ in _exports(kit)},
            "process flag": {flag for flag in _ONE for p in kit.processes if getattr(p, flag)}}


def core_clash(kit) -> str | None:
    """Why `kit` takes a process kind, an export format or a diagnostic code the core has, else None."""
    taken = sorted({p.kind for p in kit.processes} & set(CORE))
    if taken:
        return f"its process {taken[0]!r} is the core's"
    formats = sorted({f for f, _ in _exports(kit) if f.lower() in EXPORT_FORMATS})
    if formats:
        return f"its export format {formats[0]!r} is the core's (aicad export --format {formats[0].lower()})"
    codes = _codes(kit)
    if not codes:
        return None
    from aicad import diagnostics

    taken = sorted(codes & diagnostics.core_codes())
    return f"its code {taken[0]!r} is the core's" if taken else None


# the flags one process at most has, across every kit: flag -> why
_ONE = {"in_house": "one process makes a part of shop \"self\"",
        "house_printer": "one printer's settings read a part no printer of its own makes",
        "default_when_given": "one process is the project's where its section is given"}


def wants(kit) -> tuple:
    """Nothing of another kit's."""
    return ()


def refs(kit, every: dict) -> str | None:
    return None


def _origin(kit) -> str:
    return kit.module.removeprefix("aicad.")


def merged(every) -> None:
    """The registries as the kits' (`every`, in load order), each kit's entries as it declares them: the processes
    then the core's (`none`); the lints the core's then the kits'."""
    PROCESSES.clear()
    PROCESSES.update((p.kind, p) for k in every for p in k.processes)
    PROCESSES.update(CORE)
    _lints.LINTS.clear()
    _lints.LINTS.update(_lints.CORE)
    _lints.LINTS.update((i.code, replace(i, origin=_origin(k))) for k in every for p in k.processes
                        for i in p.lint_infos)
