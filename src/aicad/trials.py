"""Trying a finished design against builds it was not checked on (`aicad help trials`):

- `aicad mutate` asks whether the checks would notice a mistake. It makes one small break of the design at a time
  (`breaks`: a length changed, a screw a size smaller, a step of the assembly left out) and builds it: *caught* when
  the build fails, *warned* when it passes with a warning the design has not, *noted* when all it adds is an info
  finding, *unused* when the break changes nothing (no body, parameter or check result: a default every caller
  overrides), *silent* when it changes the design and passes all the same.
- `aicad fuzz` asks where the design stops working. It builds the design at other values of its root part's parameters
  (`ranges`, `points`), and brings each kind of failure back to the fewest changed parameters that still give it.

Each build is `aicad build` in a process of its own, so one that hangs or crashes is a result, not the end of the run,
and each runs in one copy of the project (`Bench`): the design's own files, cache and last results are never touched.
A build that was stopped or answered nothing is *unknown*, never caught and never a pass.

Pure Python: never imports the kernel."""
import ast
import contextlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from aicad import catalog
from aicad.core import units
from aicad.errors import AicadError
from aicad.profile import PROJECT_FILE

SCRIPT = "import sys; from aicad.cli import main; sys.exit(main())"  # the `aicad` script's own line
NOT_COPIED = {".": {".git", ".venv", "out"}, ".aicad": {"jobs", "run", "feedback"}}  # by folder of the project
# a model's geometry in a process of its own, through the project's cache
SHAPE = """import sys
from aicad.cache import BuildCache
from aicad.kernel.fingerprint import fingerprint
from aicad.project import build_file
built = build_file(sys.argv[1], root=sys.argv[2], checks=False, cache=BuildCache.for_root(sys.argv[2])).built
print(fingerprint(built) if built is not None else "")"""
SCALES = (0.7, 1.3)  # what a break makes of a number: well past a fit or an allowance, still a plausible slip
UNKNOWN = ("kernel-timeout", "kernel-crash", "worker-exit")  # diagnostics of a build that did not finish
PASSED, FAILED, STOPPED = "passed", "failed", "unknown"
CAUGHT, WARNED, NOTED, SILENT, UNUSED = "caught", "warned", "noted", "silent", "unused"
SPREAD = 0.2  # how far fuzz moves a parameter given no range: a fifth of its value, either way


class TrialError(AicadError):
    """A design that cannot be tried: it has no project, does not pass as it stands, or a range names nothing."""

    code = "bad-request"


# --- one build ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TrialBuild:
    """What one build said: `state` (`PASSED`, `FAILED`, or `STOPPED` for one that did not finish), its first failure
    `why` and that failure's name `what` (the check's, or the diagnostic's code and part), its `warnings` and
    info `notes`, and `said`, all it says of the design: its parts' parameters and each check's result."""

    state: str
    what: str = ""
    why: str = ""
    warnings: frozenset = frozenset()
    notes: frozenset = frozenset()
    said: str = ""


def outcome(reply: dict) -> TrialBuild:
    """`reply` (`aicad build --fail-fast --json`) as an `TrialBuild`. A build stopped at its first failure is partial, and so
    is one that ran every check; one that ran only some and failed none has said nothing."""
    counted = [d for d in reply["diagnostics"] if not d.get("suppressed_reason")]
    warnings, notes = (frozenset(f"{d['code']} {d['path']}" for d in counted if d["level"] == level)
                       for level in ("warning", "info"))
    errors = [(f"{d['code']} {d['path']}", d["message"], d["code"]) for d in counted if d["level"] == "error"]
    failed = [(f"{c['path']}: {c['name']}", c["message"], c["code"]) for c in reply["checks"] if c["status"] == "fail"]
    above = [(f"{c['path']}: {c['name']}", c.get("message") or "", None)
             for level in (reply.get("above") or {}).values() for c in level.get("current", ()) if c["status"] == "fail"]
    for what, why, code in (*errors, *failed, *above):
        return TrialBuild(STOPPED if code in UNKNOWN else FAILED, what, why, warnings, notes)
    said_of = json.dumps([reply.get("tree"), [[c["path"], c["name"], c["message"]] for c in reply["checks"]]])
    partial = reply.get("partial")
    whole = reply["ok"] or bool(partial and partial["passed"] and partial["run"] == partial["of"])
    return TrialBuild(PASSED if whole else STOPPED, "" if whole else "not every check ran", "", warnings, notes,
                      said_of)


