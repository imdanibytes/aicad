"""The scorer's verdict (1e spec §4.2): a JSON document the scorer returns, the harness validates, re-runs and
saves. Every yes or no carries evidence, and the harness re-runs all of it:

    {"verdict": 1, "packet": "b3f9a1c2e", "scorer": "primary",
     "items": [{"id": "must/knock-down", "verdict": "no", "class": "guidance",
                "reason": "...", "gap": "what aicad could have said",
                "evidence": [{"args": ["measure", "parts/bed.py", "bbox(bed.tenon).size"], "saw": "(25.4mm, ...)"},
                             {"file": "parts/bed.py", "saw": "mattress: 60 x 80in foam (given)"}]}]}

`validate` checks the form; `rerun` runs each piece of evidence on the session's own project and records whether
what the scorer saw reproduced (`reproduces`)."""
import copy
import os
import re
from pathlib import Path

from evals.aicad import Aicad
from evals.tasks import Task

VERDICT_FORMAT = 1
VERDICTS = ("yes", "no", "n/a")
CLASSES = ("language", "guidance", "author")
COMMANDS = ("build", "measure", "inspect", "query", "test")
# The flags evidence may carry, exactly spelt (`True`: the flag takes a value, `--timeout 60` or `--timeout=60`).
# Anything else starting with `-` is refused, abbreviations included: argparse accepts `--overr` for `--override`,
# and an override changes the design, so evidence would be about a variant and not the project. Only the harmless
# flags of aicad's CLI (src/aicad/cli.py) are here: `--debug` (shows the exception chain), `--timeout`, and for
# `test` `--determinism`. Left out, and why: `--root`, `--json`, `--out` (the harness supplies the root and reads
# the text form; `--out` writes), `-o`/`--override` (a variant), `--render`, `--view`, `--size` (write images
# into the project), and the rest are for commands that are not evidence.
_COMMON_FLAGS = {"--debug": False, "--timeout": True}
ALLOWED_FLAGS = {"build": _COMMON_FLAGS, "measure": _COMMON_FLAGS, "inspect": _COMMON_FLAGS,
                 "query": _COMMON_FLAGS, "test": {**_COMMON_FLAGS, "--determinism": False}}
_REFUSED_BY_NAME = {"--root": "the harness supplies the project root", "--json": "the harness reads the text form",
                    "--out": "the harness decides where files go"}
_MUST_SUCCEED = ("measure", "inspect", "query")  # these print a value or nothing; a failing one shows nothing
_RERUN_TIMEOUT = 900  # a backstop; the building commands carry no limit of their own here
_ITEM_KEYS = {"id", "verdict", "class", "reason", "gap", "evidence"}


class VerdictError(Exception):
    """A verdict the harness refuses; the message names the item (or "verdict" for the document as a whole)."""


def expected_items(task: Task, skills: list[dict]) -> dict[str, str]:
    """Every item a scorer must judge, id -> text: each `must/<id>` and `keep/<id>` of the task, then
    `check/<skill>/<item>` for every Check item of every skill the final build listed (`gates.json`'s
    `build.skills`), in that order."""
    items: dict[str, str] = {}
    for must in task.must_haves:
        items[f"must/{must.id}"] = f"{must.title}\n{must.body}".strip()
    for keep in task.keeps:
        items[f"keep/{keep.id}"] = f"{keep.title}: `{keep.expr}` is unchanged from the user's project"
    for skill in skills:
        for check in skill.get("checks", []):
            items[f"check/{skill['name']}/{check['id']}"] = check["text"]
    return items


# -- validation -------------------------------------------------------------------------------------------

def _fail(where: str, message: str):
    raise VerdictError(f"{where}: {message}")


def _check_args(where: str, args: list[str]) -> None:
    """The arguments of a command piece of evidence: only the flags of `ALLOWED_FLAGS[args[0]]`, spelt in full;
    no path outside the project; a test names no directory (the harness adds it)."""
    allowed = ALLOWED_FLAGS[args[0]]
    positionals = []
    rest = iter(args[1:])
    for arg in rest:
        if not arg.startswith("-"):
            positionals.append(arg)
            _check_path(where, arg)
            continue
        flag, joined, value = arg.partition("=")
        if flag in ("-o", "--override"):
            _fail(where, f"'args' must not hold an override ({flag}): evidence is about the project as it "
                         f"stands, not a variant of it")
        if flag in _REFUSED_BY_NAME:
            _fail(where, f"'args' must not hold {flag} ({_REFUSED_BY_NAME[flag]})")
        if flag not in allowed:
            _fail(where, f"{arg!r} is not a flag evidence may use with {args[0]} (allowed, spelt in full: "
                         f"{', '.join(allowed)}); abbreviations are refused")
        if allowed[flag]:
            value = value if joined else next(rest, "")
            try:
                if float(value) < 0 or value.lower() in ("nan", "inf", "infinity"):
                    raise ValueError
            except ValueError:
                _fail(where, f"{flag} takes a number of seconds, not {value!r}")
        elif joined:
            _fail(where, f"{flag} takes no value")
    if args[0] == "test" and positionals:
        _fail(where, "a test's 'args' is just [\"test\"] (the harness adds the project directory); "
                     f"got {args}")


