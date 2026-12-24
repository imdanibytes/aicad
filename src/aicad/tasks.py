"""Build tasks (spec `2026-11-28-aicad-build-tasks-design.md` §2, §5): a project's named builds, each a build's flags
written once in `project.toml`'s `[tasks]` and run by name (`aicad run`).

- `Task`: one task's fields (`name`, `description`, `target`, `level`, `only`, `skip`, `on`, `fail_fast`, `timeout`,
  `overrides`, `depends`, `export`) and `builtin`, whether it is one of `BUILTIN`'s (changed or not).
- `BUILTIN`: `build` (fast), `check` (medium), `verify` (heavy) and `fab` (`depends = ["verify"]`, `export = "fab"`),
  there with no `[tasks]` at all.
- `read_tasks(root)`: `<root>/project.toml`'s `[tasks]` as a `Tasks` (name -> `Task`, the built-ins first, then the
  project's in the file's order). Each field is the task's own, else the built-in's of that name, else `[tasks]`'s own
  key (`target`, `level`, `timeout`, `fail_fast`, `overrides`: a task's own params laid over these), else the field's
  default; an `export = "fab"` task runs heavy whatever it sets. `[tasks.overrides]` is `[tasks]`'s shared
  overrides; a table under `[tasks]`'s other keys (`[tasks.level]`: `target`, `level`, `timeout`, `fail_fast` are
  reserved) is refused, no task. The project's own kits (`[project] kits`) are imported first, so a kit's export
  format is one. Refused as `bad-profile` (`aicad.settings.refused`, the key `tasks.<name>.<key>`): an
  unknown key, a wrong type, an unknown level or export format, a bad timeout, an override `-o` refuses (an empty
  key or value, several in one, a number not finite), a name not `[a-z0-9_-]+` or reserved, a `depends`
  naming no task, a cycle of `depends` (named: `release -> verify -> release`). `tasks_from(table, filename)` reads a
  table already parsed (`aicad.profile.load_profile` checks the section with it, and keeps none of it).
- `plan(tasks, name)`: the tasks a run of `name` runs, in order: its `depends` depth first, each task once, `name`
  last. An unknown name is `UnknownTaskError` (`unknown-task`) naming near matches.
- `default_target(root, tasks, task=None)`: what a task builds when the run names no target.
- `build_line(task, target=None)`: the `aicad build ...` (or `aicad export ... --format X`) command it stands for.
- Running (`aicad run`, the MCP `run` tool, spec §3): `with_flags(task, ...)` lays the run's flags over a task's
  fields, `step_target(root, tasks, task, given)` is the file a step builds (else `NoTargetError`, `no-target`),
  `header(task, target)` a step's first line, `up_to_date(result)` whether its build measured nothing, `listing(root, tasks)` the tasks listed, `step_exit(build)` a step's
  exit code from its build summary, and `tasks_text()` is `aicad help tasks`.

`[tasks]` decides what runs, never a result: it is in no `Profile` field and no cache key.

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib
import math
import re
import shlex
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

from aicad.errors import AicadError
from aicad.levels import BUILD, DEFAULT, NAMES as LEVELS
from aicad.process import EXPORT_FORMATS, export_hooks
from aicad.settings import PROJECT_FILE, import_project_kits, read_toml, refused, split_override
from aicad.supervise import TimeoutSettingError, parse_timeout

SECTION = "tasks"
NAME = re.compile(r"[a-z0-9_-]+")
DEFAULT_KEYS = ("target", "level", "timeout", "fail_fast", "overrides")  # `[tasks]`'s own keys
RESERVED = tuple(k for k in DEFAULT_KEYS if k != "overrides")  # a table under these is no task: refused
FAB = "fab"


class UnknownTaskError(AicadError):
    """`aicad run` named a task the project has not (nor a built-in): its message names the near matches."""

    code = "unknown-task"


class NoTargetError(AicadError):
    """A run names no target, nor does its task or `[tasks] target`, and `parts/` holds no single part file: its
    message names the part files there and `[tasks] target`."""

    code = "no-target"


@dataclass(frozen=True)
class Task:
    """One task: a build's flags under a name. `target` is a part file relative to the root (`parts/x.py[:Class]`),
    None for the run's default (`default_target`); `level` one of `aicad.levels.NAMES`; `only`, `skip` check-name
    prefixes; `on` part paths; `timeout` seconds, 0 for no limit, None for the build's own default; `overrides`
    param -> value, as `-o` takes them; `depends` the tasks run first, in order; `export` the format written after
    the build passes (None: none); `builtin` True for `BUILTIN`'s, changed or not."""

    name: str
    description: str = ""
    target: str | None = None
    level: str = "fast"
    only: tuple = ()
    skip: tuple = ()
    on: tuple = ()
    fail_fast: bool = False
    timeout: float | None = None
    overrides: dict = field(default_factory=dict)
    depends: tuple = ()
    export: str | None = None
    builtin: bool = False


