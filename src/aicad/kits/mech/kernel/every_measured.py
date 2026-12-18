"""`mech.every_ok`'s measurer (W2 spec §2.5 "Spaces", #82): its test read over every configuration of its space
(`spaces.scan`), the count held to what is expected and every margin to its band; at the heavy level (`EveryHeavy`,
`heavy=` given) the passing configurations of least margin and the failing ones of greatest margin built
(`kernel.evaluate`) and read for overlapping parts as the `parts-overlap` lint reads a tree (`kernel.overlaps.lint`,
less what an allow, a relation or the lint's own exemptions accept): a passing configuration must build clear and a
failing one must overlap, or the test and the geometry disagree."""
from aicad.checks import FAIL, PASS
from aicad.core.part import Part
from aicad.kernel.evaluate import evaluate
from aicad.kernel.overlaps import accepted, lint
from aicad.kernel.measure import _result
from aicad.kits.mech.spaces import TOL, EveryHeavy, _plural, config_text, scan
from aicad.levels import Level, parse


def _expected(decl, total: int) -> str:
    e = decl.expect
    what = _plural(decl.what, total)
    count = {"one": f"one {decl.what} of {total}", "all": f"all {total} {what}", "none": f"none of {total} {what}"}
    got = count.get(e, f"{e} of {total} {what}")
    return got + (f", every margin clear of 0 by {decl.margin:g}{decl.unit}" if decl.margin else "")


def _matches(decl, passing: int, total: int) -> bool:
    e = decl.expect
    return passing == {"one": 1, "all": total, "none": 0}.get(e, e)


def _m(decl, m) -> str:
    return f"{m:.4g}{decl.unit}"


def run_every(node, decl, call):
    """`decl.test` over `decl.space`, then (heavy, `EveryHeavy`) the geometry of the configurations nearest the
    boundary."""
    got = scan(decl.space, decl.test, decl.k)
    total, passing = got.total, got.passing
    what, plural = decl.what, _plural(decl.what, total)
    expected = _expected(decl, total)
    if total == 0:
        return _result(node, decl, FAIL, f"the space holds no {plural} (its where= keeps none): nothing to read",
                       0, expected)
    if decl.expect == "all" and passing == total:
        words = [f"all {total} {plural} pass"]
    else:
        words = [f"{passing} {_plural(what, passing)} of {total} pass{'es' if passing == 1 else ''}"]
    if got.least:
        m, _, config = got.least[0]
        words.append(f"the passing {what}{'' if passing == 1 else ' of least margin'}: {config_text(config)}"
                     + (f" at {_m(decl, m)}" if m is not None else ""))
    if got.closest:
        m, _, config = got.closest[0]
        words.append(f"the closest failing {what}: {config_text(config)}" + (f" at {_m(decl, m)}" if m is not None
                                                                               else ""))
    said = "; ".join(words)
    faults = []
    if not _matches(decl, passing, total):
        faults.append(f"expected {expected.split(', every')[0]}")
    if got.margins and decl.margin:
        low = got.least[0] if got.least else None
        if low is not None and low[0] < decl.margin - TOL:
            faults.append(f"a passing {what} {_m(decl, low[0])} from failing, under the {_m(decl, decl.margin)} margin "
                          f"({config_text(low[2])})")
        high = got.closest[0] if got.closest else None
        if high is not None and high[0] > -decl.margin + TOL:
            faults.append(f"a failing {what} {_m(decl, -high[0])} from passing, under the {_m(decl, decl.margin)} "
                          f"margin ({config_text(high[2])})")
    if faults:
        return _result(node, decl, FAIL, f"{said}: {'; '.join(faults)}", passing, expected)
    if isinstance(decl, EveryHeavy) and parse(call.level) >= Level.HEAVY:
        return _heavy(node, decl, got, said, expected)
    return _result(node, decl, PASS, said, passing, expected)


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
                return _result(node, decl, FAIL, f"heavy= returned {type(part).__name__} for {config_text(config)}, "
                               f"not a part to build", None, expected)
            found = _overlaps(part)
            if passes and found:
                return _result(node, decl, FAIL, f"{said}; but the passing {decl.what} {config_text(config)} builds "
                               f"with parts overlapping: {found[0].message.split(': move one')[0]} (the test and the "
                               f"geometry disagree)", len(found), expected, location=found[0].location)
            if not passes and not found:
                return _result(node, decl, FAIL, f"{said}; but the failing {decl.what} {config_text(config)} builds "
                               f"clear (the test and the geometry disagree: what blocks it is not in its geometry)",
                               0, expected)
            read.append(passes)
    n_pass, n_fail = sum(read), len(read) - sum(read)
    return _result(node, decl, PASS, f"{said}; built: {n_pass} passing clear, {n_fail} failing overlapping, as the "
                   f"test says", got.passing, expected)