def _check_path(where: str, arg: str) -> None:
    path = Path(arg)
    if path.is_absolute() or ".." in path.parts or arg.startswith("~"):
        _fail(where, f"'args' must not name a path outside the project ({arg!r}): files are relative to "
                     f"the project, with no '..'")


def _evidence(where: str, entry) -> None:
    if not isinstance(entry, dict):
        _fail(where, f"an evidence entry must be an object, got {type(entry).__name__}")
    saw = entry.get("saw")
    if not isinstance(saw, str) or not saw.strip():
        _fail(where, "an evidence entry needs a non-empty 'saw' (what the command printed, or the quoted line)")
    keys = set(entry) - {"saw"}
    if keys == {"args"}:
        args = entry["args"]
        if not isinstance(args, list) or not args or not all(isinstance(a, str) for a in args):
            _fail(where, "'args' must be a non-empty list of strings")
        if args[0] not in COMMANDS:
            _fail(where, f"evidence runs one of {', '.join(COMMANDS)}, not {args[0]!r}")
        if args[0] == "measure" and not re.search(r"\d", saw):
            _fail(where, "a measure's 'saw' must hold at least one number: the line that answers the item, "
                         "not aicad's fixed text")
        _check_args(where, args)
    elif keys == {"file"}:
        file = entry["file"]
        if not isinstance(file, str) or not file.strip():
            _fail(where, "'file' must be a path relative to the project")
        path = Path(file)
        if path.is_absolute() or ".." in path.parts:
            _fail(where, f"'file' {file!r} must be relative to the project, with no '..'")
    else:
        _fail(where, "an evidence entry is {\"args\": [...], \"saw\": ...} or {\"file\": ..., \"saw\": ...}, "
                     f"not keys {sorted(entry)}")


def validate(data: dict, expected: dict[str, str], *, scorer: str, packet: str | None = None) -> dict:
    """Check a verdict against the items it must cover and return it normalised (every item with all six keys).
    Each breach is a `VerdictError` naming the item. `packet`, when given, is the blind id it must carry."""
    if not isinstance(data, dict):
        _fail("verdict", f"the verdict must be a JSON object, got {type(data).__name__}")
    if data.get("verdict") != VERDICT_FORMAT or isinstance(data.get("verdict"), bool):
        _fail("verdict", f"\"verdict\": {VERDICT_FORMAT} expected, got {data.get('verdict')!r}")
    if data.get("scorer") != scorer:
        _fail("verdict", f"scorer is {data.get('scorer')!r}, expected {scorer!r}")
    if packet is not None and data.get("packet") != packet:
        _fail("verdict", f"packet is {data.get('packet')!r}, expected {packet!r}")
    if not isinstance(data.get("packet"), str) or not data["packet"]:
        _fail("verdict", "packet must be the packet's blind id")
    items = data.get("items")
    if not isinstance(items, list):
        _fail("verdict", "items must be a list")
    seen: set[str] = set()
    out = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            _fail("verdict", f"an item must be an object with an 'id', got {item!r}")
        ident = item["id"]
        if ident in seen:
            _fail(ident, "judged twice")
        seen.add(ident)
        if ident not in expected:
            _fail(ident, "not an item of this packet (items.json lists what to judge)")
        unknown = set(item) - _ITEM_KEYS
        if unknown:
            _fail(ident, f"unknown key {sorted(unknown)[0]!r}")
        verdict = item.get("verdict")
        if verdict not in VERDICTS:
            _fail(ident, f"verdict must be one of {', '.join(VERDICTS)} ('partially' is no); got {verdict!r}")
        if verdict == "n/a" and not ident.startswith("check/"):
            _fail(ident, "a must-have or a keep is yes or no, never n/a")
        cls = item.get("class")
        if verdict == "no":
            if cls not in CLASSES:
                _fail(ident, f"a no needs a class, one of {', '.join(CLASSES)}; got {cls!r}")
        elif cls is not None:
            _fail(ident, f"class must be null for a {verdict}, got {cls!r}")
        reason = item.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            _fail(ident, "reason must be a non-empty string")
        gap = item.get("gap")
        if gap is not None and not isinstance(gap, str):
            _fail(ident, "gap must be a string or null")
        evidence = item.get("evidence")
        if not isinstance(evidence, list):
            _fail(ident, "evidence must be a list")
        if verdict in ("yes", "no") and not evidence:
            _fail(ident, f"a {verdict} needs at least one piece of evidence")
        for entry in evidence:
            _evidence(ident, entry)
        out.append({"id": ident, "verdict": verdict, "class": cls, "reason": reason, "gap": gap,
                    "evidence": copy.deepcopy(evidence)})
    for ident in expected:
        if ident not in seen:
            _fail(ident, "not judged (every item of items.json needs a verdict)")
    return {"verdict": VERDICT_FORMAT, "packet": data["packet"], "scorer": scorer, "items": out}


