# Numbers

Each value from its maker's drawing or standard, or labelled typical (a vendor's listing, not a standard). The
bought-in parts' full tables, with their sources: `aicad catalog <name>` (aicad.parts).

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