KEYS = tuple(f.name for f in fields(Task) if f.name not in ("name", "builtin"))  # a `[tasks.<name>]`'s keys

BUILTIN = {
    "build": Task("build", "the quick look: what aicad build does", level=str(BUILD), builtin=True),
    "check": Task("check", "the medium checks", level="medium", builtin=True),
    "verify": Task("verify", "a pass of the design: every check at its exact form", level="heavy", builtin=True),
    "fab": Task("fab", "verify, then the fab pack", level="heavy", depends=("verify",), export=FAB, builtin=True),
}


class Tasks(Mapping):
    """name -> `Task`, the built-ins first, then the project's in the file's order; `target` is `[tasks] target`
    (None when unset)."""

    def __init__(self, tasks: Mapping, target: str | None = None):
        self._tasks, self.target = dict(tasks), target

    def __getitem__(self, name: str) -> Task:
        return self._tasks[name]

    def __iter__(self) -> Iterator[str]:
        return iter(self._tasks)

    def __len__(self) -> int:
        return len(self._tasks)

    def __repr__(self) -> str:
        return f"Tasks({list(self._tasks)!r}, target={self.target!r})"


def read_tasks(root) -> Tasks:
    """`<root>/project.toml`'s `[tasks]` as a `Tasks` (see the module docstring): the built-ins alone where there is
    no file or no `[tasks]`. A file that is not TOML, or a `[tasks]` that is not a table, is `bad-profile` too."""
    path = Path(root) / PROJECT_FILE
    if not path.is_file():
        return tasks_from({}, PROJECT_FILE)
    data = read_toml(path, PROJECT_FILE)
    project = data.get("project")
    if isinstance(project, dict):  # its own kits first, as `load_profile` does: their export formats are formats
        import_project_kits(project.get("kits"), path.parent, PROJECT_FILE)
    table = data.get(SECTION, {})
    if not isinstance(table, dict):
        raise refused(PROJECT_FILE, SECTION, f"expected a table like [{SECTION}], got {table!r}")
    return tasks_from(table, PROJECT_FILE)


