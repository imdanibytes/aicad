"""The making kit's checks as declarations: `route_ok` and the three kinds it yields.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.checks import declares
from aicad.core.declaration import Declaration, Measured, check_part
from aicad.core.graph import ModelError
from aicad.core.units import value_text
from aicad.errors import caller_source
from aicad.kits.making.route import Route
from aicad.kits.making.welding import AsWelded
from aicad.process import in_house_process

SAFETY = 2.0  # x: the cutting force the hold must take, over the largest of the setup's tools; typical


@dataclass(frozen=True, eq=False)
class _OnRoute:
    """What every check of one part's route has beside `Declaration`; the checks of one route share the run (`shares`)."""

    levels = ("medium",)
    reads_world = False
    typical_seconds: ClassVar[float] = 30.0

    part: object = None
    route: Route | None = None

    def shares(self) -> tuple:
        return ("making.run", id(self.route))


@dataclass(frozen=True, eq=False)
class FacesMade(_OnRoute, Declaration):
    """`route_ok`'s first check: every face that isn't left as the blank had it is cut by some setup's tool."""

    measured_by = Measured("aicad.kits.making.kernel.route_checks:run_made")

    def default_name(self) -> str:
        return "every face is made"


@dataclass(frozen=True, eq=False)
class SetupHolds(_OnRoute, Declaration):
    """`route_ok`'s check of one setup's clamping: it stands on and clamps faces that are there, and holds the part
    against `safety` x the cutting force."""

    measured_by = Measured("aicad.kits.making.kernel.route_checks:run_held")

    setup: str = ""
    safety: float = SAFETY

    def default_name(self) -> str:
        return f"{self.setup} holds the part"


@dataclass(frozen=True, eq=False)
class SetupStiff(_OnRoute, Declaration):
    """`route_ok`'s check of one setup's give: the part as it stands at the setup's end, and each tool, under the cut."""

    measured_by = Measured("aicad.kits.making.kernel.route_checks:run_stiff")
    levels = ("heavy",)
    typical_seconds: ClassVar[float] = 60.0

    setup: str = ""

    def default_name(self) -> str:
        return f"{self.setup} is stiff enough"


@dataclass(frozen=True, eq=False)
class Welded(_OnRoute, Declaration):
    """`route_ok`'s check of one step of a weldment: the torch gets to each seam past the parts there by then."""

    measured_by = Measured("aicad.kits.making.kernel.weld_checks:run_welded")

    step: str = ""

    def default_name(self) -> str:
        return f"{self.step} can be welded"


@declares(many=True)
def route_ok(part, route: Route, *, safety: float = SAFETY) -> tuple:
    """`yield from making.route_ok(self, ROUTE)`: whether `part` can be made by `route` (`making.route(...)`). Checks
    that a weldment's seams can be welded in their order, that every face is made, that each setup holds the part against `safety` x its cutting force, and, for each setup
    that says what it `gives`, that the part and tool move apart by no more than that under the cut."""
    source = caller_source()
    part = check_part(part, "route_ok", source)
    if not isinstance(route, Route):
        raise ModelError(f"route_ok takes making.route(...), got {value_text(route)}", code="bad-route", source=source)
    if isinstance(safety, bool) or not isinstance(safety, (int, float)) or not safety >= 1:
        raise ModelError(f"route_ok safety= is a number, at least 1, got {value_text(safety)}", code="bad-route",
                         source=source)
    house = in_house_process()
    other = next((m for m in part.machining if m.by is not None and house is not None and m.by != house.kind), None)
    if other is not None:
        raise ModelError(f"route_ok reads milling, drilling and tapping, and {part.path}'s step {other.step!r} is done by "
                         f"{other.by}", code="bad-route", path=part.path, source=source)
    kw = {"part": part, "route": route, "source": source}
    welds = route.blank.welding.steps if isinstance(route.blank, AsWelded) else ()
    return (*(Welded(step=s.name, **kw) for s in welds), FacesMade(**kw), *(SetupHolds(setup=s.name, safety=float(safety), **kw) for s in route.setups),
            *(SetupStiff(setup=s.name, **kw) for s in route.setups if s.gives is not None))
