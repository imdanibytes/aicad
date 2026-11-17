"""The catalog's one record (`Entry`) and its sources (`Source`): what every source gives, whatever it reads.

An `Entry` is one thing a design can use: a catalogue row (a bolt, a motor), a parametric part class aicad or a kit
exports (`Nema`, `cabinet.Cabinet`), or a part class of the project's own. Each says where it comes from (`origin`:
"builtin" or "local"; "remote" is phase 2's), which source gave it, how to use it (`use`: the import line) and, for a
part class, its params with their defaults. `get` turns one back into the row or the class.

A `Source` is a function of the project root giving entries. The built-in ones are `aicad.library.builtin`'s; a kit or
an add-on adds its own with `aicad.library.register`, and the core names none of them.

Pure Python: never imports OCP or `aicad.kernel`."""
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from aicad.errors import AicadError

ORIGINS = ("builtin", "local", "remote")


class LibraryError(AicadError):
    """A catalog name that names nothing, or more than one thing; a source that gives what is not an Entry."""

    code = "bad-catalog"


@dataclass(frozen=True)
class CatalogEntry:
    """One catalog entry. `id` is unique across the catalog (`aicad.parts:Nema`, `bolt:M3`,
    `project:parts/knob.py:Knob`); `name` is what one asks for (`Nema`, `M3`, `Knob`); `kind` a row's kind or "part" /
    "assembly" for a part class; `origin` one of `ORIGINS`; `source` the source's name; `summary` one line; `use` the
    line that brings it into a part file; `params` `((name, default text), ...)` of a part class; `words` more words it
    is found by; `file` the file it is defined in (a local entry's, relative to the project root); `version` its
    version, when its source has one."""

    id: str
    name: str
    kind: str
    origin: str
    source: str
    summary: str = ""
    use: str = ""
    params: tuple = ()
    words: tuple = ()
    file: str = ""
    version: str = ""
    ref: str = field(default="", compare=False)  # how `get` finds it: "module:attr", "row", or "file.py:Class"

    def __post_init__(self):
        if self.origin not in ORIGINS:
            raise LibraryError(f"catalog entry {self.id!r}: origin {self.origin!r} is none of {', '.join(ORIGINS)}")
        if not self.id or not self.name:
            raise LibraryError("a catalog entry has an id and a name")

    def to_dict(self) -> dict:
        out = asdict(self)
        out.pop("ref")
        out["params"] = [list(p) for p in self.params]
        out["words"] = list(self.words)
        return out

    def haystack(self) -> str:
        """The text a query's words are found in, lowercased."""
        return " ".join((self.name, self.name.replace("_", " "), self.kind, self.kind.replace("_", " "), self.source,
                         self.summary, *self.words, *(p[0] for p in self.params))).lower()


@dataclass(frozen=True)
class CatalogSource:
    """A source of entries: `name` (unique), `origin`, `entries` (root or None -> iterable of `Entry`), `get` (an
    entry it gave, and the project root -> the row or class; None: the catalog's own loading by the entry's `ref`)
    and `summary` (its line in `aicad catalog --sources`)."""

    name: str
    origin: str
    entries: Callable
    summary: str = ""
    get: Callable | None = None


def first_line(text: str | None) -> str:
    """The first line of `text` that is not blank, stripped ("" for none): a docstring's summary."""
    for line in (text or "").strip().splitlines():
        if line.strip():
            return line.strip()
    return ""


_WORD = re.compile(r"[a-z0-9.]+")


def score(entry: CatalogEntry, words: list[str]) -> int:
    """How well `entry` answers `words` (lowercased), 0 for no match: every word must be in its text. A whole-name
    match ranks first, then a name holding every word, then whole words, then substrings."""
    if not words:
        return 0
    name = entry.name.lower()
    text = entry.haystack()
    if not all(w in text for w in words):
        return 0
    tokens = set(_WORD.findall(text))
    out = 1 + sum(2 for w in words if w in tokens)
    joined = " ".join(words)
    bare = name.rsplit(".", 1)[-1]
    if joined in (name, name.replace("_", " "), bare, bare.replace("_", " ")):
        out += 100
    elif all(w in name for w in words):
        out += 20
    return out