def tasks_from(table: dict, filename: str) -> Tasks:
    """A parsed `[tasks]` table (`{}` for none) as a `Tasks`, refused as `bad-profile` against `filename`."""
    defaults, own = {}, {}
    for key, raw in table.items():
        if key in RESERVED and isinstance(raw, dict):
            raise refused(filename, f"{SECTION}.{key}", f"{key!r} is a key of [{SECTION}], not a task name (reserved: "
                          f"{', '.join(RESERVED)}; [{SECTION}.overrides] is the shared overrides)")
        if key in DEFAULT_KEYS:
            defaults[key] = _value(key, raw, filename, f"{SECTION}.{key}")
        elif isinstance(raw, dict):
            if not NAME.fullmatch(key):
                raise refused(filename, f"{SECTION}.{key}", "a task's name is lower-case letters, digits, _ and -, "
                              f"like [tasks.probe-pose], got {key!r}")
            own[key] = raw
        else:
            raise refused(filename, f"{SECTION}.{key}", f"unknown key (keys: {', '.join(DEFAULT_KEYS)}; a task is a "
                          "table, like [tasks.verify])")
    tasks = {}
    for name in (*BUILTIN, *(n for n in own if n not in BUILTIN)):
        values = {k: v for k, v in defaults.items() if k in KEYS}
        if name in BUILTIN:
            given = BUILTIN[name]  # what makes it the built-in, over [tasks]'s defaults (a heavy default, a fast build)
            values |= {k: getattr(given, k) for k in ("description", "level", "depends", "export")}
        for key, raw in own.get(name, {}).items():
            where = f"{SECTION}.{name}.{key}"
            if key not in KEYS:
                raise refused(filename, where, f"unknown key (keys: {', '.join(KEYS)})")
            value = _value(key, raw, filename, where)
            values[key] = {**values.get(key, {}), **value} if key == "overrides" else value  # laid over [tasks]'s
        if values.get("export") == FAB:
            values["level"] = "heavy"  # a pack never ships on a coarse pass
        tasks[name] = Task(name, builtin=name in BUILTIN, **values)
    for name, task in tasks.items():
        for dep in task.depends:
            if dep not in tasks:
                raise refused(filename, f"{SECTION}.{name}.depends", f"no task {dep!r}{_near(dep, tasks)}")
    for name in dict.fromkeys((*own, *tasks)):  # a cycle named from the file's first task on it
        _walk(tasks, name, filename)
    return Tasks(tasks, defaults.get("target"))


def plan(tasks: Mapping, name: str) -> list[Task]:
    """The tasks a run of `name` runs, in order: each `depends` depth first (in its order, its own first), every task
    once, `name` last. An unknown `name` is `UnknownTaskError` naming near matches; a `depends` naming no task, or a
    cycle of them reachable from `name`, `bad-profile` (`read_tasks` refuses both first)."""
    if name not in tasks:
        raise UnknownTaskError(f"no task {name!r}{_near(name, tasks)} (tasks: {', '.join(tasks)})")
    return _walk(tasks, name, PROJECT_FILE)


def _walk(tasks: Mapping, name: str, filename: str) -> list[Task]:
    order, done = [], set()

    def visit(current: str, trail: tuple) -> None:
        if current in done:
            return
        if current in trail:
            loop = (*trail[trail.index(current):], current)
            raise refused(filename, f"{SECTION}.{loop[0]}.depends", f"a cycle of depends: {' -> '.join(loop)}")
        task = tasks[current]
        for dep in task.depends:
            if dep not in tasks:
                raise refused(filename, f"{SECTION}.{current}.depends", f"no task {dep!r}{_near(dep, tasks)}")
            visit(dep, (*trail, current))
        done.add(current)
        order.append(task)

    visit(name, ())
    return order


def _near(name: str, names) -> str:
    close = difflib.get_close_matches(name, list(names), n=3, cutoff=0.6)
    return f" (did you mean {', '.join(close)}?)" if close else ""


def default_target(root, tasks: Tasks, task: Task | None = None) -> str | None:
    """What a run builds when it names no target: `task`'s target, else `[tasks] target`, else the project's one part
    file, `parts/<x>.py`, where `parts/` holds exactly one `.py` file besides `__init__.py` (read by name alone: a
    file is never parsed or run here); else None (the run asks for one)."""
    if task is not None and task.target:
        return task.target
    if tasks.target:
        return tasks.target
    parts = Path(root) / "parts"
    files = sorted(p.name for p in parts.glob("*.py") if p.name != "__init__.py") if parts.is_dir() else []
    return f"parts/{files[0]}" if len(files) == 1 else None


