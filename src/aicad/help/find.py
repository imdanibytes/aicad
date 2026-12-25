"""`aicad help --find WORD [WORD ...]` and the MCP tool `find` (probe FINDINGS quick fix 3): one search over all
that aicad says about itself, so an agent stops saving every help topic to files to grep them (five probe runs did).

What it searches, each line by its label and line number:
- every help topic: `help gears:42` is line 42 of `aicad help gears`;
- every exported class's and function's page: `help mech.Swing:3` is line 3 of `aicad help mech.Swing`
  (`aicad.help.names`, the pure modules' names only);
- the parts catalog's part classes and kit rows, and the project's own parts (`aicad.library`): `catalog Knob:1`;
- every skill and its resources: `skill building-mechanisms:30` is line 30 of `aicad skill building-mechanisms`,
  `skill designing-an-object when-to-build.md:12` of `aicad skill designing-an-object when-to-build.md`;
- `docs/guide/*.md` and the docstrings of `examples/**/*.py` and of the skills' examples, by their path in the
  repository and their line in the file (left out when aicad runs from a wheel, without them).

A line is a hit when it holds one of the words (case-insensitive, as part of a word too). Hits rank by: the words
within two lines of it (all of them first), the words on the line itself, those of them that are whole words, a
name page whose name is a word (its header first) or a topic whose name is (its first line), a topic's first line, a heading, then the source (the help pages and names before the
skills and guides, before the examples). Within one source a hit two lines from a better one is left out, and at
most `PER_SOURCE` of a source's hits are shown; the text shows the best `LIMIT`, then the rest counted by source.
Several words with no line near all of them fall back to lines with some, and say so. No hit at all says so and
lists the topics.

Pure Python: never loads OCP or the kernel (the meta-test checks)."""
import textwrap
import ast
import re
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from aicad.help.names import exported, page, value_of
from aicad.help.pages import TOPICS, topic_text
from aicad.kit import per_registry

LIMIT = 15  # the hits the text shows
PER_SOURCE = 3  # the most of one source's hits among them
SNIPPET = 140  # a hit's text is cut to about this many characters, around its first word
LINE = 196  # and its whole line, label and all, to this many: a `cut -c1-200` keeps it
WINDOW = 2  # the lines either side that count as near
PACKAGE = Path(__file__).resolve().parents[1]
REPO = PACKAGE.parents[1]  # the repository, when aicad runs from it (src/aicad)
_WEIGHT = {"help": 3, "name": 3, "skill": 2, "catalog": 2, "guide": 2, "example": 1}


class Doc(NamedTuple):
    label: str  # "help gears", "help mech.Swing", "skill x", "skill x y.md", "catalog Knob", "docs/guide/gears.md"
    kind: str  # one of _WEIGHT
    lines: tuple  # ((line number, text), ...)
    name: str = ""  # a name page's name, lowercased, last part ("swing")


def _numbered(text: str) -> tuple:
    return tuple(enumerate(text.splitlines(), start=1))


def _path_label(path: Path) -> str:
    """`path` from the repository, else (aicad installed as a package) from the folder that holds `aicad`: never where
    the machine keeps it."""
    base = REPO if (REPO / "docs" / "guide").is_dir() else PACKAGE.parent
    path = path.resolve()
    return path.relative_to(base).as_posix() if path.is_relative_to(base) else path.name


def _docstrings(path: Path) -> tuple:
    """Every docstring line of a Python file (module, classes and functions), with its line in the file."""
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
    except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
        return ()
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(
                    first.value.value, str):
                file_lines = source.splitlines()[first.value.lineno - 1:first.value.end_lineno]
                out += [(first.value.lineno + i, text) for i, text in enumerate(file_lines)]
    return tuple(sorted(set(out)))


def _topics() -> list[Doc]:
    texts = {name: topic_text(name) for name, _, _ in TOPICS}  # a Markdown one is a guide's page
    return [Doc(f"help {name}", "guide" if text.startswith("# ") else "help", _numbered(text))
            for name, text in texts.items()]


