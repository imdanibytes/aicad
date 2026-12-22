"""A sweep (`aicad sim`): one param stepped over a range, the model built at each step, its probes and `--measure`
expressions read, and the table they make (`aicad.sim` has the overview).

**The range.** `KEY=START..STOP` with `steps` values, evenly spaced and both ends included (`inlet=3bar..8bar`,
`travel=-2.4mm..2.4mm`; START and STOP the same kind of quantity, in any of its units); or `KEY=V1,V2,...`, the values
listed (`inlet=3bar,5bar,8bar`), which may be catalog items (`bolt=M3,M4,M5`: the x axis then names them). The key is
an override's (`-o`): a root param (`inlet`) or a dotted one (`regulator.piston.lift`). The x axis reads in START's
unit (`3bar..8bar` in bar, `0.3MPa..0.8MPa` in MPa).

**A step.** `build_file` with the sweep's other overrides and this value, through the project's build cache (a part
whose params the value does not reach is a cache hit), checks run only with `checks=True`; then every part's
`probes()` (`read_probes`) and each measure expression (`kernel.measure_expr.measure`; it must read one number with a
unit: `distance(a, b)`, `volume(x)`, `x.mass`). A step whose build fails keeps its row, its readings empty and its
error said; a probe that fails at one step is that step's error and the others still read.

**Series.** Each probe is a series named by its `name`, or `<part path>: <name>` when two parts' probes share a name;
`only` keeps the series whose names start with one of its prefixes. A series' unit is its first reading's: a later
step reading another is that step's error (`probe-unit`). Each measure expression is a series named by itself."""
import math
import re
from dataclasses import dataclass, field

from aicad.errors import AicadError
from aicad.run_context import on_test_file

DEFAULT_STEPS = 11
MAX_STEPS = 201


class SweepError(AicadError):
    """A sweep that cannot run: a malformed range (`bad-sweep`)."""

    code = "bad-sweep"


@dataclass(frozen=True)
class Range:
    """The swept param: its override `key`, the override `texts` of its steps, the x value of each (`xs`, in `unit`;
    None for a list of catalog items, whose x axis is categorical) and the quantity's `dim` (None then too)."""

    key: str
    texts: tuple
    xs: tuple | None
    unit: str = ""
    dim: str | None = None


def _quantity(text: str, what: str):
    """`(quantity, unit word)` of an override text (`"3bar"`), or None when it is not a quantity."""
    from aicad.settings import _UNIT, _VALUE

    match = _VALUE.fullmatch(text.strip())
    if match is None:
        return None
    number, unit = match.groups()
    return float(number) * _UNIT[unit], unit


def _number_text(x: float) -> str:
    """A step's number as an override reads it back exactly (`repr`), but short when it is short: 3.5, not 3.5000."""
    text = f"{x:.12g}"
    return text if float(text) == x else repr(x)


def parse_range(text: str, steps: int | None = None) -> Range:
    """`"inlet=3bar..8bar"` (with `steps`, default `DEFAULT_STEPS`) or `"inlet=3bar,5bar,8bar"` as a `Range`;
    `bad-sweep` naming the fix otherwise."""
    from aicad.settings import _UNIT

    key, sep, spec = text.partition("=")
    key, spec = key.strip(), spec.strip()
    if not sep or not key or not spec:
        raise SweepError(f"expected KEY=START..STOP or KEY=V1,V2,... (inlet=3bar..8bar), got {text!r}")
    if steps is not None and not (2 <= steps <= MAX_STEPS):
        raise SweepError(f"--steps is 2 to {MAX_STEPS}, got {steps}")
    if ".." in spec:
        start, _, stop = spec.partition("..")
        a, b = _quantity(start, "start"), _quantity(stop, "stop")
        if a is None or b is None:
            bad = start if a is None else stop
            raise SweepError(f"{key}: a range's ends are quantities with a unit (3bar..8bar, -2.4mm..2.4mm), got "
                             f"{bad.strip()!r}")
        (qa, unit), (qb, _) = a, b
        if qa.dim != qb.dim:
            raise SweepError(f"{key}: the range's ends are a {qa.dim} and a {qb.dim}; give both the same kind")
        if qa.value == qb.value:
            raise SweepError(f"{key}: the range starts and stops at {start.strip()}; give two different ends")
        n = steps or DEFAULT_STEPS
        scale = _UNIT[unit].value
        lo, hi = qa.value / scale, qb.value / scale
        xs = tuple(lo + (hi - lo) * k / (n - 1) for k in range(n))
        xs = tuple(round(x, 12) for x in xs)
        return Range(key, tuple(f"{_number_text(x)}{unit}" for x in xs), xs, unit, qa.dim)
    if steps is not None:
        raise SweepError(f"{key}: --steps spaces a range (START..STOP); a list of values ({spec}) steps through them")
    items = [v.strip() for v in spec.split(",")]
    if len(items) < 2 or not all(items):
        raise SweepError(f"{key}: a list sweeps two or more values, comma-separated (3bar,5bar,8bar), got {spec!r}")
    if len(items) > MAX_STEPS:
        raise SweepError(f"{key}: at most {MAX_STEPS} values, got {len(items)}")
    found = [_quantity(v, key) for v in items]
    if all(f is not None for f in found):
        dims = {q.dim for q, _ in found}
        if len(dims) > 1:
            raise SweepError(f"{key}: the values are of different kinds ({', '.join(sorted(dims))}); give one kind")
        unit = found[0][1]
        scale = _UNIT[unit].value
        return Range(key, tuple(items), tuple(q.value / scale for q, _ in found), unit, found[0][0].dim)
    if any(f is not None for f in found):
        raise SweepError(f"{key}: the values mix quantities and names ({spec}); give one kind")
    return Range(key, tuple(items), None)


