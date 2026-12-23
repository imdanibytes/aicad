"""The fluid kit (the hose valve, 2026-10-28): sealed passages, O-ring glands and pressure.

    from aicad.kits import fluid

    RING = fluid.oring(23.52 * mm, 2.62 * mm)                # ISO 3601-1's sections; NBR 70 Shore A
    HEAD = fluid.Gland(RING, "piston", 28 * mm)              # the groove in the piston, sealing in a Ø28 bore
    self.groove = Revolve(HEAD.section(z).on(Datum.axial("+z")), cut=True)
    self.ring = fluid.ORing(HEAD, z)                         # the ring as fitted (it overlaps by its squeeze)
    yield from HEAD.checks(10 * fluid.bar)                   # squeeze, stretch, fill, extrusion gap
    HEAD.friction(3 * fluid.bar)                             # its sliding friction (typical)

In an assembly's checks(), the chambers of the placed model (`aicad.kits.fluid.kernel.fluid_checks`):

    inlet = fluid.opening(self.body.inlet, 24 * mm)          # a frame port, n out of the fluid; the disc closing it
    outlet = fluid.opening(self.bonnet.outlet, 20 * mm)
    yield fluid.passages_ok(inlet, outlet, vents=[self.bonnet.vent])          # joined, sealed, the vent open
    yield fluid.passages_ok(inlet, outlet, joined=(), apart=[("inlet", "outlet")],
                         moved={self.piston: (0 * mm, 0 * mm, -lift)})    # shut on its seat
    yield fluid.walls_ok(inlet, outlet, pressure=15 * fluid.bar, safety=4)    # every wetted metal wall
    yield fluid.walls_ok(inlet, outlet, pressure=10 * fluid.bar, cycles=1e6)  # and its fatigue, ports and thread roots

The analytic helpers: `orifice_flow(area, dp)` and `orifice_drop(flow, area)` (Cd 0.62), `thread_holds_ok(...)` (a
threaded joint's stripping under a pressure's end load), `bar` and `lpm` (a litre a minute); `fluid.wall_notches`
holds the cycled walls' figures and formulas (Marin, Basquin, Goodman, a port's and a thread root's Kt). Springs are
`mech.CompressionSpring` (its `fatigue_checks` for a cycled one) and `mech.CoilSpring`; pipe threads
`thread.pipe("G3/4")`."""
from aicad.analysis.facets import Reader
from aicad.kit import Kit, register
from aicad.kits.fluid.diaphragm import Diaphragm, DiaphragmSpec, diaphragm
from aicad.kits.fluid.flow import Element, Line, fitting, holes, orifice, pipe
from aicad.kits.fluid.passages import (
           Opening,
           Passages,
           Walls,
           bar,
           lpm,
           opening,
           passages_ok,
           walls_ok,
)
from aicad.kits.fluid.pressure import WATER, orifice_drop, orifice_flow, thread_holds_ok
from aicad.kits.fluid.regulator import Regulator, regulator
from aicad.kits.fluid.seals import (
           SECTIONS,
           X_SECTIONS,
           Gland,
           ORing,
           ORingSpec,
           SealError,
           oring,
           quad_ring,
           xring,
)
from aicad.kits.fluid.washers import Seated, SealWasher, SealWasherSpec, seated_ok, washer

__all__ = [
           "SECTIONS",
           "WATER",
           "X_SECTIONS",
           "Diaphragm",
           "DiaphragmSpec",
           "Element",
           "Gland",
           "Line",
           "ORing",
           "ORingSpec",
           "Opening",
           "Passages",
           "Regulator",
           "SealError",
           "SealWasher",
           "SealWasherSpec",
           "Seated",
           "Walls",
           "bar",
           "diaphragm",
           "fitting",
           "holes",
           "lpm",
           "opening",
           "orifice",
           "orifice_drop",
           "orifice_flow",
           "oring",
           "passages_ok",
           "pipe",
           "quad_ring",
           "regulator",
           "seated_ok",
           "thread_holds_ok",
           "walls_ok",
           "washer",
           "xring",
]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/fluid.kit`
KIT = register(Kit(
    name="fluid", module=__name__, requires=("mech",),
    summary="sealed passages and pressure: O-ring glands, passages and walls, springs, pipe threads",
    readers=(Reader("fluid.walls_ok", ("strength[part]",), "a metal wall's yield at its part's temperature",
                    ("aicad.kits.fluid.kernel.fluid_checks",)),),
    stops=("bad-seal",)))  # an O-ring or a gland refused at its line