def _names() -> list[Doc]:
    import inspect

    docs, seen = [], set()
    for entry in exported(pure=True):
        obj = value_of(entry)
        if not (inspect.isclass(obj) or inspect.isfunction(obj)) or id(obj) in seen:
            continue
        seen.add(id(obj))
        lines = page(entry.shown, entry.importing, obj)
        docs.append(Doc(f"help {entry.shown}", "name", tuple(enumerate(lines, start=1)), entry.name.lower()))
    return docs


def _skills() -> list[Doc]:
    from aicad.skills import SkillError, load_skills, resource_text, skill_text

    docs = []
    for name, found in load_skills().items():
        try:
            docs.append(Doc(f"skill {name}", "skill", _numbered(skill_text(name))))
            docs += [Doc(f"skill {name} {res}", "skill", _numbered(resource_text(name, res)))
                     for res in sorted(found.resources)]
        except SkillError:  # a skill that does not load is the skill command's to report
            continue
        example = found.path / "example"
        if example.is_dir():
            docs += [Doc(_path_label(p), "example", _docstrings(p)) for p in sorted(example.rglob("*.py"))]
    return docs


def _catalog() -> list[Doc]:
    """The parts catalog's part classes and kit rows (`aicad.library`'s `parts` source) and the project's own parts
    (`project`), each the page `aicad catalog --show NAME` prints. The catalogue rows are `aicad catalog`'s to find; a
    name two entries share is left out (its --show is refused)."""
    from aicad import library
    from aicad.library.reply_lines import entry_lines
    from aicad.library.builtin import is_row

    every = library.entries()
    names = Counter(e.name.lower() for e in every)
    return [Doc(f"catalog {e.name}", "catalog", _numbered("\n".join(entry_lines(e.to_dict()))), e.name.lower())
            for e in every if not is_row(e)
            and names[e.name.lower()] == 1 and " " not in e.name]


def _repository() -> list[Doc]:
    guides = REPO / "docs" / "guide"
    examples = REPO / "examples"
    docs = [Doc(_path_label(p), "guide", _numbered(p.read_text(encoding="utf-8")))
            for p in sorted(guides.glob("*.md"))] if guides.is_dir() else []
    if examples.is_dir():
        docs += [Doc(_path_label(p), "example", _docstrings(p)) for p in sorted(examples.rglob("*.py"))]
    return docs


@per_registry
def corpus() -> tuple:
    """Every document `find` searches, built once while the kit registry stands."""
    return tuple(d for d in (*_topics(), *_names(), *_skills(), *_catalog(), *_repository()) if d.lines)


def _whole(word: str, line: str) -> bool:
    return re.search(rf"(?<![a-z0-9_]){re.escape(word)}(?![a-z0-9_])", line) is not None


def _heading(doc: Doc, index: int, text: str) -> int:
    """How much of a heading the line is: 2 a help page's first line, which says what the page is about, 1 a heading."""
    if doc.kind == "guide":
        return int(text.startswith("#"))
    if doc.kind == "help":
        return 2 if index == 0 else int(bool(text) and not text.startswith(" "))
    return 0


