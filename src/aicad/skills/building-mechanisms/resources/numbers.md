# Numbers

Each value from its maker's drawing or standard, or labelled typical (a vendor's listing, not a standard). The
bought-in parts' full tables, with their sources: `aicad catalog <name>` (the mech kit's, aicad.kits.mech).

| part | value | source |
|---|---|---|
| NEMA 17 face | 42.3mm square, the screws on a 31mm square, M3 4.5mm deep, a 22mm pilot 2mm proud | MOONS hybrid stepper catalog p. 37, https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf |
| NEMA 17 shaft | 5 x 24mm from the boss face, the flat 15mm long from the tip, 4.5mm across | MOONS p. 37, https://shop.mev-elektronik.com/wp-content/uploads/MOONS_Hybrid_Stepper_Motors.pdf |
| LM8UU | 8 x 15 x 24mm, groove pitch 17.5mm | MYT linear bushings p. 8, https://in.c.misumi-ec.com/book/VONA1_MYT_V/pdf/0015.pdf |
| an LM8UU's lip | 11.5mm across, midway between the rod and the outside, typical | aicad's rule (hole.bore(LM8UU, shoulder=True)) |
| 608 shoulders | the shaft's 10.0mm min, the housing's 20.0mm max (open) | NSK E126h, https://www.nsk.com/content/dam/nsk/common/catalogs/ctrgPdf/bearings/e126h.pdf |
| 608 inner ring | the shaft's shoulder at most 12.2mm | NTN, via MROSupply's listing (B608.shaft_shoulder_max), https://www.mrosupply.com/products/280159/as-markdown/ |
| an M3 set screw's key (a coupler's grub screw) | 1.5mm (M4 2mm, M5 2.5mm, M6 3mm) | ISO 4026 (DIN 913), from the standard |
| DIN 911 2.5mm key (an M3 socket head) | 56mm long arm, 18mm short arm, 2.82mm across corners | Böllhoff, https://eshop-cz.boellhoff.com/out/media/pdf/DIN_911_Stahl_10.9___en.pdf |
| T8 flange nut | Ø22 x 3.5mm flange, 15mm long, body Ø10mm, 4 x Ø3.5mm on a 16mm circle, typical | https://3dprintingusa.com/products/t8-brass-lead-nut |
| Tr8x2 lead screw | 8mm, 2mm lead, one start, in ISO 2904's form (only Tr8x1.5 is in its preferred series) | ISO 2904, from the standard |
| 5 x 8mm helical coupler | Ø19 x 25mm, 2 x M3 set screws an end, typical | https://handsontec.com/index.php/product/shaft-couplings/ |
| the hand zone | Ø20 x 20mm beyond the key, typical | aicad's rule (reach) |
| a ball-end key's tilt | up to 25deg | Wera 950 SPKL, https://www.tooled-up.com/wera-950spkl-multicoloured-ball-end-hexagon-allen-key-metric/prod/412142/ |
| a stepper's case | 55 to 75°C running, typical | forum reports (search summary only), https://forum.v1e.com/t/fans-on-stepper-motors/36132?page=2; docs/superpowers/research/research_notes/Design know-how for printed mechanisms/assembly_rules.md |
| GT2 20T pulley | pitch diameter 12.73mm (n x 2mm / π), OD 12.22mm over the teeth | Misumi p. 1340, https://mx.misumi-ec.com/en/pdf/fa/2019/2019_MX_1340.pdf |
| GT2 6mm belt | 1.38mm thick, typical | NopSCADlib belts.scad, https://github.com/nophead/NopSCADlib/blob/master/vitamins/belts.scad |
| GT2 6mm belt's EA | 16.9kN (3.8 lb for 0.1%) | Gates Table 6 (Light Power & Precision manual), https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf |
| GT2 6mm belt's tension per span | minimum 9.3N, general 44.5N | Gates Tables 7, 8 (Light Power & Precision manual), https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf |
| teeth in mesh | at least 6 on a loaded pulley: 108deg of wrap on a 20T, 135deg on a 16T | Gates pp. 68, 104 (Light Power & Precision manual), https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf |
| smooth idlers | at least 12.7mm on the belt's back, 25.4mm on its teeth | Gates Table 9 (Light Power & Precision manual), https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf |
| a belt clamp | six teeth (12mm) at least, for the belt's full strength | Polytech Design, https://www.polytechdesign.com/clamingp.php |
| a tensioner's mount | twice the general tension: 89N on a 6mm belt with 180deg of wrap | Gates p. 66 (Light Power & Precision manual), https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf |
| SG90 servo | tab holes 27.1mm apart, typical; 0.177N·m (1.8 kgf·cm) stall at 4.8V | TowerPro, https://www.towerpro.com.tw/product/sg90-7/; MCAD servos.scad, https://raw.githubusercontent.com/openscad/MCAD/master/servos.scad |
| NEMA 17-40 torque | 0.48N·m holding, rotor 57g·cm², pull-out 0.69 of holding at 300rpm (24V) | MOONS MS17 catalogue 2013, https://devel.lulzbot.com/retail_parts/Moons_Motor_KT-MT0003/MS17-series.pdf |
| a stepper's inertia ratio | at most 10 open loop (30 closed loop) | Oriental Motor Technical Reference F-3 to F-5, https://www.orientalmotor.com/products/pdfs/F_TecRef/TecRefAll.pdf |
| a pen and its holder | at most 45g on a servo pen lift; no rubber bands | Evil Mad Scientist, https://www.evilmadscientist.com/?p=28109 |
| an M3 heat-set insert's pull-out | 1.17kN in PETG, 1.4kN in PLA, as printed; about 0.49kN in ABS or ASA (PEM's moulded x0.7); divided by the safety factor, x0.8 for PETG's week of creep when sustained | CNC Kitchen's pull-out tests, typical (aicad help structure) |
| a GT2 belt's pull on its wraps | twice its span tension: 89N for a 6mm belt at Gates' general 44.5N | Gates Light Power & Precision Drive Design Manual, Table 8, https://www.gates.com/content/dam/documents-library/catalogs/light-power-and-precision-manual.pdf |
