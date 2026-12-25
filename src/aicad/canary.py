"""The first machine made, against its design (`aicad canary`, `aicad help canary`).

- `sheet(result)` lists what to read on it and in what order (`aicad.core.foretold.STAGES`), each with the design's own
  number: the made parts' sizes and weights (`kernel.made_readings`), what each check that passed foretells
  (`CheckResult.foretells`, and a sweep's closest pair), and what the design asks for itself (`reading()` in its
  `checks()`). `written` is it as a TOML file, to be filled in by whoever takes the readings.
- `read` takes a filled-in sheet back and `judged` holds each reading against the numbers written then, before the machine
  was measured. A number changed afterwards is refused: a model tuned to its measurement says nothing.
- `Judged.why` says what a reading that is off says of the design: a part it rests on read wrong earlier, or was never read, or
  each was as designed, which leaves the model.

Nothing here fits the model to a reading. Pure Python: never imports OCP or `aicad.kernel` at module level."""
import datetime
import hashlib
import json
import math
import re
import tomllib
from collections import Counter
from dataclasses import astuple, dataclass, fields, replace
from pathlib import Path

from aicad.checks import PASS
from aicad.core.foretold import STAGES, Foretold, granted
from aicad.core.graph import ModelError
from aicad.core.part import Part, PartPattern
from aicad.core.units import Quantity, UnitError, in_unit, is_number, to_unit, unit_of, value_text
from aicad.diagnostics import ERROR
from aicad.errors import AicadError, caller_source
from aicad.fab.declare import PackRecord
from aicad.profile import PROJECT_FILE
from aicad.run_context import checking_part
from aicad.trials import sources

FORMAT = 1
ORDER = tuple(STAGES)
SURE = 4  # typical: an instrument is good to a quarter of what it must tell apart
UNTAKEN, AS_DESIGNED, HOLDS, OFF, UNSURE, FAILS = "not taken", "as designed", "holds", "off the model", "can't tell", "fails"
WRONG = (OFF, UNSURE, FAILS)  # what stops the next stage
_READING = re.compile(r"\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)\s*(.*?)\s*")
_NUMBERS = ("likely", "low", "high", "at_least", "at_most")
_FILE_FIELDS = {"of": "what", **{f.name: f.name for f in fields(Foretold) if f.name != "what"}}


class CanaryError(AicadError):
    """A sheet that cannot be written or read: a design that does not pass, a file that is no sheet, a reading in a wrong
    unit, a number of the design's that was changed."""

    code = "bad-request"


# --- what a design asks to be read ----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Asked(PackRecord):
    """`reading(...)`: what a design wants read on the machine that no check foretells."""

    foretold: Foretold | None = None


def reading(what: str, *, how: str, stage: str, expect=None, at_least=None, at_most=None, unit: str | None = None,
            parts=()) -> Asked:
    """Something to read on the first machine made (`aicad canary`) that no check foretells, in `checks()`:
    `yield reading("shaft run-out", how="a dial on the shaft, turned by hand", stage="by hand", at_most=0.01 * mm)`.
    `stage` is when: "parts", "together", "by hand", "loaded" or "running". Give what the design needs of it, `at_least` and
    `at_most`, or the range it should read in, `expect=(low, high)`, or both; `expect` as one value says only what is likely,
    so it goes with a need. They are quantities, or plain numbers with the `unit` they are in ("°C", "rpm", "" for a count).
    `parts` are those it rests on (default: this part and all in it), so a part that read wrong earlier is named as a cause.
    `bad-check-args` where one of these is missing or not so."""
    source, holder = caller_source(), checking_part.get()

    def bad(message: str) -> ModelError:
        return ModelError(f"reading({value_text(what)}): {message}", code="bad-check-args", source=source)
    if holder is None:
        raise bad("goes in checks(): yield it there")
    if not all(isinstance(t, str) and t.strip() for t in (what, how)):
        raise bad("what is read, and how=, are words: reading(\"shaft run-out\", how=\"a dial on it\", ...)")
    if stage not in STAGES:
        raise bad(f"stage= is one of {', '.join(map(repr, STAGES))}, got {value_text(stage)}")
    low, high = expect if isinstance(expect, (tuple, list)) and len(expect) == 2 else (expect, expect)
    given = [low, high, at_least, at_most]
    ranged = isinstance(expect, (tuple, list))
    if (at_least is None and at_most is None and not ranged) or all(v is None for v in given):
        raise bad("give at_least=, at_most= or a range, expect=(low, high): nothing says which reading would be wrong")
    if unit is None:
        dims = {v.dim for v in given if isinstance(v, Quantity)}
        if len(dims) != 1 or any(v is not None and not isinstance(v, Quantity) for v in given):
            raise bad("its values are quantities of one kind (0.01 * mm), or plain numbers with unit=")
        unit = unit_of(dims.pop())
    try:
        low, high, least, most = (None if v is None else in_unit(v, unit) if isinstance(v, Quantity) else v for v in given)
    except UnitError as err:
        raise bad(err.message) from None
    numbers = [v for v in (low, high, least, most) if v is not None]
    if not all(is_number(v) and math.isfinite(v) for v in numbers):
        raise bad("its values are numbers or quantities")
    if (low is not None and low > high) or (least is not None and most is not None and least > most):
        raise bad("the low end is over the high one")
    parts = tuple(parts) if isinstance(parts, (tuple, list)) else (parts,)
    if not all(isinstance(p, (Part, PartPattern)) for p in parts):
        raise bad("parts= are parts of this design (self.shaft)")
    return Asked(source, Foretold(
        f"{holder.path}: {what.strip()}", how.strip(), unit, stage, None if low is None else (low + high) / 2,
        low if ranged else None, high if ranged else None, least, most, tuple(p.path for p in parts) or (holder.path,)))


