"""Hole and edge callouts (M9 spec §8; ISO 129-1, ISO 6410): the text a drawing's leader carries, printed from the
same `HoleCall` the hole table's cells are (`fab.tables.HoleCall`, which `kernel.fab_holes` builds), never parsed
back out of those cells. Pure.

- `hole_text(call, n)`: one feature's holes on one face, `n` of them:
  - clearance `4× ⌀5.5 THRU`; counterbore `4× ⌀5.5 THRU, ⌴ ⌀9.5 ↧5.4`; countersink `⌀5.5 THRU, ⌵ ⌀10.4 × 90°`;
  - tapped `2× M4×0.7 ↧10, tap drill ⌀3.3 ↧14` (a through thread or drill reads `THRU`);
  - insert `4× ⌀4.2 ↧6 for M3 heat-set`; pilot `⌀2.5 ↧10 pilot for M3`;
  - slot `2× slot 5.5 × 11.5 THRU` (its width and overall length), its seat a slot too;
  - bore with a fit `⌀8 H7 (+0.015/0) THRU` (`drawing.tolerance.fit_text`), on its spec's nominal size; a shouldered
    bearing bore's fit on its seat, the lip plain: `⌀20 THRU, ⌴ ⌀22 H7 (+0.021/0) ↧7`; a fit outside
    the tables reads its plain name and is a gap (`fit not in the table: H7 at ⌀600`), as is a fit that is no ISO 286
    class; a press fit reads `⌀8 (press fit) ↧10`, its gap `press fit at ⌀8: give the interference on the drawing`;
    a split bore (`mech.split_bore`) adds what it is bored with: `⌀30 H7 (+0.021/0) THRU, bored with cap bolted on`;
  - anything else (a plain `Holes(d)`, a nut trap, a panel cut) `⌀8 THRU`, its seats after it;
  - a hole off square to the shop axes adds which way its drill runs: `⌀8 THRU, drilled 12° off square toward -X`.
  `(text, gaps)`.
- `hole_callouts(rows)`: the `HoleRow`s grouped by feature (their letter) and face, in table order, one `Callout`
  each, led to its lowest-numbered hole.
- `far_text(face)`: what a callout of holes its view sees from the far side adds, `from -Z (far side)`.
- `edge_text(kind, size, n)`: a fillet's `4× R3`, a chamfer's `C1`."""
from dataclasses import dataclass

from aicad.core import iso286 as tolerance
from aicad.hole.spec import BORE_FITS

TIMES = "×"


def _n(x: float) -> str:
    return tolerance.num(x, 3)


def count_text(n: int) -> str:
    return f"{n}{TIMES} " if n > 1 else ""


def run_text(numbers) -> str:
    """The sorted whole `numbers` as `1-4` where three or more run on, else listed."""
    whole = len(numbers) > 2 and list(numbers) == list(range(numbers[0], numbers[0] + len(numbers)))
    return f"{numbers[0]}-{numbers[-1]}" if whole else ", ".join(map(str, numbers))


def _deep(depth) -> str:
    """`THRU` for a through hole (None), else the depth symbol and the depth."""
    return "THRU" if depth is None else f"↧{_n(depth)}"


def thread_text(thread: str) -> str:
    """A thread's designation with ISO's multiplication sign: `M4x0.7` reads `M4×0.7`."""
    return str(thread).replace("x", TIMES)


def _seat(seat, free=None) -> str:
    shape, d, length, angle = seat
    if free is not None:  # a slot's seat is a slot of its own width
        return f"⌴ slot {_n(d)} {TIMES} {_n(d + free)} {_deep(length)}"
    if shape == "cone":
        return f"⌵ ⌀{_n(d)} {TIMES} {_n(angle)}°"
    if shape == "hex":
        return f"hex {_n(d)} A/F {_deep(length)}"
    return f"⌴ ⌀{_n(d)} {_deep(length)}"


