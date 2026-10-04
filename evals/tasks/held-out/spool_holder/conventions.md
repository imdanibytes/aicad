# Wall-mounted filament spool holder (PETG brackets, a steel rod, two 608 bearings): conventions

Date: 2026-10-04
Purpose: the researched conventions behind `held-out/spool_holder` (a wall-mounted holder next to a 3D printer for a 1kg filament spool, about 200mm across and 70mm wide with a 53mm hole, so the spool turns freely as the printer pulls the filament, with nothing printed that wears out). The user names no parts: the printed PETG brackets, steel rod and two 608 bearings in the title are the conventional answer researched here, not the user's words. The scorer's must-haves (`reference.md`) are drawn from the checklist below. Held out: never shown to an agent.

Method: web search and page reads of bearing makers' datasheets and catalogues (SKF's 608-2Z datasheets, NSK catalogue E1103, NTN's fits chapter, SKF's *Bearing Installation and Maintenance Guide* and frictional-moment model), filament makers' and retailers' spool dimensions (Polymaker, Bambu via 3DJake, eSUN, MatterHackers, sigmafilament's brand table), Prusa's knowledge base and forum, CNC Kitchen's tests, Hubs' design guide, a fischer anchor load table, DIY retailers' fixing guides, two peer-reviewed papers (press-fitting bearings into printed PETG; friction of printed PLA and PETG), and the descriptions of published spool-holder designs on Printables (read through its API, since the pages block plain fetching). ISO 15 and ISO 286 could not be read (paywalled); the makers' catalogues that apply them were. All3DP, Thingiverse and Reddit could not be read. Claims backed by one source only are marked **(single source)**; claims from a search snippet only are marked *(snippet)*. Lines marked **derived** are arithmetic on sourced numbers, not published figures. Source numbers [n] refer to the list at the end.

---

## Conventional structure

Three arrangements recur in published designs; no source counts how common each is.

- **(a) The bearings carry the spool on a fixed rod.** A printed hub adapter goes into each side of the spool's hole, with a 608 pressed into each hub; the hubs ride on a rod or bolt that does not turn. Printables 201222 ("spinners" in each side, M8 threaded rod, washers and nuts), 427749 (bearing adapters pressed into the spool's sides "ride on a metal bar"), 391527 (608 hub on M8 rod), 1609248 (hub on a 5/16in bolt) [30].
- **(b) The rod turns in the bearings, carrying the spool.** The 608s sit in the brackets (or on the rod's ends, dropped into bearing cradles) and the spool turns with the shaft: the Prusa XL roller, "two 608 bearings that simply pop onto the ends of the shaft which then lays in the bearing cradles" (913869); FloatingCam's wall mount, one 608 in the wall mount and one on the tube, on 8mm tubes (3094); 69692, 8mm rods and two 608s [30].
- **(c) Rollers.** The spool's rims sit on bearings on two parallel axes (435379, four 608s; 87163: axes about 80–95mm apart, "wider is more stable") [30]. Rollers run on the rim, and cardboard spools' rims can tear (427749) [30]; they need four bearings where the task gives two.
- **The 608 fits the rod.** Its bore is 8mm [1][4], so an 8mm rod or tube, or an M8 rod, goes straight through it [30].
- **One bearing at each side of the spool.** Every hub design puts a bearing in each side of the spool's hole (201222, 1609248) [30], so the spool's 65–70mm width separates them; no source gives a spacing rule.
- **Wall brackets.** A wall plate with two screw holes (396731) and an arm out to the rod [30]; Printables 602282 supplies a jig to set two arms' spacing on the wall [30].

## Choices and decision rules

- **Arrangement, by what may wear.** A printed hub turning on a fixed rod wears and drags: on the Prusa MK3's fixed rod "the inner spool body grinds on the fixed arm rod", restricting the feed (208968) [30]; printed PLA and PETG rubbing on steel show high friction and stick-slip, PETG's static friction up to 50% above PLA's at high load (Stoimenov et al. 2024 [24], **single source**). With (a) or (b) the bearings take all the turning, so no printed surface slides on another: the user's "nothing printed that wears out". (a) keeps the rod still in printed brackets that never move against it; (b) puts the bearing seats in the brackets.
- **Fits, by which ring turns relative to the load** (SKF guide Table 1 [5]; NTN [6]). The load (the spool's weight) points down, always.
  - In (a) the outer ring turns with the hub and the inner ring stands on the rod: a *rotating outer-ring load*, so the **outer ring takes the interference fit** (in the hub) and the **inner ring a loose fit** on the rod. SKF/NTN housing fit for a rotating outer-ring light load: M7 (P ≤ 0.05 C; "conveyor rollers, rope sheaves and belt tensioner pulleys"); shaft fit for a stationary inner ring with easy axial movement: g6 ("wheels on non-rotating axles") [5][6].
  - In (b) the inner ring turns with the rod and the outer ring stands in the bracket: the **inner ring takes the interference fit** on the rod and the **outer ring a loose fit** (H7, or H8 for light loads) in the bracket [5][6].
  - **Derived:** about 12N of spool on two bearings is about 6N each, against the 608's C = 3.45kN: P/C ≈ 0.002, far inside NTN's "light" (Pr ≤ 0.06 Cr) [1][6].
  - NTN: "a tighter than normal fit should be given when the bearing is installed ... in housings with thin walls, or housings made of light alloys or plastic" [6] **(single source)**.
- **Shields, not contact seals.** NSK: shielded (ZZ) and non-contact sealed types have low torque; contact-sealed types have higher torque "due to contact seal" [4]; SKF: with contact seals "the frictional losses from the seals may exceed those generated by the bearing" [7] **(single source)**. A 608-2Z (ZZ) spins more freely than a 608-2RS (**derived** from both). SKF's 608-2RSH also has a lower limiting speed, 22,000 r/min against 38,000 [1][3] *(snippet for the 2RSH)*.
- **Smooth rod or threaded rod.** An M8 thread's major diameter is 7.760–7.972mm, under the 608's 8mm bore *(snippet)* [25]; bearings are "designed to run on hardened 'smooth' shafts", threads "cut into the bearings" and "mush down", though threaded rod as a *dead* (non-turning) axle worked with "zero" problems (Chief Delphi [25], **single source**). Many spool designs still use M8 threaded rod with nuts (201222, 1193926, 1311651, 98137) [30]. Rule: **a smooth 8mm rod where a ring turns on it or is pressed onto it; threaded rod only as a dead axle under stationary inner rings.**
- **A hub that fits several holes.** Spool holes vary by brand (below), so hubs are stepped, slanted or conical: 1609248's slanted sides fit 51–55mm holes; 1229766 centres with a cone; 208968 needs a hole of at least 53mm; 341644 is set to one brand's 52mm [30].
- **Free spinning has a downside.** Bearings can let the spool overrun: 608s "have very low friction ... the filament got loose and sometimes it even jumped off the spool" (98137); designs add a nut to tighten "until the spool spins smoothly but has resistance" (1311651); "You don't want too much free spinning" (500221) [30]. Too much or uneven drag pulls on the extruder and causes "ringing and under-extrusion" (61388) [30]. The user asked for free turning: overrun is answered by a light drag (a thrust washer, a nut) where the docstring says so, not by dropping the bearings.

## Rules of thumb

- **The 608.** 8mm bore × 22mm outside × 7mm wide; edge chamfer at least 0.3mm (SKF 608-2Z datasheet [1]; NSK E1103 [4]). SKF 608-2Z: C = 3.45kN, C0 = 1.37kN, limiting speed 38,000 r/min, 0.013 kg; shoulder diameters d_a min 10mm, d_a max 12mm, D_a max 20mm, r_a max 0.3mm; inner ring's land d1 ≈ 12.15mm, outer ring's D2 ≈ 19.2mm [1]. NSK 608: Cr 3,300N, C0r 1,370N; Da max 20.0mm, ra 0.3mm [4]. The boundary dimensions follow ISO 15 (radial bearings, diameter series 0 for a 60-series bearing) [8][4].
- **Seat fits (metal).** 22mm H7 housing: 22.000–22.021mm; 8mm g6 shaft: about 7.986–7.995mm (SKF guide Tables 8 and 9, given in inches) [5]; tolerance grades from ISO 286 [6].
- **Seat fits (printed).** Sources disagree on direction, since printed holes come out small and printers differ:
  - modelled oversize, by makers who printed and measured: a 22.1mm seat "provides a very snug fit without breaking in PLA and PETG" (683019); 22.1mm "loose enough to recover your bearing without tools" (1197728); a 22.3mm hub bore (190736) [30]; a seat that "required hammering the 608 bearing in" was loosened (427749) [30];
  - modelled undersize: about 21.95mm plus the printer's hole compensation, 0.05–0.10mm interference per side, a 0.5mm × 45deg lead-in chamfer (creative3dp [10], **single source**, a blog); PETG seats modelled at nominal, −0.1 and −0.2mm needed press forces up to about 585N (Petrović et al. 2024 [9]).
  - Rule: a press seat sized from the bearing with the project's press allowance, stated, and checked on a test print; a lead-in chamfer.
- **Elephant's foot.** The first layer "is usually a bit wider than it should be"; about 0.2mm of compensation for a 0.4mm nozzle (Prusa [11]). A bearing seat that starts on the bed face needs a chamfer or compensation (**derived**).
- **Clearance between moving printed parts.** At least 0.3mm (Prusa, "Modeling with 3D printing in mind" [12]).
- **Spool sizes.** 1kg spools: about 200mm outside (197–204mm), 55–72mm wide (up to 93mm for a few), holes 50–57mm: Prusament 200 / 67 / 53mm, Polymaker 200 / 65.8 / 53.2mm, eSUN 199 / 64 / 53mm, Hatchbox 200 / 68 / 56mm, Overture 200 / 64 / 56mm, Spectrum 200 / 67 / 52mm, SUNLU 200 / 55 / 50mm, Bambu 197–202 / 68 / 57mm (sigmafilament [15]); Polymaker's own figures: 200 ± 1mm, 65.6 ± 2mm wide, hole 55 ± 1mm, 140g empty (cardboard) [14]; Bambu's reusable spool 200 / 67 / 55mm [18]; eSUN 200 / 65mm, 160g [18]; MatterHackers: eSUN 53mm hole, 199mm, 67mm; Atomic 52mm hole, 204mm, 72mm [17]. "Diameter converges. Everything else does not." [15]. No ISO or ASTM standard fixes spool geometry *(single source)* [19].
- **Load.** 1kg of filament plus a 140–260g empty spool [14][15]: about 11–12.3N (**derived**). An 8mm steel rod under it: about 0.006mm deflection over a 100mm span between two brackets, about 0.1mm as a 100mm cantilever (**derived**, from δ = PL³/48EI and PL³/3EI and I = πr⁴/4 [28]): the rod's stiffness is not the issue.
- **Pull.** Filament pulled off a rod holder through a PTFE tube took 0.5–1.0N; homemade dry boxes 5–7.65N (Prusa forum [20]); extruders push 2.8kg (a stock Ender-3 feeder) to 13kg (CNC Kitchen [21]).
- **Wall fixing.** fischer DuoPower in 12.5mm plasterboard: a recommended load of 0.12kN per anchor (5 × 25, 4mm screw) and 0.15kN (6 × 30, 5mm screw); in concrete 0.40–5.30kN [26]. B&Q: 38–50mm screws into timber studs (no plug), at least 50mm with plugs in masonry; the heaviest gauge the bracket's holes take, usually 4mm on small brackets [27]. **Derived:** two anchors per bracket carry the 12N spool more than ten times over even in plasterboard. Spool-holder wall bases use two screw holes (396731) [30].
- **Wall clearance.** No source gives a rule. **Derived:** a 197–204mm spool (220mm worst case [19]) needs its axis at least 102mm (110mm) from the wall, plus a clearance; with the 0.3mm moving-part clearance as a floor [12] and room for a hand on the spool, about 110–130mm.
- **Print orientation.** FDM parts' XY strength is "typically 4 to 5 times higher than in the Z direction"; for bending, orient so "continuous shell lines run along the length of the bend" (Hubs [22]). CNC Kitchen's hooks: PETG lying 55kg against standing 25kg (46%); PLA 73 against 40kg; PETG "never snapped through and just stretched"; PETG's bending modulus 1,900MPa against PLA's 3,300 [21]. "Increasing wall thickness usually adds more strength than increasing infill" (CNC Kitchen [21]). PETG: "good layer adhesion", for "mechanical parts, holders, clamps", usable below 80°C (Prusa [13]). A wall roller's bearing arms printed standing were its "achilles heel" (133167) [30].
- **Filament path.** "The most direct path for the filament is on the side"; mounted above, it "might need a longer PTFE tube to get a reasonable bend radius" (Prusa forum [20]); a wall roller needs a guide so the filament is not tugged "to the side of the spool" (602001) [30].

## Common beginner mistakes

- **A printed hub or spool core turning on a rod**, which grinds and drags (208968) [30][24].
- **Bearings too tight** ("required hammering", 427749) **or too loose** (190736, rescaled ±1%) in printed seats [30]; **gluing bearings**, which "can lead to their complete blocking" (1193926) [30].
- **The wrong ring loose**: a ring under rotating load fitted loose "will creep or turn on its seat", fretting it (SKF [5]): in a printed hub that is plastic wearing against the outer ring.
- **A seat started on the bed face with elephant's foot** [11].
- **Bearings run on threads**, which cut into the bore [25].
- **Contact-sealed (2RS) bearings and a dry, tight hub**, where the user asked for free turning [4][7]; or, the other way, **no drag at all**, so the spool overruns and the filament tangles (98137) [30].
- **A bracket arm printed standing**, which snaps at the layer lines (133167; CNC Kitchen's 46%) [21][30].
- **The spool sliding along the rod or rubbing the bracket or the wall**: 61388 tilts its support 2deg "so the spool will not migrate off"; 208968 has an end cap; 305055 tilted its arms "so they don't touch the spool while rolling" [30].
- **A sharp filament angle into the printer** [20][30].
- **One screw, or a plasterboard fixing with no anchor** [26][27].

## Checklist

- [ ] An Assembly: the PETG bracket or brackets, the PETG hub adapters (arrangement a) or bearing seats (b), the steel rod, two 608 bearings (`BEARING_608`), and the spool's envelope (about 200 × 70mm with its 53mm hole) placed as a reference for clearance.
- [ ] The arrangement is named in the docstring: (a) bearings in hubs on a rod that does not turn, or (b) the rod turning in bearings seated in the brackets, with one bearing at each side of the spool.
- [ ] Each bearing seat is sized from the 608 (22mm, the project's press allowance on the ring that turns relative to the load; a loose fit on the other), as deep as the bearing is wide (7mm), with a shoulder that stops the outer ring and clears the inner ring (a bore of about 12.2–20mm), its inside corner no rounder than 0.3mm, the interference stated in a `check()`.
- [ ] The rod is 8mm steel (the 608's bore), smooth where a ring turns on it or is pressed onto it.
- [ ] Each hub adapter fits the 53mm hole: a spigot within 1mm under 53mm, or a step or cone spanning about 51–56mm, centring the spool, with a flange larger than the hole bearing on the spool's side.
- [ ] The spool clears everything: its axis at least about 110mm from the wall (half of 200mm plus a clearance), no interference between the spool envelope and a bracket or the wall, room between the brackets for 70mm plus the hubs' flanges.
- [ ] Nothing printed rubs on a moving part: every turning part (spool, hub, outer ring in a; rod, inner ring in b) clears every stationary printed part by at least 0.3mm, the bearings being the only contact; the bearings named shielded (608-2Z or ZZ), not contact-sealed.
- [ ] The spool cannot walk off: the hubs' flanges hold it, and the hubs and the rod are held axially (end caps, collars, nuts or the brackets themselves).
- [ ] Each bracket fixed by two or more screws sized from the screw (4–5mm), the anchor named (plugs for masonry or plasterboard, or into a stud).
- [ ] Each bracket printed on its side, the arm's bending in the layers' plane (no load-across-layers), `[fdm] print_direction` or the docstring saying how it prints.
- [ ] Loads stated: the spool's weight on the rod's seat in each bracket (`load="down"`) and the wall face of each bracket (`load="up"`), with no unsupported-load warning.

## How people ask

| How people ask | What they mean | Convention to apply |
|---|---|---|
| "Do you guys use bearings for your filament spool?" [29] | free turning | 608s in hubs, or a rod in 608s |
| "Wall Mounted Spool Holder with Bearings" (Printables title) [30] | the object | brackets, rod, two 608s, wall clearance |
| "Too much force required to pull the filament out" [20] | drag | bearings, shields not seals, no rubbing |
| "Universal Spool Hub 51-55mm", "fits spools with centre hole between 5cm and 6cm. Uses 608 bearings" (Printables titles) [30] | the hub adapter | a stepped or conical hub with a 608 seat |
| "Ball bearing filament spool mount kit for M8 rod" (Printables title) [30] | arrangement (a) | hubs on a dead M8 or 8mm rod |
| "Spool Location - side or above" [20] | the filament path | beside the printer, a gentle bend |
| "Best bearings for 3D print projects? Probably not 608ZZ" [29] | drag from grease | shielded bearings, a light drag stated |
| "Spool holder being dragged towards the printer" (Prusa forum) | a weak fixing | two screws per bracket, anchors named |

Note: the phrasings come from forum thread titles (Prusa, Maker Forums, Bambu, SeeMeCNC) and Printables design titles. Reddit threads were not retrieved.

## Sources

1. SKF 608-2Z datasheet (dimensions, chamfer, shoulders, C, C0, speeds). https://docs.rs-online.com/ec36/A700000009501532.pdf
2. SKF W 608-2Z (stainless) datasheet. https://docs.rs-online.com/3ac3/A700000007154526.pdf
3. SKF 608-2RSH product page (contact seals, 22,000 r/min) *(snippet)*. https://www.skf.com/group/products/rolling-bearings/ball-bearings/deep-groove-ball-bearings/productid-608-2RSH
4. NSK catalogue E1103, part C, ball bearings (the 608's table, designations, shield and seal torque). https://us.misumi-ec.com/blog/wp-content/uploads/2019/01/NSK_CAT_E1103_partC_Ball_Bearings.pdf
5. SKF, *Bearing Installation and Maintenance Guide* (fit selection by rotating ring: g6, h6, H7, J7, M7, N7; tables 8 and 9). https://cdn.skfmediahub.skf.com/api/public/0901d1968024f02a/pdf_preview_medium/0901d1968024f02a_pdf_preview_medium.pdf
6. NTN, *Bearing Fits* (fits per ISO 286; tighter fits in plastic housings; load classes). https://ntnamericas.com/wp-content/uploads/2020/03/brgfits.pdf
7. SKF, frictional moment model (seal friction). https://cdn.skfmediahub.skf.com/api/public/0901d1968065e9e7/pdf_preview_medium/0901d1968065e9e7_pdf_preview_medium.pdf
8. ISO 15:2017 *Rolling bearings: radial bearings: boundary dimensions, general plan* (listing; the tables are paywalled). https://webstore.ansi.org/standards/iso/iso152017
9. Petrović et al., determining 3D printed housing diameters for press-fitting standard ball bearings (MVM2024). https://scidar.kg.ac.rs/bitstream/123456789/21632/1/Determining%203D%20Printed%20Housing%20Diameters%20For%20Press-Fitting%20Standard%20Ball%20Bearings.pdf
10. creative3dp, press-fit tolerances for 3D printing. https://tools.creative3dp.com/blog/press-fit-tolerances-3d-printing/
11. Prusa Knowledge Base, elephant foot compensation. https://help.prusa3d.com/article/elephant-foot-compensation_114487
12. Prusa Knowledge Base, modeling with 3D printing in mind (0.3mm for moving parts). https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135
13. Prusa Knowledge Base, PETG. https://help.prusa3d.com/article/petg_2059
14. Polymaker FAQ (spool dimensions). https://wiki.polymaker.com/polymaker-products/about-polymaker/polymaker-faq
15. sigmafilament, filament spool dimensions by brand. https://sigmafilament.com/filament-spool-dimensions/
16. iDig3Dprinting, filament spool sizes. https://www.idig3dprinting.co.uk/news/how-to-guides/3d-printer-filament-spool-sizes/
17. MatterHackers, empty spool weights and sizes. https://help.matterhackers.com/article/129-empty-spool-weights
18. 3DJake: Bambu reusable spool https://www.3djake.com/bambu-lab/bambu-reusable-spool-high-temperature-resistance ; eSUN eSpool https://www.3djake.com/esun/espool
19. thrinter, empty spool weights (a 220mm, 93mm-wide worst case) https://thrinter.com/empty-spool-weights/ ; makerxdesigns spool guide (no standard) https://makerxdesigns.com/utilities/spool-guide.html
20. Prusa forum: pull force https://forum.prusa3d.com/forum/english-forum-general-discussion-announcements-and-releases/too-much-force-required-to-pull-the-filament-out-of-filament-box/ ; spool location https://forum.prusa3d.com/forum/hardware-firmware-and-software-help/spool-location-side-or-above/
21. CNC Kitchen: comparing PLA, PETG and ASA (hook test) https://www.cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament ; extruder force https://www.cnckitchen.com/blog/which-is-the-strongest-3d-printing-extruder ; beginner guide (walls over infill) https://www.cnckitchen.com/blog/the-beginner-3d-printing-guide-i-wish-i-had
22. Hubs, how part orientation affects a 3D print. https://www.hubs.com/knowledge-base/how-does-part-orientation-affect-3d-print/
23. igus 3D printing test laboratory (wear of tribo-filaments against standard materials). https://www.igus.eu/3d-printing/material/test-laboratory
24. Stoimenov et al., friction of 3D printed PLA and PETG against steel, *Tribology in Industry* 46(1), 2024. https://tribology.rs/journals/2024/2024-1/9-1546.pdf
25. Chief Delphi, threaded rod through ball bearings. https://www.chiefdelphi.com/t/threaded-rod-through-ball-bearings/75289 (the M8 major diameter from a machiningdoctor.com search snippet)
26. fischer, DuoPower load table. https://fiproductmedia.azureedge.net/media/Load%20Tables/Load%20Tables%20fischer/LT_01_DUOPOWER-EN.pdf
27. B&Q, how to put up a shelf (screws, plugs, gauge). https://www.diy.com/ideas-advice/how-to-put-up-a-shelf/CC_npcart_1500010.art
28. Beam deflection formulas https://www.rivcut.com/resources/beam-deflection-calculator ; second moments of area https://en.wikipedia.org/wiki/List_of_second_moments_of_area
29. Maker Forums, bearings for the filament spool https://forum.makerforums.info/t/do-you-guys-use-bearings-for-your-filament-spool/33766 ; Bambu forum, 608ZZ grease https://forum.bambulab.com/t/best-bearings-for-3d-print-projects-probably-not-608zz/74643
30. Printables designs, each at https://www.printables.com/model/ID with ID one of: 201222, 427749, 391527, 1609248, 1229766, 208968, 341644, 1193926 (hubs and rods); 913869, 3094, 69692 (a shaft turning in bearings); 435379, 87163, 133167, 602001, 602282, 396731, 305055, 61388 (rollers and wall mounts); 683019, 1197728, 190736 (bearing seats); 98137, 1311651, 500221 (drag and overrun).

Not found: the ISO 15 and ISO 286 tables themselves (paywalled; the makers' catalogues that apply them were used); a primary source for the M8 thread's diameters; a rule for the spool's clearance from the wall or for the bearings' spacing; how common each arrangement is; quantified creep of PETG against PLA; a numeric friction coefficient for a deep-groove ball bearing.
