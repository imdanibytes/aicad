"""The skills (spec §6, M2d): aicad's design knowledge in the Agent Skills
format, served by `aicad skill`, the MCP resources `aicad://skills*` and the
Claude Code plugin, and pushed into every build reply as Check items.

A skill is a folder `<name>/` in one of `skill_dirs()`:

    designing-an-object/
      SKILL.md        front matter, then the body
      aicad.toml      what the skill matches
      resources/      decision tables, numbers with sources, "sounds like"
      example/        an aicad project (project.toml, parts/*.py) CI builds

`SKILL.md` starts with front matter between two `---` lines: `name: <the
folder's name>` (`[a-z0-9]+(-[a-z0-9]+)*`, at most 64 characters) and
`description: Use when ...` (one line of at most 1024 characters; a value
may be in double quotes). Other keys are ignored by the readers and refused
by the strict check, except `license`. The body holds one `## Check`
section: 1 to 12 lines `- [ ] <id>: <text>`, each `id` kebab-case and
unique in the skill (blank lines between them are fine, nothing else). A
Check item's full id is `<skill>/<id>`.

`aicad.toml` holds one `[match]` table with exactly the keys of `Match`,
each optional (false or empty by default): `always`, `processes`,
`materials`, `kits`, `hardware`, `tools`, `loads`, `lints`, and the
narrower and later keys below. Unknown
`[match]` keys and other tables are ignored by the readers (a newer add-on's
new key must not hide its skill from an older core) and kept in
`Skill.extra`; the strict check refuses them, and a `lints` value that is
no registered lint or a `hardware` value that is neither a catalog kind
nor a catalog item's name (a typo never matches).

**Review forms** (1e Task 8, Decision 25): `aicad.toml` may also hold one
`[review.<Check item id>]` table per item, its machine form for `aicad
review` (`aicad.review`), with the keys of `ReviewForm`, each optional:
`absent` (diagnostic codes whose absence is evidence), `checks` (check-name
prefixes: a matching check must exist and pass), `clean` (the build is ok,
every check passes, no warning is unallowed), `measure` (an expression in
which `{root}` stands for the root part's path) with `at_least` and/or
`at_most` (`2mm`, `45deg`, `120g`), `webs` (a bound on the thinnest
material between two faces of a part, Decision 35), `unloaded` (every
placed part states a load), `decides` (all conditions hold: the item
holds) and `look` (what to look at when it needs judgement). A value of
the wrong type is a fault, as in `[match]`. The readers ignore an unknown
key and a table for an id the skill does not have, keeping them in
`Skill.extra` (`colour in [review.reach]`, `[review.nope]: not a Check
item`); the strict check refuses them, a code `aicad.diagnostics` does not
know, a malformed bound, a bound without `measure`, a placeholder other
than `{root}`, and a table with no condition that decides.

**Where skills come from** (`skill_dirs()`), in this order; on a duplicate
name the first directory wins: `SKILL_DIRS` (the package's own directory;
tests replace it), the `aicad.skills` entry points of the installed
distributions (each naming a package whose directory holds skill folders,
found without importing it), `register_dir(path)` (this process only), and
each directory in `AICAD_SKILL_DIRS` (`os.pathsep`-separated; with
`AICAD_SKILL_DIRS_ONLY=1` the only ones). The directory code is
`aicad._dirs`, shared with the M2c guides. In a directory, every folder
whose name does not start with `_` or `.` is a skill (a folder without a
`SKILL.md` is a fault); files are ignored.

**Tolerant readers, one strict check** (as `aicad.guides`): every skill a
build points to is served by `skill(name)`. The readers
(`load_skills()`, `skill`, `index_text`, `skill_text`, `resource_text`,
`example_text`, `matching`, `pointers`) skip a skill that does not load and
report it (a build's `bad-skill` warning; the index's `skipped:` line); on a
duplicate name the first directory's skill wins. `load_skills(strict=True)`
(`check_skills()`) refuses any fault, an unknown front-matter key, an
unknown `aicad.toml` entry and a duplicate included. Parsed skills are cached on the directories and each
folder's `SKILL.md` and `aicad.toml` (path, mtime, ctime, size); a set with
a fault is not cached.

**Matching** (`matching(tree, codes)`, pure, on a `part_tree` and the
build's diagnostic codes): a skill matches when `always`; or a node of kind
`"part"` has an effective process in `processes` (when not empty) and an
effective material in `materials` (when not empty), at least one of the
two given (an assembly's own never matches); or an assembly's `kit_calls`
names a kit in `kits` (`wood` of `wood.finger_joint`); or a port's
hardware, by its kind (the tree's `hardware_kind`, so a custom `Bolt(...)`
is a `bolt`; else the catalog's, `connector` for `USB_C`) or its name, is in
`hardware`; or `tools` and the tree has a tool; or `loads` and a port has a
load; or a code is in `lints`. Each match says why. M2d Task 8 adds
narrower keys: `approach_tools` (a tool with an `approach`: a plug, not a
mortise cutter), `wall_loads` (a loaded face port whose load runs across
its face, the tree's `load_across`: a part hung on a wall, not a box on
the floor; or a hardware hole-pattern port of a loaded part whose load
runs across its holes, its own `load_across`: a bracket hung from its
screws that states only its arm's load; a tree without `load_across`,
recorded only, counts every load and every loaded part's fixings)
and `min_parts` (the processes/materials rule needs that many matching
part nodes, or every part node when the tree has fewer: 2 for something
to join, so one bought-in pine board on metal brackets lists nothing,
while a bookshelf modelled as one pine Part still does). 1e Task 10
(Decision 28) adds `assemblies` (a node of kind `"assembly"`: `assembly
<path>`, the first in tree order) and `checked` (the build declared a
check, a check result of any status, the failure of a raising `checks()`
included: `checks() in <path>`, the first in tree order), from the paths
`matching(tree, codes, checked)` is given; a recorded-only tree (a failed
build) has no check results, so only `assemblies` can match there.

Pure Python: never imports OCP or `aicad.kernel` (the meta-test checks)."""
import os
import re
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path