def build_line(task: Task, target: str | None = None) -> str:
    """The command `task` stands for, flags only where they differ from the defaults: `aicad build TARGET --level
    heavy --only walls_ok ...`; an `export` task is `aicad export TARGET --format X ...`, after `aicad build ... &&`
    when it also sets flags only a build takes (`only`, `skip`, `on`, `fail_fast`). `target` (else the task's, else
    `TARGET`) is the file built; `depends` are steps of their own, not in the line."""
    target = shlex.quote(target or task.target or "TARGET")
    common = [*(word for key, value in task.overrides.items() for word in ("-o", shlex.quote(f"{key}={value}"))),
              *(["--timeout", f"{task.timeout:g}"] if task.timeout is not None else [])]
    filters = [*(["--only", shlex.quote(",".join(task.only))] if task.only else []),
               *(["--skip", shlex.quote(",".join(task.skip))] if task.skip else []),
               *(["--on", shlex.quote(",".join(task.on))] if task.on else []),
               *(["--fail-fast"] if task.fail_fast else [])]
    build = " ".join(["aicad", "build", target, *_level(task, BUILD), *common, *filters])
    if task.export is None:
        return build
    export = " ".join(["aicad", "export", target, "--format", shlex.quote(task.export), *_level(task, DEFAULT),
                       *common])
    return f"{build} && {export}" if filters else export


def _level(task: Task, default) -> list[str]:
    """`task`'s `--level`, for a command that runs at `default` without one."""
    return ["--level", task.level] if task.level != default else []


def with_flags(task: Task, *, level: str | None = None, only=None, skip=None, on=None, fail_fast: bool | None = None,
               timeout: float | None = None, overrides: Mapping | None = None) -> Task:
    """`task` with a run's flags laid over its fields (`aicad run sealing --level medium`): each flag given (not None)
    wins over the field; `overrides` adds to and replaces the task's own key by key. An `export = "fab"` task stays
    heavy whatever `level` says (a pack never ships on a coarse pass)."""
    changes = {key: value for key, value in (("level", level), ("fail_fast", fail_fast), ("timeout", timeout))
               if value is not None}
    changes |= {key: tuple(value) for key, value in (("only", only), ("skip", skip), ("on", on)) if value is not None}
    if overrides:
        changes["overrides"] = {**task.overrides, **{str(k): str(v) for k, v in overrides.items()}}
    if task.export == FAB:
        changes["level"] = "heavy"
    return replace(task, **changes)


def step_target(root, tasks: Tasks, task: Task, given: str | None = None) -> str:
    """The file a run of `task` builds: `given` (the run's `TARGET`), else `default_target`'s; else `NoTargetError`
    naming the part files under `<root>/parts` and `[tasks] target`."""
    target = given or default_target(root, tasks, task)
    if target:
        return target
    parts = Path(root) / "parts"
    files = sorted(f"parts/{p.name}" for p in parts.glob("*.py") if p.name != "__init__.py") if parts.is_dir() else []
    found = f"parts/ holds {', '.join(files)}" if files else "there is no parts/*.py"
    raise NoTargetError(f"no target for task {task.name!r}: {found}. Name one (aicad run {task.name} parts/x.py), or "
                        f"set the project's in {PROJECT_FILE}: [tasks] target = \"parts/x.py\"")


def header(task: Task, target: str) -> str:
    """A step's first line: `> verify: parts/engine.py at heavy` (`, then the fab export` for an export task)."""
    then = f", then the {task.export} export" if task.export else ""
    return f"> {task.name}: {target} at {task.level}{then}"


def up_to_date(result) -> bool:
    """Whether a build (`aicad.BuildResult`) measured nothing, a step's `up to date` (as Gradle's `UP-TO-DATE`): it
    built through a cache and ran its checks, every part's body came from the build cache (`result.cache` with no
    miss), and its whole verdicts replayed (`result.replayed`), or every check it ran replayed from the check cache
    (`result.check_cache` with no miss, none measured unstored and none measured that is never keyed: a plain
    `check(...)`, an analysis kit's declarations; a build with no check to run too). False for a build without a
    cache, one that failed before its checks, one that ran none, or one that evaluated or measured anything."""
    if result.built is None or not result.checked or result.cache is None:
        return False
    if result.cache.get("misses"):  # a part re-evaluated (an edit, an `-o` change, a cold cache)
        return False
    if result.replayed:
        return True
    stats = result.check_cache
    return (stats is not None and not stats["misses"] and not stats["uncached"]
            and not stats.get("unkeyed"))


def step_exit(build: Mapping) -> int:
    """A step's exit code from its build summary (`aicad.replies.build_summary`), as `aicad build` exits: 0 ok, 3 a
    partial build that passed what ran, else 1."""
    if build.get("ok"):
        return 0
    return 3 if (build.get("partial") or {}).get("passed") else 1


