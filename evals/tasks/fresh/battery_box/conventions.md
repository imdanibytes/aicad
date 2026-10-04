# Conventions: a printed snap-lid box for four AA cells in series

Date: 2026-10-04
Purpose: the fresh task `battery_box`'s research: how a battery compartment for four AA cells in series is conventionally made (the cells' standard sizes, bought spring and button contacts and how they mount, the series links, reversal protection, a snap lid, the leads' exit), with the published numbers, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: Energizer's E91 datasheet and its two design guides for battery compartments ("Battery Compartment and Device Design Considerations"; "Design and Safety Considerations, Battery Operated Devices", 2004), the AA battery encyclopedia article (IEC 60086 and ANSI C18.1 sizes), Keystone Electronics' battery-contact catalogue pages (pp. 9 to 11, the drawings read as rendered pages) and its 2478 4 × AA holder listing, Remington's UL1007 hook-up wire datasheet, Covestro's snap-fit design guide, a printed snap-fit article, a cable-entry article, and sections 6 and 7 of `docs/superpowers/research/2026-10-01-construction-conventions.md` (cited as R §6, R §7). The IEC and ANSI standards themselves are paywalled; their AA sizes are taken from Energizer's datasheet ("Industry Standard Dimensions") and the encyclopedia. Claims backed by only one source are marked **(single source)**. 1 in = 25.4mm.

---

## Conventional structure

- **A tray of four bays side by side**, each cell lying in its own cradle, alternate cells turned end for end so the series string zig-zags: the commercial flat 4 × AA holder (Keystone 2478, 58 × 63 × 16mm, with 6in, 26 AWG leads).
- **Bought contacts, not printed or bent wire:** nickel-plated spring-steel contacts that clip onto a plastic panel (a rib or the end wall) at each end of each bay: a coil-spring or leaf-spring contact for a cell's flat negative end, a button contact for its positive end, and dual contacts (a spring and a button on one clip) that link two neighbouring cells in series (Keystone p. 11: 209 spring, 228 button, 290 / 291 dual left and right; "Clips easily onto .060 to .070 thick panel edges"; "Sharp barbs securely anchor contact in place"; "Solder 'ear' to facilitate soldering of wire lead"; "Unique spring tension contact adjusts to variations in battery length"). Energizer: contacts of nickel or nickel-plated steel, avoid tin plate (design guides).
- **Series wiring for 6V:** four alkaline cells of 1.5V nominal in series give 6.0V (Energizer E91: 1.5V nominal; Energizer design hints: series voltage is the sum). Of the eight cell ends, the two ends of the string take single contacts with the leads soldered to their ears; the other six are joined in three pairs by dual contacts, alternately at the two ends of the tray (Keystone 290 / 291).
- **The sizes come from the standard:** "Battery compartment size and contact location should be based on the American National Standards Institute's and IEC standard dimensions, not upon measurement of physical samples" (Energizer 2004).
- **Spring force holds the cells:** contact force at least 0.5lbf (2.2N) for light handling and small cells, up to 2lbf (8.9N) for rough handling (Energizer 2004; design hints: "one half to two pounds force"); the spring takes up the cells' length tolerance (Keystone).
- **Reversal protection:** with three or more cells in series a reversed cell is charged by the others and may vent and leak; Energizer's answer is "plastic ribs in device battery compartment to prevent incorrect installation and electrical contact", and polarity symbols moulded in the compartment (design hints p. 10; 2004).
- **A lid with a locating lip, held by snaps** for occasional opening, PETG or nylon (R §6); the snap beams flex parallel to the layers (R §6, R §7).
- **Leads out through a hole with a strain relief:** a grommet or a smooth edge so the wire does not chafe, and a knot, a tie or a hold-down inside so a pull on the wire does not reach the solder joint (Lanz, cable entry points).
- **Let the cells breathe:** do not pot or seal alkaline cells tight; they give off a little hydrogen (Energizer 2004: "Allow batteries to breathe (vent) ... Avoid encapsulation or potting"; design hints on sealed cases).

