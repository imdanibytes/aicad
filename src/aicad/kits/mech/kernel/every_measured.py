"""`mech.every_ok`'s measurer (W2 spec §2.5 "Spaces", #82): its test read over every configuration of its space
(`spaces.scan`), the count held to what is expected, every failing margin to `margin=` and every passing one to
`clear=` (in the test's own unit: a band given in another fails, naming it); at the heavy level (`EveryHeavy`,
`heavy=` given) the passing configurations of least margin and the failing ones of greatest margin built
(`kernel.evaluate`) and read for overlapping parts as the `parts-overlap` lint reads a tree (`kernel.overlaps.lint`,
less what an allow, a relation or the lint's own exemptions accept): a passing configuration must build clear and a
failing one must overlap, or the test and the geometry disagree.

The test (and `heavy=`) is user code run by design: it runs inside `check_cache.keyed_user_code`, so the result is
stored keyed by the project's sources (each loaded project file in its reads), not measured every build."""
from aicad.check_cache import keyed_user_code
from aicad.checks import FAIL, PASS
from aicad.core.part import Part
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import check_result
from aicad.kernel.overlaps import accepted, lint
from aicad.kits.mech.spaces import TOL, EveryHeavy, _plural, config_text
from aicad.levels import Level, parse


def _expected(decl, total: int) -> str:
    e = decl.expect
    what = _plural(decl.what, total)
    count = {"one": f"one {decl.what} of {total}", "all": f"all {total} {what}", "none": f"none of {total} {what}"}
    got = count.get(e, f"{e} of {total} {what}")
    bands = ([f"every failing margin at or under -{decl.margin:g}{decl.unit}"] if decl.margin else []) + \
        ([f"every passing margin at or over {decl.clear:g}{decl.unit}"] if decl.clear else [])
    return ", ".join([got, *bands])


def _matches(decl, passing: int, total: int) -> bool:
    e = decl.expect
    return passing == {"one": 1, "all": total, "none": 0}.get(e, e)


UNITS = {"length": "mm", "angle": "deg"}


def _m(decl, m, dim=None) -> str:
    """A margin with its unit: the test's (`dim`, a margin it returned), else the bands' (`decl.unit`)."""
    return f"{m:.4g}{UNITS.get(dim, '') if dim is not None else decl.unit}"


def _unit_fault(decl, got) -> str | None:
    """Where `margin=`/`clear=` (given, non-zero) and the test's margins differ in dimension: the words of a failure,
    else None (a 0 band reads in any unit)."""
    if not got.margins or not (decl.margin or decl.clear) or decl.dim == got.dim:
        return None
    given = {"length": "a length", "angle": "an angle"}.get(decl.dim, "a plain number")
    test = f"{got.dim}s" if got.dim else "plain numbers"
    return (f"margin= and clear= are given as {given}, but the test returns {test}: give them in the test's unit "
            f"(every_ok compares them with its margins)")


def run_every(node, decl, call):
    """`decl.test` over `decl.space`, then (heavy, `EveryHeavy`) the geometry of the configurations nearest the
    boundary."""
    with keyed_user_code(decl.test):  # the test is user code by design: keyed by the project's sources
        got = decl.space.scan(decl.test, decl.k)
    total, passing = got.total, got.passing
    what, plural = decl.what, _plural(decl.what, total)
    expected = _expected(decl, total)
    if total == 0:
        return check_result(node, decl, FAIL, f"the space holds no {plural} (its where= keeps none): nothing to read",
                       0, expected)
    if decl.expect == "all" and passing == total:
        words = [f"all {total} {plural} pass"]
    else:
        words = [f"{passing} {_plural(what, passing)} of {total} pass{'es' if passing == 1 else ''}"]
    if got.least:
        m, _, config = got.least[0]
        words.append(f"the passing {what}{'' if passing == 1 else ' of least margin'}: {config_text(config)}"
                     + (f" at {_m(decl, m, got.dim)}" if m is not None else ""))
    if got.closest:
        m, _, config = got.closest[0]
        words.append(f"the closest failing {what}: {config_text(config)}" + (f" at {_m(decl, m, got.dim)}"
                                                                               if m is not None else ""))
    said = "; ".join(words)
    unit = _unit_fault(decl, got)
    if unit is not None:
        return check_result(node, decl, FAIL, f"{said}: {unit}", passing, expected, code="bad-check-args")
    faults = []
    if not _matches(decl, passing, total):
        faults.append(f"expected {expected.split(', every')[0]}")
    low = got.least[0] if got.least else None
    if got.margins and decl.clear and low is not None and low[0] < decl.clear - TOL:
        faults.append(f"a passing {what} {_m(decl, low[0], got.dim)} from failing, under the {_m(decl, decl.clear)} clear= "
                      f"({config_text(low[2])})")
    high = got.closest[0] if got.closest else None
    if got.margins and decl.margin and high is not None and high[0] > -decl.margin + TOL:
        faults.append(f"a failing {what} {_m(decl, -high[0], got.dim)} from passing, under the {_m(decl, decl.margin)} "
                      f"margin= ({config_text(high[2])})")
    if faults:
        return check_result(node, decl, FAIL, f"{said}: {'; '.join(faults)}", passing, expected)
    if isinstance(decl, EveryHeavy) and parse(call.level) >= Level.HEAVY:
        with keyed_user_code(decl.heavy):
            return _heavy(node, decl, got, said, expected)
    return check_result(node, decl, PASS, said, passing, expected)


def _overlaps(part) -> list:
    """The overlapping pairs of `part` built alone, as the `parts-overlap` lint finds them and less what it accepts."""
    built = evaluate(part)
    out = []
    for d in lint(built):
        a, b = tuple(d.flags) if len(d.flags) == 2 else (None, None)
        if a is not None and accepted(built, a, b):
            continue
        out.append(d)
    return out


def _heavy(node, decl, got, said: str, expected: str):
    """The heavy form: each configuration nearest the boundary built and read for overlaps (the module docstring)."""
    read = []
    for passes, entries in ((True, got.least), (False, got.closest)):
        for _, _, config in entries:
            part = decl.heavy(dict(config))
            if not isinstance(part, Part):
                return check_result(node, decl, FAIL, f"heavy= returned {type(part).__name__} for {config_text(config)}, "
                               f"not a part to build", None, expected)
            found = _overlaps(part)
            if passes and found:
                return check_result(node, decl, FAIL, f"{said}; but the passing {decl.what} {config_text(config)} builds "
                               f"with parts overlapping: {found[0].message.split(': move one')[0]} (the test and the "
                               f"geometry disagree)", len(found), expected, location=found[0].location)
            if not passes and not found:
                return check_result(node, decl, FAIL, f"{said}; but the failing {decl.what} {config_text(config)} builds "
                               f"clear (the test and the geometry disagree: what blocks it is not in its geometry)",
                               0, expected)
            read.append(passes)
    n_pass, n_fail = sum(read), len(read) - sum(read)
    return check_result(node, decl, PASS, f"{said}; built: {n_pass} passing clear, {n_fail} failing overlapping, as the "
                   f"test says", got.passing, expected)