def unit_label(unit: str) -> str:
    """A unit as the chart writes it (`N*m` as `N·m`)."""
    return {"Nm": "N·m", "N*m": "N·m"}.get(unit, unit)


@dataclass
class Series:
    """A series: its `name`, `unit`, the part that declares it (`path`; the expression's own for a measure), its
    `kind` (`"probe"` or `"measure"`) and one value per step (None where it did not read)."""

    name: str
    unit: str
    path: str
    kind: str
    values: list = field(default_factory=list)


@dataclass
class SweepStep:
    """One step: the override `text`, its `x`, the build's `ok` (None without checks), the failed checks' names and
    the errors (`{"code", "message", "path"?}`: the build's, a probe's or a measure's)."""

    text: str
    x: float | None
    ok: bool | None = None
    failed: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    seconds: float = 0.0


def _series_names(probes: list) -> dict:
    """`(path, name) -> series name` of one step's probes: the name, or `<path>: <name>` when parts share it."""
    count: dict = {}
    for p in probes:
        count.setdefault(p.name, set()).add(p.path)
    return {(p.path, p.name): p.name if len(count[p.name]) == 1 else f"{p.path}: {p.name}" for p in probes}


def run(target: str, root, sweep: Range, *, overrides: dict | None = None, cache=None, checks: bool = False,
        only=None, measures=(), debug: bool = False, progress=None) -> dict:
    """Run `sweep` on `target`: `{"key", "unit", "dim", "steps": [Step], "series": [Series], "probes": [names]}`.
    `only`: series-name prefixes to keep (None: all). `progress(k, n, step)`, when given, is called after each
    step."""
    import time

    from aicad.kernel.measure_expr import measure
    from aicad.project import build_file
    from aicad.sim import read_probes

    series: dict = {}
    steps: list = []

    def put(name, unit, path, kind, k, value, step):
        s = series.get(name)
        if s is None:
            s = series[name] = Series(name, unit, path, kind, [None] * len(sweep.texts))
        if s.unit != unit:
            step.errors.append({"code": "probe-unit", "path": path,
                                "message": f"{name} read in {unit or 'no unit'} here, in {s.unit or 'no unit'} before"})
            return
        s.values[k] = value

    def kept(name) -> bool:
        return only is None or any(name.startswith(p) for p in only)

    hook = on_test_file.get()
    for k, text in enumerate(sweep.texts):
        if hook is not None:  # each step is a build of its own: the CLI's time limit bounds each
            hook(target)
        step = SweepStep(text, None if sweep.xs is None else sweep.xs[k])
        t0 = time.perf_counter()
        result = build_file(target, overrides={**(overrides or {}), sweep.key: text}, root=root, cache=cache,
                            debug=debug, checks=checks, spread=True)
        if checks:
            step.ok = result.ok
            step.failed = [c.name for c in result.checks if not c.passed]
        errors = [d for d in result.diagnostics if d.level == "error" and d.suppressed_reason is None]
        step.errors += [{"code": d.code, "message": d.message, "path": d.path} for d in errors]
        if result.built is not None:
            probes, failed = read_probes(result.built, result.profile)
            step.errors += failed
            names = _series_names(probes)
            for p in probes:
                name = names[(p.path, p.name)]
                if kept(name):
                    put(name, p.unit, p.path, "probe", k, p.value, step)
            for expr in measures:
                out = measure(result, expr)
                value = out.get("value")
                if "error" in out:
                    step.errors.append({"code": out["error"]["code"], "message": f"{expr}: {out['error']['message']}"})
                elif not (isinstance(value, dict) and set(value) == {"value", "unit"}
                          and isinstance(value["value"], (int, float))):
                    step.errors.append({"code": "bad-sweep", "message": f"{expr} reads {value!r}, not one number: "
                                        f"measure a number (distance(a, b), volume(x), x.mass, bbox(x).size.z)"})
                else:
                    put(expr, value["unit"], expr, "measure", k, float(value["value"]), step)
        step.seconds = time.perf_counter() - t0
        steps.append(step)
        if progress is not None:
            progress(k, len(sweep.texts), step)
    return {"key": sweep.key, "unit": sweep.unit, "dim": sweep.dim, "texts": list(sweep.texts),
            "xs": None if sweep.xs is None else list(sweep.xs), "steps": steps, "series": list(series.values())}


