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
    '  fluid.Gland(RING, "face", 36 * mm)   a face (axial) gland: the groove cut in a flat face, the ring squeezed '
    'along the axis (static, 25%); pressure="internal" (d the groove\'s outside, the ring pressed against it) or '
    '"external" (d its inside); opens="+z" or "-z"; gap= the faces\' axial gap (0); section(z) from the face at z',
    "  backups=1 or 2   back-up rings: the groove widens by each one's thickness (Parbak, 1.40mm to the 3.53 section), "
    "and the gap holds 0.20mm to 138bar, 0.13 to 345, 0.08 to 690 (typical)",
    "  fluid.xring(24.2 * mm, 1.78 * mm)   an X-ring (the Quad-Ring: one profile, two names), AS568's sections: a "
    "groove 1.14 x the section, squeeze 12% dynamic, 15% static, stretch at most 3%, fill 90% (Minnesota Rubber); "
    "ORing draws it four-lobed",
    "  not in aicad yet: other hardnesses, rotary seals, lip seals",
    "",
    "Chambers (in an assembly's checks(): the placed model, aicad.kits.fluid.kernel.fluid_checks)",
    "  inlet = fluid.opening(self.body.inlet, 24 * mm)   at a frame port of a child, its n out of the fluid; a disc of "
    "24mm closes it (what the washer or the spout seals on)",
    "  yield fluid.passages_ok(inlet, outlet, vents=[self.bonnet.vent])   the box round the assembly less every body and "
    "disc: its pieces are the chambers. The openings share one (joined=, all by default), none is the outside air "
    "(sealed: every gap a seal closes), each vent's frame is in the outside air",
    '  yield fluid.passages_ok(inlet, outlet, joined=(), apart=[("inlet", "outlet")], moved={self.piston: down, '
    "self.head_ring: down})   parts shifted first (move a part's O-rings with it): a valve shut on its seat",
    "  yield fluid.walls_ok(inlet, outlet, pressure=15 * fluid.bar, safety=4)   each wetted metal part: a ray from each "
    "wetted spot through its wall; where it comes out in the air, Lamé's hoop stress (a turned face) or a clamped "
    "plate's by its own shape (anything else: a round face, or the rectangle round it, Roark), against the yield / safety",
    "  yield fluid.walls_ok(inlet, outlet, pressure=10 * fluid.bar, cycles=1e6)   also cycled 0 to the pressure (10^3 "
    "cycles or more): each wall's stress times Kt (3 at a cross-drilled port or an off-axis hole through a flat "
    "wall, Peterson; at a thread's root, free or under its mating part, the joint's end load (p inside the part's "
    "largest wetted radius) over the root's annulus times 1 + 2 sqrt(h/rho)) as amplitude and mean, Goodman against "
    "the endurance figure by Marin (surface=\"machined\", \"ground\", \"hot_rolled\", \"as_forged\"; size in "
    "bending; load) on Basquin's line from 0.9 Sut (bending; 0.75 in tension) at 10^3 cycles, with "
    "fatigue_safety=1.5; brass, steel, steel_4130, stainless_316, aluminium_6061 (typical), or a "
    "material a project gives an endurance_strength, endurance_cycles and ultimate_strength; brass and aluminium have no knee and are held flat past their figures' 10^8 and 5 x 10^8 "
    "cycles",
    "",
    "Flat seals (a hose washer, a gasket, a diaphragm's rim)",
    "  WASHER = fluid.washer(24 * mm, 15 * mm, 2 * mm)   EPDM; fluid.SealWasher(WASHER, z) the part, drawn free",
    "  yield from WASHER.checks(1.5 * mm, 10 * fluid.bar)   clamped to a gap: compression 15 to 35%, seating stress "
    "E x strain at least ASME's m 0.5 x the pressure",
    "  yield fluid.seated_ok(self.washer, pressure=10 * fluid.bar)   measured: lines along its axis find the parts "
    "overlapping it each side; the clamped height over its thickness, the same limits (a diaphragm's rim and centre too)",
    "",
    "Diaphragms",
    "  DIA = fluid.diaphragm(44 * mm, 30 * mm, 1.2 * mm, depth=3 * mm)   clamped at Ø44 (its inside), a Ø30 plate, "
    "1.2mm fabric NBR, a 3mm convolution (at most half the annulus) bulging -z (bulge=, away from the pressure)",
    "  DIA.effective_area(x)   pi r_e^2, r_e where the loop is square to the axis ((D + d)/4 at mid); x the plate's "
    "travel from the rim's plane; .curve(x0, x1), .rate(p) (p dA/dx), .stroke (to taut: the flat formula "
    "pi/12 (D^2 + Dd + d^2) then), .tension(p, x) (p rho / t)",
    "  yield from DIA.checks(10 * fluid.bar, (-1 * mm, 3 * mm))   rolling (slack) over the travel, the area's change "
    "within 10%, the membrane's stress under 8MPa / 2",
    "  self.diaphragm = fluid.Diaphragm(DIA, z, travel=x, rim=58 * mm, hole=12 * mm)   the part (trait seal): its rim's "
    "mid-plane at z, its centre at z + x",
    "",
    "Regulators and lines",
    "  LINE = fluid.Line(fluid.holes(6, 3 * mm, 4 * mm), fluid.pipe(8 * mm, 38 * mm), fluid.fitting(1.0, 8 * mm), "
    "fluid.orifice(7 * mm))   elements in turn: Darcy-Weisbach with Swamee-Jain (laminar 64/Re), holes in parallel, "
    "Cd 0.62, K velocity heads",
    "  LINE.drop(15 * fluid.lpm), LINE.rows(...), LINE.flow_at(0.3 * fluid.bar); yield from LINE.checks(15 * "
    "fluid.lpm, most=0.2 * fluid.bar)",
    "  REG = fluid.regulator(HEAD or DIA, seat_d=11.7 * mm, stem_d=12 * mm, spring=SPRING, shut=24 * mm, "
    "glands=[HEAD, (ROD, \"inlet\")], upstream=, between=, downstream= LINEs)   a hollow-stem regulator: p_out = (spring + "
    "p_in (pi/4)(stem^2 - seat^2)) / (A_sense - (pi/4) seat^2)",
    "  yield from REG.checks(inlet=(3 * bar, 8 * bar), target=(1.5 * bar, 2 * bar), drift=0.1 * bar, flow=15 * "
    "fluid.lpm, stop=6 * mm, droop=0.3 * bar, band=0.6 * bar)   the drift's fix names the stem diameters that hold "
    "it (the seat line's balances it); the dead band is the sliding seals' friction both ways",
    "",
    "By hand",
    "  fluid.orifice_flow(area, dp), fluid.orifice_drop(15 * fluid.lpm, area)   Q = Cd A sqrt(2 dp / rho), Cd 0.62, water",
    "  yield from fluid.thread_holds_ok(M36, 12 * mm, 15 * fluid.bar, HEAD.seal_d, yield_strength=200 * N / mm / mm)   a "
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
    '  thread.pipe("R3/4"), "Rc3/4", "Rp3/4"   ISO 7-1 sealing threads (taper 1:16; R into Rc or Rp); '
    'thread.npt("3/4") (ASME B1.20.1); thread.nh("3/4") the US garden hose thread 3/4-11.5 NH (aicad help threads)',
)


def fluid_text() -> str:
    """The text of `aicad help fluid` and of `aicad://reference/fluid` (no trailing newline)."""
    return "\n".join(_LINES)