from aicad import _dirs
from aicad.errors import AicadError

PACKAGE_DIR = Path(__file__).resolve().parent

# The core's own skills: the package directory (a test replaces it with its fixtures).
SKILL_DIRS: list[Path] = [PACKAGE_DIR]
# The directories `register_dir` added, in order (this process only).
REGISTERED: list[Path] = []

GROUP = "aicad.skills"  # the entry-point group a process add-on's skills are found by
ENV = "AICAD_SKILL_DIRS"
ENV_ONLY = "AICAD_SKILL_DIRS_ONLY"  # "1": the directories in ENV are the only ones (for tests)
URI = "aicad://skills"
SKILL_FILE = "SKILL.md"
MATCH_FILE = "aicad.toml"
RESOURCES = "resources"
EXAMPLE = "example"
FENCE = "---"
CHECK_HEADING = "## Check"
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
NAME_MAX = 64
DESCRIPTION_MAX = 1024
DESCRIPTION_START = "Use when"
CHECKS_MAX = 12
KEYS = ("name", "description")
ALLOWED_KEYS = ("license",)  # front-matter keys the strict check allows beyond KEYS
_ITEM = re.compile(r"- \[ \] ([a-z0-9]+(?:-[a-z0-9]+)*): (\S.*)")
_KEY = re.compile(r"([A-Za-z_][\w-]*):(?:\s+(.*))?")
# What an example's text leaves out: caches, build output, hidden files.
_EXAMPLE_SKIP = ("__pycache__", ".aicad", "out")


class SkillError(AicadError):
    """A skill folder that does not read or parse, two skills of one name,
    an add-on's skill directory that cannot be found, or a skill, resource
    or example asked for that does not exist (`UnknownSkillError`)."""

    code = "bad-request"


class UnknownSkillError(SkillError):
    """A skill, resource or example that does not exist (`aicad skill` exits
    2: bad usage; the MCP resource is not found)."""


@dataclass(frozen=True)
class CheckItem:
    """One `- [ ] <id>: <text>` line of a skill's `## Check` section;
    `skill` is the skill's name."""

    id: str
    text: str
    skill: str = ""

    @property
    def full_id(self) -> str:
        return f"{self.skill}/{self.id}"


@dataclass(frozen=True)
class Match:
    """A skill's `aicad.toml` `[match]` table."""

    always: bool = False
    processes: tuple[str, ...] = ()
    materials: tuple[str, ...] = ()
    kits: tuple[str, ...] = ()
    hardware: tuple[str, ...] = ()
    tools: bool = False
    loads: bool = False
    lints: tuple[str, ...] = ()
    # M2d Task 8 (friction 56, 77, 86, 100): narrower forms of the rules above
    approach_tools: bool = False  # a tool with an approach (a plug that leaves its seat), not any tool
    wall_loads: bool = False  # a load across its face or its part's fixings (a part hung on a wall), not any load
    min_parts: int = 1  # the processes/materials rule needs this many matching parts (or all, when fewer)
    # 1e Task 10 (Decision 28): the reviewing skill's rules
    assemblies: bool = False  # the tree has an assembly
    checked: bool = False  # the build declared a check (a check result of any status)


MATCH_KEYS = tuple(f.name for f in fields(Match))
_BOOLS = ("always", "tools", "loads", "approach_tools", "wall_loads", "assemblies", "checked")
_INTS = ("min_parts",)


@dataclass(frozen=True)
class ReviewForm:
    """A Check item's machine form, its `aicad.toml` `[review.<item>]` table
    (1e Task 8): what `aicad review` judges the item by."""

    item: str
    absent: tuple[str, ...] = ()
    checks: tuple[str, ...] = ()
    clean: bool = False
    measure: str | None = None
    at_least: str | None = None
    at_most: str | None = None
    decides: bool = False
    look: str | None = None
    # 1e Decision 35: the thinnest web between faces, and the placed parts with no loaded port
    webs: str | None = None
    unloaded: bool = False

    @property
    def conditions(self) -> bool:
        """Whether the form checks anything (a `look` alone does not)."""
        return bool(self.absent or self.checks or self.clean or self.measure is not None or self.webs is not None
                    or self.unloaded)


