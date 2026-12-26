"""How a case's declarations are measured (`aicad.analysis.cases`): a check of the design again in its case, a limit
read against the value its facet has there, and whether the case can be read at all."""
import dataclasses
import math

from aicad.analysis.facets import facet_named
from aicad.analysis.givens import holder_of, subject_keys
from aicad.analysis.kernel.backbone_reader import backbone_for, reading
from aicad.analysis.kernel.compose import standing
from aicad.checks import FAIL, PASS, CheckResult
from aicad.core.foretold import Foretold, granted
from aicad.core.situation import SERVICE
from aicad.core.units import value_text
from aicad.errors import AicadError
from aicad.run_context import active_case, case_moments


def _within_case(case, run):
    token = active_case.set(case)
    try:
        return run()
    finally:
        active_case.reset(token)


def _at_worst(case, measure, badness) -> CheckResult:
    """`measure()` in `case`, at its worst by `badness(result)`: in one that runs in time, over each stage's end and every
    moment at which something it read is at its extremes (`run_context.case_moments`), saying when that is."""
    if case is None or not case.stages:
        return _within_case(case, measure)
    todo, done, read = {0.0, *(until for until, _ in case.stages)}, {}, set()
    token = case_moments.set(read)
    try:
        while todo:
            at = max(todo)
            done[at] = _within_case(case.moment(at), measure)
            todo = (todo | read) - set(done)
    finally:
        case_moments.reset(token)
    at = max(sorted(done, reverse=True), key=lambda t: badness(done[t]))
    got = done[at]
    of = f"the {len(done)} moments where what it reads turns or a stage ends"
    said = f"{_when(at)} into {case.label}, its worst of {of}" if any(badness(r) != badness(got) for r in done.values()) else \
        f"{_when(at)} into {case.label}, and no worse at any of {of}"
    begun = () if case.start is None else [g for g in case.start.givens if g not in case.givens]
    said += f", started with {', '.join(f'{g.subject} {g.facet}' for g in begun)} as given and the rest settled" if begun else \
        ", started from what it settles to (start= says otherwise)"
    return dataclasses.replace(got, message=f"{got.message}; {said}", foretells=tuple(
        dataclasses.replace(f, how=f"{f.how}, {_when(at)} into it") for f in got.foretells))


def _when(at: float) -> str:
    whole = round(at)
    if at < 60:
        return f"{at:.3g}s"
    return f"{whole // 3600}h{whole % 3600 // 60:02}m" if whole >= 3600 else f"{whole // 60}m{whole % 60:02}s"


def in_case(node, decl, call) -> CheckResult:
    """The declaration `decl` stands for, measured in its case, under this one's name."""
    got = _at_worst(decl.case, lambda: call.again(standing(node), decl.inner),
                    lambda r: (r.status == FAIL, r.warns is not None))
    return dataclasses.replace(got, name=decl.label, foretells=tuple(
        dataclasses.replace(f, what=f"{f.what} in '{decl.case.label}'", how=f"{f.how}, {_given(decl.case)}")
        for f in got.foretells if decl.case.during == SERVICE))  # while it is made, there is no machine to read


def _given(case) -> str:
    """What `case` is, as somebody trying it on the real thing sets it up."""
    if case is None:
        return "with nothing given"
    begun = _stated(case if case.start is None else case.start)
    course = [f"to {_when(until)} {_stated(stage)}" for until, stage in case.stages]
    return f"in '{case.label}' ({'; then '.join([f'settled with {begun}', *course]) if course else begun})"


def _stated(case) -> str:
    said = [case.surroundings.said()] if case.surroundings else []
    return ", ".join([*said, *(f"{g.subject} {g.facet} {value_text(g.value)} {facet_named(g.facet).unit}".rstrip() for g in case.givens)]) \
        or "nothing given"


def case_holds(node, decl, call) -> CheckResult:
    def said(status, words, code=None):
        return CheckResult(decl.label, node.part.path, status, f"{decl.label}: {words}", source=decl.source, code=code)
    if decl.problems:
        return said(FAIL, "; ".join(decl.problems), "bad-sim")
    every = decl.case.every_given()
    for g in every:
        backbone = backbone_for(holder_of(g.subject), call.profile)
        if not any(backbone.has(k) for k in subject_keys(g.subject, facet_named(g.facet))):
            return said(FAIL, f"{g.subject} has no {g.facet} here to give", "bad-sim")
    return said(PASS, ", ".join([*([decl.case.surroundings.said()] if decl.case.surroundings else []),
                                 *(f"{g.subject} {g.facet}" for g in every)] or ["nothing"]) + " given")


