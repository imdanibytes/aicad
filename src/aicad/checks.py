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
`aicad`: `PartDistance` (`mech.meshes`) and `RigidSweep` (`mech.turns`), with
`check_part()` to validate a check's parts and `short_name()` to name it.
`HoleCheck` (M6a) is added for each check a spec-made `Holes` brings.
`Reach` (D1) is `reach(...)`'s, made by `aicad.access` and exported from `aicad`; `Shift` and `Moved` (D1) are a
straight-line motion and a set of parts at another position (`reach(..., at=)`, `mech.Slide`).
`ThreadsMate` (G2a) is `threads_mate(screw.thread, nut.tapped)`'s, made by `aicad.thread.mate` and exported from
`aicad` and `aicad.thread`.
`Rotate` and `Composed` (G2b) are a turn about a port's axis (`mech.Swing`) and motions in order; `combine` joins
several `Moved`s into one; `Swept` (G2b) is several sweeps checked as one (`mech.turns(self, [slide_x, slide_y])`).
`BeltRule` (G2b) is one of `mech.belt_ok`'s rules; a passing check may warn (`CheckResult.warns`, an allowable code
the build adds as a warning) and an engineering check carries its record (`CheckResult.inputs`, `Input`s).

Pure Python: never imports OCP or `aicad.kernel`."""
import re
from contextvars import ContextVar
from typing import ClassVar, NamedTuple
from dataclasses import dataclass, field, fields, is_dataclass

from aicad.core.graph import ModelError, Ref
from aicad.core.part import Part, PartPattern, Port
from aicad.core.units import Quantity, deg, mm, record_text, require, value_text
from aicad.diagnostics import filter_text, partial_text
from aicad.errors import AicadError, _plain, _text, caller_source

PASS = "pass"
FAIL = "fail"
STATUSES = (PASS, FAIL)


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check. `path` is the part whose `checks()` declared
    it and `source` the `file.py:LINE` of the declaration. `measured` and
    `expected` may be Quantities (rendered with units by `to_dict()`) or
    strings. `code` is set when the check failed because of an error (the
    error's code, e.g. `encapsulation`); `location` is a world-space
    (x, y, z) point in mm for highlighting: the thinnest wall's midpoint,
    the steepest overhang's face, the closest point for `fits` and
    `no_interference`, or the centroid of an overlap. The text form shows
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
    # plan item 14: a world polyline a failure runs along (a leak's way out, `fluid.passages`), drawn by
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

    def __post_init__(self):
        if self.status not in STATUSES:
            raise AicadError(
                f"check status must be one of {', '.join(STATUSES)}, got {value_text(self.status)}",
                path=self.path, code="bad-check",
            )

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
    runs when its name, or the function that declared it (R2 fix H1: `tip_ok(..., name="wood")` by `--only tip_ok`,
    `Declaration.function`), starts with one of `only` (any, when `only` is empty) and neither starts with any of
    `skip`, as written, case and all. With `refuse_unknown`, a prefix that starts no name nor function of the model's
    checks refuses them all (`unknown-check`, `refusal`): `aicad test` turns it off for each part file and refuses a
    prefix that starts none in any of them."""

    only: tuple[str, ...] = ()
    skip: tuple[str, ...] = ()
    refuse_unknown: bool = True

    @classmethod
    def of(cls, only=None, skip=None, *, refuse_unknown: bool = True) -> "CheckFilter | None":
        """The filter of `build(only=, skip=)`, each a comma-separated string or a list of prefixes; None when both
        are empty (every check runs). An empty prefix, or one that is not a string, is `bad-check-args`."""
        chosen = {}
        for flag, given in (("only", only), ("skip", skip)):
            items = ([] if not given else given.split(",") if isinstance(given, str) else
                     list(given) if isinstance(given, (list, tuple)) else [given])
            if not all(isinstance(p, str) and p.strip() for p in items):
                raise AicadError(f"{flag}= takes check-name prefixes, a comma-separated string or a list of "
                                 f"non-empty strings, e.g. {flag}=\"cables_ok,turns\"; got {value_text(given)}",
                                 code="bad-check-args")
            chosen[flag] = tuple(dict.fromkeys(p.strip() for p in items))
        if not chosen["only"] and not chosen["skip"]:
            return None
        return cls(chosen["only"], chosen["skip"], refuse_unknown)

    def wants(self, name: str, function: str | None = None) -> bool:
        """Whether a check of `name`, declared by `function` (None: by its name alone), runs."""
        said = (name,) if not function else (name, function)
        return (not self.only or any(n.startswith(self.only) for n in said)) and \
            not any(n.startswith(self.skip) for n in said)

    def names(self, label: str) -> bool:
        """F1: whether one of `only`'s prefixes starts `label` (a deferred check, `build_order`, runs when `--only`
        names it: `kernel.measure.run_checks`' `named`)."""
        return bool(self.only) and label.startswith(self.only)

    def text(self) -> str:
        """`--only cables_ok,turns --skip reach`."""
        return filter_text(self.only, self.skip)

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


def slowest_of(seconds: float | None, checks, shown: int = 3) -> dict | None:
    """A slow build's record (`BuildResult.slowest`): `{"seconds", "groups": [{"prefix", "seconds"}], "hint"}`, the
    check groups by name prefix (`name_prefix`) that took a second or more, slowest first, at most `shown`, and the
    line the text form prints after its counts, `slowest: turns 120s, cables_ok 25s: aicad build --skip turns to
    iterate`; None for a build of `SLOW_BUILD` seconds or less, or with no timed check of a second or more."""
    if seconds is None or seconds <= SLOW_BUILD:
        return None
    groups: dict[str, float] = {}
    for c in checks:
        if getattr(c, "seconds", None) is not None:
            prefix = name_prefix(c.name)
            groups[prefix] = groups.get(prefix, 0.0) + c.seconds
    top = sorted(((p, s) for p, s in groups.items() if s >= 1.0), key=lambda t: -t[1])[:shown]
    if not top:
        return None
    hint = f"slowest: {', '.join(f'{p} {s:.0f}s' for p, s in top)}: aicad build --skip {top[0][0]} to iterate"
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
    functions: tuple = field(default=(), repr=False, compare=False)  # each name's check function, or None (R2 fix H1)

    def text(self) -> str:
        """`4 of 156 checks run (--only cables_ok)`, the counts line's."""
        return partial_text(self.to_dict(False))

    def to_dict(self, passed: bool) -> dict:
        """`{"only", "skip", "run", "of", "passed"}`: `passed` whether what ran passed, with no error."""
        return {"only": list(self.filter.only), "skip": list(self.filter.skip), "run": self.run, "of": self.of,
                "passed": passed}


# --- declarations ----------------------------------------------------------------------


class Measured(NamedTuple):
    """Where the kernel measures a declaration type (`Declaration.measured_by`), as `"module:function"` strings the
    kernel imports on first use (this layer never imports it). Each is called `fn(node, decl, call)`
    (`kernel.measure.Call`). `names`, when given, runs first and outside the guard: it refuses a part the check names
    that the checking node cannot reach, as a bad declaration is reported, and what it returns is `call.named`.
    `measure` runs guarded: an `AicadError` fails the check in its own words, any other exception as the kernel's
    failure to measure it. `guarded=False` lets every error through to the build's `on_error` (a `check()`, whose
    function is the user's)."""

    measure: str
    names: str | None = None
    guarded: bool = True