REVIEW_KEYS = tuple(f.name for f in fields(ReviewForm) if f.name != "item")
_REVIEW_LISTS = ("absent", "checks")
_REVIEW_BOOLS = ("clean", "decides", "unloaded")
_BOUND = re.compile(r"(\d+(?:\.\d+)?)(mm|deg|g)")
_PLACEHOLDER = re.compile(r"\{[^{}]*\}")
ROOT_PLACEHOLDER = "{root}"


def parse_bound(text: str) -> tuple[float, str] | None:
    """A form's bound (`at_least`, `at_most`, `webs`) as its number and
    unit, `"2mm"` -> `(2.0, "mm")`; None when it is not a number and one of
    `mm`, `deg`, `g` (`"2"`, `"2 mm"`), which the strict check refuses and
    `aicad review` leaves to judgement."""
    found = _BOUND.fullmatch(text) if isinstance(text, str) else None
    return (float(found[1]), found[2]) if found else None


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    body: str
    checks: tuple[CheckItem, ...]
    match: Match
    path: Path  # the folder
    extra: tuple[str, ...] = ()  # unknown `aicad.toml` entries: readers ignore them, the strict check refuses
    review: tuple[ReviewForm, ...] = ()  # the `[review.<id>]` forms, in Check-item order (1e Task 8)

    @property
    def uri(self) -> str:
        return f"{URI}/{self.name}"

    @property
    def resources(self) -> tuple[str, ...]:
        """The files directly in `resources/`, sorted (hidden files left out)."""
        try:
            return tuple(sorted(p.name for p in (self.path / RESOURCES).iterdir()
                                if p.is_file() and not p.name.startswith(".")))
        except OSError:
            return ()


@dataclass(frozen=True)
class SkillMatch:
    """A skill a build points to, and why (`process fdm`, `every build`)."""

    skill: Skill
    why: tuple[str, ...] = field(default=())

    def to_dict(self) -> dict:
        """`{"name", "uri", "why", "checks": [{"id", "text"}]}` (the build
        reply's `"skills"` entry)."""
        return {"name": self.skill.name, "uri": self.skill.uri, "why": list(self.why),
                "checks": [{"id": c.id, "text": c.text} for c in self.skill.checks]}


# --- directories ------------------------------------------------------------------------------------


def register_dir(path: str | os.PathLike) -> None:
    """Add a directory of skill folders for this process, after the
    package's and the entry points' (once). It must exist. A build runs in
    the worker, so an add-on whose skills builds must point to is found by
    its `aicad.skills` entry point instead."""
    _dirs.register(path, SKILL_DIRS, REGISTERED, SkillError, "skills")


def env_notes() -> list[str]:
    """A note for each `AICAD_SKILL_DIRS` entry that is not a directory (it
    is skipped): `aicad skill` prints them to stderr."""
    return _dirs.env_notes(ENV)


def skill_dirs(problems: list | None = None) -> list[Path]:
    """The directories skills are read from, in order (the module
    docstring). With `problems`, an entry point that cannot be resolved and
    an `AICAD_SKILL_DIRS` entry that is not a directory are appended to it;
    without, the entry point raises."""
    return _dirs.dirs(SKILL_DIRS, GROUP, REGISTERED, ENV, ENV_ONLY, problems, SkillError)


# --- parsing ----------------------------------------------------------------------------------------


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as err:
        raise SkillError(f"is not UTF-8 text ({err.reason} at byte {err.start})", path=str(path)) from None
    except OSError as err:
        raise SkillError(f"cannot be read: {err.strerror or err}", path=str(path)) from None


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return value


def _front_matter(lines: list[str], fault) -> tuple[dict[str, str | None], int]:
    """`{key: value}` of the front matter (None for a key whose value runs
    over more lines) and the index of its closing line."""
    if not lines or lines[0].rstrip() != FENCE:
        raise fault(f"a {SKILL_FILE} starts with front matter: a first line {FENCE}, 'key: value' lines, "
                    f"then a line {FENCE}")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].rstrip() == FENCE)
    except StopIteration:
        raise fault(f"the front matter is not closed: no second line {FENCE}") from None
    meta: dict[str, str | None] = {}
    key = None
    for number, line in enumerate(lines[1:end], start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0] in " \t-":  # a value over several lines (YAML): only an unknown key may have one
            if key is None:
                raise fault(f"front matter line {number} is not 'key: value': {line.strip()!r}")
            meta[key] = None
            continue
        found = _KEY.fullmatch(line.rstrip())
        if found is None:
            raise fault(f"front matter line {number} is not 'key: value': {line.strip()!r}")
        key = found.group(1)
        meta[key] = _unquote(found.group(2) or "")
    return meta, end