def to_dict(out: dict) -> dict:
    """The sweep's JSON (`"schema": 1`)."""
    return {
        "schema": 1, "key": out["key"], "unit": out["unit"], "values": out["texts"], "x": out["xs"],
        "series": [{"name": s.name, "unit": s.unit, "path": s.path, "kind": s.kind, "values": s.values}
                   for s in out["series"]],
        "steps": [{"value": st.text, "x": st.x, "ok": st.ok, "failed": st.failed, "errors": st.errors,
                   "seconds": round(st.seconds, 3)} for st in out["steps"]],
    }


def _cell(v) -> str:
    return "" if v is None else f"{v:.6g}"


def csv_text(out: dict) -> str:
    """The table as CSV: a row per step, the swept value, then each series (its unit in its header), then the
    checks' verdict (with checks) and the step's errors."""
    import csv
    import io

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    x_head = f"{out['key']} ({unit_label(out['unit'])})" if out["unit"] else out["key"]
    has_checks = any(st.ok is not None for st in out["steps"])
    w.writerow([x_head] + [f"{s.name} ({unit_label(s.unit)})" if s.unit else s.name for s in out["series"]]
               + (["checks"] if has_checks else []) + ["errors"])
    for k, st in enumerate(out["steps"]):
        x = _cell(st.x) if st.x is not None else st.text
        verdict = [] if not has_checks else ["ok" if st.ok else f"{len(st.failed)} failed" if st.failed else "failed"]
        w.writerow([x] + [_cell(s.values[k]) for s in out["series"]] + verdict
                   + ["; ".join(f"{e['code']}: {e['message']}" for e in st.errors)])
    return buf.getvalue()


def table_lines(out: dict, width: int = 14) -> list[str]:
    """The table as text: the swept value and each series a column (at most 6 series; the CSV has them all)."""
    shown = out["series"][:6]
    has_checks = any(st.ok is not None for st in out["steps"])

    def col(text: str) -> str:
        return text if len(text) <= width else text[: width - 1] + "…"

    head = [col(f"{out['key']} ({unit_label(out['unit'])})" if out["unit"] else out["key"])]
    head += [col(f"{s.name} ({unit_label(s.unit)})" if s.unit else s.name) for s in shown]
    lines = ["  ".join(h.rjust(width) for h in head) + ("  checks" if has_checks else "")]
    for k, st in enumerate(out["steps"]):
        row = [(_cell(st.x) if st.x is not None else st.text)] + [_cell(s.values[k]) or "-" for s in shown]
        tail = "" if not has_checks else ("  ok" if st.ok else f"  {len(st.failed)} failed" if st.failed else
                                           "  failed")
        lines.append("  ".join(col(c).rjust(width) for c in row) + tail)
    if len(out["series"]) > len(shown):
        lines.append(f"(+{len(out['series']) - len(shown)} more series in the CSV)")
    return lines


def finite(values) -> list:
    return [v for v in values if v is not None and math.isfinite(v)]


def file_stem(part: str, key: str) -> str:
    """`<part>-<key>`, safe as a file name (`regulator-inlet`, `gripper-fingers.travel`)."""
    return re.sub(r"[^A-Za-z0-9_.+-]", "_", f"{part}-{key}")