def _fit(d: float, fit: str, grades: int | None = None) -> tuple[str, list]:
    """`⌀8 H7 (+0.015/0)` and no gap, or the plain `⌀8 H7` and its gap; a fit named with what to do about it
    (`press: give the interference on the drawing`, `hole.spec.MACHINED_FITS`) reads `⌀8 (press fit)`, the sentence
    in the gap alone; a printed part's (`hole.spec.BORE_FITS`) reads `⌀8 (slide fit)` and no gap."""
    if fit in BORE_FITS:  # a printed part's fit: its allowance is in the drilled size, no limits
        return f"⌀{_n(d)} ({fit} fit)", []
    name, _, why = str(fit).partition(":")
    if why:
        return f"⌀{_n(d)} ({name.strip()} fit)", [f"{name.strip()} fit at ⌀{_n(d)}: {why.strip()}"]
    try:
        tolerance.limits(fit, d)
    except tolerance.ToleranceError as err:
        if err.code == "fit-not-in-table":
            return f"⌀{_n(d)} {fit}", [err.message]
        return f"⌀{_n(d)} {fit}", [f"fit {fit} is no ISO 286 class (as H7): drawn as its name at ⌀{_n(d)}"]
    return tolerance.fit_text(d, fit, grades=grades), []


def hole_text(call, n: int = 1) -> tuple[str, list]:
    """`(text, gaps)`: the callout of `n` holes of `call` (the module docstring)."""
    gaps: list = []
    d, deep = _n(call.d), _deep(call.depth)
    if call.slot is not None:
        w, free, _ = call.slot
        head = f"slot {_n(w)} {TIMES} {_n(w + free)} {deep}"
        seats = [_seat(s, free) for s in call.seats]
    else:
        seats = [_seat(s) for s in call.seats]
        if call.purpose == "tapped":
            thread = "THRU" if call.thread_depth is None else f"↧{_n(call.thread_depth)}"
            head = f"{thread_text(call.thread)} {thread}, tap drill ⌀{d} {deep}"
        elif call.purpose == "insert":
            head = f"⌀{d} {deep} for {call.item}"
        elif call.purpose == "pilot":
            head = f"⌀{d} {deep} pilot for {call.item}"
        elif call.purpose == "bore" and call.fit and call.seats and call.seats[0][0] not in ("cone", "hex"):
            # a shouldered bearing bore (`hole.bore(..., shoulder=)`): the fit is the bearing seat's, the lip plain
            size, gaps = _fit(call.seats[0][1] if call.nominal is None else call.nominal, call.fit, call.grades)
            seats[0] = f"⌴ {size} {_deep(call.seats[0][2])}"
            head = f"⌀{d} {deep}"
        elif call.purpose == "bore" and call.fit:
            size, gaps = _fit(call.d if getattr(call, "nominal", None) is None else call.nominal, call.fit,
                              call.grades)  # spec's
            head = f"{size} {deep}"
        else:
            head = f"⌀{d} {deep}"
        if getattr(call, "shared", None):  # a split bore (`mech.split_bore`): machined with its other half on
            head = f"{head}, {call.shared}"
    lean = [f"drilled {call.lean}"] if call.lean else []
    return count_text(n) + ", ".join([head, *lean, *seats]), gaps


@dataclass(frozen=True)
class Callout:
    """One `Holes` feature's (or one mount's) holes on one `face`: the `feature` (`HoleCall.feature`), their table ids (`holes`, `A1`...), the `lead`
    row the leader goes to (its lowest-numbered hole), the `text` and its `gaps`."""

    feature: str
    face: str
    holes: tuple
    lead: object
    text: str
    gaps: tuple


def _letter(hole: str) -> str:
    return hole.rstrip("0123456789")


def _number(hole: str) -> int:
    return int(hole[len(_letter(hole)):])


def hole_callouts(rows) -> list[Callout]:
    """`rows` (one part's `HoleRow`s, each with its `call`) grouped by feature letter and face, in table order (the
    module docstring). A group whose holes differ in what they are (a slot's direction) takes its lead's."""
    groups: dict = {}
    for r in rows:
        groups.setdefault((_letter(r.hole), r.face), []).append(r)
    out = []
    for (_, face), got in groups.items():
        lead = min(got, key=lambda r: _number(r.hole))
        text, gaps = hole_text(lead.call, len(got))
        out.append(Callout(lead.call.feature, face, tuple(r.hole for r in got), lead, text, tuple(gaps)))
    return out


def far_text(face: str) -> str:
    """What a callout of holes drawn from the far side adds: `from -Z (far side)`."""
    return f"from {face} (far side)"


def edge_text(kind: str, size: float, n: int = 1) -> str:
    """A fillet's (`kind` `fillet`) `4× R3` or a chamfer's `C1`, `n` edges."""
    return count_text(n) + ("R" if kind == "fillet" else "C") + _n(size)