def _checks(body: str, name: str, fault) -> tuple[CheckItem, ...]:
    lines = body.split("\n")
    heads = [i for i, line in enumerate(lines) if line.rstrip() == CHECK_HEADING]
    if not heads:
        raise fault(f"has no '{CHECK_HEADING}' section")
    if len(heads) > 1:
        raise fault(f"has two '{CHECK_HEADING}' sections")
    items: list[CheckItem] = []
    for line in lines[heads[0] + 1:]:
        if line.startswith("#"):
            break
        if not line.strip():
            continue
        found = _ITEM.fullmatch(line.rstrip())
        if found is None:
            raise fault(f"{line.rstrip()!r} is not a Check item (each line of '{CHECK_HEADING}' is "
                        "'- [ ] <id>: <text>', with a kebab-case id)")
        if any(item.id == found.group(1) for item in items):
            raise fault(f"has two Check items {found.group(1)!r}")
        items.append(CheckItem(found.group(1), found.group(2).strip(), name))
    if not 1 <= len(items) <= CHECKS_MAX:
        raise fault(f"'{CHECK_HEADING}' has {len(items)} items (1 to {CHECKS_MAX})")
    return tuple(items)


def _toml(folder: Path, fault) -> dict:
    """`aicad.toml`, read and parsed."""
    path = folder / MATCH_FILE
    if path.is_dir():
        raise fault(f"{MATCH_FILE} is not a file")
    if not path.is_file():
        raise fault(f"has no {MATCH_FILE}")
    try:
        return tomllib.loads(_text(path))
    except tomllib.TOMLDecodeError as err:
        raise fault(f"{MATCH_FILE} is not valid TOML: {err}") from None


def _match(data: dict, fault) -> tuple[Match, tuple[str, ...]]:
    """The `Match` of `aicad.toml`'s `data` and its unknown entries
    (`colours in [match]`, or another table or key by name), which the
    `Match` drops. A `review` table is not one (`_review_forms`)."""
    if not isinstance(data.get("match"), dict):
        raise fault(f"{MATCH_FILE} must hold a [match] table")
    table = data["match"]
    extra = tuple([f"{k} in [match]" for k in table if k not in MATCH_KEYS] +
                  [k for k in data if k not in ("match", "review")])
    values = {}
    for key, value in table.items():
        if key not in MATCH_KEYS:
            continue
        if key in _BOOLS:
            if not isinstance(value, bool):
                raise fault(f"{MATCH_FILE}: {key} must be true or false, got {value!r}")
            values[key] = value
        elif key in _INTS:
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise fault(f"{MATCH_FILE}: {key} must be a whole number from 1, got {value!r}")
            values[key] = value
        else:
            if not (isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)):
                raise fault(f"{MATCH_FILE}: {key} must be a list of non-empty strings, got {value!r}")
            values[key] = tuple(value)
    return Match(**values), extra


def _review_forms(data: dict, checks: tuple[CheckItem, ...], fault) -> tuple[tuple[ReviewForm, ...], tuple[str, ...]]:
    """The `[review.<id>]` forms of `aicad.toml`'s `data`, in the order of
    the Check items `checks`, and their unknown entries (`colour in
    [review.reach]`, `[review.nope]: not a Check item`), which the forms
    drop. A value of the wrong type is a fault."""
    tables = data.get("review", {})
    if not isinstance(tables, dict):
        raise fault(f"{MATCH_FILE}: review must be [review.<Check item id>] tables, got {tables!r}")
    ids = [c.id for c in checks]
    extra = [f"[review.{k}]: not a Check item" for k in tables if k not in ids]
    forms = []
    for item in ids:
        if item not in tables:
            continue
        table = tables[item]
        where = f"[review.{item}]"
        if not isinstance(table, dict):
            raise fault(f"{MATCH_FILE}: {where} must be a table, got {table!r}")
        extra += [f"{k} in {where}" for k in table if k not in REVIEW_KEYS]
        values = {}
        for key, value in table.items():
            if key not in REVIEW_KEYS:
                continue
            if key in _REVIEW_LISTS:
                if not (isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)):
                    raise fault(f"{MATCH_FILE}: {key} in {where} must be a list of non-empty strings, got {value!r}")
                values[key] = tuple(value)
            elif key in _REVIEW_BOOLS:
                if not isinstance(value, bool):
                    raise fault(f"{MATCH_FILE}: {key} in {where} must be true or false, got {value!r}")
                values[key] = value
            else:
                if not (isinstance(value, str) and value.strip()):
                    raise fault(f"{MATCH_FILE}: {key} in {where} must be a non-empty string, got {value!r}")
                values[key] = value
        forms.append(ReviewForm(item, **values))
    return tuple(forms), tuple(extra)


