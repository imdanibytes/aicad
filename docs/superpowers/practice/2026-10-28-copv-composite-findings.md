# Composite overwrapped pressure vessel: status and findings

The test object after the valve: a carbon-wrapped breathing-air cylinder (`examples/copv`), asked for as "maybe we can do a copv next?". It stresses what no earlier object had: a thin metal liner that shares the load, filament-wound plies at a winding angle, domes shaped by the fibres, a burst and a fatigue life read from the layers together, and a part made by winding.

The vessel was picked, not asked for: a 6.8 L, 300 bar SCBA cylinder, Type 3 (a seamless 6061-T6 liner fully wrapped in carbon), because it is the commonest COPV, a maker's figures for one are public, and its design rules (ISO 11119-2, EN 12245, DOT-CFFC) are partly open. It is checked against KB Cylinders' CFFC157-6.8-30-A (kbcylinders.com): Ø157 x 528mm, 3.8kg, M18x1.5, tested at 450 bar to EN 12245.

- **Liner** (6061-T6, modelled as turned): 2.7mm on the cylinder, thickening to 5.4mm at each opening, an isotensoid dome at each end, the neck with an EN 144-1 M18x1.5 valve thread, a boss stub at the bottom for the winding machine.
- **Helical plies** (T700S/epoxy, `wound`): 3 layers of 0.6mm at ±12.6deg (the geodesic angle for the 16mm polar opening), over the whole liner, 1.8mm on the cylinder thickening to 6.2mm at the necks.
- **Hoop plies** (T700S/epoxy, `wound`): 7 layers of 0.4mm on the cylinder, each stepping back 2mm at its ends.
- **Cover** (E-glass/epoxy, `wound`): one 0.5mm hoop layer against knocks.

It builds with 18 checks passing in about 9s (cold, after the lint fix below).

