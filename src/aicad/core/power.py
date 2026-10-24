"""A port's electrical role (W3 spec §2, plan Decisions 2 to 4): `Power`, what a supply gives, a load takes or a signal
carries at a port. Facts sit on ports: `electrics_ok` and `cables_ok` read `port.power`, never a part's class.

Three forms, made only through their constructors:

- `Power.out(48*V, 7.3*A)`: a source (a supply's output, a driver's motor output). `volts=None` is an output whose
  volts are not a rail (a driver's motor output); `set_by="motor"` makes the current the load's own, checked within
  `amps`, the range's top; `peak=` the maker's short-term figure above `amps`.
- `Power.into((20*V, 45*V), feeds=("motor",), share=0.67)`: a load or a pass-through. `volts` is one value, a
  `(low, high)` window, or `None` for a load whose volts its source sets. What it draws: `amps`, else `watts / volts`;
  else, for a pass-through, `share` of its feeds' currents (Gecko's 0.67 for a chopper driver) or their watts over
  `efficiency × volts` (one or the other, never both). W3 fix batch 16: `share` is one figure for every feed, or
  one per feed, `share={"motor1": 0.67, "motor2": 0.67, "servo": 1.0}` (a linear regulator passes its load's current
  whole); `peak=` a load's short-term draw over `amps` (a servo's stall), reported beside the supply verdict and never
  counted in it; `basis=` where the draw comes from, one of `BASES` (`"maker"` its maker's sheet, `"standard"`,
  `"typical"` a public or common figure, `"assumed"`), left out for a figure of your own ("declared"): `rated` lists
  every load whose draw is not its maker's (or a standard's). `ac=True` is a mains input: it has no cable and is
  recorded "not checked: mains".
- `Power.signal("out", form="contact", rating=(5*A, 30*V))`: a signal output or input (W3 fix 5: `ratings=` a
  switch's every DC row, `((2*A, 12*V), (1*A, 24*V))`: `rating` is then the highest-volts row and `rating_for(volts)`
  the row for a circuit's volts), its `form` one of
  `contact` (a mechanical switch), `npn`, `pnp`, `two_wire` (a 2-wire sensor), `logic`, `pwm`, `analog`; `volts` an
  input's pull-up level or an output's level, `supply` a powered sensor's window or a header's feed, `residual` a
  2-wire sensor's on-state volts, `shared=True` an input that may take two signals (two NC switches in series).

Every refusal is a `bad-power` `ModelError` at the user's line, naming the field and an example.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.core.units import Quantity, value_text
from aicad.errors import caller_source

ROLES = ("out", "into", "signal_in", "signal_out")
BASES = ("maker", "standard", "typical", "assumed")  # W3 fix batch 16: where a load's draw (or a source's set
# current) comes from; None: declared (a figure of your own)
FORMS = ("contact", "npn", "pnp", "two_wire", "logic", "pwm", "analog")


class PowerError(ModelError):
    """A `Power` that cannot be declared (`bad-power`)."""

    code = "bad-power"


def _bad(message: str) -> PowerError:
    return PowerError(message, code="bad-power", source=caller_source())


def _positive(value: object, dim: str, field: str, example: str, *, form: str, zero: bool = False) -> Quantity:
    """`value` as a finite `dim` quantity over 0 (or 0 and over when `zero`), else `bad-power` naming `field`."""
    article = "an" if dim[0] in "aeiou" else "a"
    if not isinstance(value, Quantity) or value.dim != dim:
        raise _bad(f"{form} {field} is {article} {dim} like {example}, got {value_text(value)}")
    if not math.isfinite(value.value) or value.value < 0 or (value.value == 0 and not zero):
        raise _bad(f"{form} {field} is {article} {dim} over 0 like {example}, got {value_text(value)}")
    return value


def _source(source: object) -> None:
    """`source=` is text naming where the figures come from, or None."""
    if source is not None and not (isinstance(source, str) and source.strip()):
        raise _bad(f"Power source is text naming where its figures come from like source=\"the driver's manual\", "
                   f"or left out, got {value_text(source)}")


def _fraction(value: object, field: str, example: str, *, form: str) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
            or not 0 < value <= 1):
        raise _bad(f"{form} {field} is a plain number over 0 and at most 1 like {example}, got {value_text(value)}")
    return float(value)


def _pair(value: object, field: str, example: str, *, form: str) -> tuple[Quantity, Quantity]:
    """`volts=(low, high)` as two voltages, `0 < low <= high`."""
    try:
        low, high = value
    except (TypeError, ValueError):
        raise _bad(f"{form} {field} is a voltage like 24*V or a (low, high) pair like {example}, got "
                   f"{value_text(value)}") from None
    low = _positive(low, "voltage", field, example, form=form)
    high = _positive(high, "voltage", field, example, form=form)
    if low.value > high.value:
        raise _bad(f"{form} {field} is a (low, high) window like {example}, got {value_text((low, high))}: "
                   f"the low end is over the high")
    return low, high


def _names(value: object, form: str) -> tuple[str, ...]:
    if isinstance(value, str) or not hasattr(value, "__iter__"):
        raise _bad(f"{form} feeds is the names of the ports it draws through, like feeds=(\"motor\",), got "
                   f"{value_text(value)}")
    names = tuple(value)
    if not all(isinstance(n, str) and n for n in names):
        raise _bad(f"{form} feeds is the names of the ports it draws through, like feeds=(\"motor\",), got "
                   f"{value_text(value)}")
    return names


@dataclass(frozen=True)
class Power:
    """What a port gives, takes or signals. Made by `Power.out`, `Power.into` or `Power.signal` (see the module).
    `role` is `"out"`, `"into"`, `"signal_in"` or `"signal_out"`; the other fields are those forms' arguments, `None`
    where a form does not use them."""

    role: str
    volts: object = None  # a Quantity, a (low, high) pair of them, or None
    amps: Quantity | None = None
    watts: Quantity | None = None
    feeds: tuple[str, ...] = ()
    efficiency: float | None = None
    share: object = None  # a float, or W3 fix batch 16 ((feed, share), ...) one per feed
    set_by: str | None = None
    form: str | None = None
    rating: tuple[Quantity, Quantity] | None = None
    supply: Quantity | None = None
    residual: Quantity | None = None
    shared: bool = False
    ac: bool = False
    peak: Quantity | None = None  # a source's short-term current; a load's short-term draw (fix batch 16)
    source: str | None = None
    ratings: tuple = ()  # W3 fix 5: a switch's every (current, voltage) contact rating, lowest volts first
    basis: str | None = None  # W3 fix batch 16: one of BASES, None declared

    @property
    def draw_basis(self) -> str:
        """Where this port's figure comes from (W3 fix batch 16): its `basis`, else "declared"."""
        return self.basis or "declared"

    def share_for(self, feed: str) -> float | None:
        """A pass-through's share of `feed`'s current (W3 fix batch 16): its one `share`, or that feed's own."""
        if self.share is None or isinstance(self.share, float):
            return self.share
        return dict(self.share).get(feed)

    def __post_init__(self):
        """A `Power` called directly is checked as its constructors would: a known role, volts a Quantity, a pair of
        them or None, source None or text."""
        if self.role not in ROLES:
            raise _bad(f"Power role is one of {', '.join(ROLES)}; make a Power with Power.out(48*V, 7.3*A), "
                       f"Power.into(24*V, amps=0.5*A) or Power.signal(\"in\"), got role {value_text(self.role)}")
        v = self.volts
        ok = v is None or (isinstance(v, Quantity) and v.dim == "voltage") or (
            isinstance(v, tuple) and len(v) == 2 and all(isinstance(x, Quantity) and x.dim == "voltage" for x in v))
        if not ok:
            raise _bad(f"Power volts is a voltage like 24*V, a (low, high) pair like (20*V, 45*V) or None, got "
                       f"{value_text(v)}: make a Power with Power.out(48*V, 7.3*A)")
        _source(self.source)
        if self.basis is not None and self.basis not in BASES:
            raise _bad(f"Power basis is where its figure comes from, one of {', '.join(BASES)} (basis=\"maker\" with "
                       f"source= naming the maker's sheet), or left out for a figure of your own, got "
                       f"{value_text(self.basis)}")

    @property
    def window(self) -> tuple[Quantity, Quantity] | None:
        """The volts as (low, high): a single value is its own window, `None` where no volts are given."""
        if self.volts is None:
            return None
        return self.volts if isinstance(self.volts, tuple) else (self.volts, self.volts)

    def rating_for(self, volts: object) -> tuple[Quantity, Quantity] | None:
        """W3 fix 5: the contact rating that covers a circuit of `volts` (a voltage): of the rows rated at `volts` or
        more, the one with the most current (the lowest such row, as a maker's table runs); None where no row
        reaches `volts` (or the port has no rating)."""
        if not isinstance(volts, Quantity) or volts.dim != "voltage":
            raise _bad(f"Power.rating_for takes the circuit's volts, a voltage like 24*V, got {value_text(volts)}")
        rows = self.ratings or ((self.rating,) if self.rating is not None else ())
        covering = [r for r in rows if r[1].value >= volts.value - 1e-9]
        return max(covering, key=lambda r: (r[0].value, -r[1].value)) if covering else None

    @classmethod
    def out(cls, volts: object, amps: object, *, set_by: str | None = None, peak: object = None,
            source: str | None = None, basis: str | None = None) -> "Power":
        """A source: `volts` (a voltage, or `None` for a driver's motor output) at up to `amps`. `set_by="motor"`: the
        load sets the current, within `amps`: the most the driver sets, so a motor wound for more runs at most at `amps` (W3
        fix batch 16). `peak=` the maker's short-term current, over `amps`. `basis=` where `amps` comes from (see
        the module)."""
        if volts is not None:
            volts = _positive(volts, "voltage", "volts", "Power.out(48*V, 7.3*A)", form="Power.out")
        amps = _positive(amps, "current", "amps", "Power.out(48*V, 7.3*A)", form="Power.out")
        if set_by not in (None, "motor"):
            raise _bad(f"Power.out set_by is \"motor\" (the load sets the current) or left out, got "
                       f"{value_text(set_by)}: Power.out(None, 5.6*A, set_by=\"motor\")")
        if peak is not None:
            peak = _positive(peak, "current", "peak", "Power.out(48*V, 7.3*A, peak=11*A)", form="Power.out")
            if peak.value < amps.value:
                raise _bad(f"Power.out peak is the short-term current, at least amps ({amps}), got {peak}: "
                           f"Power.out(48*V, 7.3*A, peak=11*A)")
        return cls("out", volts, amps, set_by=set_by, peak=peak, source=source, basis=basis)

    @classmethod
    def into(cls, volts: object, *, amps: object = None, watts: object = None, feeds: object = (),
             efficiency: object = None, share: object = None, ac: bool = False,
             source: str | None = None, peak: object = None, basis: str | None = None) -> "Power":
        """A load or pass-through: `volts` one voltage, a `(low, high)` window, or `None` (its source sets it). What
        it draws: `amps`, else `watts`, else `share` (one figure, or one per feed) or `efficiency` of its `feeds`;
        `peak` its short-term draw over `amps`, reported and not counted; `basis` where the draw comes from (see the
        module)."""
        example = "(20*V, 45*V)"
        if volts is not None:
            volts = _pair(volts, "volts", example, form="Power.into") if isinstance(volts, (tuple, list)) \
                else _positive(volts, "voltage", "volts", "24*V or " + example, form="Power.into")
        if amps is not None and watts is not None:
            raise _bad("Power.into takes amps= or watts=, not both: the draw is one figure "
                       "(Power.into(24*V, amps=0.5*A))")
        if amps is not None:
            amps = _positive(amps, "current", "amps", "Power.into(24*V, amps=0.5*A)", form="Power.into")
        if watts is not None:
            watts = _positive(watts, "power", "watts", "Power.into(24*V, watts=12*W)", form="Power.into")
        feeds = _names(feeds, "Power.into")
        if share is not None and efficiency is not None:
            raise _bad("Power.into takes share= (of its feeds' currents) or efficiency= (of their watts), not both: "
                       "the draw is one figure (Power.into(24*V, feeds=(\"motor\",), share=0.67))")
        if isinstance(share, dict):
            if set(share) != set(feeds):
                raise _bad(f"Power.into share by feed names each of its feeds once, {', '.join(feeds) or 'none'}, "
                           f"like share={{\"motor\": 0.67, \"servo\": 1.0}}, got {value_text(sorted(share))}")
            share = tuple((f, _fraction(share[f], f"share of {f}", "share={\"servo\": 1.0}", form="Power.into"))
                          for f in feeds)
        elif share is not None:
            share = _fraction(share, "share", "share=0.67 or share={\"motor\": 0.67, \"servo\": 1.0}",
                              form="Power.into")
        if efficiency is not None:
            efficiency = _fraction(efficiency, "efficiency", "efficiency=0.89", form="Power.into")
        if peak is not None:
            peak = _positive(peak, "current", "peak", "Power.into(6*V, amps=0.25*A, peak=0.65*A)", form="Power.into")
            if amps is None or peak.value < amps.value:
                raise _bad(f"Power.into peak is the short-term draw over amps= (a servo's stall), so it takes amps= "
                           f"at most peak, got peak {peak} and amps {value_text(amps)}: "
                           f"Power.into(6*V, amps=0.25*A, peak=0.65*A)")
        if not isinstance(ac, bool):
            raise _bad(f"Power.into ac is True for a mains input, got {value_text(ac)}: Power.into((100*V, 240*V), ac=True)")
        return cls("into", volts, amps, watts, feeds, efficiency, share, ac=ac, source=source, peak=peak,
                   basis=basis)

    @classmethod
    def signal(cls, direction: object, *, volts: object = None, rating: object = None, form: str = "contact",
               supply: object = None, residual: object = None, shared: bool = False,
               source: str | None = None, ratings: object = None) -> "Power":
        """A signal port: `direction` `"in"` or `"out"`, its `form` (see the module), `volts` the pull-up or output
        level, `rating` a switch's `(current, voltage)` contact rating, `supply` a powered sensor's window or a
        header's feed, `residual` a 2-wire sensor's on-state volts, `shared` an input that takes two signals. W3 fix
        5: `ratings` a switch's every DC row instead of `rating`, `((2*A, 12*V), (1*A, 24*V), (0.5*A, 42*V))`: kept
        lowest volts first, `rating` the highest-volts row (it covers every circuit up to its volts), `rating_for`
        the row for a circuit's."""
        if direction not in ("in", "out"):
            raise _bad(f"Power.signal direction is \"in\" or \"out\", got {value_text(direction)}: "
                       f"Power.signal(\"out\", form=\"contact\", rating=(5*A, 30*V))")
        if form not in FORMS:
            raise _bad(f"Power.signal form is one of {', '.join(chr(34) + f + chr(34) for f in FORMS)}, got "
                       f"{value_text(form)}: Power.signal(\"out\", form=\"contact\")")
        if volts is not None:
            volts = _positive(volts, "voltage", "volts", "Power.signal(\"in\", volts=3.3*V)", form="Power.signal")
        if supply is not None:
            supply = (_pair(supply, "supply", "(6*V, 36*V)", form="Power.signal")
                      if isinstance(supply, (tuple, list))
                      else _positive(supply, "voltage", "supply", "5*V or (6*V, 36*V)", form="Power.signal"))
        if residual is not None:
            residual = _positive(residual, "voltage", "residual", "Power.signal(\"out\", form=\"two_wire\", "
                                 "residual=3*V)", form="Power.signal", zero=True)
        if rating is not None and ratings is not None:
            raise _bad("Power.signal takes rating= (one row) or ratings= (every row), not both: "
                       "ratings=((2*A, 12*V), (1*A, 24*V))")
        if ratings is not None:
            if not (isinstance(ratings, (tuple, list)) and ratings):
                raise _bad(f"Power.signal ratings is a switch's (current, voltage) rows like ratings=((2*A, 12*V), "
                           f"(1*A, 24*V)), got {value_text(ratings)}")
            ratings = tuple(sorted((_rating(r, "ratings") for r in ratings), key=lambda r: r[1].value))
            rating = ratings[-1]
        elif rating is not None:
            rating = _rating(rating, "rating")
            ratings = (rating,)
        else:
            ratings = ()
        if not isinstance(shared, bool):
            raise _bad(f"Power.signal shared is True for an input that may take two signals, got {value_text(shared)}")
        return cls("signal_" + direction, volts, form=form, rating=rating, supply=supply, residual=residual,
                   shared=shared, source=source, ratings=ratings)


