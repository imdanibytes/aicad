"""The golden tests' comparison (the identity oracles: the examples' goldens, `tests/examples/golden.py`, `test_cnc_golden`,
`mech/test_members_golden`, `examples/test_tip_golden`, `examples/test_facets_golden`, `examples/test_poses_golden`,
`examples/test_statics_golden`): strict, but for float
noise.

A golden recorded on one machine was read on another (theaiserver, 48 cores, and GitHub's CI runners, against the 4-CPU
cloud box that recorded it) with the same code: its frame solves' and plate superelements' last digits moved with the platform's
BLAS/LAPACK and OCCT (a belt's stretch 0.3427791791 against 0.3427792419; a tip band's printed 3-figure bounds a last
digit apart). So, and only so:

- a float compares within `REL` relative or `ABS` absolute (an int with an int exactly; a bool only with a bool);
- a string compares with its numbers taken out: the text between them identical, the same count of numbers, and each
  pair equal as printed, else within one unit of the last digit printed (the coarser of the two; a 3-figure figure
  on a rounding boundary flips it), else within `ABS_PRINTED` (a near-zero figure's noise is absolute), else within
  `REL`/`ABS` (a full-precision float in text). A whole number of one
  or two digits (a count) and a number in a name or a reference (`router.py:1105`, `M3`, `rods[0]`) have no
  last-digit allowance: they must be the same (a whole number of three or more digits may flip its last digit, as
  a 3-figure `420` printed from 419.6 can: a count that large changing by one is the one change this lets by);
- dicts by the same keys, lists by the same length, item by item; anything else by `==`.
"""
import math
import re