def listing(root, tasks: Tasks) -> list[dict]:
    """Every task, as `aicad run` lists it: `{"name", "builtin", "description", "depends", "target", "line"}`, the
    target the one a run without `TARGET` builds (None when there is none) and `line` its build line."""
    out = []
    for task in tasks.values():
        target = default_target(root, tasks, task)
        out.append({"name": task.name, "builtin": task.builtin, "description": task.description,
                    "depends": list(task.depends), "target": target, "line": build_line(task, target)})
    return out


def listing_lines(rows: list[dict]) -> list[str]:
    """`listing`'s rows as text: a line per task (name, `built-in` where it is one, its description, what runs first),
    its build line under it."""
    width = max((len(r["name"]) for r in rows), default=0)
    lines = ["tasks (aicad run TASK [TARGET]; aicad help tasks):"]
    for row in rows:
        what = [row["description"]] if row["description"] else []
        if row["depends"]:
            what.append(f"after {', '.join(row['depends'])}")
        mark = "built-in" if row["builtin"] else "        "
        lines.append(f"  {row['name']:<{width}}  {mark}  {'; '.join(what)}".rstrip())
        lines.append(f"  {'':<{width}}            {row['line']}")
    return lines


def _value(key: str, raw, filename: str, where: str):
    """`raw`, a `[tasks]` or `[tasks.<name>]` value of `key`, as the `Task` field holds it, or refused at `where`."""
    if key in ("description", "target", "export"):
        if not isinstance(raw, str) or (key != "description" and not raw.strip()):
            example = {"description": '"the router at the probe pose"', "target": '"parts/router.py"',
                       "export": '"fab"'}[key]
            raise refused(filename, where, f"expected a string like {key} = {example}, got {raw!r}")
        if key == "export":
            formats = export_formats()
            if raw not in formats:
                raise refused(filename, where, f"unknown export format {raw!r} (formats: {', '.join(formats)})")
        return raw
    if key == "level":
        if not isinstance(raw, str) or raw.strip().lower() not in LEVELS:
            raise refused(filename, where, f"expected one of {', '.join(LEVELS)}, got {raw!r}")
        return raw.strip().lower()
    if key in ("only", "skip", "on", "depends"):
        if not isinstance(raw, list) or not all(isinstance(x, str) and x.strip() for x in raw):
            example = {"only": '["passages_ok", "walls_ok"]', "skip": '["reach"]', "on": '["engine.cooling"]',
                       "depends": '["verify"]'}[key]
            raise refused(filename, where, f"expected a list of names like {key} = {example}, got {raw!r}")
        return tuple(x.strip() for x in raw)
    if key == "fail_fast":
        if not isinstance(raw, bool):
            raise refused(filename, where, f"expected true or false, got {raw!r}")
        return raw
    if key == "timeout":
        try:
            return parse_timeout(raw, "timeout")
        except TimeoutSettingError as err:
            raise refused(filename, where, err.message) from None
    if key == "overrides":
        if not isinstance(raw, dict) or not all(isinstance(v, (str, int, float)) and not isinstance(v, bool)
                                                for v in raw.values()):
            raise refused(filename, where, 'expected a table of params, like overrides = { x_pos = "150mm" }, got '
                          f"{raw!r}")
        out = {}
        for k, v in raw.items():  # held to -o's rule (`aicad.settings.split_override`)
            if isinstance(v, float) and not math.isfinite(v):
                raise refused(filename, where, f"{k} = {v!r}: expected a finite number or a string, like "
                              'x_pos = "150mm"')
            if "=" in str(k):
                raise refused(filename, where, f"a param's name holds no =, got {str(k)!r}")
            try:
                key, value = split_override(f"{k}={v}")
            except ValueError:
                why = ("a param's name is empty" if not str(k).strip() else f"{k}: an empty value"
                       if not str(v).strip() else f"{k} = {v!r}: several overrides in one value, give each its own key")
                raise refused(filename, where, f'{why} (like overrides = {{ x_pos = "150mm" }})') from None
            out[key] = value
        return out
    raise AssertionError(key)  # builtin-ok: unreachable, KEYS and DEFAULT_KEYS are the keys above