def _parse(folder: Path, text: str) -> tuple[Skill, list[str]]:
    """The skill in `folder` whose `SKILL.md` reads `text`, and the
    front-matter keys the strict check refuses."""

    def fault(message: str) -> SkillError:
        return SkillError(message, path=str(folder))

    meta, end = _front_matter(text.split("\n"), fault)
    missing = [k for k in KEYS if k not in meta]
    if missing:
        raise fault(f"the front matter is missing {', '.join(missing)} (keys: {', '.join(KEYS)})")
    name, description = meta["name"], meta["description"]
    if name is None or description is None:
        raise fault(f"{'name' if name is None else 'description'} must be one line")
    if len(name) > NAME_MAX or not NAME.fullmatch(name):
        raise fault(f"name {name!r} must be lowercase letters and digits in words joined by '-', at most "
                    f"{NAME_MAX} characters")
    if name != folder.name:
        raise fault(f"name {name!r} is not the folder's name {folder.name!r}")
    if not description.startswith(DESCRIPTION_START):
        raise fault(f"description must start {DESCRIPTION_START!r}, got {description[:40]!r}")
    if len(description) > DESCRIPTION_MAX:
        raise fault(f"description is {len(description)} characters (at most {DESCRIPTION_MAX})")
    body = "\n".join(text.split("\n")[end + 1:])
    checks = _checks(body, name, fault)
    data = _toml(folder, fault)
    match, match_extra = _match(data, fault)
    forms, review_extra = _review_forms(data, checks, fault)
    extra = [k for k in meta if k not in KEYS and k not in ALLOWED_KEYS]
    return Skill(name, description, body, checks, match, folder, match_extra + review_extra, forms), extra


def _read(folder: Path) -> tuple[Skill, list[str]]:
    path = folder / SKILL_FILE
    if path.is_dir():
        raise SkillError(f"{SKILL_FILE} is not a file", path=str(folder))
    if not path.is_file():
        raise SkillError(f"has no {SKILL_FILE}", path=str(folder))
    return _parse(folder, _text(path))


def _unknown_keys(folder: Path, extra) -> SkillError:
    return SkillError(f"the front matter has unknown key {', '.join(extra)} (keys: {', '.join(KEYS)}; "
                      f"also allowed: {', '.join(ALLOWED_KEYS)})", path=str(folder))


def _unknown_match(folder: Path, extra) -> SkillError:
    return SkillError(f"{MATCH_FILE} has unknown {', '.join(extra)} (keys of [match]: {', '.join(MATCH_KEYS)}; "
                      f"of [review.<Check item id>]: {', '.join(REVIEW_KEYS)}; no other table)", path=str(folder))


def read_skill(folder: str | os.PathLike) -> Skill:
    """The skill in `folder`, checked strictly: any fault, an unknown
    front-matter key included, is a `SkillError` naming it."""
    folder = Path(folder)
    found, extra = _read(folder)
    if extra:
        raise _unknown_keys(folder, extra)
    if found.extra:
        raise _unknown_match(folder, found.extra)
    _check_match_values(folder, found.match)
    _check_review_values(folder, found.review)
    return found


def _check_match_values(folder: Path, match: Match) -> None:
    """The strict check of `[match]`'s values (final review C8): a typo
    never matches, so each `lints` value must be a registered lint
    (`aicad.lints.LINTS`) and each `hardware` value a hardware kind or item
    name of the catalog (`bolt`, `M3`)."""
    from aicad.catalog import Bearing, Bolt, Connector, Insert  # pure, as this module
    from aicad.catalog.data import ITEMS
    from aicad.lints import LINTS

    unknown = [code for code in match.lints if code not in LINTS]
    if unknown:
        raise SkillError(f"{MATCH_FILE} [match] lints names {', '.join(unknown)}, not a lint (lints: "
                         f"{', '.join(LINTS)})", path=str(folder))
    kinds = list(dict.fromkeys([cls.kind for cls in (Bolt, Insert, Bearing, Connector)] + [i.kind for i in ITEMS]))
    names = [item.name for item in ITEMS]
    unknown = [h for h in match.hardware if h not in kinds and h not in names]
    if unknown:
        raise SkillError(f"{MATCH_FILE} [match] hardware names {', '.join(unknown)}, neither a hardware kind "
                         f"({', '.join(kinds)}) nor a catalog item ({', '.join(names)})", path=str(folder))


def _check_review_values(folder: Path, forms: tuple[ReviewForm, ...]) -> None:
    """The strict check of the `[review.<id>]` forms' values (1e Task 8):
    each `absent` code one `aicad.diagnostics` knows; each bound (`at_least`,
    `at_most`, `webs`) a number and a unit (`2mm`, `45deg`, `120g`), and
    `at_least` or `at_most` only with a `measure`; `{root}` the measure's
    only placeholder; and a form that decides checks something."""
    from aicad.diagnostics import ADVISORY, ALLOWABLE, STOPPING  # pure, as this module

    def refuse(form: ReviewForm, message: str) -> SkillError:
        return SkillError(f"{MATCH_FILE} [review.{form.item}]: {message}", path=str(folder))

    known = set(ALLOWABLE) | STOPPING | ADVISORY
    for form in forms:
        unknown = [code for code in form.absent if code not in known]
        if unknown:
            raise refuse(form, f"absent names {', '.join(unknown)}, not a diagnostic code")
        for key in ("at_least", "at_most", "webs"):
            value = getattr(form, key)
            if value is not None and parse_bound(value) is None:
                raise refuse(form, f"{key} = {value!r} is not a number and a unit (2mm, 45deg, 120g)")
        if form.measure is None and (form.at_least is not None or form.at_most is not None):
            raise refuse(form, "at_least or at_most without a measure")
        others = [p for p in _PLACEHOLDER.findall(form.measure or "") if p != ROOT_PLACEHOLDER]
        if others:
            raise refuse(form, f"measure has {', '.join(others)}: {ROOT_PLACEHOLDER} is the only placeholder")
        if form.decides and not form.conditions:
            raise refuse(form, "decides = true with no condition (absent, checks, clean, measure, webs or "
                         "unloaded): a look alone cannot hold")


