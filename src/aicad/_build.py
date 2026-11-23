"""`aicad.build()`: the one call the AI makes after every edit (spec §5.1).

Record and evaluate the part, lint it, run its checks, and return a
`BuildResult`: diagnostics, check results, a compact text form
(`str(result)`, spec §4.3) and a JSON-ready `to_dict()`.

It never raises for a modelling error:

- While recording and evaluating, an `AicadError` stops the build as one
  error `Diagnostic`, and so does an ordinary exception raised by the user's
  own `build()` code (code `user-code-error`, message `"<ExcType>: <msg>"`,
  source the user's line that raised it).
- User code calling `sys.exit()` (a `SystemExit`) is a `user-code-error`
  too (`"SystemExit(3): build() must not exit the process"`), so a build
  never ends the process; a KeyboardInterrupt still propagates.
- While checking, any such error fails only the check (or the part's
  `checks()`, as a result named `checks`) it came from; every other result
  is kept.

An ordinary exception raised inside aicad itself is a bug and propagates.
The two are told apart by the innermost traceback frame that is either
aicad's or the user's. Frames in the standard library and installed packages
are skipped, so a `json.loads` failure called from a part file is the
user's. The flip side: part code whose frames have no real file (defined in
`<string>` via `exec`, or typed at a REPL) or that is installed non-editable
in site-packages is not recognised as user code, so its exceptions
propagate instead of becoming `user-code-error`.

This is the orchestration layer, so unlike `aicad.core` it may import the
kernel. It is `aicad._build` so that `aicad.build` is only the function."""
import ast
import contextlib
import os
import re
import sysconfig
import time
import tokenize
import traceback
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

from aicad import check_index
from aicad.checks import CheckFilter, CheckResult, Partial, slowest_of
from aicad.core.graph import ModelError, Ref
from aicad.core.part import Part, Port, _overrides, _stage, source_of
from aicad.core.part_class import same_target
from aicad.core.part_joints import allow_covers
from aicad.diagnostics import (ERROR, allowable, allowable_errors, analysis_codes, INFO, PACK_CODES, SCHEMA, WARNING,
                               Diagnostic, display_source, format_result, sort_diagnostics)
from aicad.errors import _PACKAGE, AicadError
from aicad import skills as _skills
from aicad.colour import check_colours
from aicad import verdicts
from aicad.guides import matching, pointers
from aicad.kernel import overlaps
from aicad.kernel.boolean import meeting_records, removed_volumes
from aicad.kernel.evaluate import Built, evaluate
from aicad.kernel.lint import lint
from aicad.kernel.measure import run_checks
from aicad.kernel.cards import rule_names, rule_paths, run_follows
from aicad.levels import DEFAULT, NAMES as LEVELS, parse as parse_level
from aicad.process import check_parts, named, process_of, processes
from aicad.profile import Profile, using
from aicad.timing import span, timed
from aicad.tree import evaluated_placements, part_tree
from aicad.core.graph import dict_nodes as _tree_nodes

USER_CODE_ERROR = "user-code-error"


@dataclass
class BuildResult:
    """The outcome of `build()`. `built` is None when evaluation failed.
    `ok` is True when there is no unsuppressed error diagnostic and no
    failed check; warnings and info never fail a build. `cache` is
    `{"hits": [part paths], "misses": [part paths]}` for a build given a
    cache (empty lists when it failed before evaluating anything, e.g. a
    loading error; a part whose own body failed is a miss), else None.
    `check_cache` is, for a build that ran its checks one by one through the
    check cache (`aicad.check_cache`: its whole verdicts missed), `{"hits",
    "misses", "uncached"}`: the checks replayed, measured and stored, and
    measured but not stored (with why), each `"<part>: <label>"`; else None.
    `to_dict()` leaves it out.
    `root` is the project root (`build_file()` sets it): the text form shows
    sources relative to it, or to the working directory when it is None.
    `tree` is the recorded part tree (`aicad.tree.part_tree`), partial when
    recording failed; None only when no part was ever constructed (a
    loading error). `profile` is the profile it was built under (None for
    a result made by hand); `measure`'s `mass()` reads its materials.
    `guides` is the URIs of the design guides the tree points to, which
    `build()` sets (with a `bad-guide` warning for each guide that does not
    load, `_with_guides`); None for a result made by hand, whose `to_dict()`
    matches its tree then. `skills` (M2d) is the skills the build points
    to, as `"skills"` entries (`aicad.skills.SkillMatch.to_dict`), set the
    same way with a `bad-skill` warning for each skill that does not load;
    None for a result made by hand, whose `to_dict()` matches its tree and
    diagnostic codes then. `cards` (M2e) is the spec cards the build
    follows, as `"cards"` entries (`card_entries`); None for a result made
    by hand, whose `to_dict()` reads them from its evaluated part (`[]`
    without one). `checked` is False for a build asked not to run its
    checks (`build(checks=False)`: `inspect`, `measure`, `query` and `render` by default), whose
    `checks` are then empty and whose `ok` says nothing about them. `partial` is the record of a
    build that ran only some of its checks (`build(only=, skip=)`: `aicad build --only`, `--skip`),
    an `aicad.checks.Partial`: such a build is never `ok`, whatever ran, and `passed` says whether
    what ran passed; None for a build of every check. `level` (check levels,
    `aicad.levels`) is the level its checks ran at, `"fast"`, `"medium"` or
    `"heavy"` (None for a build that ran none), and `above` what a heavier
    level would still check (`Above` each: a form of a declared check this
    level does not measure, current, out of date or never run, spec §5); a
    current result above that failed fails the build, as if it ran."""

    built: Built | None = field(repr=False)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    checks: list[CheckResult] = field(default_factory=list)
    cache: dict | None = None
    root: str | os.PathLike | None = None
    tree: dict | None = field(default=None, repr=False)
    profile: Profile | None = field(default=None, repr=False)
    guides: list[str] | None = field(default=None, repr=False)
    skills: list[dict] | None = field(default=None, repr=False)
    cards: list[dict] | None = field(default=None, repr=False)
    checked: bool = True
    partial: Partial | None = None
    # the build's wall time (s), which `build()` sets; None for a result made by hand
    seconds: float | None = field(default=None, repr=False)
    check_cache: dict | None = field(default=None, repr=False)
    level: str | None = None
    above: list = field(default_factory=list)

    @property
    def slowest(self) -> dict | None:
        """A build over a minute: its slowest check groups and the `--skip` to iterate without them
        (`aicad.checks.slowest_of`, probe FINDINGS quick fix 2), else None."""
        return slowest_of(self.seconds, self.checks, level=self.level)

    @property
    def passed(self) -> bool:
        """No unsuppressed error, no failed check and no current result above its level that failed: `ok`, for a
        build of every check."""
        return not any(d.level == ERROR and d.suppressed_reason is None for d in self.diagnostics) and all(
            c.passed for c in self.checks
        ) and not any(a.failed for a in self.above)

    @property
    def ok(self) -> bool:
        return self.passed and self.partial is None

    @timed("build.to_dict")
    def to_dict(self) -> dict:
        """JSON-ready (spec §4.3): `{"schema": 1, "ok", "diagnostics",
        "checks", "cache", "tree", "profile", "guides", "skills", "cards"}`.
        Diagnostics errors first (as in the text form),
        every check result (passed ones too), sources as recorded (absolute
        paths), `cache` the hits and misses, or None for a build without
        a cache, and `profile` the project defaults a part falls back to,
        `{"process", "material"}` (None for a result made by hand), and
        `guides` the URIs of the design guides the tree points to
        (`aicad.guides.matching`, M2c; deprecated, kept until the next
        schema), and `skills` the skills the build points to, sorted by
        name: `[{"name", "uri", "why", "checks": [{"id", "text"}]}]`
        (`aicad.skills.matching`, M2d), and `cards` the spec cards the build
        follows, sorted by name: `[{"name", "specs", "why", "checks": [{"id",
        "text", "source"}]}]`, `checks` the followed specs' conventions, each
        once. A build that skipped its checks adds `"checked":
        false`; any other leaves the key out. A partial build (`only=`,
        `skip=`) adds `"partial": {"only", "skip", "run", "of", "passed"}`
        (`Partial.to_dict`), its `ok` false; any other leaves the key out."""
        out = {
            "schema": SCHEMA,
            "ok": self.ok,
            "diagnostics": [d.to_dict() for d in sort_diagnostics(self.diagnostics)],
            "checks": [c.to_dict() for c in self.checks],
            "cache": ({"hits": list(self.cache["hits"]), "misses": list(self.cache["misses"])}
                      if self.cache is not None else None),
            "tree": self.tree,
            "profile": ({"process": self.profile.process, "material": self.profile.material}
                        if self.profile is not None else None),
            "guides": list(self.guides) if self.guides is not None else matching(self.tree),
            "skills": (list(self.skills) if self.skills is not None else
                       [m.to_dict() for m in _skills.matching(self.tree, [d.code for d in self.diagnostics])]),
            "cards": (list(self.cards) if self.cards is not None else
                      card_entries(_followed(self.built.part)) if self.built is not None else []),
        }
        if not self.checked:
            out["checked"] = False
        if self.partial is not None:
            out["partial"] = self.partial.to_dict(self.passed)
        slowest = self.slowest
        if slowest is not None:  # a build over a minute: `{"seconds", "groups", "hint"}`; any other leaves it out
            out["slowest"] = slowest
        if self.level is not None:  # check levels: the level it ran at, and what a heavier one would still check
            out["level"] = self.level
            out["above"] = above_dict(self.above)
        return out

    def __str__(self) -> str:
        return format_result(self)


