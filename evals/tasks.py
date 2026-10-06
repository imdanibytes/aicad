"""Task folders (1e spec §1): `evals/tasks/<set>/<id>/` holds `task.md` (the user's words, shown to the agent),
`reference.md` (the hidden must-haves, in a grammar this module parses), `task.toml` (metadata; optionally
`cards = [...]`, the standards cards that apply, from `CARDS`) and, for a modification task, `start/` (a
project that builds and passes its own tests).

`reference.md`'s grammar: a title; `## Must-haves`, whose `### <id>: <title>` headings (kebab-case ids, unique
in the task) are each followed by bullets, one of them `- Source: ...` (required) and optionally
`- Signals: <kind> <value>; ...` (kinds `code`, `check`, `skill`); for a modification task `## Must not change`,
whose headings each carry a `- Measure:` bullet (one aicad measure expression in backticks, valid on
`start/`) and `- Source:`; then free sections, which the scorer reads and the parser ignores. A must-have `x` is
scored as `must/x`, a keep `x` as `keep/x`."""
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from evals.model import REPO

TASKS_DIR = REPO / "evals" / "tasks"
SETS = ("dev", "held-out", "modification", "fresh", "m2e")  # fresh: Decision 37; m2e: M2e's held-out set
# the standards cards a task may name in `cards = [...]` (M2e); a literal, so `evals` never imports `aicad.cards`
CARDS = ("vesa", "nema_wd6", "iso_1222", "arca", "cells", "wood_screws", "timber", "nema_motor", "gridfinity")
PROCESSES = ("fdm", "sla", "sls", "cnc", "none")
_TASK_ID = re.compile(r"[a-z0-9_]+(-[a-z0-9_]+)*")
_HEADING = re.compile(r"### ([a-z0-9]+(?:-[a-z0-9]+)*): (\S.*)")
_SIGNAL_KINDS = ("code", "check", "skill")
_NOT_SOURCE = ("Source: ", "Signals: ")


class TaskError(Exception):
    """A task folder or a `reference.md` the harness cannot use; the message names the file and the item."""


@dataclass(frozen=True)
class Signal:
    kind: str  # code | check | skill
    value: str


@dataclass(frozen=True)
class MustHave:
    id: str
    title: str
    body: str
    sources: tuple[str, ...]
    signals: tuple[Signal, ...]


@dataclass(frozen=True)
class Keep:
    id: str
    title: str
    expr: str  # an aicad measure expression, valid on the task's `start/`
    sources: tuple[str, ...]


@dataclass(frozen=True)
class Task:
    id: str
    set: str
    title: str
    main: str  # the main part file, relative to the project
    processes: tuple[str, ...]
    path: Path
    task_text: str
    must_haves: tuple[MustHave, ...]
    keeps: tuple[Keep, ...]
    start: Path | None
    origin: str = ""  # a dev task's practice round, or where a fixture comes from
    cards: tuple[str, ...] = ()  # the standards cards that apply (M2e), from `task.toml`'s `cards`; none by default

    @property
    def key(self) -> str:
        return f"{self.set}/{self.id}"

    def must_have(self, id: str) -> MustHave:
        for must in self.must_haves:
            if must.id == id:
                return must
        raise TaskError(f"{self.path / 'reference.md'}: no must-have {id}")


# -- reference.md -----------------------------------------------------------------------------------------

def _sections(text: str) -> dict[str, list[str]]:
    """`"## <name>"` -> its lines (the lines before the first one, the title, are dropped)."""
    sections: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return sections


def _items(lines: list[str], where: str):
    """`(id, title, bullets)` for each `### ` heading; a bullet is a `- ` line with its continuation lines joined
    (a blank line ends it)."""
    item, open_bullet = None, False
    for line in lines:
        if line.startswith("### "):
            found = _HEADING.fullmatch(line.rstrip())
            if not found:
                raise TaskError(f"{where}: bad heading {line.strip()!r} (want '### <kebab-case-id>: <title>')")
            if item:
                yield item
            item, open_bullet = (found.group(1), found.group(2).strip(), []), False
        elif item is None:
            continue
        elif line.startswith("- "):
            item[2].append(line[2:].strip())
            open_bullet = True
        elif not line.strip():
            open_bullet = False
        elif open_bullet and not line.startswith("#"):
            item[2][-1] += " " + line.strip()  # a continuation (or a nested bullet) of the bullet above
    if item:
        yield item


def _signals(text: str, where: str, ident: str) -> tuple[Signal, ...]:
    out = []
    for part in text.split(";"):
        part = part.strip()
        if not part:
            continue
        kind, _, value = part.partition(" ")
        value = value.strip().strip("`").strip()
        if kind not in _SIGNAL_KINDS:
            raise TaskError(f"{where}: must-have {ident}: unknown signal kind {kind!r} in {part!r} "
                            f"(kinds: {', '.join(_SIGNAL_KINDS)})")
        if not value:
            raise TaskError(f"{where}: must-have {ident}: signal {kind!r} has no value")
        out.append(Signal(kind, value))
    return tuple(out)