class Bench:
    """A copy of the project at `root`, in a folder of its own that `close` removes, where `target` (relative to the
    root) is built at `level`, each build stopped after `timeout` seconds (None: `aicad build`'s own limit)."""

    def __init__(self, root: Path, target: str, *, level: str, timeout: float | None = None):
        if not (root / PROJECT_FILE).is_file():
            raise TrialError(f"no {PROJECT_FILE} in {root}: aicad tries a design in a copy of its project")
        self.target, self.level, self.timeout = target, level, timeout
        self._folder = tempfile.mkdtemp(prefix="aicad-trials-")
        self.root = Path(self._folder) / root.name
        shutil.copytree(root, self.root, symlinks=True, ignore=lambda folder, _: NOT_COPIED.get(
            Path(folder).relative_to(root).as_posix(), ()))

    def __enter__(self) -> "Bench":
        return self

    def __exit__(self, *exc) -> None:
        shutil.rmtree(self._folder, ignore_errors=True)

    def _run(self, *argv) -> dict | None:
        """One `aicad` command's `--json` reply, or None when it gave none."""
        limit = [] if self.timeout is None else ["--timeout", f"{self.timeout:g}"]
        done = subprocess.run([sys.executable, "-c", SCRIPT, *argv, "--json", *limit], cwd=self.root, text=True,
                              capture_output=True, env={**os.environ, "AICAD_FEEDBACK": "off"})
        with contextlib.suppress(ValueError):
            reply = json.loads(done.stdout)
            return reply if isinstance(reply, dict) else None
        return None

    def build(self, overrides: dict | None = None) -> TrialBuild:
        given = [word for name, text in (overrides or {}).items() for word in ("-o", f"{name}={text}")]
        reply = self._run("build", self.target, "--no-skills", "--fail-fast", "--level", self.level, *given)
        if reply is None or "checks" not in reply:
            return TrialBuild(STOPPED, "no answer", "the build ended without a reply")
        return outcome(reply)

    def shape(self) -> str:
        """A digest of the design's geometry (`aicad.kernel.fingerprint`), "" when it does not build."""
        done = subprocess.run([sys.executable, "-c", SHAPE, self.target, str(self.root)], cwd=self.root, text=True,
                              capture_output=True)
        return done.stdout.strip()

    def params(self) -> dict:
        """The root part's parameters as built, name -> its value (`{"value", "unit"}` for a quantity)."""
        reply = self._run("inspect", self.target) or {}
        if "params" not in (reply.get("node") or {}):
            raise TrialError(f"{self.target} does not build: aicad build {self.target} says why")
        return reply["node"]["params"]

    def passing(self) -> TrialBuild:
        """The design's own build, which every trial is held against: refused unless it passes."""
        base = self.build()
        if base.state != PASSED:
            raise TrialError(f"{self.target} does not pass at {self.level} as it stands ({base.what}): mend it first, "
                             f"then try it")
        return base


# --- mutation -------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Break:
    """One mistake to make in a file: `what` it is, the `line` it is on, and its `edits`, each (first byte, end byte,
    new text) of the file."""

    file: str
    line: int
    what: str
    edits: tuple


@dataclass(frozen=True)
class Tried:
    """A break and what its build said (`how`: `CAUGHT`, `WARNED`, `NOTED`, `SILENT`, `UNUSED` or `STOPPED`), `by` which
    check."""

    broken: Break
    code: str
    how: str
    by: str = ""


def smaller_screws() -> dict[str, str]:
    """Each screw the catalog names, by its name -> the name of the next size down of the same standard."""
    named = [(name, item) for name, item in vars(catalog).items() if isinstance(item, catalog.Bolt)]
    out = {}
    for name, item in named:
        under = [(other.d, other_name) for other_name, other in named
                 if other.standard == item.standard and other.head == item.head and other.d < item.d]
        if under:
            out[name] = max(under)[1]
    return out


def _is_check(name: str) -> bool:
    """Whether a function of this name says what must hold rather than what is made: breaking a limit tests nothing."""
    return "check" in name or name in ("probes", "drawing", "sims")