BuildResult.__module__ = "aicad"


def build(
    part: Part, profile: Profile | None = None, *, overrides=None, cache=None, debug: bool = False,
    checks: bool = True, only=None, skip=None, refuse_unknown: bool = True, level=DEFAULT,
    fail_fast: bool = False, on=None,
) -> BuildResult:
    """Record, evaluate, lint and check `part` (and its descendants) against
    `profile` (default: `Profile()`). Evaluation errors stop the build with a
    single error diagnostic; an error while checking is added to the lint
    diagnostics. Diagnostics covered by a `Part.allow()` carry its reason.

    `profile` is the active profile for the whole run (recording,
    evaluation, lints and checks), so catalog helpers like `clearance()`
    called in a part's `build()` use it by default.

    `overrides` is an `aicad.project.Overrides` (as `build_file()` makes,
    with the root's own overrides already applied when it constructed
    `part`): each child part picks up its overrides as it is registered on
    its parent, and an override that matched no parameter once the whole
    tree is recorded is an `unknown-param` error.

    `cache` is an `aicad.cache.BuildCache`: each part whose key hits takes
    its local body from it, and `BuildResult.cache` lists the hits and misses.
    A build whose every part hits replays its whole verdicts; any other
    replays each check whose own inputs are unchanged (`aicad.check_cache`)
    and lists them in `BuildResult.check_cache`.

    With `debug`, each error diagnostic made from an exception carries
    `detail`: its formatted exception chain (the raw kernel exception
    included), which the text form shows under the row (spec §5.5).

    With `checks=False` the parts' checks and card rules do not run (the
    geometry and the lints do): `inspect`, `measure`, `query` and `render` read the geometry,
    and on a large model the checks are most of a cold build. The result's
    `checked` is False and it neither replays nor stores the cached
    verdicts. A port only a check could use is then not called unused, nor
    is an allow only a check's warning could use.

    `only` and `skip` (`aicad build --only cables_ok,turns --skip reach`;
    each a comma-separated string or a list of prefixes) run only the checks
    and card rules whose names start with one of `only` and none of `skip`
    (`aicad.checks.CheckFilter`), once every part's `checks()` has declared;
    what does not run is not measured, and the geometry is made whole, as
    the lints and the tree need it. The result is `partial`: never `ok`, its
    counts line `4 of 156 checks run (--only cables_ok)`. A prefix that
    starts no check's name refuses the checks, none running: an
    `unknown-check` error listing the prefixes the names start with
    (`refuse_unknown=False` keeps it: `aicad test` refuses one no part file
    has). A partial build neither replays nor stores the cached verdicts,
    nor calls a port or an allow unused (a skipped check could use it). An
    empty prefix raises `bad-check-args`.

    `fail_fast` (`--fail-fast`, #62): the checks cheapest first, stopped at the first that fails; partial
    too (`12 of 156 checks run (--fail-fast: stopped at its first failure, engine: turns(cycle))`).

    A part already recorded under another profile (an earlier `build()`
    with different fits), or recorded before these overrides applied, is
    not re-recorded in place: the build records a fresh copy of it
    (`_fresh_copy()`), so an older `BuildResult` keeps its feature graph
    and its references keep resolving.

    `on` (`--on engine.lubrication`, check levels): only the checks declared
    on those parts (paths, full or relative to the root) and below; partial,
    as `only`. A path that names no part refuses the checks (`unknown-path`).

    `level` (check levels, `aicad.levels`: `"fast"`, the default, `"medium"`
    or `"heavy"`) runs each check at its heaviest form at or below it; one
    whose lightest form is above it (`build_order`, the analysis kits') is
    declared and not run, unless `only=` names it. Each form a heavier level
    would measure is the result's `above`. The whole verdicts are cached
    apart for each level."""
    started = time.perf_counter()  # the result's `seconds`: a build over a minute names its slowest checks
    profile = profile if profile is not None else Profile()
    level = parse_level(level)
    chosen = CheckFilter.of(only, skip, refuse_unknown=refuse_unknown, fail_fast=fail_fast, on=on) if checks else None
    with using(profile):
        if part._recorded and (overrides is not None or not part.recorded_under(profile)):
            part = _fresh_copy(part, overrides)
        if overrides is None:
            result = _build(part, profile, cache=cache, debug=debug, checking=checks, chosen=chosen, level=level)
        else:
            token = _overrides.set(overrides)
            try:
                result = _build(part, profile, overrides, cache=cache, debug=debug, checking=checks, chosen=chosen,
                                level=level)
            finally:
                _overrides.reset(token)
    _collect_stores(cache)
    result.seconds = time.perf_counter() - started
    return result


def _collect_stores(cache) -> None:
    """M6c §8: after a build, collect the build cache's disk store and the solve store if what it stored took either
    past its cap (`aicad.store_gc`). It only saves disk: it never fails the build."""
    from aicad.kernel import solve_store

    with contextlib.suppress(Exception):  # a collector's bug must not fail a build
        if cache is not None:
            cache.after_build()
    with contextlib.suppress(Exception):
        solve_store.after_build()


def _fresh_copy(part: Part, overrides=None) -> Part:
    """An unrecorded copy of `part`: the same class and params
    (`type(part)(**part.params())`, so root overrides already applied carry
    over), the same external state (attributes set on it from outside its
    `build()`), under the same name and owner, so its paths read the same.
    `overrides` for the part itself are applied again; a child's are applied
    as the copy records (see `build()`)."""
    copy = type(part)(**part.params())
    object.__setattr__(copy, "_name", part._name)
    object.__setattr__(copy, "_owner", part._owner)
    for name, value in part._external.items():
        setattr(copy, name, value)
    for name in ("_placement", "_placed_by"):  # so `_build` still sees a placed root
        object.__setattr__(copy, name, part.__dict__.get(name))
    if overrides is not None:
        overrides.apply(copy)
    return copy


def _check_unplaced_root(part: Part) -> None:
    """The root has no parent, so nothing places it: a root built with
    `.at()`/`.on()` (`aicad.build(Bracket().at(...))`) is `bad-joint`
    rather than silently unplaced."""
    placement = part.__dict__.get("_placement")
    if placement is not None and part._owner is None:
        raise ModelError(
            f"{part.path} is the root part, so nothing places it: remove its .at()/.on(), or place it in a "
            "parent's build()",
            path=part.path, code="bad-joint", source=placement.source,
        )


def _record_tree(part: Part) -> None:
    for child in part.children.values():  # `.children` records
        _record_tree(child)


def _build(part: Part, profile: Profile, overrides=None, cache=None, debug: bool = False,
           checking: bool = True, chosen: CheckFilter | None = None, level=DEFAULT) -> BuildResult:
    from aicad.kernel import check_pool

    # this build's alone: one inside it (a model's import, a lint, a check) has its own, or none
    recipe, work = check_pool.RECIPE.get(), check_pool.WORK.get()
    tokens = check_pool.RECIPE.set(None), check_pool.WORK.set(None)
    try:
        return _built(part, profile, overrides, cache, debug, checking, chosen, level, recipe, work)
    finally:
        check_pool.RECIPE.reset(tokens[0])
        check_pool.WORK.reset(tokens[1])