# --- the sheet ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CanaryRow:
    """One reading on a sheet: what the design `foretold`, and what was `got`, give or take `within`, as numbers of its unit
    (None: not taken)."""

    foretold: Foretold
    got: float | None = None
    within: float | None = None


@dataclass(frozen=True)
class CanarySheet:
    """A design's readings: its `target` as given, the check `level` they were foretold at, the day `written`, a digest of its
    `sources`, its `rows` in order, and `untried`, the checks that passed and no row tries, `name x count`."""

    target: str
    level: str
    written: str
    sources: str
    rows: tuple
    untried: tuple = ()


def sheet(result, target: str, root, level: str) -> CanarySheet:
    """The sheet of a build that passed, `CanaryError` for one that did not: a machine is not made from a design that
    fails its own checks."""
    from aicad.kernel.made_readings import made_readings  # they load the kernel
    from aicad.kernel.mass import nodes
    from aicad.kernel.measure import records_of

    if not result.passed:
        first = next((x.message for x in (*(d for d in result.diagnostics if d.level == ERROR and d.suppressed_reason is None),
                                          *(c for c in result.checks if not c.passed))), "")
        raise CanaryError(f"{target} does not pass at {level} as it stands (aicad build {target} --level {level}): mend it "
                          f"before you make it. {first}".rstrip())
    found, untried = made_readings(result.built, result.profile), Counter()
    for check in result.checks:
        if check.status != PASS:
            continue
        said = _of_check(check)
        found += said
        if not said:
            untried[re.match(r"[^\s(:]*", check.name).group() or check.name] += 1
    found += [r.foretold for node in nodes(result.built) for r in records_of(node) if isinstance(r, Asked)]
    seen, rows = Counter(), []
    for f in sorted(found, key=lambda f: ORDER.index(f.stage)):  # a stable sort: in each stage as the design says them
        f = replace(f, **{k: float(f"{v:.9g}") for k in _NUMBERS if (v := getattr(f, k)) is not None})
        seen[f.what] += 1
        rows.append(CanaryRow(f if seen[f.what] == 1 else replace(f, what=f"{f.what} ({seen[f.what]})")))
    return CanarySheet(target, level, datetime.date.today().isoformat(), digest_of(root, target), tuple(rows),
                 tuple(f"{name} x{n}" if n > 1 else name for name, n in sorted(untried.items())))


def _of_check(check) -> list:
    """What a passed `check` foretells: its own, resting on what it assumed, or a sweep's least clearance."""
    found = list(check.foretells)
    if not found and check.closest is not None:
        a, b, apart, at = check.closest
        found = [Foretold(check.name, f"move it by hand from end to end: nothing touches or binds. Then a feeler gauge between {a} "
                          f"and {b}, where they come closest ({at})", "mm", "by hand", float(apart.value), at_least=0.0,
                          parts=(a, b))]
    return [replace(_ranged(f), what=f.what if f.what.startswith(check.path) else f"{check.path}: {f.what}",
                    parts=f.parts or (check.path,), assumes=f.assumes or granted(check.inputs)) for f in found]


