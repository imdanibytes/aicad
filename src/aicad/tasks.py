"""Build tasks (spec `2026-11-28-aicad-build-tasks-design.md` §2, §5): a project's named builds, each a build's flags
written once in `project.toml`'s `[tasks]` and run by name (`aicad run`).

- `Task`: one task's fields (`name`, `description`, `target`, `level`, `only`, `skip`, `on`, `fail_fast`, `timeout`,
  `overrides`, `depends`, `export`) and `builtin`, whether it is one of `BUILTIN`'s (changed or not).
- `BUILTIN`: `build` (fast), `check` (medium), `verify` (heavy) and `fab` (`depends = ["verify"]`, `export = "fab"`),
  there with no `[tasks]` at all.
- `read_tasks(root)`: `<root>/project.toml`'s `[tasks]` as a `Tasks` (name -> `Task`, the built-ins first, then the
  project's in the file's order). Each field is the task's own, else the built-in's of that name, else `[tasks]`'s own
  key (`target`, `level`, `timeout`, `fail_fast`, `overrides`: a task's own params laid over these), else the field's
  default; an `export = "fab"` task runs heavy whatever it sets. Refused as `bad-profile` (`aicad.settings.refused`, the key `tasks.<name>.<key>`): an
  unknown key, a wrong type, an unknown level or export format, a bad timeout, a name not `[a-z0-9_-]+`, a `depends`
  naming no task, a cycle of `depends` (named: `release -> verify -> release`). `tasks_from(table, filename)` reads a
  table already parsed (`aicad.profile.load_profile` checks the section with it, and keeps none of it).
- `plan(tasks, name)`: the tasks a run of `name` runs, in order: its `depends` depth first, each task once, `name`
  last. An unknown name is `UnknownTaskError` (`unknown-task`) naming near matches.
- `default_target(root, tasks, task=None)`: what a task builds when the run names no target.
- `build_line(task, target=None)`: the `aicad build ...` (or `aicad export ... --format X`) command it stands for.

`[tasks]` decides what runs, never a result: it is in no `Profile` field and no cache key.

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib
import re
import shlex
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, fields
from pathlib import Path

from aicad.errors import AicadError
from aicad.levels import NAMES as LEVELS
from aicad.process import EXPORT_FORMATS, export_hooks
from aicad.settings import PROJECT_FILE, read_toml, refused
from aicad.supervise import TimeoutSettingError, parse_timeout

SECTION = "tasks"
NAME = re.compile(r"[a-z0-9_-]+")
DEFAULT_KEYS = ("target", "level", "timeout", "fail_fast", "overrides")  # `[tasks]`'s own keys
FAB = "fab"


class UnknownTaskError(AicadError):
    """`aicad run` named a task the project has not (nor a built-in): its message names the near matches."""

    code = "unknown-task"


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
    "build": Task("build", "the quick look: what aicad build does", level="fast", builtin=True),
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
    table = data.get(SECTION, {})
    if not isinstance(table, dict):
        raise refused(PROJECT_FILE, SECTION, f"expected a table like [{SECTION}], got {table!r}")
    return tasks_from(table, PROJECT_FILE)


def tasks_from(table: dict, filename: str) -> Tasks:
    """A parsed `[tasks]` table (`{}` for none) as a `Tasks`, refused as `bad-profile` against `filename`."""
    defaults, own = {}, {}
    for key, raw in table.items():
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
    common = [*(["--level", task.level] if task.level != "fast" else []),
              *(word for key, value in task.overrides.items() for word in ("-o", shlex.quote(f"{key}={value}"))),
              *(["--timeout", f"{task.timeout:g}"] if task.timeout is not None else [])]
    filters = [*(["--only", shlex.quote(",".join(task.only))] if task.only else []),
               *(["--skip", shlex.quote(",".join(task.skip))] if task.skip else []),
               *(["--on", shlex.quote(",".join(task.on))] if task.on else []),
               *(["--fail-fast"] if task.fail_fast else [])]
    build = " ".join(["aicad", "build", target, *common, *filters])
    if task.export is None:
        return build
    export = " ".join(["aicad", "export", target, "--format", shlex.quote(task.export), *common])
    return f"{build} && {export}" if filters else export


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
        return {str(k): str(v) for k, v in raw.items()}
    raise AssertionError(key)  # KEYS and DEFAULT_KEYS are the keys above


def export_formats() -> tuple:
    """The formats `export` takes: the core's (`aicad.process.EXPORT_FORMATS`) and each kit's process's
    (`aicad.process.export_hooks`, read when called: the registry loads the kits, none of which imports the kernel)."""
    return (*EXPORT_FORMATS, *export_hooks())


__all__ = [
    "BUILTIN",
    "Task",
    "Tasks",
    "UnknownTaskError",
    "build_line",
    "default_target",
    "export_formats",
    "plan",
    "read_tasks",
    "tasks_from",
]