def _rating(rating: object, field: str) -> tuple[Quantity, Quantity]:
    """One `(current, voltage)` contact rating, each over 0, else `bad-power` naming `field`."""
    ok = isinstance(rating, (tuple, list)) and len(rating) == 2
    if not ok:
        raise _bad(f"Power.signal {field} is a (current, voltage) pair like rating=(5*A, 30*V), got "
                   f"{value_text(rating)}")
    for part, dim in zip(rating, ("current", "voltage")):
        if not isinstance(part, Quantity) or part.dim != dim:
            raise _bad(f"Power.signal {field} is (current, voltage) in that order like rating=(5*A, 30*V), "
                       f"got {value_text(tuple(rating))}")
    return (_positive(rating[0], "current", field, "rating=(5*A, 30*V)", form="Power.signal"),
            _positive(rating[1], "voltage", field, "rating=(5*A, 30*V)", form="Power.signal"))


def basis_of(source: object) -> str | None:
    """W3 fix batch 16: a `Power` basis from a card `Source`'s kind, as links read a rating's (`parts.links`): a maker's
    sheet "maker", a standard "standard", a public summary or common practice "typical"; None for no `Source`."""
    kind = getattr(source, "kind", None)
    return {"maker": "maker", "standard": "standard", "public": "typical", "typical": "typical"}.get(kind)