def breaks(text: str, file: str = "") -> list[Break]:
    """Every break of a source `text`, in the order of its lines: nothing in an import, a check or a docstring."""
    tree, smaller = ast.parse(text), smaller_screws()
    raw = text.encode()
    starts = [0]
    for line in raw.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))

    def span(node) -> tuple[int, int]:
        return starts[node.lineno - 1] + node.col_offset, starts[node.end_lineno - 1] + node.end_col_offset

    imported = {(a.asname or a.name): a for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                and (node.module or "").startswith("aicad") for a in node.names}
    found = []

    def visit(node, made: bool) -> None:
        """`made`: inside a function that makes the part, so a whole statement of it can be left out."""
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if _is_check(node.name):
                return
            made = True
        if made and isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and _step(node.value):
            a, b = span(node)
            found.append(Break(file, node.lineno, f"without {ast.unparse(node.value.func)}(...)",
                               ((a, b, "pass" + "\n" * raw[a:b].count(b"\n")),)))
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult) and isinstance(node.right, ast.Name) \
                and isinstance(vars(units).get(node.right.id), units.Quantity):
            number = node.left.operand if isinstance(node.left, ast.UnaryOp) else node.left
            if isinstance(number, ast.Constant) and type(number.value) in (int, float) and number.value:
                for k in SCALES:
                    new = f"{number.value * k:.6g}"
                    found.append(Break(file, number.lineno, f"{number.value} {node.right.id} -> {new} {node.right.id}",
                                       ((*span(number), new),)))
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in imported:
            alias = imported[node.id]
            less = smaller.get(alias.name)
            if less is not None:
                also = () if less in imported else ((*span(alias), f"{ast.unparse(alias)}, {less}"),)
                found.append(Break(file, node.lineno, f"{alias.name} -> {less}", ((*span(node), less), *also)))
        for child in ast.iter_child_nodes(node):
            visit(child, made)

    visit(tree, False)
    return sorted(found, key=lambda b: (b.line, b.edits))


def _step(call: ast.Call) -> bool:
    """Whether a call standing alone is a step of making the design: not `super()`'s, nor an `allow`, whose loss only
    shows the warning it answers."""
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr != "allow" and not (isinstance(func.value, ast.Call) and
                                             ast.unparse(func.value.func) == "super")
    return isinstance(func, ast.Name) and func.id != "print"


def broken(text: str, one: Break) -> str:
    """`text` with the break made."""
    raw = text.encode()
    for a, b, new in sorted(one.edits, reverse=True):
        raw = raw[:a] + new.encode() + raw[b:]
    return raw.decode()


def sources(root: Path, target: str) -> list[str]:
    """The project's own files the part file `target` is made from: itself and what it imports, on and on."""
    found, queue = [], [target.rpartition(":")[0] or target]
    while queue:
        file = queue.pop(0)
        if file in found:
            continue
        found.append(file)
        for node in ast.walk(ast.parse((root / file).read_text())):
            for name in _modules(node, file):
                for path in (f"{name.replace('.', '/')}.py", f"{name.replace('.', '/')}/__init__.py"):
                    if name and (root / path).is_file():
                        queue.append(path)
    return found


def _modules(node, file: str) -> list[str]:
    """The modules an import statement may name, dotted from the project's root."""
    if isinstance(node, ast.Import):
        return [a.name for a in node.names]
    if not isinstance(node, ast.ImportFrom):
        return []
    above = list(Path(file).parts[:-node.level]) if node.level else []
    base = ".".join([*above, *([node.module] if node.module else [])])
    return [base, *(f"{base}.{a.name}" if base else a.name for a in node.names)]


def mutate(bench: Bench, count: int, seed: int, say=lambda tried: None) -> tuple[list[Tried], int]:
    """`count` breaks of the design, drawn by `seed` from every break there is, each built alone: them, and how many there
    were. `say` hears each as it is done."""
    texts = {file: (bench.root / file).read_text() for file in sources(bench.root, bench.target)}
    every = [b for file, text in texts.items() for b in breaks(text, file)]
    base, out = bench.passing(), []
    shape = bench.shape()
    chosen = random.Random(seed).sample(every, min(count, len(every)))
    for one in sorted(chosen, key=lambda b: (b.file, b.line, b.edits)):
        path = bench.root / one.file
        path.write_text(broken(texts[one.file], one))
        got = bench.build()
        same = got.state == PASSED and got.said == base.said and bench.shape() == shape
        path.write_text(texts[one.file])
        warned, noted = sorted(got.warnings - base.warnings), sorted(got.notes - base.notes)
        how, by = (CAUGHT, got.what) if got.state == FAILED else (STOPPED, got.what) if got.state == STOPPED else \
            (WARNED, warned[0]) if warned else (NOTED, noted[0]) if noted else (UNUSED if same else SILENT, "")
        out.append(Tried(one, texts[one.file].splitlines()[one.line - 1].strip(), how, by))
        say(out[-1])
    return out, len(every)