# -- reproduction -----------------------------------------------------------------------------------------

_TOKEN = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|[^\W\d_]+|\S")


def _same(a: str, b: str) -> bool:
    if a == b:
        return True
    try:
        x, y = float(a), float(b)
    except ValueError:
        return False
    return abs(x - y) <= 1e-6 * max(1.0, abs(x), abs(y))


def reproduces(saw: str, output: str) -> bool:
    """Whether `saw` appears in `output`: the same tokens in a row, whitespace ignored, numbers equal
    within 1e-6 relative. A token is a number (with its sign), a word (letters, so `mm` and `mm³`) or one other
    character, so `60mm` is found in `(60mm, 40mm)`."""
    want, have = _TOKEN.findall(saw), _TOKEN.findall(output)
    if not want:
        return False
    return any(all(_same(w, h) for w, h in zip(want, have[i:i + len(want)]))
               for i in range(len(have) - len(want) + 1))


def _escapes(project: Path, args: list[str]) -> str | None:
    """The first argument that names something that exists under the project but resolves outside it (a
    symlink), else None."""
    root = Path(project).resolve()
    for arg in args[1:]:
        if arg.startswith("-"):
            continue
        # a target may name its class, `parts/plate.py:Plate`: check the file part too
        file_part = re.sub(r":[A-Za-z_]\w*$", "", arg)
        try:
            for candidate in {arg, file_part}:
                path = Path(project) / candidate
                if os.path.lexists(path) and not path.resolve().is_relative_to(root):
                    return arg
        except (OSError, RuntimeError, ValueError):
            return arg
    return None


def _run_entry(entry: dict, aicad: Aicad, project: Path, verdict: str) -> dict:
    """One piece of evidence, re-run: `[*args, P]` for `test`, `[*args, "--root", P]` otherwise; a `file` entry
    reads `P/<file>`. The entry gains `reran: {"exit", "matched"}`. Evidence for a yes must exit 0: a failing
    build or test can only show a no."""
    entry = dict(entry)
    if "args" in entry:
        args = entry["args"]
        outside = _escapes(project, args)
        if outside is not None:  # a symlink out of the project: nothing is run
            entry["reran"] = {"exit": None, "matched": False, "note": f"{outside!r} leaves the project"}
            return entry
        argv = [*args, str(project)] if args[0] == "test" else [*args, "--root", str(project)]
        done = aicad.run(argv, timeout=_RERUN_TIMEOUT)
        output = done.stdout + "\n" + done.stderr
        # A match counts only if it measures the project: not when the command failed where it must succeed (an
        # error message echoes the arguments), and not when the scorer's own arguments alone explain it.
        matched = (reproduces(entry["saw"], output) and not reproduces(entry["saw"], " ".join(args))
                   and (done.code == 0 or (args[0] not in _MUST_SUCCEED and verdict != "yes")))
        entry["reran"] = {"exit": done.code, "matched": matched}
        return entry
    path = Path(project) / entry["file"]
    try:
        inside = path.resolve().is_relative_to(Path(project).resolve())
        text = path.read_text(encoding="utf-8") if inside and path.is_file() else None
    except (OSError, UnicodeDecodeError):
        text = None
    entry["reran"] = {"exit": None, "matched": text is not None and reproduces(entry["saw"], text)}
    return entry


def rerun(verdict: dict, aicad: Aicad, project: Path) -> dict:
    """The verdict with every piece of evidence re-run on the session's own project `project`, using `aicad`
    (the repository's, never the arm's). Each entry gains `reran`; each item gains `reproduced`: every entry
    matched (an item with no evidence, an n/a, is reproduced). The input is not changed."""
    out = copy.deepcopy(verdict)
    for item in out["items"]:
        item["evidence"] = [_run_entry(entry, aicad, Path(project), item["verdict"]) for entry in item["evidence"]]
        item["reproduced"] = all(entry["reran"]["matched"] for entry in item["evidence"])
    return out