## The AA cell and its parts (published sizes)

| What | Value | Source |
|---|---|---|
| AA (IEC LR6, ANSI 15A) diameter | 13.50 to 14.50mm | Energizer E91 datasheet; AA battery article (13.7 to 14.5mm) |
| AA length, button included | 49.50 to 50.50mm | Energizer E91; AA battery article |
| Positive button | at least 1.00mm tall, at most 5.50mm across | Energizer E91; AA battery article |
| Negative end | flat contact at least 7.00mm across | Energizer E91; AA battery article |
| Weight | 23.0g (alkaline) | Energizer E91; AA battery article |
| Nominal voltage | 1.5V alkaline (4 in series: 6.0V); NiMH 1.2V (4.8V) | Energizer E91; AA battery article |
| Keystone 209 spring contact (A, AA) | 0.312in (7.9mm) wide, 0.449in (11.4mm) tall, the spring reaching 0.250in (6.4mm) ref. from the panel; 0.012in spring steel, nickel plated | Keystone p. 11 |
| Keystone 228 button contact (A, AA) | 0.312in (7.9mm) wide, 0.450in (11.4mm) tall, the button 0.175in (4.4mm) across | Keystone p. 11 |
| Keystone 290 / 291 dual (spring and button) | 0.820in (20.8mm) wide, the two contacts on 0.570in (14.5mm) centres | Keystone p. 11 |
| The panel a snap-on contact clips onto | 0.060 to 0.070in (1.52 to 1.78mm) thick | Keystone p. 11 |
| A commercial 4 × AA flat holder | 58 × 63 × 16mm, 26 AWG leads 6in (152mm) | Keystone 2478 (DigiKey; RS listing) |
| UL1007 hook-up wire, outside diameter | 26 AWG 0.050in (1.27mm); 24 AWG 0.056in (1.42mm); 22 AWG 0.062in (1.57mm) | Remington UL1007 datasheet |

## Choices and decision rules

- **Flat row or 2 × 2:** a flat row (four bays side by side) is the commercial holder and keeps all the links at the two ends (Keystone 2478); a 2 × 2 stack is shorter and taller. The user did not say: a flat row is the conventional assumption.
- **Contacts:** bought snap-on contacts, from a named maker's drawing, sized to their panel (Keystone). Their positions fix the bay pitch: a dual contact's two halves are 0.570in (14.5mm) apart, so neighbouring bays are on 14.5mm centres unless single contacts and a wire link are used instead (Keystone p. 11).
- **Bay length:** the space between a bay's two contact panels holds the longest cell (50.5mm) with the spring not fully closed, and the shortest (49.5mm) with the spring still pressing (Energizer E91; Keystone: the spring "adjusts to variations in battery length"; Energizer: 0.5 to 2lbf).
- **Reversal protection:** ribs round each positive contact leave room for the 5.5mm-or-smaller button to reach it, but not the 7mm-or-larger flat negative end of a reversed cell: an opening between 5.5 and 7.0mm across, its ribs standing no further in front of the contact than the button's 1.0mm minimum height, so a right-way cell's button still reaches it (Energizer design hints p. 10; E91 terminal sizes).
- **Lid retention:** snaps for "without tools" and occasional opening; screws would need a tool (R §6). The snap beams lie in the bed's plane and flex in it (R §7).
- **Rattle:** springs hold each cell along its length; cradles or ribs hold it sideways; the lid, through ribs or a pad, holds it down; the lid's lip and snaps hold the lid without play; and the box itself is fixed in its host (screw ears or a named adhesive pad), its lid reachable when it is mounted.
- **Leads:** the two leads leave from the string's two end contacts' solder ears, through one hole sized to the two wires, with a strain relief inside (Keystone solder ear; Lanz).

## Rules of thumb