@dataclass(frozen=True)
class Declaration:
    """Base of every check declaration. `name` is the display name, or None
    for the helper's default.

    A declaration type says where it is measured (`measured_by`) and which declarations of the same `checks()` it
    depends on (`depends_on`): the check cache keys a check on exactly those."""

    measured_by: ClassVar[Measured | None] = None

    name: str | None = field(default=None, kw_only=True)
    source: str | None = field(default=None, kw_only=True)
    # R2 fix H1 (the after-probe's stuck point #12): the check function that declared it (`@declares`: "tip_ok"), which
    # `--only`/`--skip` match beside its name; None for a generic `check()` and a declaration made without one
    function: str | None = field(default=None, kw_only=True, compare=False, repr=False)

    @property
    def label(self) -> str:
        return self.name if self.name is not None else self.default_name()

    def default_name(self) -> str:
        raise NotImplementedError  # builtin-ok: abstract; every declaration type overrides it

    def depends_on(self, declared: list) -> list:
        """The declarations of the same `checks()` (`declared`, in order) this check reads as it measures: a
        subsequence of `declared`, none by default. The check cache keys the check on them."""
        return []


@dataclass(frozen=True)
class MinWall(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_min_wall")

    t: Quantity | None = None  # None: the profile's min_wall
    # a feature, pattern instance or face ref of the part: only walls both of whose faces are its (M2d Task 8)
    on: object = field(default=None, compare=False)

    def default_name(self) -> str:
        return "min_wall" if self.on is None else f"min_wall on {self.on}"

    def depends_on(self, declared: list) -> list:
        """The narrowed `min_wall`s (`on=`) of the same checks(): a wall one of them claims is theirs."""
        return [d for d in declared if isinstance(d, MinWall) and d.on is not None]


@dataclass(frozen=True)
class MaxOverhang(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_max_overhang")

    a: Quantity | None = None  # None: the profile's max_overhang

    def default_name(self) -> str:
        return "max_overhang"


# A1: the part whose checks() run (`kernel.measure._run_part` sets it while it declares and measures them)
_CHECKING: ContextVar = ContextVar("aicad_checking", default=None)


@dataclass(frozen=True, eq=False)
class Refused(Declaration):
    """R1 batch 9: a check refused at its line while checks() ran (`declares`): measured, it is that check's failure
    (its `error`'s code, message and line), and the checks after it still run."""

    measured_by = Measured("aicad.kernel.measure:run_refused", guarded=False)

    error: AicadError | None = field(default=None, compare=False)
    what: str = ""

    def default_name(self) -> str:
        return self.what


def declares(fn=None, *, many: bool = False):
    """A check function whose refusal at its line, while a part's checks() run, is that check's failure (a `Refused`)
    rather than the end of checks() (R1 batch 9, probe b: `screw_fits(into=[...])` stopped the 157 checks after it).
    Called anywhere else, it raises as before. `many`: it returns a tuple of declarations (`yield from` takes it), so a
    refusal is a tuple of one. A declared check returns, never yields: a generator's refusal would be raised inside the
    caller's `yield from`, past this wrapper (review: `belt_ok`); so a generator function declared `many` (a gear
    spec's `.checks()`, batch 10) has its checks gathered into a tuple here, where its refusal is caught."""
    import functools
    import inspect

    if fn is None:
        return lambda f: declares(f, many=many)

    def tagged(made):  # R2 fix H1: each declaration knows the function that declared it (the outermost wins)
        for d in (made if isinstance(made, tuple) else (made,)):
            if isinstance(d, Declaration) and not isinstance(d, Check):  # a check()'s name is all of it
                object.__setattr__(d, "function", fn.__name__)
        return made

    @functools.wraps(fn)
    def declare(*args, **kwargs):
        try:
            made = fn(*args, **kwargs)
            return tagged(tuple(made) if many and inspect.isgenerator(made) else made)
        except AicadError as err:
            if _CHECKING.get() is None or not getattr(err, "code", None):
                raise
            name = kwargs.get("name")
            refused = Refused(error=err, what=fn.__qualname__, name=name if isinstance(name, str) else None,
                              source=err.source, function=fn.__name__)
            return (refused,) if many else refused

    declare.__declares__ = True
    return declare


def short_name(part: "Part | PartPattern") -> str:
    """A part as a check's default name shows it: its own name (`lid`), else its path. Kits name their checks with
    it (`mech.meshes`). A part below a direct child of the part whose checks run (A1: an export) is named by its path
    from there (`x.carriage`), so the two axes' carriages are told apart; the checking part itself by its own name."""
    checking = _CHECKING.get()
    owner = part.owner if isinstance(part, PartPattern) else part._owner
    if checking is not None and owner is not None and owner is not checking and part is not checking:
        names, p = [], part
        while p is not None and p is not checking:
            names.append(p.name if isinstance(p, PartPattern) else p._name)
            p = p.owner if isinstance(p, PartPattern) else p._owner
        if p is checking and all(names):
            return ".".join(reversed(names))
    return part._name or part.path


@dataclass(frozen=True, eq=False)
class NoInterference(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_no_interference", names="aicad.kernel.measure:name_pair")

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

    a: Part = None
    b: Part = None
    at_least: Quantity | None = None

    def default_name(self) -> str:
        return f"apart({short_name(self.a)}, {short_name(self.b)})"


@dataclass(frozen=True, eq=False)
class Fits(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_fits", names="aicad.kernel.measure:name_fits")

    x: Part = None
    inside: Part = None
    margin: Quantity = 0 * mm

    def default_name(self) -> str:
        return f"fits({short_name(self.x)}, {short_name(self.inside)})"


def _face_name(face: "Port | Ref") -> str:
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
    measured_by = Measured("aicad.kernel.measure:run_gap")

    a: "Port | Ref" = None
    b: "Port | Ref" = None
    at_least: Quantity | None = None
    at_most: Quantity | None = None

    def default_name(self) -> str:
        return f"gap({_face_name(self.a)}, {_face_name(self.b)})"


@dataclass(frozen=True, eq=False)
class Smooth(Declaration):
    """`smooth(a, b, level, angle=, jump=)` (the mouse): two face sets meet tangent (G1), and at G2 with the same
    curvature across their shared edges (`kernel.measure._smooth`, `kernel.surfaces.continuity`)."""

    measured_by = Measured("aicad.kernel.measure:run_smooth")

    a: "Port | Ref" = None
    b: "Port | Ref" = None
    level: str = "G1"
    angle: Quantity | None = None
    jump: float | None = None

    def default_name(self) -> str:
        return f"smooth({_face_name(self.a)}, {_face_name(self.b)}, {self.level})"


@dataclass(frozen=True, eq=False)
class StackCheck(Declaration):
    """`levels.check(layer, part, tol, within=False)` (L1 spec §2; `aicad.core.stack.Stack.check`): the direct child
    `part` (or a part pattern: each instance), as placed, spans exactly `layer` along the stack's axis, within `tol`,
    in the checking part's frame (`kernel.measure._stack_check`); `within`, it lies inside the level instead."""

    measured_by = Measured("aicad.kernel.measure:run_stack_check", names="aicad.kernel.measure:name_stack")

    stack: object = None
    layer: str = ""
    part: object = None
    tol: Quantity | None = None
    within: bool = False

    def default_name(self) -> str:
        return f"stack({self.layer}, {short_name(self.part)})"


@dataclass(frozen=True, eq=False)
class Check(Declaration):
    measured_by = Measured("aicad.kernel.measure:run_check", guarded=False)  # its function is the user's

    ok: bool = False
    measured: object = None
    expected: object = None
    # a failed check's message ends ": <fix>"; a passed one's message is its `note`, else "measured <measured>,
    # expected <expected>", else "passed" (G1: a kit's analytic checks, `aicad.kits.mech.check_of`)
    fix: str | None = field(default=None, kw_only=True)
    note: str | None = field(default=None, kw_only=True)

    def default_name(self) -> str:
        return "check"


@dataclass(frozen=True, eq=False)
class PartDistance(Declaration):
    """A kit's check (G1, `mech.meshes`; not exported): the smallest distance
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


@dataclass(frozen=True)
class Spin:
    """A unit's motion in its own frame (G2a): turned `turn` degrees about its own z axis through its own origin
    (right-handed), then shifted `shift` (mm) along its own x, y and z: a gear or a worm turning on its axis, a
    rack sliding along its pitch line, wherever the assembly placed it. `carrier`, a direct child (G2a Task 10):
    the motion is in that unit's frame instead, so a part carried by a train member (a carriage on a rack) moves
    as the member does."""

    turn: float = 0.0
    shift: tuple = (0.0, 0.0, 0.0)
    carrier: object = None


@dataclass(frozen=True)
class Shift:
    """A straight-line motion (D1): a unit moved `vector` (mm) in the checking assembly's own axes, wherever it was
    placed: a carriage along its rods (`mech.Slide`), a part moved out of a tool's way (`reach(..., at=)`). `frame`
    (A1): the assembly whose axes `vector` is in instead, a `mech` motion's own (its part's assembly); the kernel
    applies that assembly's placement. Not compared: a shift equals another of the same vector."""

    vector: tuple = (0.0, 0.0, 0.0)
    frame: object = field(default=None, compare=False)


@dataclass(frozen=True)
class Roll(Shift):
    """A drag chain's motion on its slide (R1 batch 7, `mech.Slide.half`): `vector` its bend's, half the slide's
    travel (a fixed end at mid-stroke: igus), so a reader that moves the chain rigidly moves its bend right; the
    kernel's sweeps and `reach(at=)` re-solve the whole chain instead, its moving end moved twice `vector` along its
    runs (`kernel.chains`). Never summed with a `Shift` (`sum_shifts`)."""


@dataclass(frozen=True)
class Rotate:
    """A rotation (G2b, `mech.Swing`): its unit turned `degrees` about the axis of `about` (a frame or datum port of
    a direct child: through its origin, along its n, right-handed), resolved by the kernel on the placed model."""

    about: object = None
    degrees: float = 0.0


@dataclass(frozen=True)
class Planar:
    """A link's motion in its plane (the folding chair, `mech.Linkage`): its unit turned `turn` degrees about the
    axis through `origin` along `normal` (right-handed), then shifted `shift` (mm), all in the axes of `frame` (the
    linkage's assembly; the kernel applies its placement, as a `Shift`'s)."""

    turn: float = 0.0
    shift: tuple = (0.0, 0.0, 0.0)
    origin: tuple = (0.0, 0.0, 0.0)
    normal: tuple = (0.0, 0.0, 1.0)
    frame: object = field(default=None, compare=False)


@dataclass(frozen=True)
class Composed:
    """Motions applied in order (G2b, `reach(at=[...])`: a unit moved by two positions)."""

    motions: tuple = ()


def combine(moveds) -> "Moved":
    """Several `Moved`s as one (G2b): each unit moved by every one that moves it, its turns (a `Rotate`, a `Spin`)
    first, in list order, then its `Shift`s summed: a swing's angle is about its axis as built, and the axis' owner
    rides the same slide, so the list's order never matters (G2b final fixes: a shift listed first moved the unit off
    the axis it then turned about). The labels joined by " and ", the `mech` motions each came from kept (A1 final
    fixes: `Moved.motions`). A unit inside a sub-assembly another of them moves (an axis' carriage on a gantry: R1
    batch 6, as `mech`'s grid since b78c6d0f) takes that sub-assembly's motion too, with its own: the kernel gives a
    unit's own motion precedence over its sub-assembly's, so the gantry's alone was dropped. When a sub-assembly above
    it turns (a slide inside a swinging arm: R1 batch 7), each level's motion is applied in turn, its own first: its
    slide's shift is along the arm as built, then the arm turns it (applied after the arm's turn, it moved along the
    slide's direction as built, the arm's turn left out of it)."""
    order, own, seq = [], {}, 0
    for moved in moveds:
        for unit, motion in moved.moves:
            if id(unit) not in own:
                order.append(unit)
                own[id(unit)] = []
            for m in motion.motions if isinstance(motion, Composed) else (motion,):
                own[id(unit)].append((seq, m))
                seq += 1

    def split(level) -> tuple:
        ms = [m for _, m in sorted(level, key=lambda x: x[0])]  # in list order
        return [m for m in ms if not isinstance(m, Shift)], [m for m in ms if isinstance(m, Shift)]

    def motion(unit):
        levels, holder = [list(own[id(unit)])], getattr(unit, "owner", None)
        while holder is not None:  # each sub-assembly above it that one of them moves
            levels.append(list(own.get(id(holder), [])))
            holder = getattr(holder, "owner", None)
        if any(split(level)[0] for level in levels[1:]):  # batch 7: a turning sub-assembly above: level by level
            parts = tuple(m for level in levels for turns, shifts in (split(level),)
                          for m in (*turns, *sum_shifts(shifts)))
        else:
            turns, shifts = split([m for level in levels for m in level])
            parts = (*turns, *sum_shifts(shifts))
        return parts[0] if len(parts) == 1 else Composed(parts)

    return Moved(" and ".join(m.label for m in moveds), tuple((u, motion(u)) for u in order),
                 tuple(dict.fromkeys(m for moved in moveds for m in moved.motions)))


def sum_shifts(shifts) -> tuple:
    """`Shift`s summed per frame, one each, in the order their frames first come (A1: shifts sum only within one
    frame; two sub-assemblies' axes may differ, so theirs stay apart, composed). `combine`'s and `mech`'s grid's."""
    frames = {}
    for sh in shifts:
        key = (id(sh.frame), type(sh))  # batch 7: a chain's Roll is re-solved, never summed into a rigid Shift
        had = frames.get(key)
        frames[key] = sh if had is None else type(sh)(tuple(a + b for a, b in zip(had.vector, sh.vector)),
                                                      frame=sh.frame)
    return tuple(frames.values())


@dataclass(frozen=True, eq=False)
class Moved:
    """Parts at another position (D1, `reach(..., at=)`): `moves` `((unit, motion), ...)`, each motion a `Shift`, a
    `Spin`, a `Rotate`, a `Planar` (`mech.Linkage`) or a `Composed` (G2b), as a sweep's step's; `label` says where (`"carriage at 70mm"`).
    `mech.Slide.to(position)` and `mech.Swing.to(angle)` make one. `motions` (A1 final fixes): the `mech` motions it
    comes from (`combine`: each one's), which the kernel holds to the export rule as `turns` does; the parts a
    hand-made one moves are named, each a direct child or exported up to one."""

    label: str
    moves: tuple
    motions: tuple = ()


@dataclass(frozen=True, eq=False)
class RigidSweep(Declaration):
    """A kit's check (G1, `mech.turns`; not exported): at each step,
    `(label, ((unit, motion), ...))`, those units of direct children move
    rigidly: a motion `(turn_deg, du_mm, dv_mm)` turns the unit about the
    checking part's z axis through its origin, then shifts it in its xy
    plane (G1); a `Spin` moves it in its own frame (G2a). Every unit of
    each pair in `pairs` must stay more than `clear` apart (touching is a
    clash, and no boolean is run: OCCT-039). The first clashing step fails
    with `code`.

    `slack` (G1 carry, Task 3 review) forgives a pair that touches only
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
    (`kernel.belts.solve_belt`), never moved rigidly; an open one whose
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
    (`kernel.belts.belt_direction`: +1 when a + turn of the pulley moves
    the slide's part along its direction) and runs `resolve({part: sign})`,
    the stroke built with it, naming the direction in its message.

    `named` (A1 final fixes): the parts the user named (a pair's two, a
    planetary's sun, planets and ring, `also=`'s), which the kernel resolves
    as any check's named part (exported up to a direct child, else
    `encapsulation`) before the sweep; the units a sweep moves and keeps
    still for its motion are its own, read without the export rule."""

    measured_by = Measured("aicad.kernel.measure:run_rigid_sweep", names="aicad.kernel.measure:name_sweep")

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
    belts: tuple = ()  # G2b: child mech.Belts re-solved at every step and probe (their bands deform)
    belt_links: tuple = ()  # G2b fix round 1: (belt, pulley, moving, along, part) per belt link, for `resolve`
    resolve: object = field(default=None, compare=False)  # G2b fix round 1: {slide part: sign} -> the RigidSweep
    swing: tuple | None = None  # G2b: (about port, span deg, moving units): the kernel bounds the bisection by r·dθ
    followers: tuple = ()  # G2b: mech.Followers solved at every step against what they ride on
    # a box of slides (`mech.checks._Grid`; G2b's rectangle, R1's N slides, batch 6): the kernel sweeps each pair along
    # each slide of its class in turn, on lines of the others it picks from the pair's boxes, slides along one line as
    # one axis, their relative travel (batch 7); `steps` is then empty
    grid: object = field(default=None, compare=False)
    named: tuple = ()  # A1 final fixes: the parts the user named, resolved with the export rule before the sweep
    allow: tuple = ()  # R1: (cutter, part, depth mm) pairs: the cutter may enter the part so deep along its tip
    # W1 fix batch 3: the belts and cables a slide of this sweep bends, named as re-solved in its pass (a cable it
    # carries whole, or one only in a pair with what it moves, is not); None: every one of `belts`
    bent: tuple | None = None
    # the parts whose clash `fix` is for (a train's members: its "place every member at train.poses"), empty for all;
    # a clash of any other pair (an also= pair, a carried part) gets a plain touching-parts fix (probe FINDINGS 15)
    fix_for: tuple = ()
    # W3 (Decision 24): the pairs of a limit switch's actuator (`aicad.parts.SwitchActuator`) and a unit moving
    # relative to it, set apart from `pairs`: the kernel passes them as pressed by design when a `mech.trips` in the
    # same checks() names the switch, else sweeps them as any pair (its case is never set apart)
    pressed: tuple = ()
    # W3 fix batch 9: the one `mech.Slide` (or slides moved as one axis) the sweep moves along, None for a grid of
    # several or a motion that is no slide's: a `trips` owns a pressed pair only on a sweep along its own slide
    slide: object = field(default=None, compare=False)
    # B1 (sweep speed): every unit's motion between two of `ts` is a translation affine in t (a slide's stroke, a
    # box's line), so the kernel may prove a rigid pair apart over an interval by its faces' boxes swept between the
    # ends (`kernel.measure._swept_gap`) before bisecting it
    straight: bool = False
    # the folding chair (`mech.Linkage`): every motion a `Planar` about one normal, `(origin, normal, frame, ((units,
    # w, s), ...))`: each link's units turn at most w (rad) and their frame moves at most s (mm) per unit of t, so the
    # kernel bounds the bisection by w·reach + s; and a pair whose extents along the normal never overlap is apart
    planar: tuple | None = None
    # the indices into `pairs` of pairs that bear on each other by design at one pose (`mech.Linkage(rides=)`: a stop
    # and the rail it bears on): each is swept as any pair but where it touches in the run of samples at an end of the
    # range (its bearing pose), and the interval next to that run, which no bisection reads
    bears: tuple = ()

    def default_name(self) -> str:
        return "sweep"

    def depends_on(self, declared: list) -> list:
        """The `trips` of the same checks() (W3): a pressed pair passes only where a trips names its switch."""
        from aicad.kits.mech.trips import Trips

        return [d for d in declared if isinstance(d, Trips)]


@dataclass(frozen=True, eq=False)
class BeltRule(Declaration):
    """One of `mech.belt_ok`'s rules (G2b spec §2; `aicad.kits.mech.belt_checks.RULES`) for `belt`, a direct child
    `mech.Belt`, against `slide` (or None), `slack` the installation slack (or None: the default); measured by
    `aicad.kernel.belt_checks`."""

    measured_by = Measured("aicad.kernel.belt_checks:run_belt_rule")

    belt: object = None
    rule: str = ""
    slide: object = None
    slack: object = None

    def default_name(self) -> str:
        return f"belt_ok({short_name(self.belt)}): {self.rule}"

    def depends_on(self, declared: list) -> list:
        """The `holds` and `drives` of the same checks(): the frame rule's loads and the belt's peak tension."""
        from aicad.kits.mech.sizing import Drives
        from aicad.structure.holds import Holds

        return [d for d in declared if isinstance(d, (Holds, Drives))]


@dataclass(frozen=True, eq=False)
class Swept(Declaration):
    """Several sweeps checked as one (G2b, `mech.turns(self, [slide_x, slide_y])`): each pair along the motion it
    has relative to the other (one slide's line, or, moved by both, its own lines over the rectangle: `RigidSweep.grid`);
    the first failure, else one pass."""

    measured_by = Measured("aicad.kernel.measure:run_swept", names="aicad.kernel.measure:name_sweep")

    sweeps: tuple = ()
    what: tuple = ()  # each sweep's words ("along carriage", "over the rectangle")
    named: tuple = ()  # A1 final fixes: the parts the user named (`also=`'s), as `RigidSweep.named`
    allow: tuple = ()  # R1: `RigidSweep.allow`, which each of its sweeps carries too (named once in its pass)

    def default_name(self) -> str:
        return "sweep"

    def depends_on(self, declared: list) -> list:
        """The `trips` of the same checks() (W3): a pressed pair passes only where a trips names its switch."""
        from aicad.kits.mech.trips import Trips

        return [d for d in declared if isinstance(d, Trips)]


@dataclass(frozen=True, eq=False)
class ThreadsMate(Declaration):
    """`threads_mate(screw, nut)`'s declaration (G2a spec §2.3, `aicad.thread.mate`): a `Thread` of one direct
    child and a tapped `Holes` of another, measured on the placed assembly (`kernel.thread_checks`)."""

    measured_by = Measured("aicad.kernel.measure:run_threads_mate")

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

    measured_by = Measured("aicad.kernel.hole_checks:run_hole_check")

    holes: object = None
    kind: str = ""

    def default_name(self) -> str:
        return f"{self.holes.name}: {self.kind}"


@dataclass(frozen=True, eq=False)
class ScrewFits(Declaration):
    """`screw_fits(...)`'s declaration (M6a spec §4), measured on the placed assembly (`kernel.hole_checks`)."""

    measured_by = Measured("aicad.kernel.hole_checks:run_screw_fits")

    screw: object = None
    length: Quantity | None = None
    through: object = None
    into: object = None
    # E1 (spec §4): the pull along the screws and the force across them, each in total (shared evenly), and whether it
    # is "sustained" or "short" (its safety factor and creep); None checks the fit alone
    load: Quantity | None = None
    shear: Quantity | None = None
    kind: str = "sustained"
    torque: Quantity | None = None  # R2 (spec §2): the tightening torque, a face-to-face joint's preload in tip_ok

    def default_name(self) -> str:
        from aicad.hole.checks import size_name

        return f"screw_fits({size_name(self.screw)}x{self.length.value:g})"

    def warn_flags(self) -> frozenset:
        """What its warning (`short-engagement`) flags: the into= holes, so `allow("short-engagement",
        on=self.taps, ...)` in the part that owns them (or `on=` that part, from its assembly) covers these screws
        only (R2, T10 I1)."""
        into = self.into if isinstance(self.into, (list, tuple)) else [self.into]
        return frozenset(h for h in into if h is not None)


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

    measured_by = Measured("aicad.kernel.access:run_reach", names="aicad.kernel.access:name_reach")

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
def screw_fits(screw, length: Quantity, *, through, into, load=None, shear=None, kind: str | None = None,
               torque=None, name: str | None = None) -> ScrewFits:
    """A screw of `length` (a socket head's under its head, ISO 4762; a flat head's overall, ISO 10642) through
    `through`, a `hole.clearance` `Holes` of one direct child, into `into`, a `hole.insert`, `hole.pilot` or
    `hole.tapped` `Holes` of another (M6a spec §4), or a `hole.nut_trap` (D1), or several parts' holes of one kind
    (batch 9: a list of Holes, `into=[n.thread for n in self.nuts]`, or a part pattern, `into=self.nuts`, each part's
    one such Holes; a hole-pattern port, a T-nut's `screws`, is its Holes): each through hole is coaxial with its
    nearest into hole within 0.2mm, in the assembly's pose; the screw engages at least the minimum (an insert's length
    less 1mm, a pilot's 2·d, a tapped hole's 1·d) past the grip, read from the build; and it does not bottom out in a
    blind hole. A failure names the stock length that fits every pair. Both holes are for the screw's diameter (a
    maker's stated hole, `hole.clearance(M6, d=6.6*mm)` on a bought part, any screw thinner than it whose head is
    at least 1mm wider than it (assumed, `aicad.parts.data.HEAD_MARGIN`), R1), a tapped
    `into` hole for its thread (one made from a `ThreadSpec` of another pitch, a left hand or a trapezoidal thread is
    refused, G2a), and a seated `through` hole for its head (a socket head stands proud of a countersink; a head
    no narrower than a counterbore rests on the face, batch 10): else `bad-check-args`. The holes may be a part
    pattern instance's (`self.lids[0].screws`). Into a `hole.nut_trap` (D1):
    the screw must reach one pitch past the nut's far face and, into a blind trap, not past its bore's end; the trap may
    be drilled either way round (the nut is pulled toward the head). `load` (E1, spec §4) the pull along the screws and
    `shear` the force across them, each a force in total, shared evenly, `kind` "sustained" (the default) or "short"
    (given only with a load):
    when the fit passes, each screw is rated against what the printed parts hold (pull-out, its head's bearing, slip or
    the shank's bearing; `aicad help structure`) and the check fails on a rating over 1; a fastener with no data warns
    `capacity-unknown`. `torque` (R2, spec §2) the torque the screws are tightened to: their preload F = T/(K·d), K
    0.2 to 0.3, in the record, and in `tip_ok` the joint's preload (closed below its decompression moment; without it
    the joint's band runs from closed to zero preload). No torque table for screws into tapped aluminium is sourced:
    state yours."""
    from aicad.catalog import Bolt
    from aicad.core.features import Holes

    source = caller_source()
    if not isinstance(screw, Bolt):
        raise ModelError(f"screw_fits: expected a screw like M3_FLAT, got {value_text(screw)}", code="bad-check-args",
                         source=source)
    length = require(length, "length", "screw_fits length", source)
    if not length.value > 0:
        raise ModelError(f"screw_fits length must be positive, got {length}", code="bad-check-args", source=source)
    purposes_of = {"through": ("clearance",), "into": ("insert", "pilot", "tapped", "nut_trap", "clinch_thread")}
    through = _port_holes(through)  # batch 9: a hole-pattern port (a bracket's screws_a) is its Holes
    group = _into_group(into, purposes_of["into"], source)  # batch 9: several parts' holes, paired by position
    into = group[0] if len(group) == 1 else group
    for what, holes, purposes in (("through", through, purposes_of["through"]),
                                  *(("into", h, purposes_of["into"]) for h in group)):
        if not isinstance(holes, Holes) or holes.spec is None or holes.spec.purpose not in purposes:
            raise ModelError(f"screw_fits {what}= takes a Holes made from "
                             f"{' or '.join('hole.' + p for p in purposes)}"
                             + (", a list of them, or a pattern of parts each with one" if what == "into" else "")
                             + f", got {_holes_text(holes)}", code="bad-check-args", source=source)
        item = holes.spec.item
        bolt = item.bolt if holes.spec.purpose in ("insert", "clinch_thread") else item
        if holes.spec.fit == "stated":  # R1: a maker's hole of a stated diameter passes any screw thinner than it
            # W3 fix 5: a hole whose maker names its screw (`named=True`) passes that screw's diameter at no clearance
            named = getattr(holes.spec, "named", False) and screw.d.value <= holes.spec.bore_d.value + 1e-9 \
                and screw.d.value <= bolt.d.value + 1e-9
            if not (screw.d.value < holes.spec.bore_d.value or named):
                raise ModelError(f"screw_fits: {screw.name} ({value_text(screw.d)}) does not pass through "
                                 f"{holes.path}, the maker's {value_text(holes.spec.bore_d)} hole for {bolt.name}: "
                                 f"use {bolt.name}, or another screw thinner than {value_text(holes.spec.bore_d)}",
                                 code="bad-check-args", source=source)
            if not screw.head_d.value >= holes.spec.bore_d.value + _head_margin() - 1e-9:  # audit I12, batch 8
                raise ModelError(_head_passes(screw, bolt, holes), code="bad-check-args", source=source)
        elif bolt.d != screw.d:
            raise ModelError(f"screw_fits: the {what} hole is for {bolt.name}, not {screw.name}",
                             code="bad-check-args", source=source)
        if what == "through" and holes.spec.seat is not None and bolt.head != screw.head:
            raise ModelError(_head_mismatch(screw, bolt, holes), code="bad-check-args", source=source)
        if what == "through" and holes.spec.seat == "counterbore":  # batch 10 (fuzz B5): the head must enter it
            seat = next(s.d for s in holes.spec.segments if s.role == "seat")
            if not screw.head_d.value < seat.value - 1e-9:
                raise ModelError(_head_over_counterbore(screw, bolt, holes, seat), code="bad-check-args",
                                 source=source)
        if what == "into" and holes.spec.purpose == "tapped" and _other_thread(item, screw):
            raise ModelError(_thread_mismatch(screw, item), code="bad-check-args", source=source)
    forces = []
    for what, value in (("load", load), ("shear", shear)):
        if value is None:
            forces.append(None)
            continue
        value = require(value, "force", f"screw_fits {what}", source)
        if value.value < 0:
            raise ModelError(f"screw_fits {what}= is a force of 0 or more in total, shared by the screws (load is the "
                             f"pull along them), got {value}", code="bad-check-args", source=source)
        forces.append(value)
    if kind is not None and kind not in ("sustained", "short"):
        raise ModelError(f"screw_fits kind= is \"sustained\" (a belt's tension, a weight: creep and a safety factor "
                         f"of 4) or \"short\" (a push, a drive's peak: 2.5), got {value_text(kind)}",
                         code="bad-check-args", source=source)
    if isinstance(into, tuple):
        _one_kind(into, forces, source)
    if torque is not None:
        torque = require(torque, "torque", "screw_fits torque (the tightening torque: torque=0.5*N*m)", source)
        if not torque.value > 0:
            raise ModelError(f"screw_fits torque= is the torque the screws are tightened to, over 0, got {torque}",
                             code="bad-check-args", source=source)
    if kind is not None and load is None and shear is None:
        raise ModelError(f"screw_fits kind={value_text(kind)} rates a load, and there is none: give load= or shear= with it "
                         f"(alone it checks the fit only)", code="bad-check-args", source=source)
    return ScrewFits(screw, length, through, into, *forces, kind or "sustained", torque, name=name, source=source)


def _port_holes(value):
    """A hole-pattern port on its part's own Holes (a T-nut's `screws`, a bracket's `screws_a`) as those Holes (batch
    9: the router after-probes passed the port and were refused); anything else as given (a port on Holes with no
    hole spec keeps its refusal, naming the port)."""
    from aicad.core.features import Holes

    if (isinstance(value, Port) and isinstance(value.ref, Holes) and value.ref.owner is value.owner
            and value.ref.spec is not None):
        return value.ref
    return value


def _into_group(value, purposes: tuple, source) -> tuple:
    """`screw_fits(into=)` as a tuple of Holes (batch 9, router after-probes a, b and c): one Holes; a hole-pattern
    port (its Holes); a part pattern (each instance's one Holes a screw goes into: a TNut's `thread`); or a list or
    tuple of these, flattened. The kernel pairs each through hole with its nearest into hole, whichever part holds
    it. A part pattern whose parts have no such Holes, or several, is refused naming them."""
    from aicad.core.features import Holes

    if isinstance(value, (list, tuple)):
        if not value:
            raise ModelError("screw_fits into= is an empty list: give the holes the screws go into, as "
                             "into=[n.thread for n in self.nuts]", code="bad-check-args", source=source)
        return tuple(h for item in value for h in _into_group(item, purposes, source))
    if isinstance(value, PartPattern):
        parts = list(value)
        made = [f for f in parts[0].features if isinstance(f, Holes) and f.spec is not None
                and f.spec.purpose in purposes] if parts else []
        if len(made) != 1:
            what = (f"several Holes a screw goes into ({', '.join(f.name for f in made)})" if made else
                    "no Holes made from " + " or ".join("hole." + p for p in purposes))
            fix = (f"name one, into=[p.{made[0].name} for p in self.{value.name}]" if made else
                   "give the holes the screws go into, a Holes or a list of them")
            raise ModelError(f"screw_fits into={value.path}: its parts have {what}: {fix}", code="bad-check-args",
                             source=source)
        return tuple(getattr(p, made[0].name) for p in parts)
    return (_port_holes(value),)


def _one_kind(group: tuple, forces: list, source) -> None:
    """A screw_fits group's into holes (batch 9) are of one kind, one hole spec and depth (one engagement and one
    depth are read for every screw), and, rated under a load, of one material."""
    first = group[0]

    def said(h) -> str:
        return f"{_holes_text(h)}, " + (f"{h.depth:g}mm deep" if h.depth is not None else "through")

    for h in group[1:]:
        if h.spec != first.spec or h.depth != first.depth:
            raise ModelError(f"screw_fits into= takes holes of one kind, each screw read against the same hole: "
                             f"{said(first)}, and {said(h)}: one screw_fits per kind of hole",
                             code="bad-check-args", source=source)
    materials = {str(getattr(h.owner, "material", "")) for h in group}
    if any(f is not None for f in forces) and len(materials) > 1:
        raise ModelError(f"screw_fits load= or shear= rates every screw against one material, and these into holes' "
                         f"parts are of {', '.join(sorted(materials))}: one screw_fits per material",
                         code="bad-check-args", source=source)


def _holes_text(value) -> str:
    """How a `screw_fits` refusal names what it was given (D1): a `Holes` by its path and how it was made
    (`case.vents (Holes(3mm), no hole spec)`), a port by its name and what it carries, else `value_text`; never a
    raw repr."""
    from aicad.core.features import Holes

    if isinstance(value, Holes):
        made = str(value.spec) if value.spec is not None else f"Holes({value_text(2 * value.r * mm)}), no hole spec"
        return f"{value.path} ({made}){screw_field_hint(value)}"
    if isinstance(value, Port):
        ref = value.ref
        if isinstance(ref, Holes) and ref.owner is value.owner:
            return (f"port {value} (a {value.kind} port on {_holes_text(ref)}; screw_fits takes the Holes itself: "
                    f"self.{value.owner.name or value.owner.path}.{ref.name})")
        return (f"port {value} (a {value.kind} port; screw_fits takes the Holes itself, a direct child's feature "
                f"like self.base.inserts)")
    return value_text(value)


def _head_margin() -> float:
    """How much wider than a maker's stated hole a screw's head must be to bear on it (mm; batch 8, carry-over 1:
    `aicad.parts.data.HEAD_MARGIN`, assumed)."""
    from aicad.parts.data import HEAD_MARGIN  # the parts import this module

    return HEAD_MARGIN.value


def _head_passes(screw, bolt, holes) -> str:
    """Why `screw`, thinner than a maker's stated hole, cannot clamp through it (audit I12): its head is no wider
    than the hole and pulls through, or (batch 8, carry-over 1) less than `HEAD_MARGIN` wider, bearing on a sliver.
    The fix: the hole's own screw, or the catalog's screws of its head that pass the hole and whose heads are at
    least that much wider than it."""
    from aicad.catalog import ITEMS, Bolt
    from aicad.parts.data import HEAD_MARGIN

    bore, margin = holes.spec.bore_d, HEAD_MARGIN.value
    least = Quantity(bore.value + margin, "length")
    fits = sorted((b for b in ITEMS if isinstance(b, Bolt) and b.head == screw.head and b.name.startswith("M")
                   and b.d.value < bore.value and b.head_d.value >= least.value - 1e-9), key=lambda b: b.d.value)
    names = [b.name for b in fits]
    which = (f" ({names[0]})" if len(names) == 1 else f" ({names[0]} or {names[1]})" if len(names) == 2 else
             f" ({names[0]} to {names[-1]})" if names else "")
    over = screw.head_d.value - bore.value
    how = (f"passes through {holes.path}" if over <= 1e-9 else
           f"is only {value_text(Quantity(over, 'length'))} wider than {holes.path}")
    why = "" if over <= 1e-9 else (f": it bears on {value_text(Quantity(over / 2, 'length'))} a side and pulls "
                                   f"through (a head at least {value_text(HEAD_MARGIN)} wider, "
                                   f"{HEAD_MARGIN.source.note.split(';')[0]})")
    return (f"screw_fits: {screw.name}'s head ({value_text(screw.head_d)}) {how}, the maker's {value_text(bore)} hole "
            f"for {bolt.name}{why}: use {bolt.name}, or a screw whose head is at least {value_text(least)} across"
            f"{which}")


def _head_over_counterbore(screw, bolt, holes, seat: Quantity) -> str:
    """Why `screw` cannot seat in a counterbore no wider than its head (batch 10, fuzz B5: a 6-32's 7.09mm head in a
    Keystone 728's 6.7mm counterbore rested on the face, and its grip was read from the floor it never reaches), and
    the fix: the hole's own screw, or the catalog's screws of its head that pass the hole (bearing on a maker's
    stated hole) and whose heads enter the counterbore."""
    from aicad.catalog import ITEMS, Bolt

    bore = holes.spec.bore_d
    least = bore.value + _head_margin() if holes.spec.fit == "stated" else 0.0
    fits = sorted((b for b in ITEMS if isinstance(b, Bolt) and b.head == screw.head and b.name.startswith("M")
                   and b.d.value < bore.value and least - 1e-9 <= b.head_d.value < seat.value - 1e-9
                   and (holes.spec.fit == "stated" or b.d == bolt.d)), key=lambda b: b.d.value)
    names = [b.name for b in fits]
    which = (f" ({names[0]})" if len(names) == 1 else f" ({names[0]} or {names[1]})" if len(names) == 2 else
             f" ({names[0]} to {names[-1]})" if names else "")
    maker = "the maker's, " if holes.spec.fit == "stated" else ""
    return (f"screw_fits: {screw.name}'s head ({value_text(screw.head_d)}) does not enter {holes.path}'s "
            f"{value_text(seat)} counterbore ({maker}for {bolt.name}): it would rest on the face, not the counterbore's "
            f"floor: use {bolt.name}, or a screw whose head is narrower than {value_text(seat)}{which}")


def screw_field_hint(holes) -> str:
    """R1: a bare `Holes` of a bought part whose spec has a `screw` field left None (a spec of your own): the field
    to add, `"; its spec names no screw: give it one, PillowBlockSpec(..., screw=M4)"`, the example screw the hole's
    own diameter takes (ISO 273's clearances bracket it, else the largest thinner); else ""."""
    if holes.spec is not None:
        return ""
    spec = getattr(holes.owner, "spec", None)
    if not is_dataclass(spec) or "screw" not in {f.name for f in fields(spec)}:
        return ""
    if spec.screw is not None:
        return ""
    from aicad.catalog import import_name
    from aicad.hole.make import screw_for_hole

    found = screw_for_hole(2 * holes.r * mm)
    example = import_name(found) or found.name if found is not None else "<the screw it takes>"
    return f"; its spec names no screw: give it one, {type(spec).__name__}(..., screw={example})"


def _other_thread(item, screw) -> bool:
    """Whether a tapped hole's `item` (a `Bolt`, or a `ThreadSpec`: G2a) is another thread than `screw`'s, of its
    diameter: another pitch (`M6x0.75`), a left hand, or a trapezoidal thread."""
    if getattr(item, "family", "metric") != "metric" or getattr(item, "hand", "right") != "right":
        return True
    return item.pitch is not None and screw.pitch is not None and abs(item.pitch.value - screw.pitch.value) > 1e-9


def _thread_mismatch(screw, item) -> str:
    """Why `screw` cannot go into a hole tapped for `item`, another thread of its diameter, and the fix."""
    from aicad.catalog import import_name
    from aicad.hole.checks import size_name
    from aicad.hole.make import designation

    mine = import_name(screw) or screw.name
    tapped = item.label if hasattr(item, "label") else designation(item)
    metric = f', or thread.metric("{size_name(screw)}")' if size_name(screw).startswith("M") else ""
    return (f"screw_fits: the into hole is tapped {tapped}, but {mine}'s thread is {designation(screw)}: tap it "
            f"hole.tapped({mine}){metric}")


_SEAT_FOR = {"flat": "countersink", "socket": "counterbore"}
_SEATED = {"countersink": "countersunk", "counterbore": "counterbored"}


def _head_mismatch(screw, bolt, holes) -> str:
    """Why a `screw` whose head differs from the one `holes` is seated for cannot be checked, and the fix: the
    seat's screw, or a seat for this one (a socket head stands proud of a countersink; a flat head's length is
    overall, not from a counterbore's floor)."""
    from aicad.catalog import import_name

    mine, theirs = import_name(screw) or screw.name, import_name(bolt) or bolt.name
    return (f"screw_fits: {mine} is a {screw.head} head but {holes.path} is {_SEATED[holes.spec.seat]} for "
            f"{theirs}: use {theirs}, or hole.clearance({mine}, seat='{_SEAT_FOR[screw.head]}')")


def check_part(value: object, what: str, source: str | None, *, tool: bool = False) -> "Part | PartPattern":
    """A part (an `Assembly` too: all its bodies) or a part pattern (every
    instance); anything else is `not-a-child`, and a `Tool` (or a pattern
    of one) is `bad-check-args` (spec M2d §1) unless `tool` (no_interference
    checks a tool's envelope). Kits validate their checks' parts with it
    (`mech.meshes`, `mech.turns`)."""
    from aicad.core.part import export_target

    value = export_target(value) if isinstance(value, Port) and value.kind == "part" else value  # A1: a part port
    if not isinstance(value, (Part, PartPattern)):
        raise ModelError(
            f"{what}: expected a child Part like self.lid (or a part pattern like self.posts), got {value_text(value)}",
            code="not-a-child", source=source,
        )
    if not tool:
        _not_a_tool(value.prototype if isinstance(value, PartPattern) else value, value, source)
    return value


def _not_a_tool(part: Part, named: object, source: str | None) -> None:
    from aicad.core.boolean import TOOL_CHECK  # boolean imports part, which imports nothing of this module

    if part.kind == "tool":
        raise ModelError(f"{named.path} {TOOL_CHECK}", path=named.path, code="bad-check-args", source=source)


@declares
def min_wall(t: Quantity | None = None, *, on: object = None, name: str | None = None) -> MinWall:
    """Every wall of this part (and its children) is at least `t` thick;
    `None` uses the profile's `min_wall`. Heuristic: opposite flat faces, as
    the `thin-wall` lint.

    `on` (M2d Task 8: friction 42) narrows it to the walls both of whose
    faces are one feature's, pattern instance's or face ref's of this part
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
        from aicad.core.graph import Feature, FeatureInstance

        if not isinstance(on, (Feature, FeatureInstance, Ref)) or isinstance(on, Port):
            raise ModelError(f"min_wall(on=...) takes a feature, a pattern instance or a face ref of this part, "
                             f"got {value_text(on)}", code="bad-check-args", source=source)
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
def no_interference(a: Part, b: Part, *, allow: Quantity | None = None, name: str | None = None) -> NoInterference:
    """Direct children `a` and `b`, as placed, share no volume (touching is fine), or, with `allow` (a volume,
    `8*mm3`), at most that much: an intended overlap, a machined press fit, passes without deleting the check. The
    measured overlap is always reported. Either may be an `Assembly` (all its bodies), a part pattern
    (`self.posts`: every instance against the other side; a pattern against itself checks each pair of its
    instances) or a `Tool`, whose envelope is checked (a lid clear of a plug's: `no_interference(self.lid,
    self.plug)`; round 2 revisions). A printed press bore (`hole.bore(..., fit="press")`) is never smaller than
    its shaft, so it needs no `allow` (M6a)."""
    source = caller_source()
    if allow is not None:
        allow = require(allow, "volume", "no_interference allow", source)
        if allow.value < 0:
            raise ModelError(f"no_interference allow is an overlap volume, 0mm³ or more, got {allow}",
                             code="bad-check-args", source=source)
    return NoInterference(
        check_part(a, "no_interference a", source, tool=True), check_part(b, "no_interference b", source, tool=True),
        allow, name=name, source=source
    )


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
def fits(x: Part, inside: Part, margin: Quantity = 0 * mm, *, name: str | None = None) -> Fits:
    """Direct child `x` lies within `inside`'s bounding box, does not
    interfere with it, and stays at least `margin` away from every face of
    `inside`. Only intended contact is left out: the port faces of `inside`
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
    return Fits(
        check_part(x, "fits x", source), check_part(inside, "fits inside", source), margin, name=name, source=source
    )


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
        name: str | None = None) -> Gap:
    """The smallest distance between `a` and `b`, as placed, is at least
    `at_least` and at most `at_most` (give one or both). Each end is a face
    port of a direct child (`self.wheel.flange`, forwarded ports too), a
    datum or frame port (its infinite plane: the distance from the other
    end's nearest point, along its normal, on either side: it has no sign,
    so a face 1mm above the plane and one 1mm below both read 1mm; between
    two parallel planes, their separation), or a face or datum of the
    checking part itself
    (`self.base.top`); a child's face named other than through a port is
    `encapsulation`. Touching faces are 0mm apart. A failure names the
    nearest points (in the checking part's frame) and the face each lies
    on."""
    source = caller_source()
    if at_least is None and at_most is None:
        raise ModelError("gap: give at_least or at_most (or both)", code="bad-check-args", source=source)
    for bound, what in ((at_least, "gap at_least"), (at_most, "gap at_most")):
        if bound is not None:
            require(bound, "length", what, source)
    return Gap(_gap_face(a, "gap a", source), _gap_face(b, "gap b", source), at_least, at_most, name=name,
               source=source)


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
def check(name: str, ok: bool, measured=None, expected=None) -> Check:
    """A custom test: passes when `ok` is truthy."""
    source = caller_source()
    if not isinstance(name, str) or not name:
        raise ModelError(f"check() needs a non-empty name, got {value_text(name)}", code="bad-check-args", source=source)
    # probe FINDINGS quick fix 15 (the SCARA put its numbers into check names): a pass reads what it measured, as a
    # failure does, and --checks lists it
    said = [f"{what} {_text(value)}" for what, value in (("measured", measured), ("expected", expected))
            if value is not None]
    return Check(bool(ok), measured, expected, name=name, source=source,
                 note=f"passed: {', '.join(said)}" if said else None)


def mass(part, *more) -> Quantity:
    """The evaluated mass of `part` and `more` (child parts, part patterns, any part of the build) inside `checks()`
    (G2b spec §3): each body's volume times its material's density, as `aicad measure`'s `mass()`; `part.mass` is
    the same. Outside a build's checks there is no evaluated model: `bad-check-args`, naming `aicad measure`."""
    from aicad.check_run import current

    run = current()  # G2b: the run's `kernel.mass.MassReader` of the evaluated tree
    reader = None if run is None else run.mass
    source = caller_source()
    if reader is None:
        raise ModelError("mass(...) reads the evaluated model: call it inside checks() while a build runs; outside "
                         "one, aicad measure FILE \"mass(<path>)\"", code="bad-check-args", source=source)
    total = 0.0
    for p in (part, *more):
        if not isinstance(p, (Part, PartPattern)):
            raise ModelError(f"mass takes parts or part patterns (self.gantry), got {value_text(p)}",
                             code="bad-check-args", source=source)
        try:
            total += reader(p)
        except ModelError as err:
            raise ModelError(err.message, code="bad-check-args", source=source) from None
    return Quantity(total, "mass")


def centre_of_mass(part, *more) -> tuple:
    """The centre of mass of `part` and `more` (child parts, part patterns, any part of the build), each counted
    once, as world (x, y, z) mm Quantities, inside `checks()` (the capsule, 2026-10-30: a capsule's trim and a
    stack's balance read it): the same bodies and densities as `mass()`. Outside a build's checks: `bad-check-args`."""
    from aicad.check_run import current

    run = current()
    reader = None if run is None else run.mass
    source = caller_source()
    if reader is None:
        raise ModelError("centre_of_mass(...) reads the evaluated model: call it inside checks() while a build runs; "
                         "outside one, aicad measure FILE \"mass(<path>)\" gives the centre as its location",
                         code="bad-check-args", source=source)
    for p in (part, *more):
        if not isinstance(p, (Part, PartPattern)):
            raise ModelError(f"centre_of_mass takes parts or part patterns (self.gantry), got {value_text(p)}",
                             code="bad-check-args", source=source)
    try:
        _, c = reader.centre((part, *more))
    except ModelError as err:
        raise ModelError(err.message, code="bad-check-args", source=source) from None
    if c is None:
        raise ModelError("centre_of_mass: the parts have no body", code="bad-check-args", source=source)
    return tuple(Quantity(v, "length") for v in c)
