"""Check levels (spec `2026-11-22-aicad-check-levels-design.md` §3, §4): a check's forms, coarse to exact, and the
form a run's level measures it at.

- `Level`: `fast < medium < heavy`, a `str` (`"fast"`), ordered by fidelity.
- A declaration type says which forms it has (`Declaration.levels`, `("fast",)` by default: cheap and exact, the same
  at every level); a declaration may move where it sits (`runs_at=`, set by `aicad.checks.declares`): it then runs
  only from that level up, at its heaviest form.
- `form_at(decl, level)`: the form a run at `level` measures `decl` at, or None when it has none there (its lowest
  form is above the level): the run leaves it out and reports it above (`aicad._build.BuildResult.above`).
- `above(decl, level)`: the forms a heavier run would measure that this one does not, `(level, form)` each.

A lower level may miss a problem, never invent one: a lighter form reports a failure only when it is real.

Pure Python: never imports OCP or the kernel."""
import enum

from aicad.errors import AicadError


class Level(enum.StrEnum):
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
NAMES = tuple(str(level) for level in LEVELS)  # ("fast", "medium", "heavy"): the CLI's choices


def parse(text, *, code: str = "bad-check-args", what: str = "level") -> Level:
    """`text` as a `Level` (a `Level` as it is): anything else is an `AicadError` of `code` naming the levels."""
    if isinstance(text, Level):
        return text
    if isinstance(text, str):
        try:
            return Level(text.strip().lower())
        except ValueError:
            pass
    from aicad.core.units import value_text

    raise AicadError(f"{what} must be one of {', '.join(NAMES)}, got {value_text(text)}", code=code)


def forms(decl_or_type) -> tuple[Level, ...]:
    """The forms a declaration (or its type) has, lightest first (`Declaration.levels`)."""
    klass = decl_or_type if isinstance(decl_or_type, type) else type(decl_or_type)
    return tuple(sorted({parse(f, code="bad-kit", what=f"{klass.__name__}.levels") for f in klass.levels},
                        key=lambda f: f.rank))


def form_at(decl, level) -> Level | None:
    """The form a run at `level` measures `decl` at: its heaviest form at or below `level`; for a declaration with
    `runs_at`, its heaviest form when `level` is at or above `runs_at`; None when it has none there."""
    level = parse(level)
    have = forms(decl)
    if not have:
        return None
    runs_at = getattr(decl, "runs_at", None)
    if runs_at is not None:
        return have[-1] if level >= runs_at else None
    below = [f for f in have if f <= level]
    return below[-1] if below else None


def lowest(decl) -> Level:
    """The form a run that names `decl` (`--only NAME`) measures it at when the run's level has none: its lightest
    (or, with `runs_at`, its heaviest, the one form it runs)."""
    have = forms(decl)
    return have[-1] if getattr(decl, "runs_at", None) is not None else have[0]


def sits_at(decl) -> Level:
    """The lowest level at which `decl` runs at all."""
    runs_at = getattr(decl, "runs_at", None)
    return parse(runs_at) if runs_at is not None else forms(decl)[0]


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


__all__ = ["DEFAULT", "LEVELS", "Level", "NAMES", "above", "check_runs_at", "form_at", "forms", "lowest", "parse",
           "sits_at"]
