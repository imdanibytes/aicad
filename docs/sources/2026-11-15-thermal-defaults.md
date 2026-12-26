# Thermal defaults for `thermal.network` (P3): natural convection, contact conductance, emissivity

**Date:** 2026-11-15. **For:** the analysis layer spec, step P3 (`2026-11-15-aicad-analysis-layer-design.md` §4, §5
item 9). **Code:** `src/aicad/analysis/thermal_data.py` (each figure a `ThermalFigure`: nominal, low, high, `Source`).

**How it was read.** Plain HTTP fetches from the cloud session. The proxy refused every handbook, maker and journal
host tried (wikipedia.org, engineeringtoolbox.com, nist.gov, nasa.gov, osti.gov, arxiv.org, mdpi.com, springer,
sciencedirect, researchgate and others: `CONNECT tunnel failed, 403`). PyPI and GitHub (raw and the code search API)
answered, so the sources below are what those hold: a standard's table as a Python package tabulates it, two textbooks
as their FOSSEE companions reproduce their worked examples, and a mirror of Wikipedia's emissivity table. Anything none
of them gives is labelled **assumed** in the code, with why. A later session with wider access should re-read the
originals (Incropera Table 1.1 and 3.1/3.2, Holman Table 2-2 in full, a maker's emissivity table) and narrow the bands.

## Natural convection, small plates in free air

Derived, not read: the Churchill & Chu (1975) vertical-plate correlation and McAdams' horizontal-plate ones, as
[`ht.conv_free_immersed`](https://github.com/CalebBell/ht/blob/master/ht/conv_free_immersed.py) implements them
(ht 1.2.0 from PyPI), evaluated for air at a 40°C film (k 0.0271 W/m·K, ν 1.70e-5 m²/s, α 2.40e-5 m²/s, Pr 0.705):

| plate L | rise | vertical | facing up (L = A/P) | facing down |
|---|---|---|---|---|
| 30mm | 5K / 20K / 40K | 4.9 / 6.8 / 8.0 | 7.0 / 9.8 / 11.7 | 3.5 / 4.9 / 5.9 |
| 100mm | 5K / 20K / 40K | 3.5 / 5.0 / 6.1 | 5.2 / 7.3 / 8.7 | 2.6 / 3.6 / 4.3 |
| 300mm | 5K / 20K / 40K | 2.9 / 4.3 / 5.2 | 3.9 / 5.5 / 6.6 | 2.0 / 2.8 / 3.3 |

(W/m²·K.) `thermal.FREE_AIR` works these out for each part (`thermal_still`), from how its skin stands, its size and its
rise, where it used to be one figure for all, 5 W/m²K, 2.5 to 10:

- Skin within 10° of level by McAdams, its length its area over its rim (in plan, holes left out). The two formulas for skin
  the air leaves meet at Ra 4.7e6; the larger is taken, so a coefficient does not jump at the published 1e7.
- All other skin by Churchill and Chu, with gravity's share along it. That is published to 60° from upright
  ([Incropera's table](https://www.et.byu.edu/~vps/ME340/TABLES/9.2.pdf)); from there to 80° it is assumed. Its length is the way
  air runs up it, round a lying cylinder from its foot to its top. So read, cylinders of 5 to 150mm come within 8% of Churchill and
  Chu's own formula for them, and balls of 50 and 200mm 26% under to 11% over Churchill's; a 10mm ball reads 37 to 44% under
  (hotter than it is).
- Skin that ends within 5mm (a thread's flank, a chamfer) has the whole body's length: the layer of warm air on it is about as
  thick, k/h, and does not start again there (assumed).
- **The range, 0.67 to 1.33 times.** [Jaffer (arXiv 2201.02612)](https://arxiv.org/pdf/2201.02612) holds a formula within 1% of
  Churchill and Chu's to their data sets and finds 4.7 to 16.4% RMS between them; the range is twice the most. Taken for level skin
  too (assumed). It was set before any heat sink was read with it.

Not covered: a room's draughts, warm air rising from one part onto the next, a fan's draught (`thermal.convection(h, low, high)`), a
part's own fan (a spindle's). A box's inside air takes the same formulas (assumed).

## Still air between a part's own faces

`thermal_still`: Bar-Cohen & Rohsenow (1984), "Thermally optimum spacing of vertical, natural convection cooled, parallel
plates", J. Heat Transfer 106, 116-123: Nu = (576/El² + 2.873/El^(1/2))^(-1/2) between two upright plates at one
temperature, El = g·β·ΔT·s⁴/(ν·α·L). **Written from memory of the paper**, not read in this pass; its limits are Elenbaas'
(Nu = El/24, narrow) and the open plate's (0.59·El^(1/4)). Only its ratio to the open plate is used, times the open skin's
coefficient above. How air turns a corner in a gap closed at one end is assumed.

Held against, and used to choose nothing (`tests/analysis/test_still_air.py`):

- [E3S Web of Conferences 170, 01022 (2020)](https://www.e3s-conferences.org/articles/e3sconf/pdf/2020/30/e3sconf_evf2020_01022.pdf):
  nine plates 16.5mm apart and 200mm tall, 25W, measured 13.1K over the room; aicad 12.6K (10.3 to 16.8).
- [Yazicioglu (METU, 2005)](https://etd.lib.metu.edu.tr/upload/12605699/index.pdf), table E.1: fins 250mm tall and 5, 15 and 25mm
  high on a 180mm base, gaps of 5.85 to 85.5mm. The rises are measured. The heat the air took is
  [Tari & Mehrtash's (2012)](https://users.metu.edu.tr/itari/TariMehrtashIJHMT2012.pdf), table 4, who solved each sink for what its back
  lost: the thesis took that from two flat plates, which they show is too much for a finned one. All 45 of the sinks and powers
  read (three of the five powers) are in aicad's range. The rises average 0.92 of the measured ones, 0.88 in gaps of 14.7mm and less,
  the furthest 0.79: aicad reads close-set fins cool. Part of that, at high rises, is air taken at one 40°C film.
- [Mostafavi (SFU, 2012)](http://www.sfu.ca/~mbahrami/pdf/pdf/Theses/Thesis_G.%20Mostafavi.pdf) measured fins 305mm tall, 10 to 25mm high,
  6 to 14mm apart on a base, and found Bar-Cohen and Rohsenow's formula within 4.6% on average, 14% at most (their own comparison).

Skin that looks out between two walls of its own part (a base between fins) is in the walls' gap, where they stand at least half as
high as the gap is wide (assumed). Tried and left out: Van de Pol and Tierney's formula for a trough (1973), as a paper that uses
it gives it. On the 75 sinks and powers above it did no better than the plates' (RMS 10 to 12% against 10.5%), and it does not
open up as walls get low.

Tari & Mehrtash's own formula is not held against: its Grashof number could not be read (the paper's equations did not come through),
and read as El it disagrees with their table 4 by up to a third.

## Thermal contact conductance

- Holman, *Heat Transfer*, Table 2-2: 304 stainless, ground, in air: 1/h_c = 5.28e-4 m²·K/W, **h_c = 1894 W/m²K**,
  read in the FOSSEE companion's Example 2.11
  ([notebook](https://github.com/FOSSEE/all-scilab-tbc-books-ipynb/blob/master/Heat_Transfer_In_SI_Units_by_J_P_Holman/2-Steady_State_Conduction_One_Dimension.ipynb), `hc = 1893.93`).
- Cengel, *Heat and Mass Transfer*, Example 3-5: aluminium plates, **h_c = 11000 W/m²K**
  ([notebook](https://github.com/FOSSEE/Python-Textbook-Companions/blob/master/Heat_And_Mass_Transfer_-_A_Practical_Approach_by_Y._A._Cengel/ch3.ipynb)).
- Metal to metal (aluminium or steel, dry, in air): **band 1894 to 11000, nominal 4560** (their geometric mean,
  derived). The tables are at MPa contact pressures; a few bolts on a large face press less, so a real bolted joint
  may sit under the band's low end. The reply names this assumption.
- Either side a polymer (a printed part): **assumed 100 to 1000, nominal 300**. No table reached gives one; the
  part's 0.2 W/m·K bulk limits the path more than the interface, and such a part's Biot number is named.
- A material aicad has no conductivity for: **assumed 100 to 11000, nominal 1000**.

## Emissivity

Wikipedia's [Emissivity](https://en.wikipedia.org/wiki/Emissivity) table (total hemispherical, near room temperature),
read from a mirror of the article on GitHub (ajb2969/MLInformationRetrieval, `html_documents/Emissivity.html`):
aluminium foil 0.03, **aluminium anodized 0.9**, paint (including white) 0.9, copper polished 0.04, copper oxidized
0.87, smooth glass 0.95.

| surface (aicad material) | nominal | band | basis |
|---|---|---|---|
| bare aluminium (`aluminium_*`) | 0.09 | 0.03 to 0.2 | low end read (foil); the rest assumed (machined, dull, oxidised) |
| anodised extrusion (`extrusion_*`) | 0.9 | 0.8 to 0.9 | read (anodized 0.9); low end assumed (a thin clear anodise) |
| steel, stainless, copper, brass | 0.4 | 0.1 to 0.9 | assumed: the finish (bright, plated, oxidised, painted) decides it |
| polymers: PLA, PETG, ABS, ASA, nylon; FR-4, a board; rubber; a painted stepper | 0.9 | 0.85 to 0.95 | assumed from the table's paint and glass: a dielectric surface |
| a material not listed | 0.5 | 0.1 to 0.9 | assumed |

A part's class may declare `emissivity = 0.9` (an anodised plate, a painted case): it replaces the band.

## Conductivity (for the Biot caveat)

DIN EN 12524:2000's design values as [`ht.insulation.building_materials`](https://github.com/CalebBell/ht/blob/master/ht/insulation.py)
tabulates them (W/m·K): aluminium alloys 160, steel 50, stainless steel 17, copper 380, brass 120, polyamide (nylon)
0.25, polyester resin 0.19 (used for PLA and PETG: assumed nearest), polystyrene 0.16 (used for ABS and ASA: assumed
nearest), epoxy resin 0.2 (FR-4, a board), natural rubber 0.13.

## Expansion (P5's)

Typical handbook figures, not read in this pass (aluminium 23e-6, steel 12e-6, stainless 16e-6 per K; PLA 68e-6,
PETG 60e-6, ABS 90e-6, nylon 80e-6): P5 (`thermal.growth`) sources them.

## Specific heat

What a kilogram takes to warm by a degree (J/(kg·K)), from the same table of DIN EN 12524:2000 in `ht` 1.2.0
(`src/aicad/kits/thermal/thermal_data.py`, `HEATS`). A sim over time reads it; a settled one does not.

| material | figure | basis |
|---|---|---|
| aluminium alloys | 880 | read |
| steel, cast iron; a stepper motor, a rolling bearing | 450 | read; the last two taken as steel |
| stainless steel | 460 | read |
| copper, brass | 380 | read |
| nylon; timber, plywood | 1600 | read |
| oriented strand board, fibreboard | 1700 | read |
| polyurethane | 1800 | read; its foam 1500 |
| natural rubber | 1100 | read; the other rubbers taken as it |
| PLA, PETG | 1200 | assumed: polyester resin, the nearest listed |
| ABS, ASA | 1300 | assumed: polystyrene, the nearest listed |
| EVA foam | 2300 | assumed: polyethylene foam, the nearest listed |
| FR-4, a board | 1075 | assumed: half epoxy resin (1400), half glass (750), by mass |

A material the table has no figure for is refused in a sim over time, by name, until the project gives its
`specific_heat`.
