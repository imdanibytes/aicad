"""Part tests (spec §4.2): declarations a part yields from `checks()`, and
the `CheckResult`s they turn into (§4.3).

The helpers only record intent (and validate units): measuring happens in
`aicad.kernel.measure.run_checks`, on the evaluated and placed part tree.

    def checks(self):
        yield min_wall()                          # the profile's min wall
        yield no_interference(self.lid, self.body)
        yield screw_fits(M3_FLAT, 8 * mm, through=self.lid.screws, into=self.case.inserts)
        yield fits(self.pcb, inside=self.body, margin=1 * mm)
        yield gap(self.wheel.flange, self.rail.gauge, at_least=0.5 * mm, at_most=3 * mm)
        yield levels.check("board", self.pcb)     # a child spans its Stack level (L1)
        yield check("screw reach", self.reach >= 4 * mm, measured=self.reach, expected=">= 4mm")

Kits add their own declarations, made by their helpers and not exported from
`aicad`: `PartDistance` (`mech.meshes_ok`) and `RigidSweep` (`mech.turns_ok`), with
`check_part()` to validate a check's parts and `short_name()` to name it.
`HoleCheck` (M6a) is added for each check a spec-made `Holes` brings.
`Reach` (D1) is `reach(...)`'s, made by `aicad.access` and exported from `aicad`; `Shift` and `Moved` (D1) are a
straight-line motion and a set of parts at another position (`reach(..., at=)`, `mech.Slide`).
`ThreadsMate` (G2a) is `threads_mate(screw.thread, nut.tapped)`'s, made by `aicad.thread.mate` and exported from
`aicad` and `aicad.thread`.
`Rotate` and `Composed` (G2b) are a turn about a port's axis (`mech.Swing`) and motions in order; `combine` joins
several `Moved`s into one; `Swept` (G2b) is several sweeps checked as one (`mech.turns_ok(self, [slide_x, slide_y])`).
A passing check may warn (`CheckResult.warns`, an allowable code
the build adds as a warning) and an engineering check carries its record (`CheckResult.inputs`, `Input`s).

Pure Python: never imports OCP or `aicad.kernel`."""
import re
from dataclasses import dataclass, field, replace
from typing import ClassVar

from aicad.core.declaration import (_CHECKING, Check, Declaration, Measured, StackCheck, _not_a_tool,  # noqa: F401
                                    check_part, mass, moved, read_at, short_name, weighed)
from aicad.core.directions import DIRECTIONS
from aicad.core.graph import Feature, FeatureInstance, ModelError, Ref
from aicad.core.part import Part, PartPattern, Port, export_target
from aicad.core.relations import below
from aicad.core.units import Quantity, deg, g, mm, mm2, mm3, record_text, require, value_text
from aicad.diagnostics import filter_text, partial_text
from aicad.errors import AicadError, _plain, _text, call_args_message, caller_source
from aicad.levels import check_runs_at
from aicad.core.motions import (Composed, Moved, Planar, Roll, Rotate, Shift, Spin, combine,  # noqa: F401 (re-exported)
                                sum_shifts)




PASS = "pass"
FAIL = "fail"
STATUSES = (PASS, FAIL)


def check_of(name: str, ok: bool, measured=None, expected=None, fix: str | None = None,
             note: str | None = None) -> Check:
    """A kit's analytic check at the user's line (`yield from gb.checks()`)."""
    return Check(bool(ok), measured, expected, name=name, source=caller_source(), fix=fix, note=note)


def part_in_checks() -> "Part | None":
    """The part whose `checks()` is running, None outside one: what a kit's check reads the motions and parts of."""
    return _CHECKING.get()


def declared_by(part: Part) -> list:
    """The declarations `part`'s `checks()` yields, read and not run, for a check that asks what another part checks.
    One that fails keeps what it yielded before: the build reports it at its own part."""
    out, token = [], _CHECKING.set(part)
    try:
        made = part.checks()
        for d in () if made is None else [made] if isinstance(made, Declaration) else made:
            if isinstance(d, Declaration):
                out.append(d)
    except (Exception, SystemExit):  # noqa: BLE001
        pass
    finally:
        _CHECKING.reset(token)
    return out