def _ranged(f: Foretold) -> Foretold:
    """`f` with no range where its two ends are one number: a check that was unsure of nothing, not one that is exact."""
    same = f.low is not None and f.high is not None and math.isclose(f.low, f.high, rel_tol=1e-6)
    return replace(f, low=None, high=None) if same and (f.at_least, f.at_most) != (None, None) else f


def digest_of(root, target: str) -> str:
    """A digest of the design's own source files and its project.toml."""
    root, digest = Path(root), hashlib.sha256()
    for file in sorted([*sources(root, target), PROJECT_FILE]):
        if (root / file).is_file():
            digest.update(f"{file}\0".encode() + (root / file).read_bytes() + b"\0")
    return digest.hexdigest()[:16]


def _digest(rows) -> str:
    """Of the design's numbers alone, never of the readings."""
    return hashlib.sha256(json.dumps([astuple(r.foretold) for r in rows]).encode()).hexdigest()[:16]


def needed(f: Foretold) -> float | None:
    """How good the instrument should be: a quarter of the least it has to tell apart, None where nothing says."""
    def span(a, b):
        return None if a is None or b is None else abs(b - a)
    widths = [span(f.low, f.high), span(f.at_least, f.at_most)]
    if widths == [None, None]:
        widths = [span(f.likely, f.at_least), span(f.likely, f.at_most)]
    return min((w / SURE for w in widths if w), default=None)


def number(x: float) -> str:
    """To seven figures: a size's last micron shows."""
    return f"{x:.7g}"


def foretold_text(f: Foretold) -> str:
    """`the design says 0.12 (0.08 to 0.2) mm and needs at most 0.25`."""
    said = []
    if f.likely is not None or f.low is not None or f.high is not None:
        ends = {(True, True): f"{number(f.low or 0)} to {number(f.high or 0)}", (True, False): f"{number(f.low or 0)} or more",
                (False, True): f"{number(f.high or 0)} or less", (False, False): ""}[f.low is not None, f.high is not None]
        likely = "" if f.likely is None else number(f.likely)
        said.append(f"says {f'{likely} ({ends})' if likely and ends else likely or ends} {f.unit}".rstrip())
    needs = [f"{word} {number(v)}" for word, v in (("at least", f.at_least), ("at most", f.at_most)) if v is not None]
    if needs:
        said.append(f"needs {' and '.join(needs)} {f.unit}".rstrip())
    return f"the design {' and '.join(said)}"


def written(sheet: CanarySheet) -> str:
    """`sheet` as the TOML file somebody fills in."""
    def line(key, value) -> str:
        return f"{key} = {json.dumps(list(value) if isinstance(value, tuple) else value, ensure_ascii=False)}"
    out = [f"# The first machine made from {sheet.target}, against its design (aicad help canary).",
           "# Take the readings in this order. For each, fill in got (\"0.12 mm\") and within, how far off your instrument may be",
           "# (\"0.01 mm\"). Leave one you did not take empty. Then: aicad canary THIS_FILE, as often as you like.",
           "# Stop where it says so: what comes later asks more of the machine. The other lines are the design's numbers, written",
           "# before anything was measured, and are not to be changed.", "",
           line("format", FORMAT), line("target", sheet.target), line("level", sheet.level), line("written", sheet.written),
           line("sources", sheet.sources), line("numbers", _digest(sheet.rows)), line("untried", sheet.untried)]
    stage = None
    for r in sheet.rows:
        f = r.foretold
        if f.stage != stage:
            stage = f.stage
            out += ["", "", f"# --- {stage}: {STAGES[stage]} ---"]
        good = needed(f)
        out += ["", "[[reading]]", *(line(key, getattr(f, name)) for key, name in _FILE_FIELDS.items()
                                     if getattr(f, name) not in (None, ())),
                "got = \"\"", "within = \"\"" + ("" if good is None else f"  # {good:.2g} {f.unit} or better".rstrip())]
    return "\n".join(out) + "\n"


