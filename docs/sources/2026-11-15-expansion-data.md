# Linear thermal expansion (α) for the growth kit, `growth.free` (P5)

**Date:** 2026-11-15. **For:** the analysis layer spec, step P5 (`2026-11-15-aicad-analysis-layer-design.md` §2.6, §4).
**Code:** `src/aicad/kits/growth/growth_data.py` (the growth kit: `figures`, each an `Alpha`: nominal, low, high and
its `Source`).

**How it was read.** Plain HTTP fetches from the cloud session, no browser. `curl` through the proxy reached GitHub
(raw files and the code search API) and PyPI only, as in P3; the WebFetch tool (a plain fetch converted to text)
reached Wikipedia, a few maker and distributor PDFs and the US Forest Service mirror on woodweb.com. MatWeb,
materialdatacenter.com (robots), UL Prospector (login), Prusa's material table, Simplify3D's live table (loaded by
script) and research.fs.usda.gov (robots) gave nothing. Each source below is what was actually read; anything else is
labelled **assumed** in the code.

## Sources

1. **FreeCAD's material library** (`FreeCAD/FreeCAD`, `src/Mod/Material/Resources/Materials/Standard/**.FCMat`, read
   raw from GitHub). Each card's `ThermalExpansionCoefficient`, and the card's own `SourceURL` where it gives one:
   - Aluminium generic 23.1, AlMgSi1 F31 (6082) 23, 6061-T6 23.6 (MatWeb), 7075-T6 not used.
   - Steel generic 12, CalculiX-Steel 12, S235JR 11, S355J2G3 11, 34CrNiMo6 11; EN-GJL-250 (grey iron) 10;
     iron generic 11.8.
   - Stainless X5CrNi18-10 (1.4301, 304) 11 and X5CrNiMo17-12-2 (1.4401, 316) 11. **Disagrees** with Wikipedia's
     10.1 to 17.3 range, whose top is an austenitic grade's; 11 is a ferritic figure, so the cards look wrong for
     these grades.
   - Copper generic 16.5, C10200 16.9, C23000 (red brass) 18.7, C46400 (naval brass) 21.2 (copper.org's
     *144-8-mechanical.pdf*).
   - Ti-6Al-4V 8.6.
   - ABS 93 (MatWeb), PA6 82 (MatWeb), PC moulded 68, PET 72 (MatWeb), PLA 41 (SD3D's PLA data sheet), POM copolymer
     109 and homopolymer 104 (MatWeb), PP 123 (MatWeb). (µm/(m·K) throughout.)
2. **Wikipedia, *Thermal expansion*** (the "Expansion coefficients for various materials" table, read from the
   article's mirror at `ajb2969/MLInformationRetrieval/html_documents/Thermal_expansion.html` on GitHub): aluminium
   23.1, brass 19, carbon steel 10.8, CFRP −0.8 (fibre direction), copper 17, iron 11.8, Invar 1.2, stainless steel
   10.1 to 17.3, steel 11.0 to 13.0, titanium 8.6, PP 150, PVC 52; **wood**: oak 54 perpendicular to the grain,
   Douglas-fir 27 radial, 45 tangential, 3.5 parallel to the grain.
3. **Wikipedia infoboxes** (WebFetch): *Polycarbonate* 65 to 70; *Polyoxymethylene* 120 ppm/K; *Acrylonitrile
   butadiene styrene* 12e-5 /K; *FR-4* x 14, y 12, z 70 (e-6/K); *Cemented carbide* 4.4 at 5.9% cobalt, about 5.0
   at 13% (20 to 60°C). *Nylon 6*, *Nylon 12*, *Polylactic acid* and *Natural rubber* give none.
4. **The Simplify3D properties table**, as `dougbrion/3d-printing-guide/material-guide.md` reproduces it (GitHub):
   PLA 68, ABS 90, PETG 60, nylon 95, TPU 90, HIPS 80, PVA 85 µm/(m·°C). The live table loads by script and could
   not be read; this is a copy, labelled so.
5. **Eastman, Eastar™ copolyester 6763 data sheet** (`plasticker.de/docs/recybase/43561_1720088124.pdf`): 5.1e-5 /°C,
   ASTM D696, −30 to 40°C. 6763 is the PETG copolyester filament makers extrude.
6. **INEOS Styrolution, Luran® S 757R data sheet** (`plasticker.de/docs/recybase/35956_1735808178.pdf`): ASA,
   80 to 110 e-6/°C, ISO 11359.
7. **Ultimaker TPU 95A technical data sheet** v3.005 (`utwente.nl/en/rpl/Data sheets/Ultimaker 3/TPU 95A.pdf`):
   100e-6 /°C along the flow (ASTM E693, as the extraction placed it); across the flow none. Ultimaker's PC sheet
   gives none.
8. **USDA Forest Service, wood drying manual, chapter 1** (*Properties of wood related to drying*, the FPL PDF as
   woodweb.com hosts it): along the grain 0.0000017 to 0.0000025 per °F (3.1 to 4.5e-6/K) for hard- and softwoods;
   radial and tangential about 5 to 10 times that, by specific gravity (its equations are in an image the text did
   not carry). The Wood Handbook's chapter 4 (FPL-GTR-190) could not be fetched (robots).

Maker filament data sheets (Prusament PETG v0, BCN3D PETG, MG Chemicals PETG) were read and give **no** α: printers'
data sheets seldom do, so the printed polymers lean on the base resins (5, 6) and the Simplify3D table (4).

## The table (`expansion_of`; 1e-6/K: nominal, band)

| aicad materials | nominal | band | basis |
|---|---|---|---|
| `aluminium_*`, `extrusion_*` | 23.1 | 23.0 to 23.6 | 1, 2 |
| `steel`, `steel_4130`, `steel_s355`, `rolling_bearing` | 12 | 10.8 to 13 | 1, 2 |
| `grey_iron` | 10 | 10 to 11.8 | 1 (EN-GJL-250), 2 (iron) |
| `stainless_316`, `stainless_302` | 16 | 10.1 to 17.3 | 2's range; FreeCAD's 11 inside it; nominal **assumed** (an austenitic grade's) |
| `copper` | 17 | 16.5 to 17 | 1, 2 |
| `brass` | 19 | 18.7 to 21.2 | 2, 1 (C23000, C46400) |
| `titanium_6al4v` | 8.6 | 8.6 | 1, 2 |
| `carbide` | 4.7 | 4.4 to 5.0 | 3; nominal derived (the middle) |
| `pla` | 68 | 41 to 68 | 4, 1 (SD3D) |
| `petg` | 60 | 51 to 72 | 4, 5, 1 (PET) |
| `polyester`, `polyester_canvas` (PET) | 72 | 51 to 72 | 1, 5 |
| `abs`, `servo`, `servo_mg90s` (an ABS case) | 90 | 90 to 120 | 4, 1, 3 |
| `asa` | 95 | 80 to 110 | 6; nominal derived (the middle) |
| `pa`, `pa_wet`, `nylon`, `pa12`, `pa66` | 82 | 82 to 95 | 1 (PA6), 4; no PA12 or PA66 figure read |
| PC (`pc`, a project's) | 68 | 65 to 70 | 1, 3 |
| POM (`pom`, `acetal`) | 109 | 104 to 120 | 1, 3 |
| TPU (`tpu`) | 100 | 90 to 100 | 7, 4; a softer TPU expands more (not read) |
| PP (`pp`) | 123 | 123 to 150 | 1, 2 |
| `fr4`, `pcb_assembly`, `glass_epoxy` | 13 | 12 to 14 | 3, in its plane (70 through it: not modelled) |
| `carbon_epoxy` | 2 | −0.8 to 30 | 2's fibre direction; nominal (quasi-isotropic) and high (transverse) **assumed** |
| woods (`pine`, `oak`, `walnut`, the C16/C24/SPF framing, ...) along the grain | 3.8 | 3.1 to 4.5 | 8, 2 (Douglas-fir 3.5) |
| the same, across the grain | 36 | 15 to 54 | 2 (Douglas-fir 27/45, oak 54), 8 (5 to 10 times the longitudinal); nominal derived |
| `plywood`, `osb3`, `mdf`, `hdf`, `hardboard` (in their plane) | 6 | 3.1 to 15 | **assumed** between the wood figures |
| `rubber`, `nbr`, `*_compound` | 200 | 100 to 250 | **assumed** (Wikipedia: "disputed") |
| `stepper_motor` (steel stack, aluminium bells) | 12 | 10.8 to 23.6 | **assumed** from steel and aluminium |
| a `Spindle` (aluminium body, steel shaft; the cnc kit's class `expansion`) | 23.1 | 10.8 to 23.6 | **assumed** from aluminium and steel |
| `gt2_belt`, the unnamed default | none | | `missing-input`: `[materials.<name>] expansion` |

The table is separate from the P3 conductivity and emissivity families: no conductivity or emissivity changed, so every
P3 network result is unchanged.

## What a later session should narrow

- Stainless: read an austenitic grade's sheet (Outokumpu, or EN 10088-1's annex) to fix the nominal and narrow the
  band to the austenitic grades.
- Printed polymers: α of a printed part differs along and across its layers; no maker data sheet reached gives both.
- Wood across the grain by species: the Wood Handbook's radial and tangential equations in specific gravity.
- Wood's moisture movement (`wood.movement`) is far larger than its thermal expansion; growth does not include it.