def _built(part: Part, profile: Profile, overrides, cache, debug: bool, checking: bool, chosen, level,
           recipe, work) -> BuildResult:
    from aicad.kernel import check_pool

    stats = {"hits": [], "misses": []} if cache is not None else None
    kept = getattr(overrides, "kept", None)
    if kept is not None:
        kept.clear()
        overrides._overwritten.clear()
    try:
        _check_unplaced_root(part)
        with span("build.record"):
            _record_tree(part)
        if overrides is not None:
            overrides.check_unused(part)
        check_parts(part, profile)  # unknown-process, -material, a bad print_direction: before any geometry
        check_colours(part)  # bad-colour, also before any geometry
        with span("build.evaluate"):
            built = evaluate(part, cache, stats=stats)
        uncacheable = _uncacheable(stats)
    except (Exception, SystemExit) as err:  # SystemExit: user code calling sys.exit(); Ctrl-C still propagates
        diagnostic = _diagnostic(err, part, debug)
        if diagnostic is None:
            raise
        _uncacheable(stats)
        # what recording registered before the error (`Part._partial`)
        return _with_guides(BuildResult(None, [diagnostic, *_deprecations(part)], [], stats,
                                        tree=part_tree(part, profile), profile=profile, checked=checking), part)

    # the lints alone are not kept, nor a partial build's verdicts (the entry holds a whole build's)
    key = _verdict_key(cache, built, stats, profile, debug, level) if checking and chosen is None else None
    with span("build.verdicts"):
        stored = _stored_verdicts(cache, key)
    outer = verdicts._reads.get()  # this build runs inside another's checks, whose verdicts depend on its reads too
    partial = None
    above: list = []  # check levels: the forms above this level of the checks declared (`check_run.Above`)
    if stored is not None:
        diagnostics, checks, linted, reads = stored
        above = _stored_above(cache, key)
    else:
        reads = []
        token = verdicts._reads.set(reads)
        # track C: checks spread over workers only where each rebuilds warm (every part cached)
        spread = check_pool.PARALLEL.set(recipe if recipe is not None and not uncacheable else None)
        worker = check_pool.WORK.set(work)  # a check worker's own build (`check_pool.worker_main`)
        try:
            diagnostics, checks, linted, partial = _verdicts(part, built, profile, debug, checking, chosen, cache,
                                                             stats, level, above)
        finally:
            check_pool.WORK.reset(worker)
            check_pool.PARALLEL.reset(spread)
            verdicts._reads.reset(token)
        _store_verdicts(cache, key, part, diagnostics, checks, linted, reads)
        _store_above(cache, key, above)
    if outer is not None:
        outer.extend(reads)
    checked = checking and (chosen is None or partial is not None)  # a refused filter (unknown-check) ran none
    # a port a `gap` check measures from is used, as a jointed one is; without every check no port is known unused
    every = checked and partial is None
    gapped = {str(port) for c in checks for port in c.ports}
    diagnostics = [d for d in diagnostics if not (d.code == "unused-port" and (not every or d.path in gapped))]
    diagnostics += uncacheable + list(kept or ()) + _deprecations(part)
    with span("build.tree"):
        tree = part_tree(part, profile, evaluated_placements(built), removed_volumes(built), meeting_records(built),
                         _load_angles(built))
    check_stats = stats.pop("checks", None) if stats is not None else None
    return _with_guides(BuildResult(built, _apply_allows(part, diagnostics, report_unused=linted and every),
                                    checks, stats, tree=tree, profile=profile, checked=checked, partial=partial,
                                    check_cache=check_stats, level=str(level) if checked else None,
                                    above=_resolved_above(cache, part, above) if checked else []), part)


def _verdicts(part: Part, built: Built, profile: Profile, debug: bool, checking: bool = True,
              chosen: CheckFilter | None = None, cache=None,
              stats: dict | None = None, level=DEFAULT,
              above: list | None = None) -> tuple[list, list, bool, Partial | None]:
    """`(diagnostics, checks, linted, partial)`: the lints, checks and card
    rules of `built` (the lints alone when not `checking`). Lints and checks
    fail separately: an error in one keeps the other. `linted` is False when
    the lints raised. With `chosen` (`--only`, `--skip`) only the checks and
    card rules it keeps run, once every name is known, and `partial` is their
    record; a prefix that starts no name refuses them all (`unknown-check`,
    no check run, `partial` None). With a `cache` that keys verdicts, each
    check whose own key it holds is replayed (`aicad.check_cache`; a partial
    build's too: a check is keyed as in a full build), and `stats["checks"]`
    lists the replayed, measured and unkeyed checks (`{"hits", "misses",
    "uncached"}`), which `_build` moves to `BuildResult.check_cache`. Check
    levels: the checks run at `level`, and the forms a heavier one would
    measure are added to `above` (`check_run.Above`); the forms measured go
    to the last-result index (`aicad.check_index`)."""
    diagnostics: list[Diagnostic] = []
    checks: list[CheckResult] = []
    linted = True
    afters = []  # what the processes' build hooks yielded: each called on the diagnostics after the checks
    from aicad.kernel import check_pool

    try:
        if check_pool.WORK.get() is None:  # a check worker measures its checks alone (`check_pool`): no lints
            _stage("lint", part)
            # each process's build hook round the lints (`Process.build`: X1 §5, each cnc part's findings beside its
            # body in the cache); every hook is entered and its after kept though another's entry fails (its error
            # then stops the lints, as a lint's would: the wood process's held-flat step still runs after the checks)
            with span("build.lint"), contextlib.ExitStack() as hooks:
                failed = None
                for hook in _build_hooks():
                    try:
                        after = hooks.enter_context(named(hook)(cache))
                    except Exception as err:  # raised again below, once every other hook is entered
                        failed = failed or err
                        continue
                    if after is not None:
                        afters.append(after)
                if failed is not None:
                    raise failed
                diagnostics = lint(built, profile)
    except Exception as err:
        linted = False
        diagnostics.append(_diagnostic_or_raise(err, part, debug))
    if not checking:
        return diagnostics, checks, linted, None
    chose: dict[str, list[str]] = {}  # "names": every check's and card rule's name, once `select` has chosen
    stopped: list = []  # `--fail-fast`: (the failed check it stopped at, the checks left unmeasured)

    def select(declared: list[str], functions: list = (), paths: list = (), runs: list = ()):
        nonlocal chosen
        if chosen.on:  # `--on`: full paths, each naming a part of the tree (else unknown-path, no check run)
            chosen = _on_paths(chosen, built)
        rules = rule_names(built)
        every = [*declared, *rules]
        made = [*functions, *[None] * (len(every) - len(functions))]  # each check's function (rules none)
        where = [*paths, *[None] * (len(declared) - len(paths)), *rule_paths(built)]
        refused = chosen.refusal(every, part.path, made) if chosen.refuse_unknown else None
        if refused is not None:
            raise ModelError(refused, path=part.path, code="unknown-check")
        # whether the level runs each (card rules always): a heavier check left out is not counted as left out
        chose["runs"] = [*runs, *[True] * (len(every) - len(runs))]
        chose["names"], chose["functions"], chose["paths"] = every, made, where
        return chosen.wants

    store = _check_store(cache, profile, part)
    try:
        with span("build.checks"):
            naming = {"named": chosen.names} if chosen is not None else {}  # `--only` naming a heavier check runs it
            pairs, flat = [], []
            checks = run_checks(built, profile, on_error=_check_error, select=select if chosen else None,
                                store=store, level=level, above=above, pairs=pairs, flat=flat,
                                fail_fast=bool(chosen and chosen.fail_fast), stopped=stopped, **naming)
            diagnostics = overlaps.measured_by_checks(diagnostics, pairs)  # those pairs are the checks' to report
            for after in afters:  # a build hook's after the checks (the wood process's: a board held flat keeps no cup)
                diagnostics = after(diagnostics, flat)
    except Exception as err:
        diagnostics.append(_diagnostic_or_raise(err, part, debug))
    if store is not None:
        store.write_index()  # check levels: the forms measured, for a lighter build's line above its level
    if store is not None and stats is not None:
        stats["checks"] = {"hits": store.hits, "misses": store.misses, "uncached": store.uncached}
    if chosen is not None and "names" not in chose:  # refused, or failed before choosing: nothing chosen runs
        return diagnostics, checks, linted, None
    try:  # the card rules (M2e): a fault here never loses the checks above
        with span("build.follows"):
            checks += run_follows(built, profile, on_error=_check_error, wants=chosen.wants if chosen else None)
    except Exception as err:
        diagnostics.append(_diagnostic_or_raise(err, part, debug))
    diagnostics += _check_warnings(checks)
    if chosen is None:
        return diagnostics, checks, linted, None
    skipped = sum(r and not chosen.wants(n, f, p)
                  for n, f, p, r in zip(chose["names"], chose["functions"], chose["paths"], chose["runs"]))
    left = sum(n for _, n in stopped)
    return diagnostics, checks, linted, Partial(chosen, len(checks), len(checks) + skipped + left,
                                                tuple(chose["names"]), tuple(chose["functions"]),
                                                stopped[0][0] if stopped else None)


def _build_hooks() -> list:
    """Each process's build hook (`aicad.process.Process.build`), in the registry's order, each once."""
    return list(dict.fromkeys(p.build for p in processes().values() if p.build is not None))


def _check_store(cache, profile: Profile, part: Part | None = None):
    """The check cache's store for one run (`aicad.check_cache.CheckStore`), for a cache that keys verdicts
    (`BuildCache`); None for none. `part`: the build's root, which its last-result index keys under."""
    if getattr(cache, "verdict_key", None) is None:
        return None
    from aicad.check_cache import CheckStore

    return CheckStore(cache, profile, None if part is None else check_index.root_of(part))


def _on_paths(chosen: CheckFilter, built: Built) -> CheckFilter:
    """`chosen` with its `on` paths made full (one given relative to the root is under it); a path that names no part
    of the evaluated tree refuses the checks (`unknown-path`), naming the near ones."""
    import difflib

    from aicad.kernel.mass import nodes

    root = built.part.path
    paths = [n.part.path for n in nodes(built)]
    known = set(paths)
    full = []
    for p in chosen.on:
        candidate = p if p == root or p.startswith(root + ".") else f"{root}.{p}"
        if candidate not in known:
            close = difflib.get_close_matches(candidate, paths, n=3, cutoff=0.6)
            hint = f"; did you mean {', '.join(close)}?" if close else f"; paths start with {root!r}"
            raise ModelError(f"--on {p} names no part of {root}{hint}", path=root, code="unknown-path")
        full.append(candidate)
    return replace(chosen, on=tuple(dict.fromkeys(full)))