def read(text: str) -> CanarySheet:
    """The sheet in `text`, as filled in."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        raise CanaryError(f"not a canary sheet: {err}") from None
    if data.get("format") != FORMAT or not isinstance(data.get("reading"), list):
        raise CanaryError("not a canary sheet, or one another version of aicad wrote: aicad canary FILE --out SHEET writes one")
    try:
        rows = tuple(_row(dict(r)) for r in data["reading"])
        found = CanarySheet(*(data[k] for k in ("target", "level", "written", "sources")), rows, tuple(data["untried"]))
    except (KeyError, TypeError) as err:
        raise CanaryError(f"the sheet has lost a line, or gained one it had not: {err}") from None
    if data.get("numbers") != _digest(rows):
        raise CanaryError("the design's numbers in this sheet are not the ones aicad wrote: a reading is held against what the "
                          "design said before it was taken. Put them back, or write a new sheet from the changed design")
    return found


def _row(data: dict) -> CanaryRow:
    got, within = (data.pop(k, "") for k in ("got", "within"))
    f = Foretold(**{_FILE_FIELDS.get(k, k): tuple(v) if isinstance(v, list) else v for k, v in data.items()})
    got, within = _figure(got, f, "got"), _figure(within, f, "within")
    if got is not None and within is None:
        raise CanaryError(f"{f.what}: say how far off the reading may be, within = \"0.01 {f.unit}\": without it nobody can tell "
                          f"a miss from the instrument's own error")
    if within is not None and within < 0:
        raise CanaryError(f"{f.what}: within is how far off it may be either way, 0 or more")
    return CanaryRow(f, got, within)


def _figure(said, f: Foretold, key: str) -> float | None:
    """What somebody wrote, as a number of the reading's unit; a bare number is in it already."""
    if isinstance(said, str) and not said.strip():
        return None
    match = _READING.fullmatch(said) if isinstance(said, str) else None
    value, unit = (float(match[1]), match[2]) if match else (float(said) if is_number(said) else math.nan, "")
    if not math.isfinite(value):
        raise CanaryError(f"{f.what}: {key} is a number with its unit, \"0.12 {f.unit}\", got {value_text(said)}")
    if unit in ("", f.unit):
        return value
    try:
        return to_unit(value, unit, f.unit)
    except UnitError as err:
        raise CanaryError(f"{f.what}: {key}: {err.message}") from None


# --- what the readings say ------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Judged:
    """What one `row` says: `how` (`AS_DESIGNED`: what the design needs, and in the range it gave;
    `HOLDS`: what it needs, where it gave no range; `OFF`: nothing it needs is missed, but it is outside its range; `UNSURE`:
    the instrument cannot say; `FAILS`: not what it needs; `UNTAKEN`), in `words`, and `why`, for one that is wrong."""

    row: CanaryRow
    how: str
    words: str = ""
    why: str = ""


def judged(rows) -> list:
    """Each of `rows` judged, in order."""
    out = []
    for r in rows:
        how, words = _held(r)
        out.append(Judged(r, how, words, _why(r, how, out, rows) if how in WRONG else ""))
    return out


def _side(low, high, least, most) -> str:
    """Whether a reading somewhere in `low` to `high` is in `least` to `most`: "in", "out", or "across" an end of it."""
    slack = 1e-9 * max(1.0, abs(low), abs(high))
    below = least is not None and low < least - slack, least is not None and high < least - slack
    above = most is not None and high > most + slack, most is not None and low > most + slack
    return "out" if below[1] or above[1] else "across" if below[0] or above[0] else "in"


def _held(r: CanaryRow) -> tuple:
    f = r.foretold
    if r.got is None:
        return UNTAKEN, ""
    low, high = r.got - r.within, r.got + r.within
    words = f"read {number(r.got)} ± {number(r.within)} {f.unit}".rstrip() + f"; {foretold_text(f)}"
    needs = _side(low, high, f.at_least, f.at_most)
    ranged = f.low is not None or f.high is not None
    model = _side(low, high, f.low, f.high)
    if needs == "out":
        return FAILS, words + (", and was not sure of it" if ranged and model != "out" else "")
    if needs == "across":
        ends = [abs(r.got - v) for v in (f.at_least, f.at_most) if v is not None]
        return UNSURE, f"{words}. The instrument's error reaches past what is needed: read it to {number(min(ends))} {f.unit} or " \
                       f"better" if min(ends) > 0 else f"{words}. It is right at the end of what is needed"
    if ranged and model == "out":
        return OFF, words
    return (AS_DESIGNED if ranged else HOLDS), words


def _shares(f: Foretold, g: Foretold) -> bool:
    """Whether two readings rest on a part in common, or one on a part of the other's."""
    return any(a == b or a.startswith(b + ".") or b.startswith(a + ".") for a in f.parts for b in g.parts)