LEVEL_TASKS = {"heavy": ("verify", " --async"), "medium": ("check", "")}  # the line under a build's command at a level


def level_run(level: str, root, target: str | None = None, overrides=None) -> str | None:
    """The `aicad run` line that runs a build's checks at `level` (the line under a build, `aicad.diagnostics`):
    `aicad run verify --async` for heavy (a job: aicad help jobs), `aicad run check` for medium, where the project's
    task of that name is that build at that level and nothing more: at that level, with no only, skip, on,
    overrides, fail_fast, depends or export (the built-in, unless the project changed it), its default target the
    build's own `target` (`BuildResult.target`: the file built, relative to the root, and its `:Class` when one was
    named; the same file and the same class, or both none), and the build itself given no `overrides` (`-o`). Else
    None (the caller names `aicad build --level`), as for no root, no target, or a `[tasks]` that does not read: a
    bad `[tasks]` never breaks a build's output."""
    named = LEVEL_TASKS.get(level)
    if named is None or root is None or not target or overrides:
        return None
    name, then = named
    try:
        tasks = read_tasks(root)
        task = tasks.get(name)
        if task is None or task.level != level or task.only or task.skip or task.on or task.overrides or \
                task.fail_fast or task.depends or task.export:
            return None
        own = default_target(root, tasks, task)
        if own is None or not _same_target(Path(root), own, target):
            return None
    except Exception:  # builtin-ok: a bad [tasks] or project.toml is aicad run's to report, never a build's text's
        return None
    return f"aicad run {name}{then}"