def _undefined(measured: object) -> bool:
    """Whether `measured` (a Quantity, a number, or several of them) holds a NaN."""
    if isinstance(measured, (tuple, list)):
        return any(_undefined(m) for m in measured)
    value = measured.value if isinstance(measured, Quantity) else measured
    return isinstance(value, float) and value != value


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check. `path` is the part whose `checks()` declared
    it and `source` the `file.py:LINE` of the declaration. `measured` and
    `expected` may be Quantities (rendered with units by `to_dict()`) or
    strings. `code` is set when the check failed because of an error (the
    error's code, e.g. `encapsulation`); `location` is a world-space
    (x, y, z) point in mm for highlighting: the thinnest wall's midpoint,
    the steepest overhang's face, the closest point for `fits`, or the
    centroid of an overlap (none where nothing overlaps). The text form shows
    it in the checking part's own frame (`local_location`, L1) unless the
    message already says it."""

    name: str
    path: str
    status: str
    message: str
    measured: object = None
    expected: object = None
    source: str | None = None
    code: str | None = None
    location: tuple[float, float, float] | None = None
    # the ports a `gap` measured between, so they count as used (`unused-port`); not part of the reply
    ports: tuple = field(default=(), repr=False, compare=False)
    # L1: world points on the faces a failure is about (render --highlight diagnostics); not part of the reply
    marks: tuple = field(default=(), repr=False, compare=False)
    # plan item 14: a world polyline a failure runs along (a leak's way out, `fluid.passages_ok`), drawn by
    # render --highlight diagnostics; not part of the reply
    trail: tuple = field(default=(), repr=False, compare=False)
    # L1: `location` in the checking part's own frame, for the text form (failures say where); not part of the reply
    local_location: tuple | None = field(default=None, repr=False, compare=False)
    # G2b: a passing check that warns: the allowable code of the warning the build adds for it (`_build._verdicts`)
    warns: str | None = None
    # R2 (T10 I1): what that warning flags, so allow(code, on=) narrows it (a screw_fits' into= holes); set from the
    # declaration after the check runs or replays (`kernel.measure`), never cached; not part of the reply
    flags: frozenset = field(default=frozenset(), repr=False, compare=False)
    # G2b: an engineering check's record, its inputs (`Input`s) with their provenance and source
    inputs: tuple = ()
    # the wall time it took to measure (s), None when not timed (a card rule, a replayed verdict); for a slow build's
    # "slowest:" line (`slowest_text`); not part of the reply
    seconds: float | None = field(default=None, repr=False, compare=False)
    # check levels: the form it was measured at (`"fast"`, `"medium"`, `"heavy"`: a heavier form's result replayed
    # for a lighter run says its own), None for a card rule or a result made by hand
    level: str | None = field(default=None, compare=False)
    # W2 (#66.2): a passing sweep's closest pair, `(a, b, distance, at)`: the two parts' full paths, their least
    # distance (a Quantity, mm) and the pose it was read at (a sweep step's label, `"fold at 86.6deg"`); a pair allowed
    # into each other (`turns(allow=)`: a cutter and its spoilboard) is left out; None for any other result. `aicad build` prints a line per passing sweep from it (`diagnostics.closest_lines`)
    closest: tuple | None = None
    # what a person can read on the made machine to try this check (`aicad.core.foretold.Foretold`s): `aicad canary`'s;
    # not part of the reply
    foretells: tuple = field(default=(), repr=False, compare=False)
    # the measurement broke (a bug in aicad or a kit, memory run out), so this says nothing of the design: a failure,
    # never stored (`aicad.verdicts`), so the next build measures it again; not part of the reply
    broke: bool = field(default=False, repr=False, compare=False)

    def __post_init__(self):
        if self.status not in STATUSES:
            raise AicadError(
                f"check status must be one of {', '.join(STATUSES)}, got {value_text(self.status)}",
                path=self.path, code="bad-check",
            )
        if self.status == PASS and _undefined(self.measured):  # every comparison with NaN is False: no verdict (#69)
            object.__setattr__(self, "status", FAIL)
            object.__setattr__(self, "message", f"measured {_text(self.measured)}, not a number: nothing was verified")

    @property
    def passed(self) -> bool:
        return self.status == PASS

    def to_dict(self) -> dict:
        out = {
            "status": self.status,
            "name": self.name,
            "path": self.path,
            "source": self.source,
            "message": self.message,
            "measured": _plain(self.measured),
            "expected": _plain(self.expected),
            "code": self.code,
            "location": _plain(self.location),
        }
        if self.warns is not None:  # G2b: only when set, as a diagnostic's cause and detail
            out["warns"] = self.warns
        if self.inputs:
            out["inputs"] = [i.to_dict() for i in self.inputs]
        if self.level is not None:  # check levels: the form it was measured at
            out["level"] = self.level
        if self.closest is not None:  # W2 (#66.2): a passing sweep's closest pair
            a, b, distance, at = self.closest
            out["closest"] = {"a": a, "b": b, "distance": _plain(distance), "at": at}
        return out


@dataclass(frozen=True)
class Input:
    """One input of an engineering check's record (G2b spec §3): its `name`, `value` (a Quantity, a number or
    text), `provenance` ("measured" from the model, "derived" from measured and sourced inputs, "declared" by the
    user, "datasheet" or "typical") and `source`
    (where it comes from: a part's path, a catalogue's page)."""

    name: str
    value: object
    provenance: str
    source: str = ""

    def __str__(self) -> str:
        if isinstance(self.value, str):
            shown = self.value
        elif isinstance(self.value, Quantity):
            shown = record_text(self.value)  # three figures; to_dict() keeps every digit
        elif isinstance(self.value, float):
            shown = f"{self.value:.3g}"
        else:
            shown = value_text(self.value)
        return f"{self.name} = {shown} ({self.provenance}{': ' + self.source if self.source else ''})"

    def to_dict(self) -> dict:
        return {"name": self.name, "value": _plain(self.value), "provenance": self.provenance, "source": self.source}


# --- choosing checks by name: aicad build --only, --skip --------------------------------------------------------------

_LEADING = re.compile(r"[^\s(:]+")


def name_prefix(name: str) -> str:
    """The word a check's name starts with, as a refused `--only` lists them: `reach` of `reach(tray.screws)`,
    `holes` of `holes: under seat`, `nema_motor` of the card rule `nema_motor NEMA 23: ...`, `fits` of
    `check("fits the bed", ...)`."""
    m = _LEADING.match(name)
    return m.group() if m else name


@dataclass(frozen=True)
class CheckFilter:
    """Which checks a build runs, by name (`aicad build --only cables_ok,turns --skip reach`): a check or card rule
    runs when its name, or the function that declared it (`tip_ok(..., name="wood")` by `--only tip_ok`,
    `Declaration.function`), starts with one of `only` (any, when `only` is empty) and neither starts with any of
    `skip`, as written, case and all. With `refuse_unknown`, a prefix that starts no name nor function of the model's
    checks refuses them all (`unknown-check`, `refusal`): `aicad test` turns it off for each part file and refuses a
    prefix that starts none in any of them. `fail_fast` (`aicad build --fail-fast`, #62): the checks it keeps run
    cheapest first (by their last measured seconds) and stop at the first that fails, the rest not run. `on`
    (`aicad build --on engine.lubrication`, check levels): only the checks declared on those parts and below, by the
    checking part's path (full paths: the build resolves one given relative to the root, and refuses one that names
    no part, `unknown-path`)."""

    only: tuple[str, ...] = ()
    skip: tuple[str, ...] = ()
    refuse_unknown: bool = True
    fail_fast: bool = False
    on: tuple[str, ...] = ()

    @classmethod
    def of(cls, only=None, skip=None, *, refuse_unknown: bool = True, fail_fast: bool = False,
           on=None) -> "CheckFilter | None":
        """The filter of `build(only=, skip=, fail_fast=, on=)`, each prefix (or path) list a comma-separated string
        or a list of them; None when all are empty and not `fail_fast` (every check runs). An empty prefix, or one
        that is not a string, is `bad-check-args`."""
        chosen = {}
        for flag, given in (("only", only), ("skip", skip), ("on", on)):
            items = ([] if not given else given.split(",") if isinstance(given, str) else
                     list(given) if isinstance(given, (list, tuple)) else [given])
            if not all(isinstance(p, str) and p.strip() for p in items):
                raise AicadError(f"{flag}= takes check-name prefixes, a comma-separated string or a list of "
                                 f"non-empty strings, e.g. {flag}=\"cables_ok,turns\"; got {value_text(given)}",
                                 code="bad-check-args")
            chosen[flag] = tuple(dict.fromkeys(p.strip() for p in items))
        if not chosen["only"] and not chosen["skip"] and not chosen["on"] and not fail_fast:
            return None
        return cls(chosen["only"], chosen["skip"], refuse_unknown, bool(fail_fast), chosen["on"])

    def wants(self, name: str, function: str | None = None, path: str | None = None) -> bool:
        """Whether a check of `name`, declared by `function` (None: by its name alone) in the checks() of the part
        at `path` (None: anywhere), runs."""
        said = (name,) if not function else (name, function)
        return (not self.only or any(n.startswith(self.only) for n in said)) and \
            not any(n.startswith(self.skip) for n in said) and \
            (not self.on or path is None or any(path == p or path.startswith((p + ".", p + "[")) for p in self.on))

    def names(self, label: str) -> bool:
        """F1: whether one of `only`'s prefixes starts `label` (a check heavier than the run's level, `build_order`,
        runs when `--only` names it: `kernel.measure.run_checks`' `named`)."""
        return bool(self.only) and label.startswith(self.only)

    def text(self) -> str:
        """`--only cables_ok,turns --skip reach --on engine.lubrication --fail-fast`."""
        return filter_text(self.only, self.skip, self.fail_fast, self.on)

    def unknown(self, names, functions=()) -> list[str]:
        """`--only x` for each prefix that starts none of `names` nor of `functions` (their checks' functions), in the
        order given."""
        said = [*names, *(f for f in functions if f)]
        return [f"--{flag} {p}" for flag, given in (("only", self.only), ("skip", self.skip)) for p in given
                if not any(n.startswith(p) for n in said)]

    def refusal(self, names, where: str, functions=()) -> str | None:
        """The `unknown-check` message when a prefix starts no name of `names` (the checks and card rules of
        `where`) nor function of `functions` (the functions that declared them), naming the prefixes the names start
        with and the functions they don't; None when every prefix starts one."""
        names = list(names)
        unknown = self.unknown(names, functions)
        if not unknown:
            return None
        said = f"{unknown[0]} matches" if len(unknown) == 1 else f"{', '.join(unknown[:-1])} and {unknown[-1]} match"
        counts: dict[str, int] = {}
        for n in names:
            counts[name_prefix(n)] = counts.get(name_prefix(n), 0) + 1
        if not counts:
            return f"{said} no check of {where}: it has no checks or card rules; build without --only and --skip"
        listed = ", ".join(f"{p} ({counts[p]})" for p in sorted(counts))
        own = sorted({f for f in functions if f and f not in counts})  # the functions the prefixes don't say
        others = f", or the function a check is declared with: {', '.join(own)}" if own else ""
        return (f"{said} no check of {where}, whose check names start with: {listed}; give one of those prefixes"
                f"{others} (a build's --checks, MCP checks=\"all\", lists every check's full name)")