# --- loading ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Entry:
    """One skill folder: its skill and unknown keys, or the fault reading it."""

    path: Path
    skill: Skill | None
    extra: tuple[str, ...]
    fault: SkillError | None


_CACHE: dict[tuple, tuple[_Entry, ...]] = {}
_CACHE_SIZE = 8


def _folders(directory: Path) -> list[Path]:
    try:
        return sorted(p for p in directory.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))
    except OSError:
        return []


def _stamp(path: Path) -> tuple:
    try:
        st = path.stat()
        return str(path), st.st_mtime_ns, st.st_ctime_ns, st.st_size
    except OSError:
        return str(path), None, None, None


def _entries(dirs: list[Path]) -> tuple[_Entry, ...]:
    """Every skill folder of `dirs`, in order (each directory's sorted by
    name), parsed; cached while no `SKILL.md` or `aicad.toml` changes."""
    folders = [folder for directory in dirs for folder in _folders(directory)]
    key = (tuple(dirs), tuple((_stamp(f / SKILL_FILE), _stamp(f / MATCH_FILE)) for f in folders))
    cached = _CACHE.get(key)
    if cached is not None:
        return cached
    entries = []
    for folder in folders:
        try:
            found, extra = _read(folder)
            entries.append(_Entry(folder, found, tuple(extra), None))
        except SkillError as err:
            entries.append(_Entry(folder, None, (), err))
    out = tuple(entries)
    if all(entry.fault is None for entry in out):  # a faulty folder is read again, so a fix is seen
        if len(_CACHE) >= _CACHE_SIZE:
            _CACHE.clear()
        _CACHE[key] = out
    return out


def _duplicate(name: str, first: Path, later: Path) -> SkillError:
    return SkillError(f"two skills named {name!r}: {first} and {later}", path=str(later))


def _fresh(err: SkillError) -> SkillError:
    """A new error like `err` (a cached one would grow its traceback on each raise)."""
    return type(err)(err.message, path=err.path)


def _lenient() -> tuple[dict[str, Skill], list[SkillError]]:
    """The load every reader shares: never raises. Each fault is skipped and
    returned as a problem; on a duplicate name the first directory's skill
    wins; unknown front-matter keys are ignored."""
    problems: list[SkillError] = []
    found: dict[str, Skill] = {}
    for entry in _entries(skill_dirs(problems)):
        if entry.fault is not None:
            problems.append(_fresh(entry.fault))
        elif entry.skill.name in found:
            problems.append(_duplicate(entry.skill.name, found[entry.skill.name].path, entry.path))
        else:
            found[entry.skill.name] = entry.skill
    return dict(sorted(found.items())), problems


def load_skills(*, strict: bool = False) -> dict[str, Skill]:
    """Every skill folder in `skill_dirs()`, by name, sorted by name.
    Tolerant by default (`_lenient`); with `strict=True` any fault is a
    `SkillError`, two skills of one name naming both folders."""
    if not strict:
        return _lenient()[0]
    found: dict[str, Skill] = {}
    for entry in _entries(skill_dirs()):
        if entry.fault is not None:
            raise _fresh(entry.fault)
        if entry.extra:
            raise _unknown_keys(entry.path, entry.extra)
        if entry.skill.extra:
            raise _unknown_match(entry.path, entry.skill.extra)
        _check_match_values(entry.path, entry.skill.match)
        _check_review_values(entry.path, entry.skill.review)
        if entry.skill.name in found:
            raise _duplicate(entry.skill.name, found[entry.skill.name].path, entry.path)
        found[entry.skill.name] = entry.skill
    return dict(sorted(found.items()))


def check_skills() -> dict[str, Skill]:
    """`load_skills(strict=True)`: the skills, or the first fault as a `SkillError`."""
    return load_skills(strict=True)


def skill(name: str) -> Skill:
    """The skill `name`, loaded as matching loads it, so it serves every
    skill a build points to. A name that did not load raises: its folder's
    own fault (`SkillError`), or, if no folder has it, an
    `UnknownSkillError` listing the skills."""
    loaded, _ = _lenient()
    if name in loaded:
        return loaded[name]
    for entry in _entries(skill_dirs([])):
        if entry.path.name == name and entry.fault is not None:
            raise _fresh(entry.fault)
    raise UnknownSkillError(f"no skill named {name!r} (skills: {', '.join(loaded) or 'none'})")


# --- text -------------------------------------------------------------------------------------------


def _list(values) -> str:
    return ", ".join(values)