def _same_file(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return False


def _split_target(target: str) -> tuple[str, str | None]:
    """`"parts/a.py:Cls"` -> `("parts/a.py", "Cls")` (as `aicad.project` splits one)."""
    file, sep, name = target.rpartition(":")
    return (file, name) if sep and name.isidentifier() else (target, None)


def _same_target(root: Path, a: str, b: str) -> bool:
    """Whether targets `a` and `b` (each relative to `root`, or absolute) name the same file and the same class."""
    (file_a, class_a), (file_b, class_b) = _split_target(a), _split_target(b)
    return class_a == class_b and _same_file(root / file_a, root / file_b)


def tasks_text() -> str:
    """`aicad help tasks`."""
    return """build tasks: a project's named builds, in project.toml's [tasks] (aicad run TASK)

A task is a build's flags written once under a name, so the line an agent retypes (aicad build parts/engine.py
--level heavy --only coolant,oil --fail-fast --timeout 1h) is aicad run sealing, and the project says which runs
matter, which target is its own and what done means for it. Step 2 of the build file (1: check levels, aicad help
levels; 3: jobs, aicad help jobs).

  [tasks]
  target = "parts/engine.py"        # the project's main target: every task that names none builds it

  [tasks.sealing]
  description = "the coolant and oil passages, exactly"
  level = "heavy"
  only = ["coolant", "oil"]
  fail_fast = true
  timeout = "60min"

  [tasks.probe-pose]
  description = "the gantry out at the probe pose"
  overrides = { x_pos = "150mm", y_pos = "-150mm", z_pos = "-40mm" }

  [tasks.release]
  depends = ["verify"]
  export = "fab"

  [tasks.build]                     # a built-in task, changed
  skip = ["reach"]

A task's fields, each optional (the flag it stands for):
  description   one line, shown by aicad run
  target        the file, parts/x.py[:Class], relative to the root                       TARGET
  level         edit, fast, medium or heavy (default fast)                                --level
  only, skip    check-name prefixes, lists                                                --only, --skip
  on            part paths: the checks declared on them and below                        --on
  fail_fast     stop at the first failing check                                           --fail-fast
  timeout       "90s", "20min", "2h" or seconds; 0 for no limit (default: the build's)   --timeout
  overrides     params, as -o takes them                                                  -o
  depends       tasks run first, in order; the first that fails stops the run
  export        after the build passes in full, an export format (fab, step, ...); fab runs heavy aicad export --format
[tasks]'s own keys (target, level, timeout, fail_fast, overrides) are defaults under every task's own; a table
[tasks.overrides] is the shared overrides, and target, level, timeout and fail_fast are reserved: no task takes their
name. A name is lower-case letters, digits, _ and -. The project's own kits ([project] kits) load first, so a kit's
export format is one. Refused as bad-profile, naming the key: an unknown key, a wrong type, an unknown level or export
format, a bad timeout, an override -o refuses (an empty key or value, nan or inf), a bad or reserved name, a depends
naming no task, a cycle (release -> verify -> release).

The built-in tasks, there with no [tasks] at all, each changed by a [tasks.<name>] of its name:
  build    level edit: the quick look, what aicad build does
  check    level medium
  verify   level heavy: a pass of the design, the done gate
  fab      depends on verify, then export fab (heavy)

Running
  aicad run                         every task: name, built-in or not, description, and the build line it stands for
  aicad run TASK [TARGET]           its depends first (each once, depth first), then TASK; each step prints a header
                                    (> verify: parts/engine.py at heavy), then what aicad build prints (--brief,
                                    --checks and --no-skills pass through), and an export step what aicad export
                                    prints. The first step that fails stops the run; the rest are listed as not run
  aicad run TASK --dry-run          the build lines it stands for, nothing run
  aicad run TASK --json             {"task", "target", "steps": [{"task", "target", "level", "up_to_date", "build",
                                    "export"?, "error"?}], "not_run", "ok"}
The target: TARGET, else the task's target, else [tasks] target, else the one parts/*.py; else refused (no-target).
Flags on the line win over the task's fields, for every step of the run: --level, --only, --skip, --on, --fail-fast
and --timeout replace them (aicad run sealing --level medium); -o adds to and replaces the task's overrides key by
key. A fab export stays heavy whatever --level says.
up to date: a step that measured nothing (every part from the build cache, and its whole verdicts, or every check it
ran, replayed from the check cache; a check never keyed, check(...) or an analysis kit's, measures every build) says
so under its header, as Gradle's UP-TO-DATE. An export step always writes. An export runs only after a full pass of
its step's build (exit 0): a partial one (exit 3: only, skip, on, fail_fast) leaves it not run ("export": null).
Timeout: each step under its own limit: --timeout, else the task's timeout, else $AICAD_TIMEOUT, else 600s.
Exit codes: as aicad build for the last step run (0 ok, 1 a failure, 3 partial and passed: --only, --skip, --on,
--fail-fast); 2 for bad usage (an unknown task names the near ones; no target). The MCP run tool takes {task?,
target?, root?, level?, only?, skip?, on?, fail_fast?, overrides?} and replies as --json; no task lists them.

A task picks which checks run, when and how, never what passes: tolerances stay in the parts' checks(), and a check
still moves its own level with runs_at=. [tasks] is in no cache key: editing it misses no cache entry.
Working: aicad run build while editing, a task of your own (aicad run sealing) after a change it covers, aicad run
verify before calling the design done, aicad run fab to ship.
Jobs (aicad help jobs): a long run outlasts a tool call, so start it as a job, aicad run verify --async, carry on at
fast, and read it with aicad jobs wait ID; the MCP run tool takes async_=true and the jobs tool reads it."""


def export_formats() -> tuple:
    """The formats `export` takes: the core's (`aicad.process.EXPORT_FORMATS`) and each kit's process's
    (`aicad.process.export_hooks`, read when called: the registry loads the kits, none of which imports the kernel)."""
    return (*EXPORT_FORMATS, *export_hooks())


__all__ = [
    "BUILTIN",
    "LEVEL_TASKS",
    "NoTargetError",
    "Task",
    "Tasks",
    "UnknownTaskError",
    "build_line",
    "default_target",
    "export_formats",
    "header",
    "level_run",
    "listing",
    "listing_lines",
    "plan",
    "read_tasks",
    "step_exit",
    "step_target",
    "tasks_from",
    "tasks_text",
    "up_to_date",
    "with_flags",
]