SLOW_BUILD = 60.0  # s: a build longer than this names its slowest check groups (probe FINDINGS quick fix 2)


SLOW_AT_FAST = 60.0  # s: a check longer than this at fast is named, with `runs_at=` to move it (check levels §3)


def slowest_of(seconds: float | None, checks, shown: int = 3, level: str | None = None) -> dict | None:
    """A slow build's record (`BuildResult.slowest`): `{"seconds", "groups": [{"prefix", "seconds"}], "hint"}`, the
    check groups by name prefix (`name_prefix`) that took a second or more, slowest first, at most `shown`, and the
    line the text form prints after its counts, `slowest: turns 120s, cables_ok 25s: aicad build --skip turns to
    iterate`; None for a build of `SLOW_BUILD` seconds or less, or with no timed check of a second or more."""
    if seconds is None or seconds <= SLOW_BUILD:
        return None
    groups: dict[str, float] = {}
    timed = [c for c in checks if getattr(c, "seconds", None) is not None]
    for c in timed:
        prefix = name_prefix(c.name)
        groups[prefix] = groups.get(prefix, 0.0) + c.seconds
    top = sorted(((p, s) for p, s in groups.items() if s >= 1.0), key=lambda t: -t[1])[:shown]
    if not top:
        return None
    hint = f"slowest: {', '.join(f'{p} {s:.0f}s' for p, s in top)}: aicad build --skip {top[0][0]} to iterate"
    slow = [c for c in timed if level in ("edit", "fast") and c.seconds > SLOW_AT_FAST]
    if slow:  # check levels: declared, never measured, so moved by hand; the slowest named
        worst = max(slow, key=lambda c: c.seconds)
        hint += (f"; {worst.name} took {worst.seconds:.0f}s at {level}: runs_at=\"heavy\" on its declaration runs it "
                 f"only at --level heavy")
    return {"seconds": round(seconds, 1), "groups": [{"prefix": p, "seconds": round(s, 1)} for p, s in top],
            "hint": hint}


@dataclass(frozen=True)
class Partial:
    """A filtered build's record (`BuildResult.partial`): its `filter`, the `run` checks that ran (card rules and a
    failed `checks()` counted as checks) of the `of` its model has, and the `names` of all of them (for `aicad
    test`'s refusal; not in the reply). A partial build is never ok: what did not run did not pass."""

    filter: CheckFilter
    run: int
    of: int
    names: tuple[str, ...] = field(default=(), repr=False, compare=False)
    functions: tuple = field(default=(), repr=False, compare=False)  # each name's check function, or None
    stopped: str | None = None  # `--fail-fast`: the failed check the run stopped at (None: it never stopped)

    def text(self) -> str:
        """`4 of 156 checks run (--only cables_ok)`, the counts line's."""
        return partial_text(self.to_dict(False))

    def to_dict(self, passed: bool) -> dict:
        """`{"only", "skip", "run", "of", "passed"}`: `passed` whether what ran passed, with no error; with
        `--fail-fast`, `"fail_fast": true` and `"stopped"`, the failed check it stopped at (or null)."""
        out = {"only": list(self.filter.only), "skip": list(self.filter.skip), "run": self.run, "of": self.of,
               "passed": passed}
        if self.filter.on:  # `--on`: the parts whose checks ran
            out["on"] = list(self.filter.on)
        if self.filter.fail_fast:
            out.update(fail_fast=True, stopped=self.stopped)
        return out


# --- declarations ----------------------------------------------------------------------