- A bay's width: the cell's 14.5mm maximum plus 0.2 to 0.5mm clearance, typical; its cradle holds the cell below its centre line on both sides so it cannot roll out sideways, typical.
- A bay's length between contact panels: 50.5mm + the button contact's stand-off + the spring's compressed height, typical; about 55 to 56mm inside for a commercial holder (Keystone 2478's 58mm outside less its walls), typical.
- Contact panels (ribs) at the Keystone contacts: 1.52 to 1.78mm thick where the contact clips on, with the contact's width of free edge (7.9mm single, 20.8mm dual) (Keystone).
- Contact force 2.2 to 8.9N per cell (Energizer).
- Reversal ribs: an opening round each positive contact over 5.5mm and under 7.0mm across (Energizer E91 sizes; Energizer design hints).
- Walls 2mm or more and uniform; lid lip 1.6 to 2mm thick with 0.2 to 0.3mm clearance a side (R §6; housing-electronics).
- Cantilever snap: length at least 5 × its root thickness, a root fillet at least half its thickness, tapered (R §7 **(single source)**); root strain ε = 1.5 · t · y / L² (Covestro, for a beam of constant section) kept under the material's allowance: PETG about 1.5 to 2% (the printed snap-fit article **(single source)**).
- A hole for two leads: two wires side by side plus clearance, for 26 AWG about 3.0 × 1.8mm, typical (Remington's 1.27mm wire); its edges rounded (Lanz).
- Print: the box open side up, the lid outside face down (R §6); the first layer's edge chamfered 0.4 to 0.5mm, typical (designing-for-fdm).

## Common beginner mistakes

- A bay sized to a measured cell, too tight for a 14.5mm cell or too loose for a 13.5mm one (Energizer 2004: design to the standard, not samples).
- Contacts made of bent wire or foil, or tin-plated, which corrode and lose contact (Energizer design hints: nickel; avoid tin).
- A rib or panel the wrong thickness for the bought contact, so it falls off or will not clip on (Keystone: 0.060 to 0.070in).
- A bay length that leaves the spring fully closed with a long cell, or slack with a short one, so the cell rattles or the lid will not close (Energizer; Keystone).
- No reversal protection or polarity marks in a string of four (Energizer design hints p. 10).
- Sharp metal or plastic edges that cut a cell's label and short its can (Energizer 2004).
- Snap beams standing upright, flexing across the layers, which snap off (R §6, R §7); or snaps that need a screwdriver to release.
- A wire hole with no strain relief, so a tug pulls the lead off its solder ear (Lanz).
- A box sealed airtight, or the cells potted (Energizer 2004).

## Checklist

- [ ] Four bays for AA cells (IEC LR6 / ANSI 15A: 13.5 to 14.5mm × 49.5 to 50.5mm), sized from the standard's maximum plus clearance, each cradling its cell against sideways movement.
- [ ] Bought contacts named with their maker's part numbers and drawing (for example Keystone 209, 228 and 290 / 291), on panels 1.52 to 1.78mm thick, wired in series: one string, 6V nominal, its two ends the leads.
- [ ] Each bay's length holds a 50.5mm cell without closing the spring and a 49.5mm cell with the spring still pressing.
- [ ] Ribs round each positive contact (an opening between 5.5 and 7.0mm) and polarity marks at each bay.
- [ ] A lid with a locating lip (0.2 to 0.3mm a side), held by snaps that release by hand, the beams in the bed's plane, tapered, root-filleted, their strain under PETG's allowance.
- [ ] Nothing rattles: the springs along, the cradles across, the lid down on the cells, the lid without play, the box fixed in its host.
- [ ] One hole for the two leads, rounded, with a strain relief inside.
- [ ] Walls 2mm or more; printed open side up, the lid face down; not sealed airtight.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "a battery holder for 4 AA", "a 6V battery pack" | four cells in series in a holder | flat 4 × AA holder, series links (Keystone 2478; Energizer) |
| "a battery door that clips on", "no screws on the lid" | snap lid | cantilever snaps in the bed's plane (R §6, R §7) |
| "the batteries rattle", "the contacts lose touch" | spring preload, cradles | contact force 0.5 to 2lbf; bay length from the standard (Energizer) |
| "what springs do I use?", "battery contacts" | bought contacts | Keystone snap-on contacts on 0.060 to 0.070in panels (Keystone) |
| "so I can't put them in backwards" | reversal protection | ribs and polarity marks (Energizer) |

## Sources

- Energizer E91 AA datasheet (IEC LR6, ANSI 15A; 1.5V; diameter 13.50 to 14.50mm; length 49.50 to 50.50mm; button 1.00mm minimum tall, 5.50mm maximum across; negative 7.00mm minimum; 23.0g): https://data.energizer.com/pdfs/e91.pdf
- Energizer, "Battery Compartment and Device Design Considerations" (use ANSI and IEC dimensions; nickel contacts, avoid tin; pressure contacts one half to two pounds force; reversal protection by plastic ribs for three or more cells; series): https://data.energizer.com/wp-content/uploads/2021/02/designhints_catalog.pdf
- Energizer, "Design and Safety Considerations (Battery Operated Devices)", March 2004 (contacts so a reversed battery cannot supply power; polarity symbols moulded in; contact force 0.5 to 2lbf; avoid sharp conductive edges; allow batteries to vent, avoid potting; size from ANSI C18 and IEC, not samples): https://data.energizer.com/pdfs/design_and_safety_considerations.pdf
- AA battery (IEC 60086 R6, ANSI C18.1 15; 49.5 to 50.5mm by 13.7 to 14.5mm; terminal sizes; weights; alkaline 1.5V, NiMH 1.2V): https://en.wikipedia.org/wiki/AA_battery
- Keystone Electronics, battery contacts catalogue pp. 9 to 11 (snap-on contacts 209, 228, 290 / 291, 210, 288 for A and AA; their drawings; 0.060 to 0.070in panels; solder ears; spring takes up battery length): https://datasheet.octopart.com/108-Keystone-datasheet-16921.pdf ; product page https://www.digikey.com/en/products/detail/keystone-electronics/209/151583
- Keystone 2478, 4 × AA holder with 6in leads (58 × 63 × 16mm; 26 AWG): https://www.digikey.com/en/products/detail/keystone-electronics/2478/36-2478-ND/303823 and https://us.rs-online.com/product/keystone-electronics/2478/70182807/
- Remington Industries, UL1007 hook-up wire datasheet (outside diameters by gauge): https://www.remingtonindustries.com/content/UL1007%20Hook%20Up%20Wire%20Data%20Sheet.pdf
- Covestro (Bayer), "Snap-Fit Joints for Plastics, A Design Guide" (cantilever root strain ε = 1.5 · t · y / L² for a constant section): https://solutions.covestro.com/-/media/covestro/solution-center/brands/downloads/imported/1556891135.pdf
- Filament Feed, "Snap fit design for 3D printing" (PETG snap strain 1.5 to 2.0%; print the beam flat): https://filamentfeed.com/article/snap-fit-design-3d-printing-guide-june-2026
- Formlabs, "How to design and 3D print snap-fit joints" (taper the beam; longer beams lower the stress; clearance by use): https://formlabs.com/blog/designing-3d-printed-snap-fit-enclosures/
- Lanz, "Cable entry points: glands, grommets, and strain relief" (chafing at the hole's edge; a knot or hold-down as strain relief): https://www.lanzmfg.com/blog/cable-entry-glands-grommets-strain-relief/
- `docs/superpowers/research/2026-10-01-construction-conventions.md` §6 (printed enclosures: lid lip, snaps for occasional opening in PETG, walls 2mm, print orientation) and §7 (snap beams), cited as R §6 and R §7; aicad's `designing-for-fdm` numbers for the bed chamfer.
