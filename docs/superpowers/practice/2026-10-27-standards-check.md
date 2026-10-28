# Standards tables checked against their sources (2026-10-27)

Item 14 of the 2026-10-27 next-steps plan: the tables first transcribed from memory, because the cloud network
blocked the standards' and makers' sites, read against sources. Most were reached from the cloud session's web
fetch; the drawings (ATX, mini-ITX, SFX12V), a gear K_A table, de.wikipedia's DIN 6935 page and StepperOnline's
datasheets were fetched on theaiserver (Daniel's approval, 2026-10-27 22:43) and read as rendered pages. Paywalled
standards were read only where a publisher's free sample or table of contents shows them.

## What matched

| Table | Where in aicad | Read against | Result |
|---|---|---|---|
| ISO 6336-5 MQ lines | `mech.GEAR_MATERIALS`, `ISO_6336_5` | ISO 6336-5:2003 Table 1 (iTeh's published sample, pp. 6-7) | through-hardened alloy 1.313 HV + 373 and 0.425 HV + 187 (HV 200 to 360), case-hardened 1500 and 500MPa: match. The 500MPa needs a core of at least 30HRC (425 or 461MPa at 25HRC): now in the material's treatment. The 2016 edition was not open. |
| Y_ST = 2 | `ISO_6336_3` | ISO 6336-5:2003 5.3.2 | match |
| ISO 281 X, Y, e | `rating._XY`, `SHIGLEY_X_Y` | NSK's catalogue table (f0 Fa/C0 0.172 to 6.89) | all nine ISO rows match at f0 = 12.3; three rows are Shigley's in between. NSK gives f0 13.1 to 13.9 for the 6204 to 6206, so the table reads Y a little high: conservative, noted. |
| ISO 76 P0 | `ISO_76` | NSK's catalogue | match |
| DIN 6885-1 keys | `mech.PARALLEL_KEYS` | fasten.it's table of the 1968 edition; Ganter GN 6885-1 to 44mm | every row 6 to 65mm matches |
| SKF 6202 to 6206 | `parts.DEEP_GROOVE_BEARINGS` | simplybearings' SKF pages (d, D, B, C, C0, da, Da), RS's SKF 6204, an SKF series table | all match. skf.com's own pages render no text without a browser. |
| Sheet rules | `sheet_rules` | Machine Design, Fictiv, Protolabs, Protocase | hole to bend 2.5t + r, hole to edge 2t, hole at least t, relief t wide, radius at least t, flange 4t: match. Protolabs asks 3.5t + R for a flange (4.5t at r = t); Protocase's louvre tools keep 15.9mm from an edge or bend (aicad 3t); 6061-T6's 2.5t is unread. Noted, kept typical. |
| DIN 6935 k | `sheet_rules.din_k_factor` | de.wikipedia "Biegeverkürzung" (after Tabellenbuch Metall) | k = 0.65 + 0.5 lg(r/t): match. The page states no r/t range; the cap at 1 (r/t 5) is where the formula reaches mid-thickness, and HiCAD's DIN6935.DAT holds 1.0 there. |
| Mini-ITX holes | `examples/pc_case` | Intel Mini-ITX Addendum v2.0, Table 3, Figure 3 | C, F, H, J at (6.35, 10.16), (163.83, 33.02), (6.35, 165.10), (163.83, 165.10): match |
| Gecko's 0.67 driver share | `elec_data.GECKO_SHARE` | Gecko G201X manual (Wayback) | match; the DM556T manual gives no terminal rating and only a range (50 to 70%, unregulated) |

## What was wrong, and the fix

1. **K_A.** Ondrives' DIN 3990 / ISO 6336 table (driving machine by row): a uniform driver gives 1.00, 1.25, 1.50,
   1.75 for a uniform, light, moderate and heavy shock driven machine. aicad's 1.25 "for moderate shocks" was light
   shocks' value, and the annex cited was wrong (ISO 6336-1:2006's Annex B is crowning; the K_A guide values are
   ISO 6336-6:2006 Annex B, now ISO 6336-1:2019 5.3.2). `Rating`'s default and the reducer's moderate-shock duty
   are now 1.5. Both stages still pass: pitting safety 1.65 and 1.39 (was 1.81 and 1.52).
2. **The PC case's I/O aperture** (ATX 2.2 Figure 4 and section 3.3.5): its near edge is 5.196in from the datum,
   7.52mm past hole C, so 13.87mm from the board's edge (was 5.6mm); its bottom 0.150in under the top of a 0.062in
   board, 0.088in (2.24mm) under the board's underside (was 2.24mm under its top).
3. **The PC case's SFX supply** (Intel doc 336521 rev 2.1a, SFX12V 4.1, Figure 14-8): the rear face is 100 wide x
   63.5 high, 125 deep, with three No. 6-32 holes at (6, 6), (6, 57.5) and (94, 31.8)mm. The model had a 125mm face
   and four holes 113 x 50 apart, outside a 100mm supply. Fixed, with a 76 x 50mm exhaust clear of the screws.
   Both fixes put a hole inside the rear bend's 2.5t + r (the lint warned), so the board stands on 8mm standoffs
   (ATX asks at least 6.35) and the supply on two 2mm rubber strips, both assumed.
4. **The 23HS22-2804S** (StepperOnline's drawing, oyostepper's copy): 1.26N·m (was 1.2, a reseller's), and its lead
   is four UL 1007 AWG 22 cores, 500 ± 10mm (was 300mm, a reseller's, its gauge assumed). Its winding and torque
   now cite the maker's drawing, so the router's three motor draws leave its rated="list" record.

## Still unread

ISO 6336-2/-3's formulas (spot checks pass), K_Fbeta's formula, AGMA's K_v, the minimum safety factors, Shigley's
Tables 11-4 and 11-5, key pressures, ISO 76's s0, the 17HS19's lead gauge, the DM556T's terminal rating, the DLC32's
and the converter's draws, the governor's derating and terminals, the spindle's 500W. Each Source still says so.

## Cost

One cloud session: about 45 web fetches and 15 searches; one fetch job on theaiserver (about 10 minutes). Blocked
there too: omc-stepperonline.com (a Cloudflare 403; oyostepper's copies used), geckodrive.com and Thingiverse (a
JavaScript check; the Wayback Machine and archive.org used). No open ISO 6336-6 or DIN 3990 table was found.
