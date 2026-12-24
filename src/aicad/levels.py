"""Check levels (spec `2026-11-22-aicad-check-levels-design.md` §3, §4): a check's forms, coarse to exact, and the
form a run's level measures it at.

- `Level`: `edit < fast < medium < heavy`, a `str` (`"fast"`), ordered by how much a run at it asks.
- A form is fast, medium or heavy. `edit` is a level alone, what a build after an edit runs: the fast forms of the
  checks about one part or one joint (`Declaration.scope`), and none about a whole assembly (its motion, stiffness,
  wiring), which every level from fast up measures.
- A declaration type says which forms it has (`Declaration.levels`, `("fast",)` by default: cheap and exact, the same
  at every level); a declaration may move where it sits (`runs_at=`, set by `aicad.checks.declares`): it then runs
  only from that level up, at its heaviest form.
- `form_at(decl, level)`: the form a run at `level` measures `decl` at, or None when it has none there (its lowest
  form is above the level): the run leaves it out and reports it above (`aicad._build.BuildResult.above`).
- `above(decl, level)`: the forms a heavier run would measure that this one does not, `(level, form)` each.

A lower level may miss a problem, never invent one: a lighter form reports a failure only when it is real.

Pure Python: never imports OCP or the kernel."""
import enum

from aicad.core.units import value_text
from aicad.errors import AicadError


class Level(enum.StrEnum):
    EDIT = "edit"
    FAST = "fast"
    MEDIUM = "medium"
    HEAVY = "heavy"

    @property
    def rank(self) -> int:
        return _RANK[self]

    def __lt__(self, other) -> bool:
        return self.rank < parse(other).rank

    def __le__(self, other) -> bool:
        return self.rank <= parse(other).rank

    def __gt__(self, other) -> bool:
        return self.rank > parse(other).rank

    def __ge__(self, other) -> bool:
        return self.rank >= parse(other).rank

    __hash__ = str.__hash__


LEVELS: tuple[Level, ...] = tuple(Level)
_RANK = {level: k for k, level in enumerate(LEVELS)}
DEFAULT = Level.FAST
NAMES = tuple(str(level) for level in LEVELS)  # ("edit", "fast", "medium", "heavy"): the CLI's choices
BUILD = Level.EDIT  # what `aicad build` runs unasked; `aicad.build()` in Python, and `aicad test`, run at `DEFAULT`
NEAR = ("part", "joint")  # what a check that `edit` measures is about
SCOPES = (*NEAR, "assembly")


def parse(text, *, code: str = "bad-check-args", what: str = "level") -> Level:
    """`text` as a `Level` (a `Level` as it is): anything else is an `AicadError` of `code` naming the levels."""
    if isinstance(text, Level):
        return text
    if isinstance(text, str):
        try:
            return Level(text.strip().lower())
        except ValueError:
            pass
    raise AicadError(f"{what} must be one of {', '.join(NAMES)}, got {value_text(text)}", code=code)


def forms(decl_or_type) -> tuple[Level, ...]:
    """The forms a declaration (or its type) has, lightest first (`Declaration.levels`)."""
    klass = decl_or_type if isinstance(decl_or_type, type) else type(decl_or_type)  # its name; a check of a check has
    # the levels of the one it repeats, so they are read of the declaration itself
    found = {parse(f, code="bad-kit", what=f"{klass.__name__}.levels") for f in decl_or_type.levels}
    if Level.EDIT in found:
        raise AicadError(f"{klass.__name__}.levels: edit is no form of a check, but what a build after an edit runs: "
                         f"levels = (\"fast\",) and scope = \"part\" or \"joint\" run it there", code="bad-kit")
    return tuple(sorted(found, key=lambda f: f.rank))


def near(decl) -> bool:
    """Whether `decl` is about one part or one joint (`Declaration.scope`), so measured after each edit."""
    if decl.scope not in SCOPES:
        raise AicadError(f"{type(decl).__name__}.scope must be one of {', '.join(SCOPES)}, got {value_text(decl.scope)}",
                         code="bad-kit")
    return decl.scope in NEAR


def form_at(decl, level) -> Level | None:
    """The form a run at `level` measures `decl` at: its heaviest form at or below `level`; for a declaration with
    `runs_at`, its heaviest form when `level` is at or above `runs_at`; at `edit`, its fast form where it is about one
    part or one joint (`near`); None when it has none there."""
    level = parse(level)
    have = forms(decl)
    if not have:
        return None
    if decl.runs_at is not None:
        return have[-1] if level >= decl.runs_at else None
    if level is Level.EDIT:
        return Level.FAST if Level.FAST in have and near(decl) else None
    below = [f for f in have if f <= level]
    return below[-1] if below else None


def lowest(decl) -> Level:
    """The form a run that names `decl` (`--only NAME`) measures it at when the run's level has none: its lightest
    (or, with `runs_at`, its heaviest, the one form it runs)."""
    have = forms(decl)
    return have[-1] if decl.runs_at is not None else have[0]


def sits_at(decl) -> Level:
    """The lowest level at which `decl` runs at all."""
    return next(level for level in LEVELS if form_at(decl, level) is not None)


def above(decl, level, form: Level | None = None) -> list[tuple[Level, Level]]:
    """`(level, form)` for each level above `level` whose run would measure `decl` at a form other than `form` (the
    one this run measures, None for none) and than the levels between: what a heavier run would still check."""
    level = parse(level)
    out, seen = [], {form} if form is not None else set()
    for higher in LEVELS:
        if higher <= level:
            continue
        f = form_at(decl, higher)
        if f is not None and f not in seen and (form is None or f > form):
            seen.add(f)
            out.append((higher, f))
    return out