| check | result |
|---|---|
| burst (the layers stepped through autofrettage, then to the first fibre break) | 1020 bar against 900 (twice the test pressure); the hoop plies break first; netting (fibres alone) gives 772 bar |
| side-wall failure | at 900 bar the hoop plies are at 87% of their strength, the helical at 57%: it splits along the cylinder |
| fibre stress ratio (ISO 11119-2 7.1.3) | 2.94 (hoop), 3.09 (helical) against 2.4 for carbon |
| autofrettage at 520 bar | the liner yields 0.39% in hoop |
| liner at zero | 182 MPa von Mises in compression (hoop -210, axial -112), under 0.95 x 276, no reverse yield |
| liner at 300 bar / at 450 bar | 89 MPa (under 0.6 x 276) / 216 MPa, elastic |
| liner fatigue, 0 to 450 bar | 10,619 cycles against 10,000; unlimited to 300 bar |
| dome shape, no bridging | the isotensoid's netting balance 0.0%; the fibres' normal curvature on the liner positive everywhere |
| capacity | 6.833 L (6.8 asked) |
| diameter, length | Ø157.0mm (the maker's 157); 506mm (the maker's 528, -4%) |
| mass | 3.43 kg (the maker's 3.8, -10%): liner 1.79, helical 0.72, hoop 0.76, cover 0.16 |
| the neck's M18x1.5 | 18.5 MPa of stripping shear at 450 bar against 80 |
| the layers | no overlap between liner, helical, hoop and cover; `build_order` (run with `--only`) takes the helical plies off with the liner as one |

Renders are in `/mnt/project-files/renders/copv/`: iso, front, a half section (iso and front), and the exploded iso.

## What aicad gained for it

- **The composite kit, `aicad.kits.composite`** (`aicad help composite`, the MCP resource `aicad://reference/composite`):
  - `composite.Dome.isotensoid(radius, polar)`: the netting dome, integrated along its arc from its curvature and checked against the closed form cos(gamma) = Y³ sqrt(1 - Y0²) / sqrt(Y² - Y0²). It ends where its tangent turns axial again, just outside the opening. Also `Dome.ellipse`, `Dome.hemisphere` and `Dome.through(points)` for any other end.
  - `composite.Vessel(dome, length, liner=, helical=, hoop=, cover=, band=, drop=)`: the liner's outside and its cavity, and each ply family as a half-section to revolve. The helical plies thicken toward the opening as the same fibres cross smaller circles (held one band width out from it). The hoop and cover plies step back at their ends. `capacity()` is the cavity by Pappus, and the model's measured cavity agrees with it to 0.2%.
  - `composite.Plies(lamina, count, thickness)`, `composite.Liner(metal, wall, polar_wall=, neck=, boss=)`, the plies `T700_EPOXY` and `EGLASS_EPOXY` and the liner metal `AL6061_T6`.
  - `VESSEL.checks(working=, test=, autofrettage=, burst=, cycles=)`: ten checks. Netting gives the hand numbers. The cylinder model is the new piece: the liner (elastic-perfectly plastic, von Mises with return mapping) and each ply family (classical lamination, ±a balanced) as thin rings at their own radii, sharing one axial strain and one radial displacement. The pressure is stepped along a path, so the autofrettage's residual compression carries into every later state. Then come the burst and where it starts, ISO 11119-2's fibre stress ratio, the liner at zero, working and test pressure, the liner's fatigue (Smith-Watson-Topper on a Basquin curve), the dome's netting balance (0 on an isotensoid, 48% on a hemisphere) and the fibres' bridging (their normal curvature on the liner).
  - `composite.wound(plies, onto=)`: in an Assembly's build(), plies wound on a part for good. `permanent_pairs` reads it, so a build order takes them off together, and its note says "wound and cured as one" rather than "glued up on the bench".
- **A `wound` process** (filament winding about the part's `turn_axis`) and its lint `wound-cut` (warning): a face that is not a surface of revolution about the winding axis, such as a hole, slot or flat cut through the plies, severs their fibres.
- **`turn-off-axis` reads revolved curves.** The turning lints' `turned()` now accepts a surface of revolution about the axis (a `Revolve` of a spline). Before, the COPV liner's domes would have been flagged as needing a second setup.
- **The CNC thin-wall lint's `_near` got 70x faster on revolved walls.** It compared every sample of one face's 200 x 200 grid with every sample of the other's: 1.6e9 pairs a face pair, which made the liner's cold build take 142s. Each block of samples is now compared only with the other face's samples near the block's box, and the check stops at the first pair within reach. The result is the same and the build takes about 2s.
- **Materials:** `carbon_epoxy` (1.56 g/cm³, T700S at 60% fibre) and `glass_epoxy` (1.94).
- **Tests:** `tests/composite/` (the domes against their closed forms, netting by hand, the cylinder model linear below yield and balanced after autofrettage, the checks passing on a sound vessel and failing on too few hoops, too many hoops, a wrong autofrettage and a hemispherical dome, the sections built apart with the cavity's volume, `wound-cut` on a drilled ply, bridging under a knee, refusals). There are also Hypothesis fuzz tests (`test_fuzz_composite.py`, `ci` and `fuzz` profiles, which pass) and `tests/test_copv.py`.
- **OCCT issues:** none found. The block 330-339 is unused.

## Where aicad fell short (findings)

1. **Only the cylinder is analysed.** The burst, autofrettage and fatigue checks model the cylinder's wall. The liner's domes and neck, where real liners crack first (the neck's thread root and the dome-to-neck knuckle), are not modelled; the fatigue check is on smooth metal at the cylinder. A real design needs an axisymmetric shell or FEA model of the dome and neck.
2. **The dome's composite is netting only.** The dome check proves the shape is balanced. It does not give the helical plies' strength near the opening, where the band piles up and the turnaround region is held at one value; the real thickness there comes from the tow width and the winding pattern, which aicad does not model.
3. **No winding pattern.** The band width, the number of circuits to close the pattern, the dwell at the poles, the tows and the machine's path are not modelled; a helical "layer" is a thickness. Non-geodesic winding (friction-held angles) is not possible.
4. **The ply drop-offs and the hoop ends are not analysed.** Bending where the hoop plies end and where the dome meets the cylinder is not checked, so the stepped ends are geometry only.
5. **The fatigue curve and the liner limits are from memory.** The 6061-T6 constants (Boller and Seeger), the 0.95 and 0.6 x yield liner limits, the 2 x test-pressure minimum burst and ISO 11119-2's cycle test are cited as typical. Only ISO 11119-2 7.1.3 (the fibre stress ratios) and 7.2.4 e) (working at most 0.67 ph) were read, from the standard's public sample, along with DOT-CFFC's 10,000 cycles and 3.4 burst ratio from PHMSA's form. The fatigue margin, 10,619 cycles against 10,000, rests on those constants.
6. **The burst is the first fibre break at 80% of the coupon's strength.** The realised fraction (translation efficiency) is assumed. No progressive failure is modelled: matrix cracking, the helical plies' share after the hoop plies go, or the liner tearing.
7. **No Type 4.** There is no polymer liner with metal bosses, no boss blow-out or shear check, and no permeation. These would need a boss part the plies are wound over and a check of its flange in shear.
8. **No stress rupture, impact, temperature or fire.** Carbon's stress rupture is only covered through the fibre stress ratio. There is no damage tolerance (a drop test, a cut), no thermal stress from cure or service temperature, and no pressure relief device.
9. **No spinning or deep-drawing process.** The liner is modelled as turned (`turn-stock` allowed with the reason). Its real process (a slug drawn to a cup, the end spun closed, the neck machined) has no aicad process, stock or lints.
10. **`fluid.walls` cannot read a wrapped liner.** It reads each wetted part's own wall, so the 2.7mm liner alone at 450 bar would fail. It has no notion of an overwrap sharing the load, so the example uses the composite kit's checks and not `fluid.walls`.
11. **The section render hatches every part alike.** In the half section the liner and the three ply families are one yellow hatch, so the layers can't be told apart in it. The plain renders show them by part colour.
12. **`build_order` with wound plies.** With `composite.wound`, it takes the helical plies and the liner off as one, but still reads the hoop and cover as fitted along -z (a cylindrical band slides off), not as wound. It also takes 123s on these revolved parts, so the example leaves it to `--only build_order`. The explode shows the same: the hoop and cover lift off the helical plies.
13. **Length and mass come in under the maker's.** The length is 506mm against 528 and the mass 3.43kg against 3.8. The maker's length likely counts a longer neck and thicker domes, and its mass a heavier liner (KB's liner wall is not published). Both are within the checks' ±5% and ±10%, and the misses stay visible.
14. **The valve's seal is not modelled.** EN 144-1 seals the valve with an O-ring at the neck's face or thread run-out. The fluid kit has radial glands only (the valve's finding 4), so the neck has its thread and no seal.
15. **`hole-edge` reads the neck's thread against a steel plate rule** (info, left visible), as on the valve; the thread's own strength is `thread_holds`.

## Still missing against a real product

- An analysis of the liner's dome and neck (shell or axisymmetric FEA), the dome's composite thickness from the band, and a winding pattern a machine could run.
- The valve, its seal and a pressure relief device; a foot ring; the label and the test stamp.
- The fab pack and drawings were not tried: a winding programme, the liner's drawing with its neck thread and the cure and autofrettage steps.
- The probe feature for plotting a measurement over a sweep (the thread "Add probes that plot measurements over a sweep") had not landed. It would suit the liner's stress over the autofrettage pressure, or the burst over the hoop count.
