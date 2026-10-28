# Fluids, round two: outcome

Plan item 13 (rev 2): the hose valve's findings 1, 3 to 7 and 10 (`2026-10-28-valve-fluid-findings.md`). Branch
`claude/project-thread-lia8m9`, straight to master.

## What landed

- **Diaphragms** (`fluid.diaphragm(D, d, t, depth=, bulge=)`, `fluid.Diaphragm` the part). A clamped, fabric-reinforced
  membrane on a rigid plate. Its free annulus is drawn as an arc of fixed length from the clamp to the plate's edge;
  the effective area is pi c^2, c the arc's centre radius (a torus section's equilibrium: where the arc turns square
  to the axis no axial tension crosses, and the same holds when that point is off the arc), so it is (D + d)/4 at
  mid-travel and moves with the travel; taut, the flat formula pi/12 (D^2 + Dd + d^2). `rolling(x)` says whether the
  loop still rolls (its square point on the arc), which the slack check asks. `effective_area(x)`, `curve`, `rate(p)` (p dA/dx), `stroke`, `tension(p, x)` (p rho /
  t), and `checks(p, (lo, hi))`: rolling over the travel, the area's change within 10%, the membrane stress.
- **The diaphragm variant of the valve** (`examples/valve/parts/diaphragm.py`): the piston's head and O-ring replaced by
  a Ø44/Ø30 diaphragm clamped between a housing and a cap (M64x1.5), a plate and a pressed-on retainer on the tube, a
  stiffer spring, an X-ring on the tube. 35 checks, all passing, open (lift 1mm) and shut (lift 0). Dead band ±0.08 bar
  (the tube's X-ring alone) against the piston's ±0.47.
- **Glands**: `Gland(kind="face", pressure="internal"|"external", opens="+z"|"-z")`, the groove in a flat face, static;
  `backups=1|2` widen the groove by a Parbak's thickness and hold a larger gap (aicad's figures); `fluid.xring` (alias
  `quad_ring`), Minnesota Rubber's narrower groove and lower squeeze (read), drawn four-lobed.
- **Washers**: `fluid.washer`, `fluid.Washer`, `WasherSpec.checks(gap, p)` by hand, and `fluid.seated(part, pressure=)`
  measured on the placed model (`kernel/fluid_seats.py`: lines along the seal's axis find the parts bearing on it each
  side): 15 to 35% compression and ASME's m 0.5 seating stress. The valve checks its hose washer under the tap's spout
  (an assumed 1.5mm gap: the spout is not modelled); the variant measures the diaphragm's rim and centre.
- **Drops along a path**: `fluid.Line(pipe, holes, orifice, fitting...)`, Darcy-Weisbach with Swamee-Jain, summed,
  `flow_at`, `checks(flow, most=)`.
- **The regulator's balance**: `fluid.regulator(sensing, seat_d=, stem_d=, spring=, shut=, glands=, upstream=,
  between=, downstream=)` with `checks(inlet=, target=, drift=, flow=, stop=, droop=, band=)`; the lift a flow takes
  is bisected on the seat's curtain, its far side above the sensing chamber by the `between` line's drop. The drift check's fix names the
  stem diameters that hold the limit and the balancing one (the seat line's). The piston valve was rebalanced with it:
  the rim closes on a 0.3mm land at its outside (seal line Ø11.7 against the tube's Ø12 ring): drift 0.30 bar over
  3 to 8 bar in (the old geometry, read correctly) to 0.055.
- Pipe threads (ISO 7-1 R/Rc/Rp, NPT, NH) and the leak's place: see below.

## Review fixes

A review of the diff found: the lift solve (a fixed point from lift 0) gave up where a lift exists, now a bisection;
the tube's drop sat downstream of the sensing chamber, now `between`; a face ring with a back-up was drawn against the
groove's wall, now a back-up's thickness in, and seals on that diameter, and a radial ring sits in the middle of the
width its back-ups leave; `seated` ignored its `thickness`, counted parts meeting through a seal as loose (now 100%)
and let one seal clamp another; the effective radius was dropped to the flat formula wherever the square point left
the arc.

## Corrections to round one

- **The dead band was under-read by half.** Round one took the O-rings' friction over the head as the band's full
  width and printed half of it (±0.21 bar). Friction holds the piston either way, so the outlet must fall F/A to open
  and rise F/A to shut: ±F/A. The piston valve's band is ±0.47 bar; its check now asks ±0.5 (the piston's known
  weakness, the reason for the diaphragm variant).
- **The closing area was the head less the tube's bore**; the outlet also pushes up under the rim inside the seal line,
  so it is the head less the seat line's circle. With the old Ø10 seal line the set point read 1.78 to 2.10 bar, out
  of the 1.5 to 2.0 target at 8 bar: the old check passed on the wrong area.

## Findings

1. `passages(moved=)` shifts parts rigidly, so it can't shut a diaphragm valve (the membrane bends). The variant reads
   its pose instead: built at lift 0 it checks the inlet and outlet apart. A pose-aware `moved=` (re-evaluate the
   assembly at a parameter) would cover both.
2. The diaphragm's arc model is aicad's; the effective-area principle is exact, the arc shape is not (a real
   convolution is moulded, and its hoop stress is ignored). No diaphragm fatigue, no fabric data.
3. Back-up ring pressures and the Parbak thicknesses are from memory (the makers' pages gave no numbers); the X-ring
   friction uses Lindley's O-ring formula (an upper bound).
4. The hose washer under a tap's spout can't be measured: the tap isn't modelled. `seated` needs both clamping parts.
5. The diaphragm variant builds in about 290s cold here (the M64x1.5 thread's helix and the larger chamber boolean);
   the piston valve about 140s.
6. Flow is 1D: no CFD, no cavitation; the K of the tube's exit into the chamber (1.0) dominates the outlet line.

## Pipe threads and the leak's place

- **ISO 7-1, NPT, NH** (`thread.pipe("R3/4" | "Rc3/4" | "Rp3/4")`, `thread.npt("3/4")`, `thread.nh("3/4")`): a taper is
  drawn as a cosmetic 1:16 cone of its major diameter, the small end at the `end` face and the gauge plane
  `gauge_length` in from it, its volume checked against the frustum; tapped Rc, Rp and NPT holes are cosmetic (the
  drill for tapping without a reamer); `threads_mate` passes a sealing pair by its standard (least engagement the gauge
  length or L1) and refuses R with NPT or R into G; NH (3/4-11.5, the garden hose's) is modelled like a metric thread,
  class 2A/2B with 2A's 0.254mm allowance. Callouts R3/4, 3/4-14 NPT, 3/4-11.5 NH-2A. Read: ISO 7-1's sample, Wikipedia,
  machiningdoctor, Chicago Tube's ASME table, LBL's tap chart, a B1.20.7-derived table; from memory: some ISO 7-1
  useful lengths, NPT 1/16's L2 (by the standard's formula). Not done: fire-hose NH sizes (no source read), G into Rp
  (ISO 7-1 allows it, may not seal; refused).
- **A leak's place**: viewing round two traced the leak and named its narrowest gap; now the message says which seal
  is there and fails to reach across it, or that no seal is there (a groove without its ring).