def _snippet(text: str, words: list[str], width: int = SNIPPET) -> str:
    """The line with its spaces closed up, cut to `width` around its first word (`...` where it is cut)."""
    text = " ".join(text.split())
    if len(text) <= width:
        return text
    lowered = text.lower()
    at = min((p for p in (lowered.find(w) for w in words) if p >= 0), default=0)
    width -= 6  # room for the dots
    start = max(0, min(at - width // 3, len(text) - width))
    cut = text[start:start + width]
    return ("..." if start else "") + cut + ("..." if start + width < len(text) else "")


def _ranked(words: list[str]) -> tuple[list[dict], bool]:
    """Every hit, best first, and whether they are near all the words."""
    scored = []
    for order, doc in enumerate(corpus()):
        lowered = [text.lower() for _, text in doc.lines]
        holds = [{w for w in words if w in line} for line in lowered]
        for i, found in enumerate(holds):
            if not found:
                continue
            near = set().union(*(holds[j] for j in range(max(0, i - WINDOW), min(len(holds), i + WINDOW + 1))
                                 if abs(doc.lines[j][0] - doc.lines[i][0]) <= WINDOW))
            named = i == 0 and (doc.kind == "name" and doc.name in words  # a name page's header: its name
                                or doc.kind == "help" and doc.label.removeprefix("help ") in words)  # a topic's
            score = (len(near), len(found), sum(_whole(w, lowered[i]) for w in found), named,
                     _heading(doc, i, doc.lines[i][1]), _WEIGHT[doc.kind])
            scored.append((score, order, i, doc))
    every = len(words) > 1 and any(s[0][0] == len(words) for s in scored)
    if every:
        scored = [s for s in scored if s[0][0] == len(words)]
    scored.sort(key=lambda s: (tuple(-v for v in s[0]), s[1], s[2]))
    kept, taken = [], {}
    for score, order, i, doc in scored:
        number, text = doc.lines[i]
        if any(abs(number - other) <= WINDOW for other in taken.get(order, ())):
            continue  # the same passage as a better hit
        taken.setdefault(order, []).append(number)
        width = max(60, min(SNIPPET, LINE - len(f"{doc.label}:{number}  ")))
        kept.append({"source": doc.label, "line": number, "text": _snippet(text, words, width), "line_text": text})
    return kept, every


def find(words: list[str], limit: int | None = LIMIT) -> dict:
    """The search for `words`: `{"schema": 1, "words", "all_words", "hits": [{"source", "line", "text",
    "line_text"}], "total", "more": [[source, count], ...]}`, the best `limit` hits (None: all of them), at most
    `PER_SOURCE` from one source, the rest counted by source in `more`."""
    typed = list({w.strip().lower(): w.strip() for w in reversed(words) if w.strip()}.values())[::-1]
    wanted = [w.lower() for w in typed]
    ranked, every = _ranked(wanted) if wanted else ([], False)
    if limit is None:
        shown, rest = ranked, []
    else:
        shown, rest, per = [], [], {}
        for hit in ranked:
            if len(shown) < limit and per.get(hit["source"], 0) < PER_SOURCE:
                shown.append(hit)
                per[hit["source"]] = per.get(hit["source"], 0) + 1
            else:
                rest.append(hit)
    more: dict[str, int] = {}
    for hit in rest:
        more[hit["source"]] = more.get(hit["source"], 0) + 1
    return {"schema": 1, "words": typed, "all_words": every or len(wanted) == 1, "hits": shown,
            "total": len(ranked), "more": sorted(more.items(), key=lambda kv: -kv[1])}


HOW_TO_READ = ("help T:N is line N of aicad help T; skill S [F]:N of aicad skill S [F]; catalog C:N of aicad "
               "catalog --show C; paths are in the aicad repository")


def find_text(result: dict) -> str:
    """The text of `aicad help --find` and of the MCP tool `find` (no trailing newline)."""
    words = " ".join(result["words"])
    if not result["hits"]:
        return "\n".join([
            f"no hits for {words}: no help page, exported name, guide, skill or example mentions "
            f"{'it' if len(result['words']) == 1 else 'any of them'}, so aicad may have none yet",
            *textwrap.wrap("the topics: " + ", ".join(n for n, _, _ in TOPICS) + " (aicad help TOPIC)", 120,
                           subsequent_indent="  "),
            f"hardware: aicad catalog {words}; every exported name: aicad help api"])
    total, shown = result["total"], len(result["hits"])
    some = "" if result["all_words"] else f"no line is near all of {', '.join(result['words'])}; lines with some, "
    head = f"aicad help --find {words}: {some}{total} hit{'s' if total != 1 else ''}"
    head += f", the best {shown}" if shown < total else ""
    lines = [head, f"({HOW_TO_READ})"]
    lines += [f"{h['source']}:{h['line']}  {h['text']}" for h in result["hits"]]
    if result["more"]:
        lead, tail = f"+ {total - shown} more: ", " (add a word to narrow it)"
        counts, named = [], 0
        for source, n in result["more"]:
            piece = f"{source} {n}"
            if len(lead) + len(", ".join([*counts, piece])) + len(tail) + 20 > LINE:
                break
            counts.append(piece)
            named += 1
        others = len(result["more"]) - named
        if others:
            counts.append(f"{others} more source{'s' if others != 1 else ''}")
        lines.append(lead + ", ".join(counts) + tail)
    return "\n".join(lines)