def _check_warnings(checks: list[CheckResult]) -> list[Diagnostic]:
    """G2b: a warning diagnostic for each passing check that warns (`CheckResult.warns`, an allowable code: a
    belt's rule that protects quiet running, a close inertia ratio), so `allow(code, reason=...)` takes it and the
    summary counts it; its path, source and message the check's, its flags the check's (`CheckResult.flags`: a
    screw_fits' into= holes, so `allow("short-engagement", on=...)` narrows it, R2)."""
    return [Diagnostic(WARNING, c.warns, c.path, f"{c.name}: {c.message}", source=c.source, flags=c.flags)
            for c in checks if c.warns is not None and c.passed]


def _verdict_key(cache, built: Built, stats: dict | None, profile: Profile, debug: bool,
                 level=DEFAULT) -> str | None:
    """The key `built`'s verdicts are cached under (`aicad.verdicts`), or
    None (not cached) without a cache that keys them, when a part was
    uncacheable, or when any node of the evaluated tree has no key: the
    root's key covers its whole tree only when every part in it is keyed.
    Nor when a part's class is defined inside a function: what its closure
    holds can change its `build()` or `checks()` and no key sees it. The key
    holds the tree's allows (`_allow_material`), and the run's check level
    (a heavy build's verdicts are never a fast one's)."""
    make = getattr(cache, "verdict_key", None)
    if (make is None or (stats or {}).get("uncacheable") or not _all_keyed(built)
            or any("<locals>" in type(p).__qualname__ for p in _recorded_parts(built.part))):
        return None
    allows = _allow_material(built.part)
    return make(built.key, profile, debug, [*allows, ["level", str(level)]])


def _allow_material(root: Part) -> list:
    """Every allow of the tree, as the verdict key holds them: `[part path,
    [code, reason] ..., [[code, reason, on, source] ...]]`. A stored
    diagnostic's scoped allows are kept as indices into the tree's
    (`_store_verdicts`), right only for the same allows, and an allow made
    under a condition no key sees would otherwise replay another tree's."""
    return [[path, sorted(part.allows.items()), [[a.code, a.reason, a.text, a.source] for a in part.scoped_allows]]
            for path, part in _allowing(root, {}).items()]


def _all_keyed(built: Built) -> bool:
    return built.key is not None and all(_all_keyed(child) for child in built.children.values())


def _stored_verdicts(cache, key: str | None):
    if key is None:
        return None
    data = cache.get(key)
    return None if data is None else verdicts.load(data)


def _store_verdicts(cache, key: str | None, part: Part, diagnostics: list, checks: list, linted: bool,
                    reads: list) -> None:
    """Store the verdicts under `key`, each diagnostic's flags as the
    indices of the scoped allows that cover them, with the project files
    read while they were computed (`aicad.verdicts`)."""
    if key is None:
        return
    scoped = _scoped_allows(part)
    covered = [[i for i, (_, a) in enumerate(scoped) if a.code == d.code and _covered(a.on, d.flags, d.code)]
               if d.flags else [] for d in diagnostics]
    data = verdicts.dump(diagnostics, checks, linted, covered, reads)
    if data is not None:
        cache.put(key, data)


def _above_key(key: str) -> str:
    """The key of the forms above the build's level (`check_run.Above`) stored beside the verdicts under `key`."""
    import hashlib

    return hashlib.sha256(f"above:{key}".encode()).hexdigest()


def _stored_above(cache, key: str) -> list:
    """The forms above its level of the checks a build whose verdicts are stored under `key` declared (none stored:
    none); their state is read afresh (`_resolved_above`): a heavier build since may have made one current."""
    import json

    from aicad.check_run import Above

    data = cache.get(_above_key(key))
    try:
        items = json.loads(data) if data is not None else []
    except ValueError:
        return []
    return [a for a in (Above.of(x) for x in items) if a is not None] if isinstance(items, list) else []


def _store_above(cache, key: str | None, above: list) -> None:
    import json

    if key is not None and above:
        cache.put(_above_key(key), json.dumps([a.to_list() for a in above]).encode())


@dataclass(frozen=True)
class AboveCheck:
    """One form above a build's level (check levels spec §5), with its state: `"current"` (the check cache holds
    its key, or a heavier form's: `result` is that stored result, counted as if it ran), `"stale"` (out of date: a
    miss, the last-result index has it: `status` and `at` are its last), or `"never"` (never run)."""

    level: str
    form: str
    path: str
    name: str
    state: str
    status: str | None = None
    at: float | None = None
    result: CheckResult | None = field(default=None, repr=False)

    @property
    def failed(self) -> bool:
        """A current result that failed: the build fails, as if it ran."""
        return self.state == "current" and self.status != "pass"


def _resolved_above(cache, part: Part, above: list) -> list[AboveCheck]:
    """Each of `above` (`check_run.Above`) with its state, read now from the check cache and the last-result index
    (`aicad.check_index`), in order."""
    index = check_index.read(check_index.index_path(cache)) if above else {}
    root = check_index.root_of(part)
    out = []
    for a in above:
        result = None
        for k in a.keys:
            data = cache.get(k) if cache is not None else None
            got = verdicts.load_check(data) if data is not None else None
            if got is not None:
                result = got[0]
                break
        if result is not None:
            out.append(AboveCheck(a.level, a.form, a.path, a.label, "current", result.status, result=result))
            continue
        last = check_index.entry(index, root, a.path, a.label, a.form)
        if last is not None:
            out.append(AboveCheck(a.level, a.form, a.path, a.label, "stale", last["status"], last["at"]))
        else:
            out.append(AboveCheck(a.level, a.form, a.path, a.label, "never"))
    return out


def above_dict(above: list) -> dict:
    """`BuildResult.to_dict()`'s `"above"`: by level, `{"current": [{"path", "name", "form", "status"}], "stale":
    [{"path", "name", "form", "status", "at"}], "never": [{"path", "name", "form"}]}`, a failed current entry with
    its `message`; a level with nothing above is left out."""
    out: dict = {}
    for a in sorted(above, key=lambda a: LEVELS.index(a.level)):  # lightest first
        row = {"path": a.path, "name": a.name, "form": a.form}
        if a.state != "never":
            row["status"] = a.status
        if a.state == "stale":
            row["at"] = a.at
        if a.failed and a.result is not None:
            row["message"] = a.result.message
        out.setdefault(a.level, {"current": [], "stale": [], "never": []})[a.state].append(row)
    return out


def _load_angles(built) -> dict | None:
    """`kernel.lint.load_angles` (the tree's `load_across`), or None when
    it cannot be read: a fact for skill matching never breaks a build."""
    from aicad.kernel.port_lints import load_angles

    try:
        return load_angles(built)
    except Exception:  # builtin-ok: matching falls back to the recorded tree
        return None


def _with_guides(result: BuildResult, part: Part) -> BuildResult:
    """Set `result.guides` from its tree (`aicad.guides.pointers`, which
    never raises) and add a `bad-guide` warning for each guide file or
    directory that could not be read: its path, and the fault. A broken
    guide never breaks a build reply. Likewise `result.skills`, from the
    tree and the build's diagnostic codes (`aicad.skills.pointers`), with a
    `bad-skill` warning for each skill that does not load (M2d). And
    `result.cards`, the cards `part`'s tree follows, and, for a build that
    evaluated, the `card-available` hints, before the skills read the codes
   , the `gears-available` hint, the `threads-available` hint and the
    `holes-available` hint."""
    with span("build.guides"):
        return _guided(result, part)


def _guided(result: BuildResult, part: Part) -> BuildResult:
    result.cards = card_entries(_followed(part))
    if result.built is not None:
        result.diagnostics += _card_hints(result.tree)
        result.diagnostics += _gear_hints(result.tree)
        result.diagnostics += _thread_hints(result.tree)
        result.diagnostics += _hole_hints(part, result.profile)
    result.diagnostics += _drill_hints(part)
    codes = [d.code for d in result.diagnostics]
    result.guides, problems = pointers(result.tree)
    found, skill_problems = _skills.pointers(result.tree, codes)
    result.skills = [m.to_dict() for m in found]
    result.diagnostics += [Diagnostic(WARNING, "bad-guide", err.path or "guides", err.message) for err in problems]
    result.diagnostics += [Diagnostic(WARNING, "bad-skill", err.path or "skills", err.message)
                           for err in skill_problems]
    return result


# --- spec cards -------------------------------------------------------------------


def _followed(part: Part) -> list[tuple[str, object]]:
    """`(part path, Follows)` for every `follows()` of the recorded parts, in
    tree order (as the tree lists them: a part whose `build()` failed has
    none, its partial children theirs)."""
    out = [(part.path, f) for f in part.__dict__.get("_follows", ())] if part.__dict__.get("_recorded") else []
    partial = part.__dict__.get("_partial")
    children = part.__dict__.get("_children", {}) if part._recorded or partial is None else partial[1]
    for child in children.values():
        out += _followed(child)
    return out


