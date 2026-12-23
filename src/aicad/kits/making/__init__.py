"""The making kit, `from aicad.kits import making`: whether a part can really be made by the route its design states.

    def checks(self):
        yield from making.route_ok(self, making.route(
            making.as_cast(allowance=3*mm, varies=1*mm),
            making.setup("op10", up="-z", hold=making.vise(...), tools=(FACE, ROUGH)),
            making.setup("op20", up="+z", hold=making.straps(...), tools=(FACE, BORE, DRILL, TAP))))

The design states the blank, the setups, the tools with their holders, and what holds the part. aicad carries the
route out on the part's body, each tool cutting only what it reaches with its shank and holder clear of the part, the
stock left so far and the clamps, and the next setup starting from what the last one left. `aicad help making` has the
checks. It writes no toolpaths: the shop's CAM does that."""
from aicad.kit import Kit, register
from aicad.kits.making.checks import Held, Made, Stiff, route_ok
from aicad.kits.making.route import (AsCast, Block, Route, RouteTool, Setup, Straps, Vise, as_cast, block, drill, mill,
                                     route, setup, straps, tap, vise)

__all__ = ["AsCast", "Block", "Held", "Made", "Route", "RouteTool", "Setup", "Stiff", "Straps", "Vise", "as_cast",
           "block", "drill", "mill", "route", "route_ok", "setup", "straps", "tap", "vise"]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/making.kit`
KIT = register(Kit(
    name="making", module=__name__,
    summary="whether a part can be made by its stated route: tool and holder reach, setups, clamping, stiffness",
    warnings=("rough-datum", "route-unread"),
    stops=("bad-route", "route-gives", "route-not-held", "route-not-made")))
