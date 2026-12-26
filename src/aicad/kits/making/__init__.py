"""The making kit, `from aicad.kits import making`: whether a part can really be made by the route its design states.

    def checks(self):
        yield from making.route_ok(self, making.route(
            making.as_formed(),
            making.setup("op10", up="-z", hold=making.vise(...), tools=(FACE, ROUGH)),
            making.setup("op20", up="+z", hold=making.straps(...), tools=(FACE, BORE, DRILL, TAP))))

The design states the blank, the setups, the tools with their holders, and what holds the part. aicad carries the
route out on the part's body, each tool cutting only what it reaches with its shank and holder clear of the part, the
stock left so far and the clamps, and the next setup starting from what the last one left. `aicad help making` has the
checks. The toolpaths are the shop's CAM's, or `aicad.kits.toolpath`'s, which
has FreeCAD write G-code for a route and checks it."""
from aicad.analysis.facets import Reader
from aicad.kit import Kit, register
from aicad.kits.making.route import (AsFormed, ScrewedDown, Route, RouteTool, SawnBlock, Setup, Straps, Vise, as_formed, block, bolted,
                                     chamfer_mill, mill, route, setup, straps, tap, twist_drill, vise)
from aicad.kits.making.route_ok import FacesMade, SetupHolds, SetupStiff, Welded, route_ok
from aicad.kits.making.welding import AsWelded, FilletWeld, Torch, Welding, WeldStep, as_welded, fillet, torch, weld_step
from aicad.kits.making.welding import welding as welding

__all__ = ["AsFormed", "AsWelded", "ScrewedDown", "FacesMade", "FilletWeld", "Route", "RouteTool", "SawnBlock", "Setup", "SetupHolds",
           "SetupStiff", "Straps", "Torch", "Vise", "WeldStep", "Welded", "Welding", "as_formed", "as_welded", "block",
           "bolted", "chamfer_mill", "fillet", "mill", "route", "route_ok", "setup", "straps", "tap", "torch", "twist_drill",
           "vise", "weld_step", "welding"]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/making.kit`
KIT = register(Kit(
    name="making", module=__name__,
    summary="whether a part can be made by its stated route: tool and holder reach, setups, clamping, stiffness",
    readers=(Reader("route_ok: stiffness", ("modulus[part]",), "how far the part gives under the cut and the clamps, by its "
                    "modulus at the setup's own temperature", ("aicad.kits.making.kernel.route_checks",)),),
    warnings=("rough-datum", "route-unread"),
    stops=("bad-route", "route-gives", "route-not-held", "route-not-made",
           "weld-not-reached")))