# --- fuzzing --------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Varied:
    """The values one parameter is tried at: `lo` to `hi` in `unit` (whole numbers only, for `whole`), or its
    `choices`; `base` its value in the design, as `-o` takes it."""

    name: str
    base: str
    lo: float = 0.0
    hi: float = 0.0
    unit: str = ""
    whole: bool = False
    choices: tuple = ()

    def at(self, share: float) -> str:
        """The value `share` (0 to 1) of the way through, as `-o` takes it."""
        if self.choices:
            return self.choices[min(int(share * len(self.choices)), len(self.choices) - 1)]
        value = self.lo + share * (self.hi - self.lo)
        return f"{round(value) if self.whole else float(f'{value:.6g}'):g}{self.unit}"

    def text(self) -> str:
        return f"{self.name} {', '.join(self.choices) if self.choices else f'{self.at(0)} to {self.at(1)}'}"


def said(value) -> str:
    """A parameter's value (`Bench.params`) as `-o` takes it."""
    if isinstance(value, dict):
        return f"{value['value']:g}{value['unit']}"
    return str(value).lower() if isinstance(value, bool) else str(value)


def ranges(params: dict, asked: list[tuple[str, str]]) -> tuple[list[Varied], list[str]]:
    """What fuzz varies: the parameters `asked` for (`("wall", "2mm..4mm")`, `("kind", "a,b")`, or `("wall", "")` for
    its own range), else every one that has a range of its own; and the names of those left alone. A number's own range
    is a fifth either way, at least one for a whole number; a switch's is both ways; a zero, a word and a part have
    none."""
    unknown = [name for name, _ in asked if name not in params]
    if unknown:
        raise TrialError(f"no parameter {', '.join(unknown)} (the design has {', '.join(params) or 'none'})")
    if asked:
        out = [_asked(name, params[name], text) if text else _own(name, params[name]) for name, text in asked]
        bare = [name for (name, _), r in zip(asked, out) if r is None]
        if bare:
            raise TrialError(f"{bare[0]} is {said(params[bare[0]])}, which gives no range: say one, "
                             f"--vary {bare[0]}=LOW..HIGH")
        return out, []
    own = {name: _own(name, value) for name, value in params.items()}
    return [r for r in own.values() if r is not None], [name for name, r in own.items() if r is None]


def _own(name: str, value) -> Varied | None:
    if isinstance(value, bool):
        return Varied(name, said(value), choices=("false", "true"))
    number, unit = (value["value"], value["unit"]) if isinstance(value, dict) and "unit" in value else (value, "")
    if type(number) not in (int, float) or not number or not math.isfinite(number):
        return None
    if type(number) is int:
        step = max(1, round(abs(number) * SPREAD))
        return Varied(name, said(value), number - step, number + step, unit, whole=True)
    lo, hi = sorted((number * (1 - SPREAD), number * (1 + SPREAD)))
    return Varied(name, said(value), lo, hi, unit)


def _asked(name: str, value, text: str) -> Varied:
    lo, dots, hi = text.partition("..")
    if not dots:
        return Varied(name, said(value), choices=tuple(v.strip() for v in text.split(",") if v.strip()))
    try:
        (low, unit), (high, end) = _number(lo), _number(hi)
    except ValueError:
        raise TrialError(f"--vary {name}={text}: a range is two numbers with their unit, {name}=2mm..4mm") from None
    if (unit or end) != (end or unit) or low > high:
        raise TrialError(f"--vary {name}={text}: give both ends in one unit, the lower first")
    return Varied(name, said(value), low, high, unit or end, whole=type(value) is int)


def _number(text: str) -> tuple[float, str]:
    text = text.strip()
    digits = len(text) - len(text.lstrip("+-0123456789.")) if text else 0
    return float(text[:digits]), text[digits:].strip()


