"""The settings section of a kit (open core spec §4.4): what a `aicad.kit.Kit` declares of `project.toml`, checked and
merged here, the section's handler (`aicad.kit.SECTIONS`):

- `settings=(CncSettings, ...)`: its `aicad.settings.Settings` classes, a `[section]` each, merged into
  `aicad.settings.SETTINGS` (read through `aicad.settings.sections()`) in the kits' load order (each kit's in its
  declared order): `aicad.profile` reads each, `Profile.settings(section)` gives it, `aicad help project` shows it.

A section has one owner: a section name (or an old name of one) two kits declare is refused naming both
(`aicad.kit.register`, `bad-kit`), and so is one of the core's (`aicad.settings.CORE`: `[project]`, `[fits]`,
`[drawing]`, `[materials]`, ...). A process's `settings` (`aicad.process.Process.settings`) names a section its kit
declares.

Pure Python: never imports OCP or `aicad.kernel`."""
import re
from dataclasses import fields, is_dataclass

from aicad.kit import KitError
from aicad.settings import CORE, SETTINGS, Setting, Settings, _DEFAULTS, defaulted

error = KitError

_NAME = re.compile(r"[a-z][a-z0-9_]*")


def _names(cls) -> tuple:
    return (cls.section, *cls.old_names)


def _hook(hook) -> bool:
    return hook is None or callable(hook) or (isinstance(hook, str) and ":" in hook)


def _class_problem(cls) -> str | None:
    """What is wrong with one settings class, else None."""
    if not isinstance(cls.section, str) or not _NAME.fullmatch(cls.section):
        return f"settings {cls.__name__}: section is a lower-case name like \"cnc\", got {cls.section!r}"
    if not isinstance(cls.old_names, tuple) or not all(isinstance(n, str) and _NAME.fullmatch(n)
                                                       for n in cls.old_names):
        return f"settings {cls.__name__}: old_names is a tuple of lower-case section names"
    if not isinstance(cls.help, str):
        return f"settings {cls.__name__}: help is a string"
    if not defaulted(cls):
        return f"settings {cls.__name__}: every field has a default (a project may leave the section out)"
    for f in fields(cls):
        spec = f.metadata.get("setting")
        if not isinstance(spec, Setting):
            return f"settings {cls.__name__}: its field {f.name!r} is declared with aicad.settings.setting(...)"
        if not (_hook(spec.check) and _hook(spec.read)):
            return f"settings {cls.__name__}: {f.name}'s check and read are callables or 'module:function' names"
        if spec.unit is not None and not isinstance(spec.unit, str):
            return f"settings {cls.__name__}: {f.name}'s unit is a dimension's name like \"length\""
    return None


def invalid(kit) -> str | None:
    """What is wrong with `kit`'s settings section on its own, else None: each class (a frozen `Settings` dataclass
    of a lower-case section, every field a `setting()` with a default), a section named twice, a process naming a
    section the kit does not declare."""
    if not isinstance(kit.settings, tuple) or not all(
            isinstance(c, type) and issubclass(c, Settings) and c is not Settings and is_dataclass(c)
            and c.__dataclass_params__.frozen for c in kit.settings):
        return "settings is a tuple of aicad.settings.Settings classes (frozen dataclasses)"
    for cls in kit.settings:
        problem = _class_problem(cls)
        if problem is not None:
            return problem
    names = [n for c in kit.settings for n in _names(c)]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        return f"its settings section {twice[0]!r} is declared twice"
    own = {c.section for c in kit.settings}
    for p in kit.processes:
        if p.settings is not None and p.settings not in own:
            return (f"its process {p.kind!r} names the settings section {p.settings!r}, which the kit does not "
                    f"declare (settings=)")
    return None


def owned(kit) -> dict:
    """What `kit` takes a name of: its settings sections and their old names."""
    return {"settings section": {n for c in kit.settings for n in _names(c)}}


def core_clash(kit) -> str | None:
    """Why `kit` takes a section the core has, else None."""
    taken = sorted({n for c in kit.settings for n in _names(c)} & set(CORE))
    return f"its settings section {taken[0]!r} is the core's ([{taken[0]}] in project.toml)" if taken else None


def refs(kit, every: dict) -> str | None:
    return None


def added(kit) -> None:
    """`kit`'s settings classes into the registry (put in order by `ordered`)."""
    for cls in kit.settings:
        SETTINGS[cls.section] = cls


def dropped(kit) -> None:
    """`kit`'s settings classes out of the registry again."""
    for cls in kit.settings:
        if SETTINGS.get(cls.section) is cls:
            del SETTINGS[cls.section]
        _DEFAULTS.pop(cls, None)


def ordered(every) -> None:
    """Keep the registry in the kits' order (`every`), each kit's classes as it declares them."""
    kept = {c.section: c for k in every for c in k.settings if SETTINGS.get(c.section) is c}
    SETTINGS.clear()
    SETTINGS.update(kept)


def changed() -> None:
    return None


def loaded() -> None:
    return None