def check_runs_at(value) -> str | None:
    """A declaration's `runs_at=`: None, or a level's name; anything else is `bad-check-args`."""
    if value is None:
        return None
    return str(parse(value, what="runs_at"))


def levels_text() -> str:
    """`aicad help levels`."""
    return """check levels: edit, fast, medium and heavy (aicad build FILE --level edit|fast|medium|heavy)

Checking is graduated, as software is tested: what an edit touched first, then how the parts work together, the full
analysis at the end. aicad build alone runs at edit:
  edit    the unit tests: the checks about one part (its walls, its holes, whether it can be made) or one joint (a fit,
          a screw, a clearance between two parts), those of what changed; the rest replay. A check about a whole
          assembly (a motion, stiffness, a belt, the wiring) does not run: the line under the counts names it as out of
          date or never run, under fast.
From fast up every check runs, each in one or more forms:
  fast    do the parts work together, roughly? Coarse and cheap: a sweep's rest and end poses, the static
          clash. Most checks (min_wall, fits, a clearance from measure) are cheap and exact already: they are the
          same at every level and declare fast alone, which every level runs.
  medium  the middle ground: a basic sweep, each circuit sealed.
  heavy   exact and pedantic: the full certified sweep, a leak traced to its breach, build_order, the analysis kits'
          checks (thermal, vibration, growth, rf), anything that solves a complex model. A check with no lighter
          form runs only here.
A build at a level runs each check at its heaviest form at or below it. The rule that makes it safe: a lower level
may miss a problem, never invents one. A fast failure is real, so fix it at once; a fast pass means nothing found at
fast. Only a heavy pass is a pass of the design.

A heavier level waits for the lighter ones: a medium or heavy run measures the checks at fast first, then those at
medium, then heavy. When one fails, the heavier forms are held, not measured (a sweep still gets the form of the level
that failed), so an analysis never spends its time on a
model a quick check has already failed: heavy: 2 held until gap(a, b) passes (thermal.network, build_order). A check
that reads what an analysis solves waits with it. A held check has not passed. To run one all the same, name it
(--only thermal), or aicad analyse FILE for the analyses.

Running a level
  aicad build FILE [--level edit|fast|medium|heavy]
                                                 edit by default; aicad test, and the reads with --checks (inspect,
                                                 measure, query, render, export, drawing), take it too, fast by
                                                 default, as aicad.build() in Python; the MCP build and test tools
                                                 take level=.
  aicad export FILE --format fab                 runs heavy (replaying what is current), so a pack never ships on a
                                                 coarse pass; render --explode runs the build orders at heavy.
  --only NAME,... / --skip NAME,...              pick checks by name or prefix at any level; --only naming a check
                                                 heavier than the level runs it at its lightest form.
  --on PATH,...                                  keeps the checks declared on those parts and below (paths full or
                                                 relative to the root: --on engine.lubrication; a pattern's name,
                                                 engine.blocks, keeps each instance's); partial, as --only.
Working: ok at edit after each edit; --on SUBASSEMBLY --level medium when a sub-assembly is finished; --level medium
after a group of changes; ok at --level heavy before calling the design done. A project names its runs in
project.toml's [tasks] (aicad help tasks): aicad run build is edit, aicad run check medium, aicad run verify heavy, and a task of its own runs its checks at its level (aicad run sealing). A heavy
run outlasts a tool call: aicad run verify --async starts it as a job, read with aicad jobs wait (aicad help jobs).

On a declaration: runs_at=
  Any check takes runs_at= to move where it sits: min_wall(runs_at="heavy") on a slow check of your own runs it only
  at heavy; runs_at="fast" on a sweep cheap enough to run exactly every build runs its heaviest form at every level.
  runs_at="edit" keeps a check of a whole assembly in every build.
  It is part of the declaration, so of its cache key. A check's level never depends on how long it took, so a build
  says the same on every machine; a check over 60s at fast is named on a slow build's line, with runs_at= to move it.

What a build says
  ok — 133 checks passed at edit
  fast: 41 out of date (cables_ok, +3: last passed 2h ago); medium: 2 current (passed); heavy: 3 out of date (turns: last passed 2h ago; coolant, oil: last failed 2h ago):
    aicad build --level heavy
The counts line says the level. The line under it names, for each heavier level, what it would still check:
  current      the check cache holds that form's result (or a heavier form's, which stands in): it counts exactly as
               if it ran, and a current failure fails the build (its row says the form: FAIL turns [heavy]);
  out of date  a miss, with its last status and when, from the last-result index (.aicad/cache/checks-last.json);
  never run    no entry;
  held         this run stopped before it, at the lighter check named;
  not cached   an analysis kit's check (or one the cache cannot key): never current, run it to know (the line adds
               aicad analyse FILE for the analyses).
Ok at edit says nothing of the checks it names there: none of them has passed on this model until it reads current.
Exit 0 when every check passed at its level and every current result above it passed. The JSON adds "level" and
"above": {"medium": {"current", "stale", "never", "uncached"?}, "heavy": {...}}; a held one's row has "held", the check it
waits for; each check's row has its "level", the form it was measured at."""


__all__ = ["SCOPES", "BUILD", "DEFAULT", "LEVELS", "Level", "NAMES", "above", "check_runs_at", "form_at", "forms",
           "levels_text", "lowest", "near", "parse", "sits_at"]