def points(over: list[Varied], count: int, seed: int) -> list[dict]:
    """`count` sets of overrides: each parameter alone at each end of its range first, where designs break most, then
    all of them together at random."""
    rng = random.Random(seed)
    ends = [{r.name: r.at(share)} for r in over for share in ((k / max(1, len(r.choices) - 1) for k in
            range(len(r.choices))) if r.choices else (0.0, 1.0)) if r.at(share) != r.base]
    if len(ends) > count:
        ends = [ends[i] for i in sorted(rng.sample(range(len(ends)), count))]
    drawn = [{r.name: r.at(rng.random()) for r in over} for _ in range(count - len(ends))] if over else []
    return ends + drawn


@dataclass(frozen=True)
class Found:
    """One kind of failure (`what`, `why`; `state` `FAILED` or `STOPPED`), how many trials gave it (`times`), and the
    fewest overrides that still do (`at`)."""

    what: str
    why: str
    state: str
    times: int
    at: dict


def least(bench: Bench, at: dict, got: TrialBuild) -> dict:
    """`at` with each parameter put back to the design's own value that `got`'s failure does not need."""
    for name in list(at):
        fewer = {k: v for k, v in at.items() if k != name}
        if fewer:
            again = bench.build(fewer)
            if (again.state, again.what) == (got.state, got.what):
                at = fewer
    return at


def fuzz(bench: Bench, over: list[Varied], count: int, seed: int, say=lambda at, got: None) -> tuple[list[Found], int]:
    """The design built at `count` points of `over`: the kinds of failure found, most frequent first, and how many trials
    passed. `say` hears each trial as it is done."""
    bench.passing()
    seen: dict[tuple, list] = {}
    passed = 0
    for at in points(over, count, seed):
        got = bench.build(at)
        say(at, got)
        if got.state == PASSED:
            passed += 1
        else:
            seen.setdefault((got.state, got.what), []).append((at, got))
    found = []
    for (state, what), trials in seen.items():
        at, got = min(trials, key=lambda t: len(t[0]))
        found.append(Found(what, got.why, state, len(trials), least(bench, at, got) if state == FAILED else at))
    return sorted(found, key=lambda f: -f.times), passed


def trials_text() -> str:
    return HELP_TEXT


HELP_TEXT = """trying a finished design: aicad mutate and aicad fuzz

A build says the design passes its checks. These two say how much that is worth. Both are for a design that is done or
nearly (each trial is a build), not for every edit, and both work in a copy of the project: your files, cache and last
results stay as they are. The design must pass at the level first.

aicad mutate FILE [--count 20] [--seed 1] [--level fast]
  Would the checks notice a mistake? One small break at a time is made in the design's source (the part file and the
  project's own files it imports): a length 30% shorter or longer, a screw one size down, a step of the assembly left
  out. Nothing in a checks() is touched. Each is built:
    caught   the build fails; the check that caught it is named
    warned   it passes, with a warning the design does not have
    noted    it passes, with only a new info finding, which no build stops for: read it and say whether it is enough
    silent   the design changed and still passes. Either the change does no harm, or a check is missing: read the line
             and say which. A wall that may be 30% thinner without a word wants a min_wall or a holds_ok.
    unused   nothing changed: no body, parameter or check result (a default that every caller overrides)
    unknown  the build did not finish: neither caught nor silent
  Exits 0 once it has run: a silent break is a question, not a failure.

aicad fuzz FILE [--vary NAME[=LOW..HIGH | =A,B]] [--count 20] [--seed 1] [--level fast]
  Where does the design stop working? It is built at other values of its root part's parameters: each alone at both
  ends of its range, then all together at random. With no --vary, every number moves a fifth either way and every
  switch both ways; a zero, a word or a part is left alone and named (--vary x_travel=0mm..150mm gives one a range).
  Each kind of failure is shown once, with the fewest changed parameters that still give it, as an aicad build line to
  run. Exits 1 when any trial failed or did not finish.

--seed gives other trials; the same seed gives the same ones. --level heavy runs the exact checks and the analyses, and
takes as long as that many heavy builds. --timeout stops one build, not the run."""


__all__ = ["Bench", "Break", "Found", "TrialBuild", "Varied", "TrialError", "Tried", "breaks", "broken", "fuzz", "least",
           "mutate", "outcome", "points", "ranges", "said", "smaller_screws", "sources", "trials_text"]
