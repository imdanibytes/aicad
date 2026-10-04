# Conventions: a machined aluminium clamp collar for a 12mm shaft

Date: 2026-10-04
Purpose: the held-out task `shaft_collar`'s research: how a clamp-on shaft collar is conventionally made (the split, the clamp screw, the bore and its fit, the faces), with the catalogue numbers for a 12mm bore, so the reference's must-haves rest on sources and not on memory. Never shown to an agent.

Method: makers' catalogues and technical pages read as text or PDF (Ruland's shaft-collar catalogue, Climax Metal Products' technical data, Stafford Manufacturing's axial-holding-power and how-it-works pages), Machine Design articles on clamp collars, the shaft-collar encyclopedia article, a machining guide for aluminium shaft clamps, ISO 286 limit tables, ISO 4762 screw tables, and section 11 of `docs/superpowers/research/2026-10-01-construction-conventions.md` (CNC design for manufacture), cited as R §11; aicad's `machining-parts` numbers for ISO 273, DIN 974-1 and tap drills. Ruland's own product pages refused the fetch tool; its catalogue PDF (via an electronics distributor) was read instead. Claims backed by only one source are marked **(single source)**.

---

## Conventional structure

- **A ring with a smooth bore, split on one side** (the clamp cut, from the bore out through the ring), and **one socket-head cap screw** crossing the split at right angles to it, tangential to the bore: clear through the jaw on the head's side, threaded into the jaw beyond the split. Tightening the screw closes the split and wraps the ring round the shaft, so it holds by friction all round (Machine Design; Ruland catalogue; shaft collar article).
- **A back-cut** (backslot) in the bore opposite the clamp cut on small one-piece collars: it thins the ring at the hinge so the screw spends its torque clamping, not bending the ring. Ruland cuts it on its metric one-piece collars up to 38mm bore (MCL-40 and up "do not have backslot") (Ruland catalogue; Machine Design, "Hold it right there").
- **Square faces:** the faces are faced in the same operation as the bore, perpendicular to it, because a collar is a stop, a bearing face or a mount (Ruland catalogue: "single point faced ... to insure perpendicularity"; Machine Design).
- **Two-piece** collars (two half rings, two screws) clamp harder for the same screw and fit on without taking parts off the shaft (Machine Design; shaft collar article). One-piece is the default where the end of the shaft is free.
- **Not a set screw collar:** a set screw bites into the shaft and raises a burr that makes the collar hard to remove; a clamp collar does not mark the shaft and holds up to about twice as hard (Machine Design; shaft collar article; Ruland catalogue).

## A 12mm one-piece clamp collar (catalogue sizes)