def matches_text(match: Match) -> str:
    """What a skill matches, in words (the index's second line)."""
    parts = []
    if match.always:
        parts.append("every build")
    several = f" ({match.min_parts} or more such parts, or every part)" if match.min_parts > 1 else ""
    if match.processes and match.materials:
        parts.append(f"process {_list(match.processes)} with material {_list(match.materials)}{several}")
    elif match.processes:
        parts.append(f"process {_list(match.processes)}{several}")
    elif match.materials:
        parts.append(f"material {_list(match.materials)}{several}")
    if match.kits:
        parts.append(f"kit {_list(match.kits)}")
    if match.hardware:
        parts.append(f"hardware {_list(match.hardware)}")
    if match.tools:
        parts.append("a tool")
    if match.approach_tools:
        parts.append("a tool with an approach")
    if match.loads:
        parts.append("a port with a load")
    if match.wall_loads:
        parts.append("a load across its face (hung on a wall)")
    if match.lints:
        parts.append(f"lint {_list(match.lints)}")
    if match.assemblies:
        parts.append("an assembly")
    if match.checked:
        parts.append("a part with checks()")
    return "; ".join(parts) or "nothing: read it by name"


def _one_line(problem: SkillError) -> str:
    return " ".join(str(problem).split())


def index_text() -> str:
    """The index (`aicad skill`, `aicad://skills`): a three-line entry per
    skill (its name; what it matches; its description), sorted by name; no
    trailing newline. Tolerant: a skill that did not load is left out, and
    each problem ends the text as a line `skipped: <path>: <fault>`."""
    loaded, problems = _lenient()
    lines = [f"aicad skills: aicad skill NAME prints one (MCP: {URI}/NAME)", ""]
    if not loaded:
        lines.append("no skills installed")
    for s in loaded.values():
        lines += [s.name, f"  matches {matches_text(s.match)}", f"  {s.description}"]
    if problems:
        lines.append("")
        lines += [f"skipped: {_one_line(p)}" for p in problems]
    return "\n".join(lines)


def skill_text(name: str) -> str:
    """The whole `SKILL.md`, trailing whitespace stripped (`aicad skill
    NAME`, `aicad://skills/<name>`); raises as `skill(name)` does."""
    return _text(skill(name).path / SKILL_FILE).rstrip()


def resource_text(name: str, file: str) -> str:
    """The resource `file` of the skill `name` (`notes.md`, or
    `resources/notes.md`), trailing whitespace stripped (`aicad skill NAME
    FILE`, `aicad://skills/<name>/resources/<file>`). A resource is a file
    directly in `resources/`: any other name (`../x`) is an
    `UnknownSkillError` listing the resources."""
    s = skill(name)
    wanted = file.removeprefix(f"{RESOURCES}/")
    if wanted not in s.resources:
        raise UnknownSkillError(f"skill {name!r} has no resource {file!r} (resources: "
                                f"{_list(s.resources) or 'none'})")
    return _text(s.path / RESOURCES / wanted).rstrip()


def _example_files(directory: Path) -> list[Path]:
    out = []
    for path in directory.rglob("*"):
        parts = path.relative_to(directory).parts
        if any(p in _EXAMPLE_SKIP or p.startswith(".") for p in parts):
            continue
        if path.is_file():
            out.append(path)
    return sorted(out, key=lambda p: p.relative_to(directory).as_posix())


def example_text(name: str) -> str:
    """The skill's example project, each file under a `# file: <path>`
    line (its path in `example/`, sorted), files apart by a blank line
    (`aicad skill NAME --example`, `aicad://skills/<name>/example`). A skill
    without an example is an `UnknownSkillError`. Examples are text: a file
    that is not UTF-8 is listed with a `# skipped:` note."""
    s = skill(name)
    directory = s.path / EXAMPLE
    if not directory.is_dir():
        raise UnknownSkillError(f"skill {name!r} has no example")
    blocks = []
    for p in _example_files(directory):
        rel = p.relative_to(directory).as_posix()
        try:
            blocks.append(f"# file: {rel}\n{_text(p).rstrip()}")
        except SkillError as err:  # examples are text; anything else is noted, not fatal
            blocks.append(f"# file: {rel}\n# skipped: {err.message}")
    return "\n\n".join(blocks)


# --- matching ---------------------------------------------------------------------------------------


def _nodes(node):
    if not isinstance(node, dict):
        return
    yield node
    children = node.get("children")
    if isinstance(children, list):
        for child in children:
            yield from _nodes(child)


def _value(node: dict, key: str):
    resolved = node.get(key)
    value = resolved.get("value") if isinstance(resolved, dict) else None
    return value if isinstance(value, str) else None


def _list_of_dicts(value) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _hardware_kind(name: str) -> str | None:
    from aicad.catalog import lookup

    try:
        return next((item.kind for item in lookup(name) if item.name == name), None)
    except Exception:  # a catalog lookup never breaks a reply
        return None


@dataclass(frozen=True)
class _Facts:
    """What the tree and the codes offer, in tree order."""

    kinds: tuple  # (process, material) of each part node
    kits: tuple  # (kit,)
    hardware: tuple  # (kind, name, port path)
    tools: tuple  # tool paths
    loads: tuple  # loaded port paths
    codes: tuple
    approach_tools: tuple = ()  # paths of tools with an approach
    wall_loads: tuple = ()  # loaded port paths whose load runs across the face, and hardware hole patterns of a
    # loaded part whose load runs across their holes (or unknown: a recorded tree)
    assemblies: tuple = ()  # assembly paths (1e Task 10)
    checked: tuple = ()  # the paths of the parts whose checks() declared a check, tree order first (1e Task 10)