def parse_reference(text: str, where: str) -> tuple[tuple[MustHave, ...], tuple[Keep, ...]]:
    """The must-haves and keeps of a `reference.md` (`where` names it in errors)."""
    sections = _sections(text)
    if "Must-haves" not in sections:
        raise TaskError(f"{where}: no '## Must-haves' section")
    must, keeps = [], []
    for ident, title, bullets in _items(sections["Must-haves"], where):
        sources = tuple(b[len("Source: "):] for b in bullets if b.startswith("Source: "))
        if not sources:
            raise TaskError(f"{where}: must-have {ident} has no '- Source:' line")
        signals = tuple(_signals(b[len("Signals: "):], where, ident) for b in bullets if b.startswith("Signals: "))
        body = "\n".join(f"- {b}" for b in bullets if not b.startswith(_NOT_SOURCE))
        must.append(MustHave(ident, title, body, sources, tuple(s for group in signals for s in group)))
    for ident, title, bullets in _items(sections.get("Must not change", []), where):
        exprs = [b for b in bullets if b.startswith("Measure: `") and b.endswith("`")]
        if len(exprs) != 1:
            raise TaskError(f"{where}: keep {ident} needs exactly one '- Measure: `<expr>`' line")
        sources = tuple(b[len("Source: "):] for b in bullets if b.startswith("Source: "))
        keeps.append(Keep(ident, title, exprs[0][len("Measure: `"):-1], sources))
    ids = [m.id for m in must] + [k.id for k in keeps]
    if len(ids) != len(set(ids)):
        twice = sorted({i for i in ids if ids.count(i) > 1})
        raise TaskError(f"{where}: an id is used twice: {', '.join(twice)}")
    return tuple(must), tuple(keeps)


# -- task folders -----------------------------------------------------------------------------------------

def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        raise TaskError(f"{path}: missing or unreadable") from None


def _string(meta: dict, key: str, where: Path) -> str:
    value = meta.get(key)
    if not isinstance(value, str) or not value.strip():
        raise TaskError(f"{where}: task.toml needs a non-empty {key}")
    return value


def load_task(path: Path) -> Task:
    path = Path(path)
    toml_path = path / "task.toml"
    try:
        meta = tomllib.loads(_read(toml_path))
    except tomllib.TOMLDecodeError as error:
        raise TaskError(f"{toml_path}: not valid TOML ({error})") from None
    ident = _string(meta, "id", toml_path)
    set_ = _string(meta, "set", toml_path)
    title = _string(meta, "title", toml_path)
    main = meta.get("main")
    processes = meta.get("processes")
    if not _TASK_ID.fullmatch(ident):
        raise TaskError(f"{toml_path}: id {ident!r} is not [a-z0-9_]+(-[a-z0-9_]+)*")
    if path.name != ident:
        raise TaskError(f"{toml_path}: id {ident!r} does not match the folder name {path.name!r}")
    if set_ not in SETS:
        raise TaskError(f"{toml_path}: set {set_!r} is not one of {', '.join(SETS)}")
    if path.parent.name != set_:
        raise TaskError(f"{toml_path}: set {set_!r} does not match the parent folder {path.parent.name!r}")
    if not (isinstance(main, str) and main.startswith("parts/") and main.endswith(".py") and len(main) > 9):
        raise TaskError(f"{toml_path}: main {main!r} must start 'parts/' and end '.py'")
    if (not isinstance(processes, list) or not processes
            or any(p not in PROCESSES for p in processes)):
        raise TaskError(f"{toml_path}: processes {processes!r} must be a non-empty list of: {', '.join(PROCESSES)}")
    cards = meta.get("cards", [])
    if (not isinstance(cards, list) or any(c not in CARDS for c in cards)
            or len(cards) != len(set(cards))):
        raise TaskError(f"{toml_path}: cards {cards!r} must be a list, each once, of: {', '.join(CARDS)}")
    task_text = _read(path / "task.md")
    if not task_text.strip():
        raise TaskError(f"{path / 'task.md'}: is empty")
    must, keeps = parse_reference(_read(path / "reference.md"), str(path / "reference.md"))
    start = path / "start"
    if set_ == "modification":
        if not start.is_dir():
            raise TaskError(f"{path}: a modification task needs a start/ project")
        for needed in ("project.toml", main):
            if not (start / needed).is_file():
                raise TaskError(f"{start}: has no {needed}")
        if not keeps:
            raise TaskError(f"{path / 'reference.md'}: a modification task needs at least one keep "
                            f"('## Must not change')")
    elif start.exists():
        raise TaskError(f"{path}: only a modification task has a start/ ({set_} task {ident})")
    return Task(ident, set_, title, main, tuple(processes), path, task_text, must, keeps,
                start if set_ == "modification" else None, str(meta.get("origin", "")), tuple(cards))


def load_set(name: str, root: Path = TASKS_DIR) -> list[Task]:
    """Every task of a set, by folder name; none for a set with no folder."""
    if name not in SETS:
        raise TaskError(f"unknown set {name!r} (sets: {', '.join(SETS)})")
    folder = Path(root) / name
    if not folder.is_dir():
        return []
    return [load_task(p) for p in sorted(folder.iterdir()) if p.is_dir() and not p.name.startswith(".")]


def find_task(key: str, root: Path = TASKS_DIR) -> Task:
    set_, slash, ident = key.partition("/")
    if not slash or not ident:
        raise TaskError(f"task key {key!r} is not <set>/<id>")
    if set_ not in SETS:
        raise TaskError(f"task key {key!r}: unknown set {set_!r} (sets: {', '.join(SETS)})")
    path = Path(root) / set_ / ident
    if not path.is_dir():
        raise TaskError(f"no task {key!r}: {path} is not a folder")
    return load_task(path)