def card_entries(followed: list[tuple[str, object]]) -> list[dict]:
    """The reply's `"cards"`: a card per followed card, sorted by name,
    `{"name", "specs": [str(spec)], "why": ["follows on <path>"], "on":
    {str(spec): [path]}, "checks": [{"id", "text", "source"}]}`, `checks`
    its followed specs' conventions, each id once; `on` the parts that follow
    each spec, for the block's summary (`replies.cards_lines`)."""
    cards: dict[str, dict] = {}
    for path, follows in followed:
        spec = follows.spec
        entry = cards.setdefault(spec.card, {"name": spec.card, "specs": [], "why": [], "on": {}, "checks": []})
        for key, value in (("specs", str(spec)), ("why", f"follows on {path}")):
            if value not in entry[key]:
                entry[key].append(value)
        on = entry["on"].setdefault(str(spec), [])
        if path not in on:
            on.append(path)
        seen = {c["id"] for c in entry["checks"]}
        entry["checks"] += [{"id": c.id, "text": c.text, "source": str(c.source)} for c in spec.conventions
                            if c.id not in seen]
    return [cards[name] for name in sorted(cards)]


def _card_hints(tree: dict | None) -> list[Diagnostic]:
    """The `card-available` hints: an info per card whose keyword the
    build's part files name, in a docstring, comment or string constant
    (`tokenize`: code identifiers never match), as a whole word and in any
    case, when no node's `follows` names that card (`_card_available`), by
    card name. Text inside a class whose body sets `process = "none"` (a
    bought-in part, D1) is not read. The files are those the tree's sources name (the root part's
    module, the project modules its parts and features come from), the
    user's only. It reads only the files' text, never the model. A hint
    never breaks a build: a card module that does not load, or a card that
    cannot be described (`bad-card`), loses only its own hint."""
    import importlib.util

    from aicad.cards import _core as cards_core

    present = []
    for name in cards_core.CARD_MODULES:  # read when called: the tests extend it
        try:
            if importlib.util.find_spec(f"aicad.cards.{name}") is not None:  # written yet
                present.append(name)
        except Exception:  # builtin-ok: one card's fault loses only its own hint
            continue
    if tree is None or not present:
        return []
    try:
        followed = {f.get("card") for node in _tree_nodes(tree) for f in node.get("follows", ())}
        segments = []
        for file in _source_files(tree):  # D1: not inside a bought-in part's class (`process = "none"`)
            spans = _bought_in_spans(file)
            segments += [s for s in _text_segments(file) if not any(lo <= s[1] <= hi for lo, hi in spans)]
    except Exception:  # builtin-ok: the hint is advice, never a fault of the build
        return []
    hints = []
    for name in present:
        try:
            hints += _card_available(name, tree, followed, segments)
        except Exception:  # builtin-ok: one card's fault loses only its own hint
            continue
    return [hint for _, hint in sorted(hints, key=lambda pair: pair[0])]


def _card_available(module_name: str, tree: dict, followed: set, segments) -> list[tuple[str, Diagnostic]]:
    """`(card name, hint)` for each card the card module `module_name`
    registers, not followed, whose keyword
    `segments` name: its path the root part, its source the first place a
    keyword appears. Keywords shorter than 3 characters and the module's
    `WEAK_KEYWORDS` (generic words) do not count; the module's
    `HINT_KEYWORDS` (strong compounds of weak words, `2x4 studs`, too many
    to list among the card's keywords) count too."""
    import importlib

    from aicad.cards import CARDS, spec_call
    from aicad.profile import find_root

    dotted = f"aicad.cards.{module_name}"
    module = importlib.import_module(dotted)
    weak = {w.lower() for w in getattr(module, "WEAK_KEYWORDS", ())}
    out = []
    for card in sorted((c for c in CARDS.values() if c.module == dotted), key=lambda c: c.name):
        if card.name in followed:
            continue
        strong = [k for k in card.keywords if len(k) >= 3 and k.lower() not in weak]
        found = _first_keyword(strong + list(getattr(module, "HINT_KEYWORDS", ())), segments)
        if found is None:
            continue
        file, line, named = found
        source = f"{file}:{line}"
        out.append((card.name, Diagnostic(
            INFO, "card-available", tree["path"],
            f"{display_source(source, find_root(file))} names {named}: aicad has the card '{card.name}' (aicad card "
            f"{card.name}); follow it with self.follows({spec_call(card)}, ...) so the build checks it",
            source=source,
        )))
    return out


# --- the gears-available hint ---------------------------------------------------------

GEAR_WORDS = ("gear", "gears", "gearbox", "planetary", "involute")
# Generic alone (climbing gear, camping gear): as a card module's `WEAK_KEYWORDS`, never counted by itself, only in
# the compounds of `GEAR_HINT_WORDS` (fix round 1)
WEAK_GEAR_WORDS = ("gear",)
GEAR_HINT_WORDS = ("spur gear", "ring gear", "sun gear", "planet gear", "gear ratio", "gear train", "gear teeth")


def _gear_hints(tree: dict | None) -> list[Diagnostic]:
    """The `gears-available` hint (G1): an info at the first place the
    user's part files (`_source_files`) name a gear word in prose (a strong
    one of `GEAR_WORDS`, or a compound of `GEAR_HINT_WORDS`: `gear` alone is
    weak), when none of them imports aicad.kits.mech. Never breaks a build.
    Its skeleton is `_card_hints`'."""
    from aicad.profile import find_root

    if tree is None:
        return []
    try:
        files = _source_files(tree)
        if any(_uses_mech(f) for f in files):
            return []
        strong = [w for w in GEAR_WORDS if w not in WEAK_GEAR_WORDS] + list(GEAR_HINT_WORDS)
        found = _first_keyword(strong, [s for f in files for s in _text_segments(f)])
    except Exception:  # builtin-ok: the hint is advice, never a fault of the build
        return []
    if found is None:
        return []
    file, line, named = found
    source = f"{file}:{line}"
    return [Diagnostic(INFO, "gears-available", tree["path"],
                       f"{display_source(source, find_root(file))} names {named}: aicad has involute gears (aicad help "
                       "gears, aicad://reference/gears): mech.Planetary.options(ratio=, planets=, fits_in=) picks the tooth counts, "
                       "mech.gear_sketch and mech.ring_sketch draw them, mech.meshes_ok and mech.turns_ok prove they mesh "
                       "and turn", source=source)]