@dataclass(frozen=True)
class MinWall(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_min_wall")
    scope = "part"
    reads_world = False

    t: Quantity | None = None  # None: the profile's min_wall
    # a feature, pattern instance or face ref of the part, or a tuple of them: only walls both of whose faces are
    # theirs
    on: object = field(default=None, compare=False)

    def default_name(self) -> str:
        if self.on is None:
            return "min_wall"
        return f"min_wall on {', '.join(map(str, self.on)) if isinstance(self.on, tuple) else self.on}"

    def depends_on(self, declared: list) -> list:
        """The narrowed `min_wall`s (`on=`) of the same checks(): a wall one of them claims is theirs."""
        return [d for d in declared if isinstance(d, MinWall) and d.on is not None]


@dataclass(frozen=True)
class MaxOverhang(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_max_overhang")
    scope = "part"

    a: Quantity | None = None  # None: the profile's max_overhang

    def default_name(self) -> str:
        return "max_overhang"


@dataclass(frozen=True, eq=False)
class Refused(Declaration):
    """A check refused at its line while checks() ran (`declares`): measured, it is that check's failure
    (its `error`'s code, message and line), and the checks after it still run."""

    measured_by = Measured("aicad.kernel.measure:run_refused", guarded=False)
    scope = "part"

    error: AicadError | None = field(default=None, compare=False)
    what: str = ""

    def default_name(self) -> str:
        return self.what


def declares(fn=None, *, many: bool = False):
    """A check function whose refusal at its line, while a part's checks() run, is that check's failure (a `Refused`)
    rather than the end of checks() (`screw_fits(into=[...])` stopped the 157 checks after it).
    Called anywhere else, it raises as before. `many`: it returns a tuple of declarations (`yield from` takes it), so a
    refusal is a tuple of one. A declared check returns, never yields: a generator's refusal would be raised inside the
    caller's `yield from`, past this wrapper (`belt_ok`); so a generator function declared `many` (a gear
    spec's `.checks()`) has its checks gathered into a tuple here, where its refusal is caught."""
    import functools
    import inspect

    if fn is None:
        return lambda f: declares(f, many=many)

    def tagged(made, runs_at):  # each declaration knows the function that declared it (the outermost wins)
        for d in (made if isinstance(made, tuple) else (made,)):
            if isinstance(d, Declaration) and not isinstance(d, Check):  # a check()'s name is all of it
                object.__setattr__(d, "function", fn.__name__)
        return moved(made, runs_at)  # check levels: where the call moved it

    @functools.wraps(fn)
    def declare(*args, **kwargs):
        try:
            runs_at = check_runs_at(kwargs.pop("runs_at", None))
            try:
                made = fn(*args, **kwargs)
            except TypeError as err:  # Python refused the call's arguments (`no_interference(self)`): said as one
                said = call_args_message(err, fn)
                if said is None:
                    raise
                raise ModelError(said, code="bad-check-args", source=caller_source()) from None
            return tagged(tuple(made) if many and inspect.isgenerator(made) else made, runs_at)
        except AicadError as err:
            if _CHECKING.get() is None or not getattr(err, "code", None):
                raise
            name = kwargs.get("name")
            refused = Refused(error=err, what=fn.__qualname__, name=name if isinstance(name, str) else None,
                              source=err.source, function=fn.__name__)
            return (refused,) if many else refused

    declare.__declares__ = True
    return declare


@dataclass(frozen=True, eq=False)
class NoInterference(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_no_interference", names="aicad.kernel.measure:name_pair")
    scope = "joint"
    reads_world = False

    a: Part = None
    b: Part = None
    allow: Quantity | None = None  # M6a: the overlap volume that still passes (no_interference(allow=))

    def default_name(self) -> str:
        return f"no_interference({short_name(self.a)}, {short_name(self.b)})"

    def depends_on(self, declared: list) -> list:
        """The `threads_mate`s of the same checks(): a passing one names the turn a failing screw-nut overlap wants."""
        return [d for d in declared if isinstance(d, ThreadsMate)]


@dataclass(frozen=True)
class Apart(Declaration):
    """`apart(a, b, at_least)` (the bicycle: a tire inside its stays): the smallest distance between two placed
    parts' bodies (`kernel.measure.run_apart`)."""

    measured_by = Measured("aicad.kernel.measure:run_apart", names="aicad.kernel.measure:name_pair")
    scope = "joint"
    reads_world = False

    a: Part = None
    b: Part = None
    at_least: Quantity | None = None

    def default_name(self) -> str:
        return f"apart({short_name(self.a)}, {short_name(self.b)})"


@dataclass(frozen=True, eq=False)
class Fits(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_fits", names="aicad.kernel.measure:name_fits")
    scope = "joint"
    reads_world = False

    x: Part = None
    inside: Part = None
    margin: Quantity = 0 * mm
    open: tuple[str, ...] = ()

    def default_name(self) -> str:
        return f"fits({short_name(self.x)}, {short_name(self.inside)})"


def face_name(face: "Port | Ref") -> str:
    """A gap end as its check's name shows it: `wheelset.left_flange`, `lug.top`, `mark` (a datum of its own, L1)."""
    from aicad.core.datums import Datum

    if isinstance(face, Port):
        return f"{short_name(face.owner)}.{face.name}"
    node = face if isinstance(face, Datum) else face.node  # a face ref's or a datum instance's node: its feature
    prefix = f"{node.owner.path}."
    text = str(face)
    return text[len(prefix):] if text.startswith(prefix) else text


@dataclass(frozen=True, eq=False)
class Gap(Declaration):
    measured_by = Measured("aicad.kernel.measure.at_pose:run_gap", names="aicad.kernel.access:name_position")
    scope = "joint"
    reads_world = False

    a: "Port | Ref" = None
    b: "Port | Ref" = None
    at_least: Quantity | None = None
    at_most: Quantity | None = None
    nearest: bool = False
    at: Moved | None = None

    def default_name(self) -> str:
        at = "" if self.at is None else f" at {self.at.label}"
        return f"gap({face_name(self.a)}, {face_name(self.b)}){at}"


@dataclass(frozen=True, eq=False)
class Smooth(Declaration):
    """`smooth(a, b, level, angle=, jump=)` (the mouse): two face sets meet tangent (G1), and at G2 with the same
    curvature across their shared edges (`kernel.measure._smooth`, `kernel.surfaces.continuity`)."""

    measured_by = Measured("aicad.kernel.measure:run_smooth")
    scope = "joint"

    a: "Port | Ref" = None
    b: "Port | Ref" = None
    level: str = "G1"
    angle: Quantity | None = None
    jump: float | None = None

    def default_name(self) -> str:
        return f"smooth({face_name(self.a)}, {face_name(self.b)}, {self.level})"


@dataclass(frozen=True, eq=False)
class PartDistance(Declaration):
    """A kit's check (G1, `mech.meshes_ok`; not exported): the smallest distance
    between each unit of `a` and each of `b` (direct children; a pattern's
    instances), as placed, is `expected` within `tol`, else failed with
    `code`, its message ending in `fix`. A pair that touches must part
    under a shift of `slack` along the line of their origins, as
    `RigidSweep`'s does, else it overlaps and fails: at an expected 0mm (gears
    at zero backlash), touching and a misphased tooth both measure 0.
    `slack_along` (G2a), a direction in b's own frame, shifts b along it
    instead: a rack's pitch-line normal (0, 1, 0), since the line between a
    pinion's origin and a rack's runs mostly along the rack."""

    measured_by = Measured("aicad.kernel.measure:run_part_distance", names="aicad.kernel.measure:name_pair")
    scope = "joint"
    reads_world = False

    a: object = None
    b: object = None
    expected: Quantity | None = None
    tol: Quantity | None = None
    slack: Quantity = 0 * mm
    slack_along: tuple | None = None
    code: str = ""
    fix: str = ""

    def default_name(self) -> str:
        return f"distance({short_name(self.a)}, {short_name(self.b)})"



@dataclass(frozen=True, eq=False)
class RigidSweep(Declaration):
    """A kit's check (G1, `mech.turns_ok`; not exported): at each step,
    `(label, ((unit, motion), ...))`, those units of direct children move
    rigidly: a motion `(turn_deg, du_mm, dv_mm)` turns the unit about the
    checking part's z axis through its origin, then shifts it in its xy
    plane (G1); a `Spin` moves it in its own frame (G2a). Every unit of
    each pair in `pairs` must stay more than `clear` apart (touching is a
    clash, and no boolean is run: OCCT-039). The first clashing step fails
    with `code`.

    `slack` (G1 carry) forgives a pair that touches only
    within the solids' own error: one that a shift of `slack`, either way
    along the line through the two units' origins, moves more than `clear`
    apart. Gears built at zero backlash touch, their splines overlapping by
    about 3µm; a misphased tooth overlaps by far more. 0mm forgives nothing.
    `slack_along` (G2a), one item per pair of `pairs` (missing: None),
    gives a pair's b a direction in its own frame to shift along instead
    of that line: a rack's pitch-line normal (0, 1, 0).

    `engaged` (G2a), one item per pair (missing: None, no bound), is the
    farthest apart that pair may be at any step: two gears that must stay in
    mesh. A sample beyond it fails with `apart_code`, its message ending in
    `apart_fix` (a pinion run off its rack's end, a wheel placed off its
    worm): without it a sweep of parted gears would pass.

    `between`, `ts` and `stroke` (D1): a continuous straight-line sweep;
    `between(t)` gives the step `(label, motions)` at t in [0, 1], `ts`
    each step's t, `stroke` the most any unit moves over the whole sweep
    (mm); the kernel bisects between steps by the 1-Lipschitz bound of a
    translation (pairs whose units only translate). A failure with no
    `code` is a plain failed check (a stroke's).

    `belts` (G2b): child `mech.Belt`s whose bands the kernel re-solves at
    every step and every bisection probe from that step's moves
    (`kits.mech.kernel.belts.solve_belt`), never moved rigidly; an open one whose
    length a step would change (a clamp run into or past its wrap) fails
    the stroke there. A pair with a band bisects with the doubled bound:
    for a span parallel to the slide (`belt_ok`'s rule) its points move no
    faster than its ends; a span across it swings its tangent point round
    its wrap at r/L of the clamp's speed across it, which the doubling
    covers while the span is longer than about r·sinθ/2 (θ its angle to
    the slide), a few mm at most on a GT2 pulley.

    `resolve` and `belt_links` (G2b fix round 1): a belt train's stroke,
    whose direction only the evaluated layout shows: `belt_links` holds
    `(belt, pulley, slide's moving parts, slide's direction, slide's part)`
    per belt link, and the kernel measures each link's sign
    (`kits.mech.kernel.belts.belt_direction`: +1 when a + turn of the pulley moves
    the slide's part along its direction) and runs `resolve({part: sign})`,
    the stroke built with it, naming the direction in its message.

    `named`: the parts the user named (a pair's two, a
    planetary's sun, planets and ring, `also=`'s), which the kernel resolves
    as any check's named part (exported up to a direct child, else
    `encapsulation`) before the sweep; the units a sweep moves and keeps
    still for its motion are its own, read without the export rule."""

    measured_by = Measured("aicad.kernel.measure:run_rigid_sweep", names="aicad.kernel.measure:name_sweep")
    scope = "assembly"
    # check levels: fast reads the poses at t = 0, `rest_t` and 1 (a gear's samples: its first and last), medium 12 of
    # its steps (all when fewer), heavy the certified sweep (`kernel.measure.grid._rigid_sweep`)
    levels = ("fast", "medium", "heavy")

    steps: tuple = ()
    pairs: tuple = ()
    clear: Quantity = 1e-6 * mm
    slack: Quantity = 0 * mm
    slack_along: tuple = ()
    engaged: tuple = ()
    code: str = ""
    fix: str = ""
    apart_code: str = ""
    apart_fix: str = ""
    between: object = field(default=None, compare=False)
    ts: tuple = ()
    stroke: float = 0.0
    belts: tuple = ()  # child mech.Belts re-solved at every step and probe (their bands deform)
    belt_links: tuple = ()  # G2b fix round 1: (belt, pulley, moving, along, part) per belt link, for `resolve`
    resolve: object = field(default=None, compare=False)  # G2b fix round 1: {slide part: sign} -> the RigidSweep
    # G2b: (about port, span deg, moving units): the kernel bounds the bisection by r·dθ; a nested sweep's fourth (E1
    # (e)): each unit's fixed motion inside the swing (or None), r read where that puts it; a mixed line's fifth: the
    # units held still along it (rate 0, the kernel bounding each pair by its own units' rates)
    swing: tuple | None = None
    followers: tuple = ()  # G2b: mech.Followers solved at every step against what they ride on
    # a box of slides (`mech.checks._Grid`; G2b's rectangle, R1's N slides): the kernel sweeps each pair along
    # each slide of its class in turn, on lines of the others it picks from the pair's boxes, slides along one line as
    # one axis, their relative travel; `steps` is then empty
    grid: object = field(default=None, compare=False)
    named: tuple = ()  # the parts the user named, resolved with the export rule before the sweep
    allow: tuple = ()  # R1: (cutter, part, depth mm) pairs: the cutter may enter the part so deep along its tip
    # the belts and cables a slide of this sweep bends, named as re-solved in its pass (a cable it
    # carries whole, or one only in a pair with what it moves, is not); None: every one of `belts`
    bent: tuple | None = None
    # the parts whose clash `fix` is for (a train's members: its "place every member at train.poses"), empty for all;
    # a clash of any other pair (an also= pair, a carried part) gets a plain touching-parts fix
    fix_for: tuple = ()
    # W3 (Decision 24): the pairs of a limit switch's actuator (`aicad.kits.devices.SwitchActuator`) and a unit moving
    # relative to it, set apart from `pairs`: the kernel passes them as pressed by design when a `mech.trips_ok` in the
    # same checks() names the switch, else sweeps them as any pair (its case is never set apart)
    pressed: tuple = ()
    # the one `mech.Slide` (or slides moved as one axis) the sweep moves along, None for a grid of
    # several or a motion that is no slide's: a `trips` owns a pressed pair only on a sweep along its own slide
    slide: object = field(default=None, compare=False)
    # B1 (sweep speed): every unit's motion between two of `ts` is a translation affine in t (a slide's stroke, a
    # box's line), so the kernel may prove a rigid pair apart over an interval by its faces' boxes swept between the
    # ends (`kernel.measure._swept_gap`) before bisecting it
    straight: bool = False
    # the folding chair (`mech.Linkage`): every motion a `Planar` about one normal, `(origin, normal, frame, ((units,
    # w, s), ...))`: each link's units turn at most w (rad) and their frame moves at most s (mm) per unit of t, so the
    # kernel bounds the bisection by w·reach + s; and a pair whose extents along the normal never overlap is apart.
    # A nested sweep's (E1 (e)): a link's entry may hold a fourth, each unit's fixed motion inside it (or None), its
    # reach read where that puts it; and a fifth, False, when a unit moves off its layer (no pair proved apart so).
    # The kernel bounds each pair by its own units' rates (w·its reach + s, summed); a mixed line adds an entry
    # `(held units, 0, 0)` for the units the other coordinates hold still along it
    planar: tuple | None = None
    # one motion state (W2 spec §2.3): a tied family's line whose bodies do not all turn in one plane (a cam square to
    # the crank, a slide tied to a turn), `((units, axis, w, s, before), ...)`, one entry per body: its units turn at
    # most w (rad over the line) about `axis` (a port, as `swing`'s about, or `(origin, normal, frame)`, as `planar`'s;
    # None where w is 0) and their axis point moves at most s (mm); `before` each unit's fixed motion inside the line
    # (or None), its reach read where that puts it. The kernel bounds each unit by w x its box's farthest corner from
    # its own axis + s (`kernel.measure.sweep._turning_stroke`) and each pair by its two units' (`_pair_scale`); the
    # units the other coordinates hold still are an entry of w = s = 0
    turning: tuple | None = None
    # one motion state: the ties of the family the line moves (`Mech.ties_text`: "with intake cams at 0.5x + -20deg"),
    # named once at the end of its pass; "" for a motion with none
    tied: str = ""
    # the indices into `pairs` of pairs that bear on each other by design at one pose (`mech.Linkage(rides=)`: a stop
    # and the rail it bears on): each is swept as any pair but where it touches in the run of samples at an end of the
    # range (its bearing pose), and the interval next to that run, which no bisection reads
    bears: tuple = ()
    # check levels: the t in [0, 1] of the pose the parts are built at (the rest pose), which fast reads besides the
    # ends; None when the builder does not say (a gear's samples start at it: fast reads the first)
    rest_t: float | None = None
    # what its motions are joined by, `(reading, motion)` each: the kernel function (by name) that holds the motion's
    # joints as built, and the motion (a linkage's pins: `mech`'s `pin_seats.held`)
    joints: tuple = ()

    def joined(self, joints: tuple) -> "RigidSweep":
        return replace(self, joints=joints)

    @property
    def reads_world(self) -> bool:
        """A follower rises against gravity (`kernel.measure.sweep`); any other sweep stays in its own assembly."""
        return bool(self.followers)

    def default_name(self) -> str:
        return "sweep"

    def depends_on(self, declared: list) -> list:
        """What settles its pressed pairs among the same checks() (W3: a trips that names the pair's switch)."""
        return [d for d in declared if d.settles_pressed]

    def unpressed(self) -> "RigidSweep":
        """Itself with its pressed pairs swept as any pair."""
        return replace(self, pairs=(*self.pairs, *self.pressed), pressed=())


@dataclass(frozen=True, eq=False)
class Swept(Declaration):
    """Several sweeps checked as one (G2b, `mech.turns_ok(self, [slide_x, slide_y])`): each pair along the motion it
    has relative to the other (one slide's line, or, moved by both, its own lines over the rectangle: `RigidSweep.grid`);
    the first failure, else one pass."""

    measured_by = Measured("aicad.kernel.measure:run_swept", names="aicad.kernel.measure:name_sweep")
    scope = "assembly"
    levels = ("fast", "medium", "heavy")  # each of its sweeps at the form (`RigidSweep.levels`)

    sweeps: tuple = ()
    what: tuple = ()  # each sweep's words ("along carriage", "over the rectangle")
    named: tuple = ()  # the parts the user named (`also=`'s), as `RigidSweep.named`
    allow: tuple = ()  # R1: `RigidSweep.allow`, which each of its sweeps carries too (named once in its pass)
    joints: tuple = ()  # as `RigidSweep.joints`
    # E1 (e): a mixed list's words before its lines' passes, what the lines prove together; set on the instance by
    # `kits.mech.sweep_build.mixed` (`with_lead`), not a field, so the declarations' fingerprints are as before
    lead: ClassVar[str] = ""

    def with_lead(self, lead: str) -> "Swept":
        object.__setattr__(self, "lead", lead)
        return self

    def joined(self, joints: tuple) -> "Swept":
        return replace(self, joints=joints).with_lead(self.lead)

    @property
    def reads_world(self) -> bool:
        return any(s.reads_world for s in self.sweeps)

    def default_name(self) -> str:
        return "sweep"

    def depends_on(self, declared: list) -> list:
        """What settles its pressed pairs among the same checks() (W3: a trips that names the pair's switch)."""
        return [d for d in declared if d.settles_pressed]

    def unpressed(self) -> "Swept":
        """Itself with its sweeps' pressed pairs swept as any pair."""
        return replace(self, sweeps=tuple(s.unpressed() for s in self.sweeps)).with_lead(self.lead)


@dataclass(frozen=True, eq=False)
class ThreadsMate(Declaration):
    """`threads_mate(screw, nut)`'s declaration (G2a spec §2.3, `aicad.thread.mate`): a `Thread` of one direct
    child and a tapped `Holes` of another, measured on the placed assembly (`kernel.thread_checks`)."""

    measured_by = Measured("aicad.kernel.measure:run_threads_mate")
    scope = "joint"
    reads_world = False

    screw: object = None
    nut: object = None
    engagement: Quantity | None = None  # the least axial engagement, where a strength check sets it (else 0.8·d)

    def default_name(self) -> str:
        return f"threads_mate({_feature_name(self.screw)}, {_feature_name(self.nut)})"


def _feature_name(feature) -> str:
    """`screw.thread`: a child part's feature by the child's own name (`short_name`) and the feature's."""
    return f"{short_name(feature.owner)}.{feature.name}"


@dataclass(frozen=True, eq=False)
class HoleCheck(Declaration):
    """A spec-made `Holes`' own check (M6a spec §4; not exported): `kind` one of its spec's `CheckSpec` kinds
    (`insert wall`, `pilot wall`, `under seat`, `panel`), added to its part's checks automatically
    (`aicad.hole.checks.auto_checks`) and named `<feature>: <kind>`."""

    measured_by = Measured("aicad.hole.kernel.hole_checks:run_hole_check")
    scope = "part"

    holes: object = None
    kind: str = ""

    def default_name(self) -> str:
        return f"{self.holes.name}: {self.kind}"


@dataclass(frozen=True, eq=False)
class Reach(Declaration):
    """`reach(...)`'s declaration (D1 spec §3, `aicad.access`): `targets` the holes (a `hole.clearance` Holes of a
    direct child) and ports (a direct child's frame port carrying a screw as its hardware) whose screws are driven;
    `tool` (None: by each screw); `room` (mm, or None: the tool's own); `at` a `Moved`, or None as placed, or an
    `AnyOf` (E1: each screw reachable in one of its positions at least); `without` the children left out of the
    tool's way (E1: a cover off; never a target's own holder), in the order they come off (R2: each one's own
    screws reached and its straight way out verified, `kernel.states`); `out` the directions declared for some of
    them; `empty` the Holes no screw is in at that step (a spoilboard's clamp grid: never a part's fastening screws);
    `cables` whether the cables are in the tool's way (False: fitted last and pushed aside, left out).
    Measured on the placed assembly (`kernel.access`)."""

    measured_by = Measured("aicad.kernel.access:run_reach", names="aicad.kernel.access:name_position")
    scope = "assembly"
    # check levels: fast reads each screw's first tool piece straight in (`kernel.access.fast_reach`); heavy the
    # whole approach (the hand, a ball-end key's tilts, the fixes, the `without=` state verified)
    levels = ("fast", "heavy")

    targets: tuple = ()
    tool: object = None
    room: float | None = None
    at: object = None
    without: tuple = ()  # E1: the parts left out of the tool's way (a cover off)
    desk: bool = True  # A1: the plane under the feet is solid (False: a screw driven at the bench)
    cables: bool = False  # the cables in the tool's way (False: they go in last, left out)
    out: tuple = ()  # R2: ((part, unit vector in the checking assembly's axes), ...): how a part left out comes off
    empty: tuple = ()  # R2 H2: Holes no screw is in at this step (a clamp grid): never a part's fastening screws

    def default_name(self) -> str:
        names = ", ".join(_feature_name(t) if not isinstance(t, Port) else f"{short_name(t.owner)}.{t.name}"
                          for t in self.targets)
        off = f" without {', '.join(short_name(p) for p in self.without)}" if self.without else ""
        bench = "" if self.desk else " at the bench"  # A1: desk=False
        wired = " with cables" if self.cables else ""
        return f"reach({names})" + (f" at {self.at.label}" if self.at is not None else "") + off + bench + wired



@declares
def min_wall(t: Quantity | None = None, *, on: object = None, name: str | None = None) -> MinWall:
    """Every wall of this part (and its children) is at least `t` thick;
    `None` uses the profile's `min_wall`. Walls are read as the `thin-wall`
    lint reads them: opposite flat faces, and any two faces facing away from
    each other across material (outward normals within 30deg of opposite),
    read by rays from every face: a pin, a tube's wall, a hole's sliver to an
    edge, a knife edge (0mm where its two faces meet, under 30deg).

    `on` (friction 42) narrows it to the walls both of whose
    faces are one feature's, pattern instance's or face ref's of this part, or, given a list, each face one of
    theirs (the wall between a pocket and a screw's pilot beside it: `on=[self.pilots, self.pocket]`)
    (each face read by the feature latest in the timeline among its tags):
    a standard's deliberately thin lip, `min_wall(0.7*mm, on=self.lip)`.
    A plain `min_wall()` of the same part then leaves those walls to it. A
    lip stood flush on a wall's inner face merges with that face, yet the
    wall under it (the body's outer face to the merged face) is not the
    lip's and stays with the plain check. The `thin-wall` lint narrows the
    same way, wall for wall: `self.allow("thin-wall", on=self.lip,
    reason=...)`. With `on`, a check that finds no wall of its own fails
    (`nothing was measured on ...`): a check that measured nothing proves
    nothing."""
    source = caller_source()
    if t is not None:
        require(t, "length", "min_wall t", source)
    if on is not None:
        targets = tuple(on) if isinstance(on, (list, tuple)) else (on,)
        if not targets or any(not isinstance(x, (Feature, FeatureInstance, Ref)) or isinstance(x, Port)
                              for x in targets):
            raise ModelError(f"min_wall(on=...) takes a feature, a pattern instance or a face ref of this part, or a "
                             f"list of them, got {value_text(on)}", code="bad-check-args", source=source)
        on = targets if isinstance(on, (list, tuple)) else on
    return MinWall(t, on=on, name=name, source=source)


@declares
def max_overhang(a: Quantity | None = None, *, name: str | None = None) -> MaxOverhang:
    """No face of this part (and its children) overhangs more than `a` from
    vertical; `None` uses the profile's `max_overhang`. Heuristic, as the
    `potential-overhang` lint."""
    source = caller_source()
    if a is not None:
        require(a, "angle", "max_overhang a", source)
    return MaxOverhang(a, name=name, source=source)


@declares
def no_interference(a: Part, b: Part, *more: Part, allow: Quantity | None = None,
                    name: str | None = None) -> "NoInterference | tuple":
    """Direct children `a` and `b`, as placed, share no volume (touching is fine), or, with `allow` (a volume,
    `8*mm3`), at most that much: an intended overlap, a machined press fit, passes without deleting the check. The
    measured overlap is always reported. Either may be an `Assembly` (all its bodies), a part pattern
    (`self.posts`: every instance against the other side; a pattern against itself checks each pair of its
    instances) or a `Tool`, whose envelope is checked (a lid clear of a plug's: `no_interference(self.lid,
    self.plug)`; round 2 revisions). A printed press bore (`hole.bore(..., fit="press")`) is never smaller than
    its shaft, so it needs no `allow` (M6a). Three or more parts (`no_interference(*self.panels)`) are each pair of
    them, a declaration a pair (yielded as one: `yield no_interference(a, b, c)`), `name` suffixed with the pair's.
    The `parts-overlap` lint already looks at every pair in the tree; this makes a pair a check that fails."""
    source = caller_source()
    if allow is not None:
        allow = require(allow, "volume", "no_interference allow", source)
        if allow.value < 0:
            raise ModelError(f"no_interference allow is an overlap volume, 0mm³ or more, got {allow}",
                             code="bad-check-args", source=source)
    parts = [check_part(p, f"no_interference {'ab'[i] if i < 2 else f'part {i + 1}'}", source, tool=True)
             for i, p in enumerate((a, b, *more))]
    if not more:
        return NoInterference(parts[0], parts[1], allow, name=name, source=source)
    return tuple(NoInterference(x, y, allow, name=None if name is None else f"{name} {x.name}-{y.name}",
                                source=source) for i, x in enumerate(parts) for y in parts[i + 1:])


@declares
def apart(a: Part, b: Part, at_least: Quantity, *, name: str | None = None) -> Apart:
    """Direct children `a` and `b` (a part, an `Assembly`: all its bodies, a part pattern: each instance), as placed,
    are at least `at_least` apart at their nearest: a tire inside its frame's stays, a moving part clear of a guard.
    A failure names the nearest points (in the checking part's frame) and the parts they lie on. For faces, ports
    and planes, `gap()`."""
    source = caller_source()
    require(at_least, "length", "apart at_least", source)
    if at_least.value < 0:
        raise ModelError(f"apart at_least is a distance, 0mm or more, got {at_least}", code="bad-check-args",
                         source=source)
    return Apart(check_part(a, "apart a", source), check_part(b, "apart b", source), at_least, name=name,
                     source=source)


@declares
def fits(x: Part, inside: Part, margin: Quantity = 0 * mm, *, open: tuple[str, ...] = (),
         name: str | None = None) -> Fits:
    """Direct child `x` lies inside `inside`, does not interfere with it, and
    stays at least `margin` away from every face of it. Inside is within its
    bounding box, with its material beyond at least half of `x` on both sides
    along at least two of its own axes: a tray's four walls, a tube's bore.
    `open=("+y",)` names sides open by design (a case with no front, a
    channel's two ends); they count as closed. Only intended contact is left out: the port faces of `inside`
    that `x` is mated to (the standoff top a board rests on), and faces `x`
    touches only where it touches those (the standoff's sides, along its top
    edge). Any other face `x` touches is 0mm away, so a board pressed
    against a wall fails. With no mate between them, nothing is left out.
    `inside` is a direct child (an `Assembly` or a part pattern: all their
    bodies), or the checking part itself (`inside=self`: its own body only;
    an `Assembly` has none, so that is `needs-body`). `x` may be a part
    pattern: each instance must fit."""
    source = caller_source()
    require(margin, "length", "fits margin", source)
    if not isinstance(open, (tuple, list)) or any(side not in DIRECTIONS for side in open):
        raise ModelError(f'fits open: expected sides of `inside` like ("+y",), got {value_text(open)}',
                         code="bad-check-args", source=source)
    return Fits(check_part(x, "fits x", source), check_part(inside, "fits inside", source), margin, tuple(open),
                name=name, source=source)


def _gap_face(value: object, what: str, source: str | None) -> "Port | Ref":
    """A face, datum or frame port (a direct child's, or the part's own), a face ref of the part's own, or one of
    its datums (L1: a datum or frame is its infinite plane); anything else is `bad-check-args`."""
    from aicad.core.datums import Datum, DatumPattern, DatumRef

    if isinstance(value, Port) and value.kind in ("face", "datum", "frame"):
        _not_a_tool(value.owner, value.owner, source)
        return value
    if isinstance(value, Ref) or (isinstance(value, (Datum, DatumRef)) and not isinstance(value, DatumPattern)):
        return value
    shown = f"port {value} (a {value.kind} port)" if isinstance(value, Port) else value_text(value)
    raise ModelError(
        f"{what}: expected a face, a child's face, datum or frame port like self.wheel.flange, or a face or datum "
        f"of this part like self.base.top, got {shown}",
        code="bad-check-args", source=source,
    )


@declares
def gap(a: "Port | Ref", b: "Port | Ref", *, at_least: Quantity | None = None, at_most: Quantity | None = None,
        nearest: bool = False, at=None, name: str | None = None) -> Gap:
    """`a` and `b`, as placed, are at least `at_least` apart at their nearest
    and at most `at_most` at their widest (give one or both). The widest is
    read where the two faces lie across from each other, which at least half
    of one of them must; `nearest=True` holds `at_most` to the nearest
    points alone (a round side against a flat one, a face near only an edge
    of the other). Faces that do not face each other (a board's top and the
    side of its groove, a socket's mouth and the outside it is let into) are
    read at their nearest points. Each end is a face
    port of a direct child (`self.wheel.flange`, forwarded ports too), a
    datum or frame port (its infinite plane: the distance along its normal,
    on either side: it has no sign,
    so a face 1mm above the plane and one 1mm below both read 1mm; between
    two parallel planes, their separation), or a face or datum of the
    checking part itself
    (`self.base.top`); a child's face named other than through a port is
    `encapsulation`. `at=` reads it at a position of the parts' motions
    instead of as placed: `at=slide.to(70*mm)`, a list of them together, or
    a mechanism's pose (`Mech(...).poses()`), with all that motion moves
    where it stands there. Touching faces are 0mm apart. A failure names the
    nearest points (in the checking part's frame) and the face each lies
    on."""
    from aicad.mechanism import position

    source = caller_source()
    if at_least is None and at_most is None:
        raise ModelError("gap: give at_least or at_most (or both)", code="bad-check-args", source=source)
    for bound, what in ((at_least, "gap at_least"), (at_most, "gap at_most")):
        if bound is not None:
            require(bound, "length", what, source)
    if nearest and at_most is None:
        raise ModelError("gap: nearest= says how at_most is read; give at_most", code="bad-check-args", source=source)
    return Gap(_gap_face(a, "gap a", source), _gap_face(b, "gap b", source), at_least, at_most, bool(nearest),
               None if at is None else position(at, "gap at=", source), name=name, source=source)


SMOOTH_LEVELS = ("G1", "G2")


@declares
def smooth(a: "Port | Ref", b: "Port | Ref", level: str = "G1", *, angle: Quantity | None = None,
           jump: float | None = None, name: str | None = None) -> Smooth:
    """`a` and `b`, two face sets that share edges (a loft's side and the fillet rounding its end, a child's face
    ports), meet smoothly along every edge they share: at `level="G1"` tangent, their outward normals within `angle`
    (default 1deg) of each other; at `"G2"` also with the same curvature across the edge, the normal curvature square
    to it differing by at most `jump` (1/mm, default 0.01: radii of 50mm and 100mm). Each end is a face ref of the
    checking part's own or a direct child's face port, as `gap()` takes them. A rolling-ball fillet (`Fillet`) meets
    its faces G1, never G2: its radius jumps from r to the face's. A failure names the reading and where (aicad
    measure continuity(a, b) reads the same)."""
    source = caller_source()
    if level not in SMOOTH_LEVELS:
        raise ModelError(f'smooth level is "G1" or "G2", got {value_text(level)}', code="bad-check-args",
                         source=source)
    if angle is not None:
        require(angle, "angle", "smooth angle", source)
        if not 0 < angle.value < 90:
            raise ModelError(f"smooth angle must be more than 0deg and under 90deg, got {angle}",
                             code="bad-check-args", source=source)
    if jump is not None:
        if isinstance(jump, bool) or not isinstance(jump, (int, float)) or not jump > 0 or jump != jump:
            raise ModelError(f"smooth jump is a curvature in 1/mm, a number more than 0, like 0.01, got "
                             f"{value_text(jump)}", code="bad-check-args", source=source)
        if level != "G2":
            raise ModelError("smooth jump= bounds the curvature's change, which only level=\"G2\" reads",
                             code="bad-check-args", source=source)
    ends = []
    for value, what in ((a, "smooth a"), (b, "smooth b")):
        end = _gap_face(value, what, source)
        if not isinstance(end, (Port, Ref)) or (isinstance(end, Port) and end.kind != "face"):
            raise ModelError(f"{what}: expected a face, not a plane: smooth() reads how two faces meet",
                             code="bad-check-args", source=source)
        ends.append(end)
    return Smooth(ends[0], ends[1], level, angle if angle is not None else 1 * deg,
                  float(jump) if jump is not None else (0.01 if level == "G2" else None), name=name, source=source)


@declares
def check(name: str, ok: bool, measured=None, expected=None, *, fix: str | None = None,
          note: str | None = None) -> Check:
    """A custom test: passes when `ok` is truthy. `fix` (#56) is what to do when it fails (its message ends
    ": <fix>"), `note` what a pass reads (else the measured and expected values), as a kit's own checks say."""
    source = caller_source()
    if not isinstance(name, str) or not name:
        raise ModelError(f"check() needs a non-empty name, got {value_text(name)}", code="bad-check-args", source=source)
    for what, value in (("fix", fix), ("note", note)):
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ModelError(f"check() {what}= takes a sentence, got {value_text(value)}", code="bad-check-args",
                             source=source)
    # probe FINDINGS quick fix 15 (the SCARA put its numbers into check names): a pass reads what it measured, as a
    # failure does, and --checks lists it
    said = [f"{what} {_text(value)}" for what, value in (("measured", measured), ("expected", expected))
            if value is not None]
    if note is None and said:
        note = f"passed: {', '.join(said)}"
    return Check(bool(ok), measured, expected, name=name, source=source, fix=fix, note=note)


_MEASURES = ("diameter", "radius", "area", "normal", "center", "axis", "bbox_center", "count", "volume", "mass", "bbox",
             "removed")
_FUNCTIONS = ("area", "volume", "mass", "bbox")  # measured as `volume(<path>)`: a part's or a face set's, a feature's


def measure(of, what: str):
    """`what` of `of` in the evaluated model, inside `checks()` (#45: a check reads the bores as built, not the
    constant they were cut from): `measure(self.block.bores, "diameter")`, `measure(self.head.chamber, "removed")`
    (the volume a cut removed: a combustion chamber's), `measure(self.block, "volume")`. `of` is anything `aicad
    measure` names (a part, a part pattern, a feature, a face ref, a port, a datum, a cut, a meeting) or its path,
    and `what` one of its measures: diameter, radius, area, normal, center, axis, bbox_center, count, volume, mass,
    bbox, removed. A length, area, volume, angle or mass comes back as a Quantity, a point as a tuple of lengths, a
    box as a dict of them. What has no such measure (the diameter of a flat face) is `bad-check-args`, naming why;
    outside a build's checks there is no evaluated model: `bad-check-args`, naming `aicad measure`."""
    from aicad.check_run import current

    run = current()
    source = caller_source()
    if what not in _MEASURES:
        raise ModelError(f"measure() measures one of {', '.join(_MEASURES)}, not {value_text(what)}",
                         code="bad-check-args", source=source)
    if run is None or run.mass is None:
        raise ModelError("measure(...) reads the evaluated model: call it inside checks() while a build runs; outside "
                         "one, aicad measure FILE \"<path>.<measure>\"", code="bad-check-args", source=source)
    if isinstance(of, str):
        path = of
    elif isinstance(of, (Part, PartPattern, Port, Ref)) or hasattr(of, "path"):
        path = str(of)
    else:
        raise ModelError(f"measure() takes a part, feature, face, port or datum of the build, or its path, got "
                         f"{value_text(of)}", code="bad-check-args", source=source)
    expr = f"{what}({path})" if what in _FUNCTIONS else f"{path}.{what}"
    reply = run.mass.measure(expr)
    if "error" in reply:
        raise ModelError(f"measure({path}, {value_text(what)}): {reply['error']['message']}", code="bad-check-args",
                         source=source)
    return _measured(reply["value"])


def _measured(value):
    """A `measure` reply's value as Quantities: `{"value", "unit"}` one, a list a tuple, a dict each of its values."""
    if isinstance(value, dict) and set(value) == {"value", "unit"}:
        unit = {"mm": mm, "mm2": mm2, "mm3": mm3, "deg": deg, "g": g}.get(value["unit"])
        return value["value"] if unit is None else value["value"] * unit
    if isinstance(value, dict):
        return {k: _measured(v) for k, v in value.items()}
    if isinstance(value, list):
        return tuple(_measured(v) for v in value)
    return value


def centre_of_mass(part, *more, frame=None) -> tuple:
    """The centre of mass of `part` and `more` (child parts, part patterns, any part of the build), each counted
    once, as (x, y, z) mm Quantities, inside `checks()` (the capsule, 2026-10-30: a capsule's trim and a
    stack's balance read it): the same bodies and densities as `mass()`. In the **world**'s axes, those of the whole
    build, so a sub-assembly's own check reads other numbers once a parent places it: give `frame=self` for this
    part's own axes, wherever it stands (or any part of the build). Outside a build's checks: `bad-check-args`."""
    source = caller_source()
    outside = "; outside one, aicad measure FILE \"mass(<path>)\" gives the centre as its location"
    reader, parts = weighed("centre_of_mass", (part, *more), source, outside)
    _, c = read_at(reader.centre, parts, _frame_part(frame, "centre_of_mass", source), source=source)
    if c is None:
        raise ModelError("centre_of_mass: the parts have no body", code="bad-check-args", source=source)
    return tuple(Quantity(v, "length") for v in c)


def _frame_part(frame, call: str, source: str | None) -> "Part | None":
    """`frame=`: the one part whose axes a point is read in, or None for the world's."""
    frame = export_target(frame)
    if frame is not None and not isinstance(frame, Part):
        raise ModelError(f"{call} frame= is the part whose own axes the point is in, as in frame=self, got "
                         f"{value_text(frame)}", code="bad-check-args", source=source)
    return frame


def rest_points(part, on=None, *, frame=None) -> tuple:
    """Where `part`, placed by `rests()` (W1, relations spec §5.6), touches its supports: the contact points on them,
    each an (x, y, z) of mm Quantities in the world's axes, or in those of the part `frame` (`frame=self`), inside
    `checks()` (the lock's "on their pads": a beam's pins on its
    followers' pads). `on=` a support part (or a part above one) keeps only the points on it. Empty for a part that
    touched nothing (a relation only `relate()`d). Outside a build's checks, or for a part `rests()` did not place:
    `bad-check-args`."""
    source = caller_source()
    reader, (part,) = weighed("rest_points", (part,), source, "")
    on, frame = export_target(on), _frame_part(frame, "rest_points", source)
    if isinstance(part, PartPattern):
        raise ModelError(f"rest_points takes one part placed by rests(), got {value_text(part)}",
                         code="bad-check-args", source=source)
    owner = part._owner
    holder = None if owner is None else read_at(reader.nodes, owner, source=source)[0]
    local = (lambda p: p) if frame is None else read_at(reader.nodes, frame, source=source)[0].to_local
    mine = [] if holder is None else [(r, c) for r, c in holder.rested.items() if r.a is part]
    if not mine:
        raise ModelError(f"rest_points({part.path}): rests() did not place it; place it with rests(part, on=[...]) "
                         f"in {getattr(owner, 'path', 'its assembly')}'s build()", code="bad-check-args",
                         source=source)
    out = []
    for r, c in mine:
        if on is not None and not (r.b is on or below(on, r.b)):
            continue
        out += [tuple(Quantity(v, "length") for v in local(holder.to_world(p))) for p in c.points]
    return tuple(out)