REL = 1e-5  # the frame solves move up to 1.8e-6 relative with the BLAS thread count (P1's note)
ABS = 1e-6  # mm (or the unit): a near-zero residual's noise (P1's 4e-9; a plotter seam couple that cancels to zero read
# 2.2e-7N on the cloud box and 5.5e-7N on GitHub's runners, of a 1.85N load)
# a printed figure's: a near-zero value left by cancellation carries the noise of the large ones it came from (1e-7 of
# a 20N closure; a closure under 1e-4 of the largest is no longer printed, as weak_router's y.bed–base read 0.000414N,
# 0.000412N and 0.000573N on three machines)
ABS_PRINTED = 1e-5
NUMBER = re.compile(r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
REFERENCE = re.compile(r"[\[:#_]")  # a number right after one of these is part of a reference or a name: exact


def _close(a: float, b: float) -> bool:
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return math.isclose(a, b, rel_tol=REL, abs_tol=ABS)


def _unit(text: str) -> float | None:
    """One unit of the last digit `text` (a number as printed) shows, or None for a whole number of under three
    digits (a count: exact)."""
    mantissa, _, exponent = text.lower().lstrip("-").partition("e")
    shift = int(exponent) if exponent else 0
    whole, dot, decimals = mantissa.partition(".")
    if not dot and not exponent and len(whole.lstrip("0")) < 3:
        return None
    return 10.0 ** (shift - len(decimals))


def _named(before: str, number: str) -> bool:
    """Whether `number`, after the text `before`, is part of a name or a reference: right after `[`, `:`, `#` or `_`
    (`rods[0]`, a source's `router.py:1105`), or a whole number right after a letter (`M3`, `Ø8`); a figure such as
    `x1.02` is not."""
    last = before[-1:]
    return bool(last) and (REFERENCE.match(last) is not None or (last.isalpha() and number.lstrip("-").isdigit()))


def _same_number(a: str, b: str, named: bool) -> bool:
    """Whether `a` and `b` (numbers as printed) are the same up to noise; `named`: part of a name or a reference (a
    source's line `router.py:1105`, `M3`, `rods[0]`), which has no last-digit allowance."""
    if a == b or named:
        return a == b
    x, y = float(a), float(b)
    units = [u for u in (_unit(a), _unit(b)) if u is not None]
    if len(units) == 2 and abs(x - y) <= max(units) * (1 + 1e-9):
        return True
    return _close(x, y) or (len(units) == 2 and abs(x - y) <= ABS_PRINTED)


def _text_mismatch(a: str, b: str) -> str | None:
    if a == b:
        return None
    words_a, words_b = NUMBER.split(a), NUMBER.split(b)
    nums_a, nums_b = NUMBER.findall(a), NUMBER.findall(b)
    if words_a != words_b or len(nums_a) != len(nums_b):
        at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        return f"text differs at {at}: {a[max(0, at - 60):at + 60]!r} against {b[max(0, at - 60):at + 60]!r}"
    for m, x, y in zip(NUMBER.finditer(a), nums_a, nums_b):
        if not _same_number(x, y, _named(a[:m.start()], x)):
            return f"number {x} against {y} in {a[:200]!r}"
    return None


def mismatch(got, want, where: str = "") -> str | None:
    """Where and how `got` differs from `want` beyond float noise (the module docstring), or None when it doesn't."""
    if isinstance(got, bool) or isinstance(want, bool):
        return None if got is want or (type(got) is type(want) and got == want) else f"{where}: {got!r} against {want!r}"
    if isinstance(got, float) or isinstance(want, float):
        if isinstance(got, (int, float)) and isinstance(want, (int, float)) and _close(float(got), float(want)):
            return None
        return f"{where}: {got!r} against {want!r}"
    if isinstance(got, str) and isinstance(want, str):
        found = _text_mismatch(got, want)
        return None if found is None else f"{where}: {found}"
    if isinstance(got, dict) and isinstance(want, dict):
        if got.keys() != want.keys():
            return f"{where}: keys {sorted(got.keys() ^ want.keys())} on one side only"
        for k in got:
            found = mismatch(got[k], want[k], f"{where}.{k}")
            if found is not None:
                return found
        return None
    if isinstance(got, (list, tuple)) and isinstance(want, (list, tuple)):
        if len(got) != len(want):
            return f"{where}: {len(got)} items against {len(want)}"
        for i, (x, y) in enumerate(zip(got, want)):
            found = mismatch(x, y, f"{where}[{i}]")
            if found is not None:
                return found
        return None
    return None if got == want and type(got) is type(want) else f"{where}: {got!r} against {want!r}"


def same(got, want) -> bool:
    return mismatch(got, want) is None


def assert_entries(key: str, part: str, got: list, want: list, limit: int = 4000) -> None:
    """Each of `got[part]`'s entries (check results, diagnostics) the same as the golden's, item by item, then the
    same count: every one that differs is named with how, as the engine's golden takes 50 minutes to read again, and
    the first is shown whole (cut at `limit`)."""
    import json

    found = [(i, how) for i, (a, b) in enumerate(zip(got, want)) if (how := mismatch(a, b)) is not None]
    if found:
        first, more = found[0][0], "".join(f"\n {part}[{i}]: {how[:600]}" for i, how in found[1:])
        raise AssertionError(f"{key} {part}[{first}] differs ({found[0][1][:600]}):\n got  {json.dumps(got[first])[:limit]}\n"
                             f" want {json.dumps(want[first])[:limit]}" + (f"\nand {len(found) - 1} more:{more}" if more else ""))
    assert len(got) == len(want), f"{key} {part}: {len(got)} entries, golden {len(want)}"


def unlevelled(checks: list, level: str | None = None) -> list:
    """A reply's check rows as recorded before check levels: each row's `"level"` (the form it was measured at, added
    by check levels) taken out, after asserting it is a level (and `level` where given: a build at fast measures its
    checks at fast, `--only` naming a heavier one at its lightest form), or absent (a card rule's row, measured at no
    form); every other key is the oracle's."""
    from aicad.levels import NAMES

    out = []
    for row in checks:
        row = dict(row)
        got = row.pop("level", None)
        assert got is None or (got in NAMES and (level is None or got == level)), (got, row.get("name"))
        out.append(row)
    return out


def as_recorded(build_fn):
    """`build_fn` (`aicad.build` or `aicad.project.build_file`) as the goldens recorded a build before check levels:
    every check at its exact form (check level heavy) but those then deferred, `build_order` and the analysis kits'
    declarations, which the run leaves above its level as it did then (the build is whole, not partial: its
    `unused-port` infos stand, as a plain build's did), and none held by another's failure, so a failing model's record
    keeps every check. A call's own `level=` wins. The run's choice of a form and of its stage
    (`kernel.measure.run._form`, `_stage_of`) are wrapped for the call: the build cache it uses must be its own (a copy of the
    project, as the goldens build)."""
    import functools
    from unittest import mock

    from aicad.fab.declare import BuildOrder
    from aicad.kernel.measure import run as measure_run
    from aicad.levels import Level

    real = measure_run._form

    def deferred(decl, label, run):
        return None if isinstance(decl, BuildOrder) or decl.analysis else real(decl, label, run)

    def recorded(*args, **kwargs):
        kwargs.setdefault("level", "heavy")
        with mock.patch.object(measure_run, "_form", deferred), \
                mock.patch.object(measure_run, "_stage_of", lambda *_: Level.FAST):
            return build_fn(*args, **kwargs)

    return functools.wraps(build_fn)(recorded)