def _uses_mech(file: str) -> bool:
    """Whether `file` imports aicad.kits.mech (`import aicad.kits.mech`, `from aicad.kits.mech import ...`, `from
    aicad.kits import mech`); False when it does not parse."""
    try:
        module = ast.parse(Path(file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return False
    for node in ast.walk(module):
        if isinstance(node, ast.Import) and any(a.name == "aicad.kits.mech" or a.name.startswith("aicad.kits.mech.")
                                                for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and (
                node.module == "aicad.kits.mech" or node.module.startswith("aicad.kits.mech.")
                or (node.module == "aicad.kits" and any(a.name == "mech" for a in node.names))):
            return True
    return False


# --- the threads-available hint -----------------------------------------------------------------------

DESIGNATION = re.compile(r"\b(M(\d+(?:\.\d+)?)(?:x\d+(?:\.\d+)?)?|Tr\d+(?:\.\d+)?x\d+(?:\.\d+)?)\b")
# "thread" or "threads" as a word, not in a hyphenated compound (a thread-forming screw), nor "threaded" (a threaded
# insert): what a file drawing its own thread says
THREAD_WORD = re.compile(r"\bthreads?\b(?!-)", re.IGNORECASE)


def _thread_hints(tree: dict | None) -> list[Diagnostic]:
    """The `threads-available` hint (G2a, Decision 30): an info at the first `Loft(` or `Sketch.path(` call of a
    user part file that names a thread designation of M5 or larger (or Tr) and says "thread" in its prose, when no
    loaded file uses aicad.thread (an import of thread, Thread or threads_mate, or a hole.tapped call). Never breaks
    a build."""
    from aicad.profile import find_root

    if tree is None:
        return []
    try:
        files = _source_files(tree)
        if any(_uses_thread(f) for f in files):
            return []
        for file in files:
            found = _hand_thread(file)
            if found is not None:
                line, call, named = found
                source = f"{file}:{line}"
                spec = f'thread.{"trapezoidal" if named.startswith("Tr") else "metric"}("{named}")'
                return [Diagnostic(INFO, "threads-available", tree["path"],
                                   f"{display_source(source, find_root(file))} draws a {call} in a file that names "
                                   f"{named}: aicad has modelled threads (aicad help threads, "
                                   f"aicad://reference/threads): {spec}, Thread(t, length).on(face), "
                                   f"Holes(hole.tapped(t)), threads_mate(screw.thread, nut.tapped)", source=source)]
    except Exception:  # builtin-ok: the hint is advice, never a fault of the build
        return []
    return []


def _uses_thread(file: str) -> bool:
    """Whether `file` uses aicad's threads: imports `aicad.thread` (or `thread`, `Thread`, `threads_mate` from
    aicad), or calls `hole.tapped`; False when it does not parse."""
    try:
        module = ast.parse(Path(file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return False
    for node in ast.walk(module):
        if isinstance(node, ast.Import) and any(a.name == "aicad.thread" or a.name.startswith("aicad.thread.")
                                                for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and (
                node.module == "aicad.thread" or node.module.startswith("aicad.thread.")
                or (node.module == "aicad" and any(a.name in ("thread", "Thread", "threads_mate") for a in node.names))):
            return True
        if (isinstance(node, ast.Attribute) and node.attr == "tapped" and isinstance(node.value, ast.Name)
                and node.value.id == "hole"):
            return True
    return False


def _hand_thread(file: str) -> tuple[int, str, str] | None:
    """`(line, "Loft" or "Sketch.path", designation)` when `file` draws a Loft or a path and its prose names a
    thread designation of M5 or larger (or Tr) and the word thread or threads (`THREAD_WORD`); else None."""
    try:
        module = ast.parse(Path(file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return None
    calls = []
    for node in ast.walk(module):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id == "Loft":
                calls.append((node.lineno, "Loft"))
            elif (isinstance(f, ast.Attribute) and f.attr == "path" and isinstance(f.value, ast.Name)
                  and f.value.id == "Sketch"):
                calls.append((node.lineno, "Sketch.path"))
    if not calls:
        return None
    prose = " ".join(text for _, _, text in _text_segments(file))
    if THREAD_WORD.search(prose) is None:
        return None
    for m in DESIGNATION.finditer(prose):
        name, d = m.group(1), m.group(2)
        if d is None or float(d) >= 5:
            line, call = min(calls)
            return line, call, name
    return None


# --- the holes-available hint -------------------------------------------------------------------------

_UNITS = ("mm", "cm", "inch")  # the unit names a diameter typed by hand multiplies


def _bare_number(node) -> bool:
    """Whether an expression is a number literal, or one times a unit name (`3.7 * mm`, `mm * 3.7`): what a
    diameter typed by hand looks like."""
    def number(n) -> bool:
        return isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool)

    if number(node):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        sides = (node.left, node.right)
        return any(number(s) for s in sides) and any(
            (s.id if isinstance(s, ast.Name) else s.attr if isinstance(s, ast.Attribute) else None) in _UNITS
            for s in sides)
    return False


def _bare_diameter(tree: ast.AST, line: int) -> bool:
    """Whether the `Holes(...)` call on `line` of the module `tree` takes a bare diameter (its first argument, or
    `diameter=`)."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and node.lineno == line and (
                node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)) == "Holes":
            first = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "diameter"), None)
            return first is not None and _bare_number(first)
    return False


def _names(text: str, item) -> bool:
    """Whether the source `text` names the catalog `item` as a whole word (its name or its import name)."""
    from aicad.catalog import import_name

    return any(re.search(rf"(?<![\w.]){re.escape(n)}(?!\w)", text) for n in {item.name, import_name(item) or item.name})


def _hole_calls(d: float, text: str, profile: Profile) -> list[str]:
    """The spec constructors a bare diameter `d` (mm) on an FDM part may stand for, among the catalog hardware the
    source `text` names (a socket screw's ISO 273 clearances, any fit; an insert's hole), each once, in this order:
    the size the spec prints (nominal + `[fits] hole`: the call reproduces the hole); the unprinted nominal size,
    saying what the spec prints instead; the old `clearance()` size (nominal + `[fits] clearance`)."""
    from aicad.catalog import Bolt, Insert, clearance_table, import_name
    from aicad.catalog.data import ITEMS

    printed, clearance = profile.hole_allowance.value, profile.fits["clearance"].value
    found: dict[str, tuple[int, str]] = {}  # call -> (reading, its note)

    def add(call: str, nominal: float, what: str) -> None:
        for rank, extra in enumerate((printed, 0.0, clearance)):
            if abs(d - (nominal + extra)) <= 1e-6:
                note = "" if rank != 1 else (f" ({d:g}mm is {what}: the spec adds [fits] hole and prints "
                                             f"{round(nominal + printed, 6):g}mm)")
                if call not in found or rank < found[call][0]:
                    found[call] = (rank, note)
                return

    for item in ITEMS:
        if isinstance(item, Bolt) and item.head == "socket":
            sizes = (clearance_table(item) or {}).items()
            near = [(fit, s.value) for fit, s in sizes if any(abs(d - (s.value + e)) <= 1e-6
                                                             for e in (printed, 0.0, clearance))]
            if near and _names(text, item):
                name = import_name(item) or item.name
                for fit, nominal in near:
                    add(f"hole.clearance({name})" if fit == "normal" else f"hole.clearance({name}, {fit!r})",
                        nominal, "ISO 273's unprinted size")
        elif isinstance(item, Insert) and any(abs(d - (item.hole_d.value + e)) <= 1e-6 for e in (printed, 0.0)) \
                and _names(text, item):
            add(f"hole.insert({import_name(item) or item.name})", item.hole_d.value, "the insert's unprinted hole")
    # the readings in order (printed, nominal, old clearance), each call once; the catalog's order within a reading
    ordered = sorted(found.items(), key=lambda kv: kv[1][0])
    return [call + note for call, (_, note) in ordered]


def _hole_hints(part: Part, profile: Profile | None) -> list[Diagnostic]:
    """The `holes-available` hint (M6a spec §6, Decision 22): an info at each `Holes(...)` line of a printed (FDM)
    part of the recorded tree that takes a bare diameter (a number literal, or one times a unit) equal to a
    clearance or an insert hole of catalog hardware its file names, printed or not (`_hole_calls`), naming the spec
    constructors that know the screw, the process and the checks. A literal is read from the source (AST), never
    guessed from words (G1's lesson). Never breaks a build.

    Only parts whose process adds a hole allowance (`aicad.process.HoleRules.allowance`: FDM's; M6a Task 8
    decision): there a hand-typed diameter is wrong in a way the spec fixes (no `[fits] hole`, no teardrop). A part that is not printed (a drilled board, a bought or machined plate) is left alone:
    its bare diameters are the author's drilled sizes, which the spec would mostly reproduce (ISO 273's nominal
    sizes), and hinting at them added noise to existing non-printed parts (a process-`none` M4 plate's 4.5mm holes);
    the hint is skipped there even for the old `clearance()` size, which the spec would change."""
    from aicad.core.features import Holes

    p = profile if profile is not None else Profile()
    out, seen, files = [], set(), {}
    try:
        for node in _recorded_parts(part):
            if not processes()[process_of(node, p, strict=False).value].holes.allowance:
                continue
            for feature in node.__dict__.get("_features", ()):
                source = getattr(feature, "_source", None)
                if not isinstance(feature, Holes) or feature.spec is not None or not source or source in seen:
                    continue
                seen.add(source)
                file, _, line = source.rpartition(":")
                if not line.isdigit() or _kind(file) != "user":
                    continue
                if file not in files:
                    try:
                        text = Path(file).read_text(encoding="utf-8")
                        files[file] = (text, ast.parse(text))
                    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
                        files[file] = None
                if files[file] is None or not _bare_diameter(files[file][1], int(line)):
                    continue
                d = 2 * feature.r
                calls = _hole_calls(d, files[file][0], p)
                if calls:
                    out.append(Diagnostic(INFO, "holes-available", node.path,
                                          f"Holes({d:g}mm): {' or '.join(calls)} knows the screw, the process and its "
                                          "checks (aicad help holes, aicad://reference/holes)", source=source))
    except Exception:  # builtin-ok: the hint is advice, never a fault of the build
        return []
    return out


def _drill_hints(part: Part) -> list[Diagnostic]:
    """The `drilled-in-assembly` info (matched holes spec §6): a part of the recorded tree that an assembly of its
    file (or of its class's module) drills (`drill(self.<name>, ...)` in that assembly's build(), `self.<name>` made
    from the part's class: read from the source, AST), built here without that assembly, so none of those holes are
    in it. One line per part, naming the assembly and its drill() lines. Never breaks a build."""
    import importlib
    import sys

    from aicad.core.part import Assembly

    try:
        nodes = list(_recorded_parts(part))
        built_classes = {type(n) for n in nodes}
        modules = {type(n).__module__ for n in nodes}
        found: dict[int, tuple] = {}  # id(node) -> (node, [(assembly class, line, name)])
        for module_name in sorted(modules):
            module = sys.modules.get(module_name) or importlib.import_module(module_name)
            file = getattr(module, "__file__", None)
            if not file or _kind(file) != "user":
                continue
            text = Path(file).read_text(encoding="utf-8")
            if "drill(" not in text:
                continue
            for cls_node in ast.parse(text).body:
                cls = getattr(module, getattr(cls_node, "name", ""), None) if isinstance(cls_node, ast.ClassDef) \
                    else None
                if not isinstance(cls, type) or not issubclass(cls, Assembly) \
                        or any(issubclass(b, cls) for b in built_classes):  # it (or a variant of it) is built here
                    continue
                for drilled, line, name in _drills_in(cls_node, module):
                    for n in nodes:
                        if type(n) is drilled and not any(f.__dict__.get("_matched") is not None
                                                          for f in n.__dict__.get("_features", ())):
                            found.setdefault(id(n), (n, []))[1].append((cls, line, name))
        out = []
        for node, drills in found.values():
            cls, line, _ = drills[0]
            file = Path(sys.modules[cls.__module__].__file__).name
            names = [name for _, _, name in drills]
            listed = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")
            out.append(Diagnostic(
                INFO, "drilled-in-assembly", node.path,
                f"{node.path} ({type(node).__name__}) is drilled by {cls.__name__}'s build() ({listed}, {file}:{line}): "
                f"built without it, it has none of those holes; build {cls.__name__} to see them",
                source=getattr(node, "_source", None)))
        return out
    except Exception:  # builtin-ok: the hint is advice, never a fault of the build
        return []


def _drills_in(cls_node: ast.ClassDef, module) -> list[tuple[type, int, str]]:
    """`(the target's class, line, the holes' name)` of each `drill(self.<x>, ...)` in `cls_node`'s build(), the
    class read from the `self.<x> = <Class>(...)` assignment there (a name the module defines or imports); a name
    built by an f-string reads as written (`bracket_taps_{tag}{i}`)."""
    build = next((f for f in cls_node.body if isinstance(f, ast.FunctionDef) and f.name == "build"), None)
    if build is None:
        return []

    def self_attr(node) -> str | None:
        ok = isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self"
        return node.attr if ok else None

    made: dict[str, type] = {}
    for node in ast.walk(build):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            func = node.value.func
            while isinstance(func, ast.Attribute):  # Base().at(...): the call it is made by
                func = func.value.func if isinstance(func.value, ast.Call) else func.value
            made_cls = getattr(module, func.id, None) if isinstance(func, ast.Name) else None
            if isinstance(made_cls, type):
                for target in node.targets:
                    if self_attr(target) is not None:
                        made[self_attr(target)] = made_cls
    out = []
    for node in ast.walk(build):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "drill" \
                and len(node.args) >= 2 and self_attr(node.args[0]) in made:
            name = node.args[1]
            text = name.value if isinstance(name, ast.Constant) else ast.unparse(name).strip("f'\"")
            out.append((made[self_attr(node.args[0])], node.lineno, str(text)))
    return sorted(out, key=lambda d: d[1])


def _recorded_parts(part: Part):
    """`part` and every recorded part below it, parents first."""
    yield part
    for child in part.__dict__.get("_children", {}).values():
        yield from _recorded_parts(child)


def _source_files(tree: dict) -> list[str]:
    """The user's files the tree's sources name (any `"source": "file:LINE"`
    in it, the root part's first), each once."""
    files: dict[str, None] = {}

    def walk(value) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if key == "source" and isinstance(item, str):
                    file, sep, line = item.rpartition(":")
                    if sep and line.isdigit() and _kind(file) == "user" and os.path.isfile(file):
                        files.setdefault(file)
                else:
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(tree)
    return list(files)


# the tokens whose text is prose: docstrings and other strings, comments, and the text of f- and t-strings
_PROSE = {tokenize.STRING, tokenize.COMMENT} | {getattr(tokenize, name) for name in (
    "FSTRING_MIDDLE", "TSTRING_MIDDLE") if hasattr(tokenize, name)}


def _bought_in_spans(file: str) -> list[tuple[int, int]]:
    """The line spans of the class bodies in `file` that assign `process = "none"` (D1 spec §5: a bought-in part's
    docstring names its standard without designing to it); none when it does not parse."""
    try:
        module = ast.parse(Path(file).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return []
    spans = []
    for node in ast.walk(module):
        if isinstance(node, ast.ClassDef) and any(_sets_no_process(s) for s in node.body):
            spans.append((node.lineno, node.end_lineno))
    return spans


def _sets_no_process(statement: ast.stmt) -> bool:
    """Whether a class-body statement is `process = "none"` (or `process: str = "none"`)."""
    if isinstance(statement, ast.Assign):
        targets = statement.targets
    elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
        targets = [statement.target]
    else:
        return False
    return (any(isinstance(t, ast.Name) and t.id == "process" for t in targets)
            and isinstance(statement.value, ast.Constant) and statement.value.value == "none")


def _text_segments(file: str) -> list[tuple[str, int, str]]:
    """`(file, line, text)` of each string or comment token of `file`, in order; none when it does not read."""
    try:
        with tokenize.open(file) as stream:
            return [(file, token.start[0], token.string) for token in tokenize.generate_tokens(stream.readline)
                    if token.type in _PROSE]
    except (OSError, SyntaxError, UnicodeDecodeError, tokenize.TokenError):
        return []


@lru_cache(maxsize=4096)
def _keyword_pattern(keyword: str) -> re.Pattern:
    """`keyword` as a whole word or words, any case, any whitespace between them."""
    return re.compile(r"(?<!\w)" + r"\s+".join(re.escape(w) for w in keyword.split()) + r"(?!\w)", re.IGNORECASE)


def _first_keyword(keywords: list[str], segments) -> tuple[str, int, str] | None:
    """`(file, line, the words as written)` of the first place any of
    `keywords` appears as a whole word (any case; a space in a keyword
    matches any run of whitespace), the longest keyword at a place; None
    when none does. A keyword one of whose words appears nowhere in the
    segments (case folded) cannot match, so no pattern is compiled or
    searched for it: a build reads every card's keywords."""
    folded = "\n".join(text for _, _, text in segments).casefold()
    patterns = [_keyword_pattern(k) for k in keywords
                if k.split() and all(w.casefold() in folded for w in k.split())]
    if not patterns:
        return None
    for file, line, text in segments:
        hits = [m for m in (p.search(text) for p in patterns) if m is not None]
        if hits:
            first = min(hits, key=lambda m: (m.start(), -len(m.group())))
            return file, line + text.count("\n", 0, first.start()), " ".join(first.group().split())
    return None


def _deprecations(part: Part) -> list[Diagnostic]:
    """Every part's `deprecated` warnings (spec §3.7), in tree order, as far
    as recording got, one per line that used an old spelling: a `mate()`
    line recorded by several instances of one class reports once."""
    out, seen = [], set()
    for d in _walk_deprecations(part):
        if (d.message, d.source) not in seen:
            seen.add((d.message, d.source))
            out.append(d)
    return out


def _walk_deprecations(part: Part) -> list[Diagnostic]:
    """The `deprecated` warnings of `part` and its descendants: a part whose
    `build()` failed is walked through what it had registered
    (`Part._partial`)."""
    out = list(part.__dict__.get("_deprecations", ()))
    partial = part.__dict__.get("_partial")
    children = part.__dict__.get("_children", {}) if part._recorded or partial is None else partial[1]
    for child in children.values():
        out += _walk_deprecations(child)
    return out


def _uncacheable(stats: dict | None) -> list[Diagnostic]:
    """Info diagnostics for the parts `evaluate()` could not cache: their
    inputs changed after recording, or their state is not plain data
    (taken out of `stats`)."""
    parts = stats.pop("uncacheable", []) if stats is not None else []
    return [
        Diagnostic(
            INFO, "uncacheable-part", p.path,
            (f"{p.path} was not cached: its inputs changed after it was built (e.g. a list set on it was modified "
             "in place); set its values before it is used") if reason is None else
            (f"{p.path} was not cached, nor its ancestors: {reason}; pass values to a part as params (or plain "
             "data)"),
            source=p.__dict__.get("_recorded_at") or source_of(p),
        )
        for p, reason in parts
    ]


def _diagnostic_or_raise(err: Exception, root: Part, debug: bool = False) -> Diagnostic:
    diagnostic = _diagnostic(err, root, debug)
    if diagnostic is None:
        raise err
    return diagnostic


# --- allow() -----------------------------------------------------------------------------


def _allowing(part: Part, out: dict[str, Part]) -> dict[str, Part]:
    """`part path -> part` for every part in the tree that made an `allow()`, in tree order."""
    if part.allows or part.scoped_allows:
        out[part.path] = part
    for child in part.children.values():
        _allowing(child, out)
    return out


def _scoped_allows(root: Part, parts: dict[str, Part] | None = None) -> list[tuple[str, object]]:
    """`(part path, scoped allow)` of every `allow(code, on=x)` in the tree, in tree order."""
    parts = _allowing(root, {}) if parts is None else parts
    return [(path, a) for path, part in parts.items() for a in part.scoped_allows]


def _covered(on: object, flags: frozenset, code: str) -> bool:
    """Whether a scoped allow `on` covers a diagnostic of `code` flagging
    `flags`: every flag is `on` or inside it; or `on` is the port a port
    lint is about (its other flags, the features covering the port, are
    what it measured, not what it is about); or, for `port-obstructed`,
    `on` is the face ref the port is declared on (the port's own face); or,
    for `load-unstated` (flagging both ends of a joint) and `parts-overlap`
    (flagging both parts), `on` is a direct child holding either; or, for
    `internal-void` (flagging its cut),
    `on` is the part the cut cuts; or, for a lint whose info says `either`
    (`aicad.lints.LintInfo.either`: the mould kit's `mould-inside-corner`,
    flagging the features whose faces meet in the corner), `on` is any of
    them."""
    if all(allow_covers(on, flag) for flag in flags):
        return True
    ports = [f for f in flags if isinstance(f, Port)]
    if isinstance(on, Port):
        return any(allow_covers(on, f) for f in ports)
    if code == "internal-void" and isinstance(on, Part):
        # its flag is the cut: an allow on the part it cuts covers it too (round 2 of the final review, as B4)
        return any(getattr(f, "target", None) is on for f in flags)
    if code == "load-unstated" and isinstance(on, Part):
        # its flags are both ends of the joint, on two parts: a direct child holding either end covers it, as
        # its message and help recommend
        return any(allow_covers(on, f) for f in ports)
    from aicad.lints import lints

    info = lints().get(code)
    if info is not None and info.either:
        # its flags meet (a corner between two features: a wear bar's root in its groove): the one allowed is left
        return any(allow_covers(on, f) for f in flags)
    if code == "parts-overlap" and isinstance(on, Part):
        # its flags are the two parts: a child holding either covers it, as load-unstated's ends
        return any(allow_covers(on, f) for f in flags)
    if code == "port-obstructed" and isinstance(on, Ref):
        return any(isinstance(f.ref, Ref) and (same_target(on, f.ref) or on.tag.matches(f.ref.tag)) for f in ports)
    return False


def _apply_allows(root: Part, diagnostics: list[Diagnostic], *, report_unused: bool = True,
                  pack: bool = False) -> list[Diagnostic]:
    """Suppress each diagnostic allowed by its own part or an ancestor, by
    path component (`rack.tray` covers `rack.tray.tip`, not `rack.tray2`);
    the innermost allow wins. A scoped allow (`allow(code, on=x)`, M2d)
    comes first: it suppresses a diagnostic of its code whose every flag
    (`Diagnostic.flags`) is `x` or inside it (`allow_covers`).

    With `report_unused` (the lints ran), each allow that suppressed nothing,
    including one shadowed by an inner allow of the same code, adds an info
    `unused-allow` at its part and its `allow()` line; each scoped allow on
    its own. F1: an allow for one of `PACK_CODES` (raised only by the fab
    pack) is reported unused only with `pack` (the fab export, over the pack's diagnostics), never by a build; P3: one
    for `analysis_codes()` (an analysis kit's, raised only by `aicad analyse` or `--only <kind>`) never."""
    parts = _allowing(root, {})
    if not parts:
        return diagnostics
    allowances = {path: part.allows for path, part in parts.items()}
    scoped = _scoped_allows(root, parts)
    used: set[tuple[str, str]] = set()
    used_scoped: set[int] = set()
    allowed, by_analyses, errs = allowable(), analysis_codes(), allowable_errors()

    def reason_for(d: Diagnostic) -> str | None:
        if d.code not in allowed or (d.level == ERROR and d.code not in errs):  # R2: a CNC lint's error
            return None
        if d.flags:
            for i, (_, a) in enumerate(scoped):
                # cached verdicts (`aicad.verdicts`) carry which scoped allows covered their flags
                if a.code == d.code and (i in d.flags if isinstance(d.flags, verdicts.Covered)
                                         else _covered(a.on, d.flags, d.code)):
                    used_scoped.add(id(a))
                    return a.reason
        else:
            # a diagnostic that flags nothing narrower than its part (a blank over the stock sheet): a scoped allow on
            # that part, or on a part above it, from an assembly above (a kit's part, whose build() is not the
            # allower's), covers it
            for _, a in scoped:
                on = a.on.path if isinstance(a.on, Part) else None
                if a.code == d.code and on is not None and (d.path == on or d.path.startswith(on + ".")):
                    used_scoped.add(id(a))
                    return a.reason
        path = d.path
        while True:
            reason = allowances.get(path, {}).get(d.code)
            if reason is not None:
                used.add((path, d.code))
                return reason
            if "." not in path:
                return None
            path = path.rpartition(".")[0]

    out = []
    for d in diagnostics:
        reason = reason_for(d)
        out.append(d if reason is None else replace(d, suppressed_reason=reason))
    if report_unused:
        out += [
            Diagnostic(
                INFO, "unused-allow", path,
                f"{path}: allow('{code}') suppressed nothing: no {code} diagnostic on {path} or its descendants; "
                "remove it",
                source=part.__dict__.get("_allow_sources", {}).get(code),
            )
            for path, part in parts.items() for code in allowances[path] if (path, code) not in used
            and (pack or code not in PACK_CODES) and code not in by_analyses
        ]
        out += [
            Diagnostic(
                INFO, "unused-allow", path,
                f"{path}: allow('{a.code}', on={a.text}) suppressed nothing: no {a.code} diagnostic flagged only "
                f"{a.text}; remove it",
                source=a.source,
            )
            for path, a in scoped if id(a) not in used_scoped and (pack or a.code not in PACK_CODES)
            and a.code not in by_analyses
        ]
    return out


# --- exceptions -> diagnostics ----------------------------------------------------------------


@lru_cache(maxsize=1)
def _library_roots() -> tuple[str, ...]:
    paths = sysconfig.get_paths()
    roots = {paths[key] for key in ("stdlib", "platstdlib", "purelib", "platlib") if paths.get(key)}
    return tuple(os.path.join(os.path.realpath(r), "") for r in roots)


@lru_cache(maxsize=512)
def _kind(filename: str) -> str | None:
    """"aicad", "user", or None for frames to skip (no real file, standard
    library, installed packages)."""
    if filename.startswith(_PACKAGE):
        return "aicad"
    if filename.startswith("<") or os.path.realpath(filename).startswith(_library_roots()):
        return None
    return "user"


def _frames(tb):
    """`(kind, frame, lineno)` for each aicad or user traceback frame, outermost first."""
    while tb is not None:
        kind = _kind(tb.tb_frame.f_code.co_filename)
        if kind is not None:
            yield kind, tb.tb_frame, tb.tb_lineno
        tb = tb.tb_next


def _classify(err: Exception) -> tuple[bool, str | None, str | None]:
    """`(is_user_error, user_source, part_path)`: whether the innermost aicad
    or user frame is the user's; the innermost user frame's `file:LINE`; and
    the path of the part whose method that user frame (or an outer one) is."""
    frames = list(_frames(err.__traceback__))
    user = [(frame, line) for kind, frame, line in frames if kind == "user"]
    user_source = f"{user[-1][0].f_code.co_filename}:{user[-1][1]}" if user else None
    part_path = next(
        (f.f_locals["self"].path for f, _ in reversed(user) if isinstance(f.f_locals.get("self"), Part)), None
    )
    return bool(frames) and frames[-1][0] == "user", user_source, part_path


def _exception_text(err: Exception) -> str:
    text = str(err)
    return f"{type(err).__name__}: {text}" if text else type(err).__name__


def exit_text(err: SystemExit, what: str = "build()") -> str:
    """The message for user code that called `sys.exit()`: `"SystemExit(3):
    build() must not exit the process"` (the exit code, or the message)."""
    return f"SystemExit({err.code!r}): {what} must not exit the process"


def detail_of(err: BaseException, debug: bool) -> str | None:
    """With `debug`, `err`'s formatted exception chain (tracebacks and all
    the exceptions it was raised from), after a first line `OCCT: <status>`
    when the kernel recorded what a builder reported (`builder_status`, e.g.
    a fillet that is not done); None otherwise."""
    if not debug:
        return None
    chain = "".join(traceback.format_exception(err))
    status = getattr(err, "builder_status", None)
    return f"OCCT: {status}\n{chain}" if status else chain


def _diagnostic(err: Exception, root: Part, debug: bool = False) -> Diagnostic | None:
    """The error diagnostic for `err`, or None if it is an aicad bug. With
    `debug` it carries `detail` (`detail_of`)."""
    is_user, user_source, part_path = _classify(err)
    detail = detail_of(err, debug)
    if isinstance(err, SystemExit):  # user code ending the process: always the user's
        return Diagnostic(ERROR, USER_CODE_ERROR, part_path or root.path, exit_text(err), source=user_source,
                          detail=detail)
    if isinstance(err, AicadError):
        d = err.to_dict()
        return Diagnostic(
            ERROR, d["code"], d["path"] or part_path or root.path, d["message"],
            source=d["source"] or user_source or root._source, measured=err.measured, expected=err.expected,
            cause=d.get("cause"), detail=detail,
        )
    if not is_user:
        return None
    return Diagnostic(ERROR, USER_CODE_ERROR, part_path or root.path, _exception_text(err), source=user_source,
                      detail=detail)


def _check_error(err: Exception) -> tuple[str, str | None, str] | None:
    """`run_checks`' `on_error`: `(message, source, code)` for the failed
    check, or None (propagate) for an aicad bug."""
    is_user, user_source, _ = _classify(err)
    if isinstance(err, SystemExit):
        return exit_text(err, "checks()"), user_source, USER_CODE_ERROR
    if isinstance(err, AicadError):
        return str(err), err.source or user_source, err.code
    if not is_user:
        return None
    return _exception_text(err), user_source, USER_CODE_ERROR