def within(node, decl, call) -> CheckResult:
    far = {}

    def measure() -> CheckResult:
        got, over = _within(node, decl, call)
        far[id(got)] = over
        return got
    return _at_worst(decl.case, measure, lambda r: (r.status == FAIL, r.warns is not None, far[id(r)]))


def _within(node, decl, call) -> tuple:
    """`(its result, how far past the limit it is)`. A limit holds where every value it covers, and the whole of each one's band, is inside it; where only a band
    crosses it, it passes with the warning `limit-band`; where no value is known, or one is outside what its analysis
    covers, it is `not-shown`: a failure, for a limit nobody could check is not one that holds."""
    limit = decl.limit
    spec = facet_named(limit.facet)
    low, high = (None if v is None else spec.value_of(v) for v in (limit.at_least, limit.at_most))

    def foretold(key, got) -> tuple:
        # a vector or a grid is no one number to read, and while it is made there is no machine to read
        if spec.form.dims or (decl.case is not None and decl.case.during != SERVICE):
            return ()
        band = got.bands.get(key, (None, None))
        return (Foretold(decl.label, f"measure {key.path}'s {limit.facet}, {_given(decl.case)}", spec.unit, "running",
                         got.values[key], *band, at_least=low, at_most=high, parts=(part.path,) if part is not None else (),
                         assumes=granted(got.assumed)),)

    def said(status, words, value=None, code=None, warns=None, over=-math.inf, foretells=()):
        return CheckResult(decl.label, node.part.path, status, f"{decl.label}: {words}", value,
                           " to ".join(spec.form.cell(v, None) for v in (low, high) if v is not None) + f" {spec.unit}",
                           source=decl.source, code=code, warns=warns, foretells=foretells), over
    read, unknown = [], []
    part = holder_of(limit.subject)
    for key in subject_keys(limit.subject, spec):
        try:
            got = reading(key, limit.facet, part, call.profile)
        except AicadError as err:
            if err.code != "missing-input":
                raise
            unknown.append((key, str(err)))
            continue
        if key in got.doubts:
            unknown.insert(0, (key, got.doubts[key]))
        read.append((_over(spec, got.values[key], low, high), key, got))
    if not read:
        if decl.also:
            return said(PASS, "nothing gives it at rest; each sim reads it")
        why = unknown[0][1] if unknown else f"{limit.subject} has no {limit.facet}"
        return said(FAIL, f"not shown: {why}", code="not-shown")
    over, key, got = max(read, key=lambda r: r[0])
    value, band = got.values[key], got.bands.get(key)
    what = f"{key.path} is {spec.form.cell(value, band)} {spec.unit} ({got.origins.get(key, got.writer)})"
    if over > 0:
        return said(FAIL, what, value, code="limit-broken", over=over)
    doubted = next(((k, why) for k, why in unknown if any(k == r[1] for r in read)), None)
    if doubted is not None:
        return said(FAIL, f"not shown: {doubted[0].path}: {doubted[1]}", value, code="not-shown")
    for _, k, v in read:
        if k in v.bands and max(_over(spec, end, low, high) for end in v.bands[k]) > 0:
            return said(PASS, f"{k.path} is {spec.form.cell(v.values[k], v.bands[k])} {spec.unit}, and its range crosses "
                              f"the limit: narrow what is assumed, or allow('limit-band', reason=...)", v.values[k],
                        warns="limit-band", over=over, foretells=foretold(k, v))
    return said(PASS, what, value, over=over, foretells=foretold(key, got))


def _over(spec, value, low, high) -> float:
    """How far `value` is past the nearer end, in the facet's unit: under 0 inside."""
    flat = spec.form.flat
    return max([b - a for v in (low,) if v is not None for a, b in zip(flat(value), flat(v))]
               + [a - b for v in (high,) if v is not None for a, b in zip(flat(value), flat(v))])
