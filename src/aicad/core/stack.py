"""`Stack` (L1 spec §2): named levels along one axis of the part that holds them. A frozen value: the layers in
the order given, each a thickness ≥ 0; every bottom and top is a sum done once, nothing is solved. `levels.check`
declares that a child spans its level exactly (or, `within=True`, lies inside it), so the stack and the geometry stay
one source of truth.

    levels = Stack(floor=2*mm, standoff=5*mm, board=1.6*mm, headroom=8*mm)
    levels.bottom("board"), levels.top("board"), levels["board"]   # 7mm, 8.6mm, (7mm, 8.6mm)
    levels.height                                                  # 16.6mm
    yield levels.check("board", self.pcb)

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib

from aicad.core.units import Quantity, mm, require, value_text
from aicad.errors import AicadError, caller_source

AXES = ("x", "y", "z")


class StackError(AicadError):
    """A stack misused (`bad-stack`): an unknown layer, a negative thickness, a bad axis."""

    code = "bad-stack"


def _mm(value: float) -> str:
    return f"{round(value, 6) + 0.0:g}mm"


class Stack:
    """Named levels along `axis`, bottom to top from `start`. See the module docstring. `start` and `axis` are the
    stack's own keywords, so a layer cannot be named either."""

    __slots__ = ("_layers", "_start", "_axis")

    def __init__(self, *, start: Quantity = 0 * mm, axis: str = "z", **layers: Quantity):
        source = caller_source()
        start = require(start, "length", "Stack start", source)
        if axis not in AXES:
            raise StackError(f"Stack axis must be one of x, y, z, got {value_text(axis)}", source=source)
        if not layers:
            raise StackError("a Stack needs at least one layer, as Stack(floor=2*mm, board=1.6*mm)", source=source)
        out = {}
        for name, thickness in layers.items():
            q = require(thickness, "length", f"Stack layer {name}", source)
            if q.value < 0:
                raise StackError(f"Stack layer {name}: a thickness is 0mm or more, got {q}", source=source)
            out[name] = q
        object.__setattr__(self, "_layers", tuple(out.items()))
        object.__setattr__(self, "_start", start)
        object.__setattr__(self, "_axis", axis)

    def __setattr__(self, name, value):
        raise StackError("a Stack is a value: make a changed one with levels.with_(name=...)",
                         source=caller_source())

    # --- reading --------------------------------------------------------------------------------------

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(name for name, _ in self._layers)

    @property
    def start(self) -> Quantity:
        return self._start

    @property
    def axis(self) -> str:
        return self._axis

    def _index(self, name: object, *, adding: bool = False) -> int:
        names = self.names
        if name in names:
            return names.index(name)
        close = difflib.get_close_matches(str(name), names, n=1)
        hint = f"; did you mean {close[0]}?" if close else ";"
        new = (f"; with_ changes the thickness of a layer that exists, to add a layer make a new "
               f"Stack(..., {name}=...)") if adding else ""
        raise StackError(f"no layer {value_text(name)} in the stack{hint} its layers: {', '.join(names)}{new}",
                         source=caller_source())

    def thickness(self, name: str) -> Quantity:
        return self._layers[self._index(name)][1]

    def bottom(self, name: str) -> Quantity:
        i = self._index(name)
        return Quantity(self._start.value + sum(t.value for _, t in self._layers[:i]), "length")

    def top(self, name: str) -> Quantity:
        i = self._index(name)
        return Quantity(self._start.value + sum(t.value for _, t in self._layers[:i + 1]), "length")

    def __getitem__(self, name: str) -> tuple[Quantity, Quantity]:
        return self.bottom(name), self.top(name)

    @property
    def height(self) -> Quantity:
        return Quantity(sum(t.value for _, t in self._layers), "length")

    def between(self, a: str, b: str) -> Quantity:
        """From `a`'s bottom to `b`'s top; `b` may be `a`, never below it."""
        if self._index(b) < self._index(a):
            raise StackError(f"{a} lies above {b}: between(a, b) runs from a's bottom up to b's top; "
                             f"did you mean between({value_text(b)}, {value_text(a)})?", source=caller_source())
        return Quantity(self.top(b).value - self.bottom(a).value, "length")

    # --- changing ---------------------------------------------------------------------------------------

    def with_(self, **changes: Quantity) -> "Stack":
        """A new stack with these layers' thicknesses changed; the order and the other layers are kept."""
        for name in changes:
            self._index(name, adding=True)
        layers = {name: changes.get(name, t) for name, t in self._layers}
        return Stack(start=self._start, axis=self._axis, **layers)

    # --- showing ----------------------------------------------------------------------------------------

    def explain(self) -> str:
        """A table, a row per layer: its thickness, bottom and top; then the height."""
        rows = [("layer", "thickness", "bottom", "top")]
        rows += [(name, _mm(t.value), _mm(self.bottom(name).value), _mm(self.top(name).value))
                 for name, t in self._layers]
        widths = [max(len(r[i]) for r in rows) for i in range(3)]
        lines = ["  ".join([*(cell.ljust(w) for cell, w in zip(r, widths)), r[3]]) for r in rows]
        lines.append(f"height {_mm(self.height.value)} along {self._axis}, from {_mm(self._start.value)}")
        return "\n".join(lines)

    def __repr__(self) -> str:
        layers = ", ".join(f"{name}={t}" for name, t in self._layers)
        start = "" if self._start.value == 0 else f"start={self._start}, "
        axis = "" if self._axis == "z" else f"axis={value_text(self._axis)}, "
        return f"Stack({start}{axis}{layers})"

    def __eq__(self, other) -> bool:
        return isinstance(other, Stack) and (self._layers, self._start, self._axis) == (
            other._layers, other._start, other._axis)

    def __hash__(self) -> int:
        return hash((self._layers, self._start, self._axis))

    # --- the check --------------------------------------------------------------------------------------

    def check(self, layer: str, part, tol: Quantity = 0.01 * mm, *, within: bool = False, name: str | None = None,
              runs_at: str | None = None):
        """A check declaration for `checks()`: the direct child `part` (or `self`, or a part pattern: each
        instance), as placed, spans exactly `layer` along the axis, within `tol`, in the checking part's frame;
        `within=True` passes a part that lies inside its level (a button shorter than the OLED beside it).
        Its failure names both ends. `runs_at=` moves it to a heavier level, as on any check (`aicad.levels`)."""
        from aicad.core.declaration import StackCheck, check_part
        from aicad.levels import check_runs_at

        source = caller_source()
        self._index(layer)
        tol = require(tol, "length", "Stack.check tol", source)
        if tol.value < 0:
            raise StackError(f"Stack.check tol is 0mm or more, got {tol}", source=source)
        if not isinstance(within, bool):
            raise StackError(f"Stack.check within is True or False, got {value_text(within)}", source=source)
        try:
            runs_at = check_runs_at(runs_at)
        except AicadError as err:
            raise StackError(f"Stack.check {err.message}", source=source) from None
        return StackCheck(self, layer, check_part(part, "Stack.check part", source), tol, within, name=name,
                          source=source, runs_at=runs_at)