def _facts(tree, codes, checked=()) -> _Facts:
    kinds, kits, hardware, tools, loads, approach_tools, wall_loads, assemblies = [], [], [], [], [], [], [], []
    paths = []
    for node in _nodes(tree):
        kind = node.get("kind")
        paths.append(str(node.get("path")))
        if kind == "assembly":
            assemblies.append(str(node.get("path")))
        if kind == "part":
            kinds.append((_value(node, "process"), _value(node, "material")))
        elif kind == "tool":
            tools.append(str(node.get("path")))
            if node.get("approach") is not None:
                approach_tools.append(str(node.get("path")))
        for call in _list_of_dicts(node.get("kit_calls")):
            name = call.get("call")
            if isinstance(name, str) and "." in name:
                kits.append(name.split(".", 1)[0])
        node_ports = _list_of_dicts(node.get("ports"))
        loaded = any(port.get("load") is not None for port in node_ports)
        for port in node_ports:
            path = str(port.get("path"))
            item = port.get("hardware")
            if isinstance(item, str):
                kind = port.get("hardware_kind")  # recorded: a custom Bolt(...) is a bolt (round 2 revisions)
                hardware.append((kind if isinstance(kind, str) else _hardware_kind(item), item, path))
            if port.get("load") is not None:
                loads.append(path)
                if port.get("load_across", True) is not False:  # a recorded tree cannot tell: counted
                    wall_loads.append(path)
            elif loaded and port.get("kind") == "pattern" and isinstance(item, str) and \
                    port.get("load_across", True) is not False:
                # fix round 1: a loaded part hung from its fixings (its load across their holes), though only
                # its arm's load is stated; a recorded tree cannot tell: counted
                wall_loads.append(path)
    given = [str(p) for p in checked or ()]
    # tree order first; a path the tree lacks (a hand-made result's) after, as given
    ordered = [p for p in paths if p in given] + [p for p in given if p not in paths]
    return _Facts(tuple(kinds), tuple(kits), tuple(hardware), tuple(tools), tuple(loads),
                  tuple(c for c in codes or () if isinstance(c, str)), tuple(approach_tools), tuple(wall_loads),
                  tuple(assemblies), tuple(dict.fromkeys(ordered)))


def _why(match: Match, facts: _Facts) -> tuple[str, ...]:
    why: list[str] = []

    def add(reason: str) -> None:
        if reason not in why:
            why.append(reason)

    if match.always:
        add("every build")
    if match.processes or match.materials:
        kinds = [(process, material) for process, material in facts.kinds
                 if not (match.processes and process not in match.processes)
                 and not (match.materials and material not in match.materials)]
        # min_parts, or every part when there are fewer (a bookshelf modelled as one Part still has joints)
        for process, material in kinds if len(kinds) >= min(match.min_parts, len(facts.kinds)) else ():
            if match.processes:
                add(f"process {process}")
            if match.materials:
                add(f"material {material}")
    for kit in facts.kits:
        if kit in match.kits:
            add(f"kit {kit}")
    for kind, name, path in facts.hardware:
        if kind is not None and kind in match.hardware:
            add(f"hardware {kind} on {path}")
        elif name in match.hardware:
            add(f"hardware {name} on {path}")
    if match.tools:
        for path in facts.tools:
            add(f"tool {path}")
    if match.approach_tools:
        for path in facts.approach_tools:
            add(f"tool {path}")
    if match.loads:
        for path in facts.loads:
            add(f"load on {path}")
    if match.wall_loads:
        for path in facts.wall_loads:
            add(f"load across {path}")
    for code in facts.codes:
        if code in match.lints:
            add(f"lint {code}")
    if match.assemblies and facts.assemblies:
        add(f"assembly {facts.assemblies[0]}")
    if match.checked and facts.checked:
        add(f"checks() in {facts.checked[0]}")
    return tuple(why)


def pointers(tree: dict | None, codes, checked=()) -> tuple[list[SkillMatch], list[SkillError]]:
    """`matching(tree, codes, checked)` and the problems met on the way
    (never raises; a build reports each as a `bad-skill` warning)."""
    loaded, problems = _lenient()
    facts = _facts(tree, codes, checked)
    found = []
    for s in loaded.values():
        why = _why(s.match, facts)
        if why:
            found.append(SkillMatch(s, why))
    return found, problems


def matching(tree: dict | None, codes, checked=()) -> list[SkillMatch]:
    """The skills a build points to, sorted by name, each with why: `tree`
    a `part_tree` (partial, or None for a build that loaded nothing),
    `codes` the build's diagnostic codes and `checked` the paths of its
    check results (`CheckResult.path`, one per check, any status; 1e Task
    10), as the module docstring's rules read them. A skill that does not
    load is skipped (`pointers` returns the problems too)."""
    return pointers(tree, codes, checked)[0]