| What | Ruland MCL-12 | Climax M1C-12 | Source |
|---|---|---|---|
| Bore | 12mm, tolerance +0.012 / +0.050mm | 12mm | Ruland catalogue p. 9; Climax listing |
| Outside diameter | 28mm | 28.6mm | Ruland catalogue; Climax listing (Amazon) |
| Width | 11mm (+0.076 / −0.254mm) | 11mm | same |
| Clamp screw | M4 (M4 × 12 socket head cap screw, 3mm key) | M4 × 12 | Ruland catalogue; Ruland MCL-12 search listing; Climax technical data (M4 cap screw, 3.0mm key) |
| Screw axis from the bore's centre (R) | 10.01mm | not given | Ruland catalogue |
| Swing clearance diameter (C) | 32.0mm max (the screw head's circle as it turns) | not given | Ruland catalogue |
| Materials | steel, zinc-plated steel, aluminium, 303 and 316 stainless, plastic | aluminium 6061-T651 among others | Ruland catalogue; Climax technical data p. 34 |

## Choices and decision rules

- **Clamp, not set screw:** the user asked for a collar that grips hard, comes off again and "not chew up the shaft": a clamp collar on all three counts (Machine Design; shaft collar article).
- **One-piece or two-piece:** one-piece if the collar can slide on from the shaft's end; two-piece if it must go on between parts, or for more holding for the same screw (Machine Design).
- **Aluminium:** for weight or corrosion. The makers disagree on whether it changes the screw's torque. Ruland's seating-torque chart (catalogue p. 19) gives M4 as 4.60Nm with an alloy-steel screw and 2.50Nm with a stainless one; its aluminium MCL-12-A lists 4.6Nm (it ships with an alloy screw), and the anodized MCL-12-AN's 2.5Nm is the stainless-screw figure, not an aluminium reduction. Climax supplies its 6061 collars with steel screws (technical data p. 34) and gives no aluminium reduction. Only Stafford halves it: "the screw torque should be 50% of that shown for alloy screws in 1215 [steel] ... and the resulting torsional hold will also be 50%", and Stafford says it of couplings **(single source for any aluminium reduction)**.
- **Shock loads:** a clamp collar holds well under steady loads; shock can shift it, and the answer there is a two-piece collar on an undercut shaft (Machine Design).
- **Bore fit:** a clearance fit that the split closes up: Ruland's +0.012 / +0.050mm on 12mm, or H7 / H8 on an h7 / h8 shaft (Xinqida); never an interference, which the split cannot take up (Xinqida).

## Rules of thumb

- Proportions for 12mm: OD about 28mm, width about 11mm, an M4 clamp screw about 10mm from the bore's centre (Ruland; Climax).
- Holding: an M4 alloy clamp screw seated at 41 in-lb (4.6Nm) holds about 450lb (2000N) axially (Climax technical data; Ruland's chart gives 4.60Nm for an alloy M4, and its aluminium MCL-12-A lists 4.6Nm). A stainless M4 seats at 2.5Nm (Ruland) or 22 in-lb with about 225lb (1000N) of hold (Climax). Stafford would halve torque and hold in aluminium, said of couplings **(single source)**.
- ISO 286, 10 to 18mm: h7 shaft 0 / −0.018mm, h8 0 / −0.027mm; H7 hole +0.018 / 0mm, H8 +0.027 / 0mm (ISO 286 tables).
- The split: about 0.8 to 1.5mm wide for small aluminium clamps **(single source, Xinqida)**; where a slot stops in the material, a relief hole at least twice the slot's width **(single source)**.
- Thread in 6061: about 1.5 × the diameter of engagement, M4 6.0mm (Xinqida); the tap drill is the diameter less the pitch, M4 3.3mm (ISO 261 pitch 0.7mm; machining-parts numbers).
- Clearance hole for the screw: ISO 273 medium M4 4.5mm (machining-parts numbers).
- ISO 4762 M4 head: 7.0mm across, 4.0mm tall, 3mm key (ISO 4762 tables; Climax key table); a counterbore for it per DIN 974-1 is 8mm (machining-parts numbers).
- Edges: bore mouths chamfered about 0.5 × 45° against burrs and for the shaft's entry (Xinqida); outside edges broken 0.2 to 0.5mm (machining-parts).
- Bore surface about Ra 1.6µm for precise assemblies **(single source, Xinqida)**.
- CNC: inside corners radiused, at least the cutter's radius × 1.3; hole depth at most 4 × diameter recommended (R §11).

## Common beginner mistakes

- A set screw straight onto the shaft: it marks it, and the burr stops the collar coming off (Machine Design; shaft collar article).
- No split, or a split with no screw across it, so nothing clamps.
- A bore sized to the shaft exactly or tighter, so the collar will not slide on before clamping (Xinqida).
- A screw placed far from the catalogue's position (about 10mm from the bore's centre on a 28mm ring), so it either barely crosses the split or breaks into the bore (Ruland catalogue's R).
- A thread too short in aluminium, so it strips at the clamping torque (Xinqida: about 1.5 × D).
- Faces not square to the bore, so the pulley it stops is pushed off square (Ruland catalogue; Machine Design).
- A seating torque or holding claim with no source, or one that mixes the alloy-screw and stainless-screw figures (Ruland; Climax).
- Sharp bore edges that score the shaft as the collar slides on.

## Checklist

- [ ] The bore is 12mm with a clearance fit (about +0.01 to +0.05mm, or H7 / H8), smooth, with no set screw.
- [ ] A clamp cut runs from the bore through the ring on one side, about 0.8 to 1.5mm wide, and the collar's ring is open (not a closed ring) at the cut.
- [ ] A back-cut in the bore opposite the clamp cut (one-piece collars), or two half rings with two screws.
- [ ] One M4 socket-head cap screw (two for a two-piece) crosses the cut at right angles, its axis about 10mm from the bore's centre: a 4.5mm clearance hole in the head's jaw, a counterbore or flat seat for its 7mm head, and a 3.3mm tap drill in the far jaw with at least 6mm of thread.
- [ ] The outside is about 28mm across and the collar about 11mm wide (both ±3mm), and no wall (round the screw's hole, or between it and the bore) is thinner than 0.8mm (R §11, metal).
- [ ] The faces are flat and perpendicular to the bore.
- [ ] The bore mouths are chamfered about 0.5mm, and every outside edge is broken.
- [ ] The stock, the setups, the screw (alloy or stainless), its seating torque and the expected holding are stated, with their source.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "stop a pulley sliding on the shaft", "a stop ring for a shaft" | a shaft collar as a stop | clamp collar, face square to the bore (Ruland; Machine Design) |
| "won't mark the shaft", "set screw chewed up my shaft" | no set screw | clamp-style collar (shaft collar article; Machine Design) |
| "collar keeps slipping" | holding power | clamp collar; two-piece for more; seat the screw to its torque (Climax; Ruland) |
| "can I take it off without removing the pulley" | two-piece | two half rings (Machine Design) |
| "aluminium or steel collar" | material | aluminium for weight; torque per the screw's material (Ruland, Climax; Stafford would halve it) |

## Sources

- Ruland Manufacturing, "Shaft Collars & Rigid Couplings" catalogue (MCL metric one-piece clamp collar table p. 9: 12mm bore, 28mm OD, R 10.01mm, C 32.0mm, W 11mm, M4; bore +0.012 / +0.050mm; backslot note; single-point facing; seating torques and installation p. 19): https://www.electronicfasteners.com/wp-content/uploads/2020/11/Shaft-Collars.pdf
- Ruland, MCL-12-A product listing (12mm bore, 28mm OD, 11mm wide, M4 × 12, 3.0mm key; seen via search, the page refused the fetch tool): https://www.ruland.com/mcl-12-a.html
- Climax Metal Products, technical data pp. 32 to 35 (M4 clamping screw 41 in-lb and 450lb axial; cap screw key sizes; aluminium 6061-T651; collar width tolerance): https://catalog.climaxmetal.com/asset/Technical-Information-Collars-Couplings.pdf
- Climax M1C-12-S listing (12mm bore, 28.6mm OD, 11mm wide, M4 × 12 clamp screw): https://www.amazon.com/Climax-M1C-12-S-Collar-Stainless-28-6mm/dp/B000IL832I
- Stafford Manufacturing, "Axial Holding Power" (aluminium couplings at 50% of the steel torque and hold): https://www.staffordmfg.com/axial-holding-power/
- Stafford Manufacturing, "What is a Shaft Collar & How Does it Work?": https://www.staffordmfg.com/blog/what-is-a-shaft-collar-and-how-does-it-work/
- Machine Design, "Clamp Collars Hold Tight Without Harming Shafts" (up to twice the holding of set-screw collars; one- and two-piece; shock loads): https://www.machinedesign.com/news/whats-inside/article/21832721/clamp-collars-hold-tight-without-harming-shafts
- Machine Design, "Hold it right there" (back-cut opposite the clamp cut; face-to-bore squareness): https://www.machinedesign.com/fastening-joining/article/21832492/hold-it-right-there
- Shaft collar (set-screw burr; one- and two-piece clamp collars; holding nearly twice): https://en.wikipedia.org/wiki/Shaft_collar
- Xinqida Machining, "Anodized Aluminum Shaft Clamp Design: Bore, Slot & Thread Best Practices" (H7/H8 bore, 0.8 to 1.5mm slot, 1.5 × D thread in 6061, 0.5 × 45° bore chamfer): https://www.xinqidamachining.com/anodized-aluminum-shaft-clamp-design-bore-slot-thread-best-practices/
- ISO 286-2 limits, 10 to 18mm (h6 to h9, H7, H8), via https://simplybearings.co.uk/shop/Info-Pages-ISO-Limits/c4746_4779/index.html
- ISO 4762 socket head cap screws, M4: head 7.0mm, height 4.0mm, key 3mm, via https://www.engineersedge.com/iso_socket_head_screw.htm
- ISO 273 clearance holes (M4 medium 4.5mm), DIN 974-1 counterbores (M4 8mm) and ISO 261 tap drills (M4 3.3mm): `src/aicad/skills/machining-parts/resources/numbers.md`.
- `docs/superpowers/research/2026-10-01-construction-conventions.md` §11 (CNC design for manufacture), cited as R §11.
