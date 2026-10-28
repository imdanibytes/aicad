"""`aicad help fluid` (the hose valve, 2026-10-28): the fluid kit's page, the text the CLI prints and the MCP resource
`aicad://reference/fluid` serves. Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad fluid: sealed passages, O-ring glands, springs, pipe threads and pressure (from aicad.kits import fluid)",
    "",
    "O-rings and glands (aicad.kits.fluid; every rule typical, from the O-ring handbooks)",
    "  RING = fluid.oring(25 * mm, 1.5 * mm)   inside diameter x section; the section AS568's (1.02 to 6.99mm),"
    " ISO 3601-1's metric (1.8, 2.65, 3.55, 5.3, 7) or a maker's round one (1, 1.5, 2, 2.5, 3, 4, 5); NBR 70 Shore A",
    '  HEAD = fluid.Gland(RING, "piston", 28 * mm)   the groove in the inner part, sealing in a Ø28 bore; "rod": the '
    "groove in the bore, d the rod's; gap= the radial clearance (0.05mm), service= \"dynamic\" (13% squeeze) or "
    '"static" (20%), squeeze=',
    "  HEAD.groove_d, .width (1.4 x the section), .depth, .part_d (the grooved part's diameter at the gland), .squeeze, "
    ".stretch, .fill, .seal_d",
    '  self.groove = Revolve(HEAD.section(z).on(Datum.axial("+z")), cut=True)   the groove, from z up by its width',
    "  self.ring = fluid.ORing(HEAD, z)   the ring as fitted, a torus overlapping both parts by its squeeze (trait seal:"
    " parts-overlap leaves it out)",
    "  yield from HEAD.checks(10 * fluid.bar)   squeeze (15-30% static, 10-20% dynamic), stretch (0-5%, piston) or "
    "compression (0-3%, rod), fill (<= 85%), the gap against the 70 Shore A extrusion chart at that pressure",
    "  HEAD.friction(2 * fluid.bar)   its sliding friction, an estimate (Lindley's load per length, mu 0.3): a piston "
    "regulator's dead band is the rings' friction over its area",
    "  not in aicad yet: face glands, back-up rings, other hardnesses, rotary seals, lip seals, diaphragms",
    "",
    "Chambers (in an assembly's checks(): the placed model, aicad.kernel.fluid_checks)",
    "  inlet = fluid.opening(self.body.inlet, 24 * mm)   at a frame port of a child, its n out of the fluid; a disc of "
    "24mm closes it (what the washer or the spout seals on)",
    "  yield fluid.passages(inlet, outlet, vents=[self.bonnet.vent])   the box round the assembly less every body and "
    "disc: its pieces are the chambers. The openings share one (joined=, all by default), none is the outside air "
    "(sealed: every gap a seal closes), each vent's frame is in the outside air",
    '  yield fluid.passages(inlet, outlet, joined=(), apart=[("inlet", "outlet")], moved={self.piston: down, '
    "self.head_ring: down})   parts shifted first (move a part's O-rings with it): a valve shut on its seat",
    "  yield fluid.walls(inlet, outlet, pressure=15 * fluid.bar, safety=4)   each wetted metal part: a ray from each "
    "wetted spot through its wall; where it comes out in the air, Lamé's hoop stress (a turned face) or a clamped "
    "plate's (anything else), against the yield / safety",
    "  yield fluid.walls(inlet, outlet, pressure=10 * fluid.bar, cycles=1e6)   also cycled 0 to the pressure (10^3 "
    "cycles or more): each wall's stress times Kt (3 at a cross-drilled port or a hole through a flat wall, "
    "Peterson; at a thread's root the end load's axial stress times 1 + 2 sqrt(h/rho)) as amplitude and mean, "
    "Goodman against the endurance figure by Marin (surface=\"machined\", \"ground\", \"hot_rolled\", "
    "\"as_forged\"; size in bending; load) on Basquin's line, with fatigue_safety=1.5; brass, steel, steel_4130, "
    "stainless_316, aluminium_6061 (aicad.kits.fluid.fatigue.ENDURANCE, typical)",
    "",
    "By hand",
    "  fluid.orifice_flow(area, dp), fluid.orifice_drop(15 * fluid.lpm, area)   Q = Cd A sqrt(2 dp / rho), Cd 0.62, water",
    "  yield from fluid.thread_holds(M36, 12 * mm, 15 * fluid.bar, HEAD.seal_d, yield_strength=200 * N / mm / mm)   a "
    "threaded joint's stripping under a pressure's end load; threads_mate(..., engagement=9 * mm) then sets its least "
    "engagement in place of 0.8·d",
    "",
    "Springs (aicad.kits.mech; EN 13906-1, typical)",
    "  SPRING = mech.CompressionSpring(1.9 * mm, 17 * mm, 6, 46 * mm)   wire d, mean D, active coils, free length; "
    'ends="ground" (or "closed"), material="stainless_302" (or "music_wire"), guided=',
    "  SPRING.rate, .force(L), .length_at(F), .stress(L) (Bergstrasser), .solid, .shortest (L_c + S_a), "
    ".buckling_deflection",
    "  yield from SPRING.checks(shortest, longest, axis_guided=True)   index 4-20, the shortest length, stress <= 0.5 Rm "
    "there and 0.56 Rm at solid, buckling (unless guided on a rod or in a bore), a preload",
    "  yield from SPRING.fatigue_checks(shortest, longest, cycles=1e7, peened=False)   cycled (10^4 or more): the "
    "stroke tau_k2 - tau_k1 (Bergstrasser) against the wire's Goodman line, min(TU(d) + slope tau_k1, TO(d)) - "
    "tau_k1 (EN 13906-1 as VDFI L-001 drew it, 10^7; the 10^6 line 1.1 to 1.17 x; SPRING.fatigue_strength(tau_k1, "
    "cycles=, peened=))",
    "  self.spring = mech.CoilSpring(SPRING, 24 * mm).at(...)   a true helix at that length, its ends cut flat",
    "",
    "Pipe threads (aicad.thread)",
    '  G34 = thread.pipe("G3/4")   ISO 228-1 (BSPP): 55deg Whitworth, G1/16 to G2; Thread(G34, 12 * mm), '
    "hole.tapped(G34) (its drill from the standard's table, 24.5mm); class A on a drawing (G3/4A)",
    "  not in aicad yet: tapers (ISO 7-1's R and Rp, NPT), the US garden hose thread (NH)",
)


def fluid_text() -> str:
    """The text of `aicad help fluid` and of `aicad://reference/fluid` (no trailing newline)."""
    return "\n".join(_LINES)