def _why(r: CanaryRow, how: str, before: list, rows) -> str:
    """What a wrong reading says of the design: `before` is what was judged earlier, in the order taken."""
    f = r.foretold
    if how == UNSURE:
        return ""
    if f.stage == "parts":
        return "the part is not the one that was drawn: look at it (its material, a missing cut, how it was printed or machined) " \
               "before it goes on"
    earlier = [j for j in before if j.row.foretold.stage != f.stage and _shares(f, j.row.foretold)]
    wrong = [j.row.foretold.what for j in earlier if j.how in WRONG]
    if wrong:
        return f"something it rests on read wrong first, and may be all of it: {_listed(wrong)}"
    untaken = [j.row.foretold.what for j in earlier if j.how == UNTAKEN]
    if untaken:
        return f"the making and the model can't be told apart yet: first read {_listed(untaken)}"
    rests = f"It takes for granted: {_listed(f.assumes)}" if f.assumes else "It names nothing it takes for granted"
    if not earlier:
        return f"nothing it rests on was on this sheet to read first, so this may be the making or the model. {rests}"
    return f"everything read before it that it rests on is right, so look to the model, not the making. {rests}"


def _listed(names, most: int = 5) -> str:
    more = len(names) - most
    return "; ".join(names[:most]) + (f"; and {more} more" if more > 0 else "")


def next_up(found: list) -> tuple:
    """`(what is wrong, the readings to take next)`: those of the first stage with one untaken, none where an earlier stage
    has one wrong, since what comes later asks more of the machine."""
    stage = next((s for s in ORDER if any(j.how == UNTAKEN and j.row.foretold.stage == s for j in found)), None)
    wrong = [j for j in found if j.how in WRONG]
    if stage is None:
        return wrong, []
    if any(ORDER.index(j.row.foretold.stage) < ORDER.index(stage) for j in wrong):
        return wrong, []
    return wrong, [j for j in found if j.how == UNTAKEN and j.row.foretold.stage == stage]


def canary_text() -> str:
    return HELP_TEXT


HELP_TEXT = """the first machine made, against its design: aicad canary

A design that passes every check is right about a machine that is made as drawn and behaves as the model says. Nobody knows
either until one is made and measured. This says what to read on the first one, in what order, and what the readings say.

aicad canary FILE --out canary/first.toml [--level heavy]
  Builds the design, which must pass, and writes the sheet: a file with each reading, how to take it, the design's number for
  it and room for yours. It never writes over a file. What is on it:
    every made part's weight, and every diameter given a fit (self.fit)
    what the checks foretell: gap and apart, a sweep's closest pair, stiffness_ok's deflection, a limit() in each sim, and
      the temperatures, first modes and propellers of the kits that check them
    whatever the design asks for itself, in checks():
      yield reading("shaft run-out", how="a dial on the shaft, turned by hand", stage="by hand", at_most=0.01 * mm)
  The checks that passed and that no reading tries are named on it.
  The order is by what a mistake costs: parts on the bench, put together, moved by hand, loaded, running.

aicad canary canary/first.toml
  Reads the sheet as far as it is filled in; no build. Each reading, with your instrument's error on it, is
    as designed    what the design needs, and in the range it gave
    holds          what the design needs; it gave no range, so how far off is too far is yours to say
    off the model  outside the range the design gave, though it may still do
    can't tell     the instrument's error reaches past what is needed: read it better
    fails          not what the design needs
  One that is off says why, as far as the readings tell: a part it rests on read wrong earlier; or one was not read, so read
  that first; or they are all as designed, and then it is the model, and what the model took for granted is listed.
  While one is wrong it gives no reading of a later stage to take: do not power a machine whose parts are not right.
  Exits 0 only when every reading was taken and none is wrong: one not taken is never a pass.

Each reading is held against the numbers written before it was taken. aicad refuses a sheet whose numbers were changed, and
never fits the model to a reading: correct the design from what you learned, and write a new sheet for the next machine. It
says so when the design's files have changed since the sheet was written.

A range holds what a check is unsure of; a gap or a fit has none, only what is needed. A printed part's weight is
its walls, solid layers and infill as project.toml's [fdm] gives them: slice it so."""


__all__ = ["Asked", "CanaryError", "CanaryRow", "CanarySheet", "Judged", "canary_text", "digest_of", "foretold_text", "judged",
           "needed", "next_up", "read", "reading", "sheet", "written"]
