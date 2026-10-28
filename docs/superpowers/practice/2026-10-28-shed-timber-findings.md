# Timber-framed garden shed: status and findings

One of the five test objects Daniel asked for on 2026-10-28: a timber-framed garden shed (`examples/shed`), to stress building scale. It is a 3.0 x 2.4m apex shed with 1.9m walls and a 25deg roof, framed in C16 at EN 336 sizes and nailed together: a floor of three bearers and six joists, two side walls and two gables of studs between a sole and a top plate, a door opening in the front gable with king and jack studs under a 75 x 100 header, six rafter pairs birdsmouthed over the wall plates and cut to a 47 x 150 ridge, four ceiling ties, and gable studs cut to the end rafters.

It builds with every check passing and no warning (224 checks, 160 of them the framing kit's: 158 joints and 2 spans) in about 4s. It has 64 members weighing 178kg, 286 nails, and a cut list that buys 126.6m of timber for 119.1m of pieces (6% offcut and kerf). The fab pack (about 8s) has the cut list, the lengths to buy, the nail schedule and 13 shop drawings, with no fab gaps.

Picked without asking (per Daniel's standing rule):

- **C16 at EN 336 sizes** (47 x 100 floor and rafters, 47 x 75 walls, 47 x 150 ridge). That is what a UK or EU merchant sells for sheds, and the `timber` card already knew it. US SPF (`timber.dimensional`) works in the same kit; the span check reads its NDS `Fb`.
- **Nails, not screws.** Round wire nails are the common way to frame a shed and have the clearest published rules (Eurocode 5's penetration, spacings and distances). Screws would add a second fastener family for no new capability.
- **600mm centres**, the usual stud, joist and rafter spacing for a shed clad in 1.2m sheets.

## What aicad gained for it

- **The framing kit, `aicad.kits.framing`.**
  - `framing.member(a, b, spec=, up=)` places a stock member between two points in an assembly, its depth along `up`. Its section, grade, material and stock lengths come from the timber card.
  - `framing.nail(through, into, nails=, size=, skew=, predrill=)` nails one member to another, with round wire nails from a merchant's list (2.65 x 50 to 6 x 150).
  - `framing.notch(member, onto=)` cuts a birdsmouth (or any housing) where a member sits over another.
  - `framing.trim(member, to=)` cuts a member's end flush to the face of the member it runs into, at whatever angle. That is how the rafters' ridge cuts and the gable studs' raked tops are made.
- **`framing.checks(self)`** checks every joint:
  - **Nails.** The members touch, and each nail's pointside penetration is at least 8d (a skew nail counts about two thirds of its length). The nails must fit the contact patch at Eurocode 5's spacings and edge and end distances, or at the pre-drilled ones with `predrill=True`; skew nails must fit the member's faces. A nail that runs out of the far side warns `framing-nail-through`. A member too thin to nail without a pilot hole warns `framing-nail-split`. A nail into end grain is noted, since it carries no withdrawal load.
  - **Notches and trims.** The member stays one piece and the cut removed wood. A notch deeper than a third of the member's depth warns `framing-notch`.
- **`framing.span(member, supports=, dead=, imposed=, spacing=)`** checks a member as a simply supported beam over its longest bay. It reads the bearings from the supports' geometry and takes the loads square to a sloped member, with snow on plan, plus the member's own weight. Bending is checked against EN 1995-1-1's `fm,d` under 1.35G + 1.5Q (or NDS `Fb` for US stock), and sag is limited to span/300.
- **The `timber` process.** It adds the `timber-stock` lint (each member's stock, its cut length, how each end is cut and its mass) and the `timber-length` lint (a member longer than the longest length sold). C16, C24 and SPF densities are in the materials.
- **The fab pack's `timber.md`.**
  - The cut list: each member's id, stock, cut length, end cuts and notches, and mass.
  - The pieces to cut, grouped.
  - The lengths to buy, laid out first fit decreasing on the lengths sold, with a 3mm kerf and a 5mm end trim. Each length is the shortest sold that holds its pieces, and each line shows its offcut.
  - The nail schedule, with the nails to buy by size and their mass.
  - The BOM names each member's stock and lists the nails as fastener rows.
  - A member's drawing gets TIMBER, START, END and NOTCHES notes, and the kit's cuts no longer count as undimensioned features.
- **`kN` and `kPa`** as units.
- **Tests:** `tests/kernel/test_framing.py` (the kit's refusals, every nail fact, notch depth, trim, span by hand, the lints, `lay_out` and the patch geometry), Hypothesis fuzz in `tests/kernel/test_fuzz_framing.py` (`lay_out` keeps and fits every piece and buys the shortest length; `inset` and `fits` are monotone; a face nail passes exactly at 8d), and `tests/test_shed.py`.

## Metres

Building scale itself was the easy part. A probe of plain boxes 3m long built, rendered and exported a fab pack with nothing changed, and the drawings scaled themselves to 1:5 or 1:10. The shed's parameters are in metres (`3 * m`) and every check, lint and table reads them. What metres did break:

1. **The command line takes no metres.** `aicad build -o length=3.6m` is refused ("expected a length like 3.6mm"): overrides accept only mm, cm and in. `-o length=3600mm` works.
2. **Drawings print to three decimals of a millimetre.** A rafter's datum ordinates read 669.533, -551.673 and -38.302. That precision is noise on a sawn member, and a site drawing would read to the millimetre.

## Where aicad fell short (findings)

1. **A huge cutting tool hides a small cut.** A `Cut`'s no-effect guard compares the removed volume with noise relative to the tool's volume. The kit's first trim tool, a 10m box, cut 0.3% off a rafter's end and was refused as having no effect. The trim tool is now sized to the member, but any user who cuts with a big box will hit the same thing. The guard could compare against the target's volume instead.
2. **Kit joints need a flat assembly.** A kit joint reads its members as the assembly's direct children, so the whole shed is one flat assembly of 64 members and 158 joints. A wall can't be its own sub-assembly and still be nailed to the floor. Wall panels built flat and stood up are how sheds are really made, and `build_order` would read them better too.
3. **The skills and cards blocks are noisy at this scale.** The build reply lists the timber card's record for each of the 64 members. A summary by spec would read better.
4. **No longest-length setting.** The cut list buys 7.2m lengths, which are awkward to carry home. There is no `[timber] longest` setting for a project to cap the lengths it buys.
5. **The rafter's tail is cut square, not plumb.** A rafter's foot is usually cut plumb (vertical) or level. The kit only trims a member to another member, so a free end stays square to the member.
6. **A notch is drawn but not dimensioned.** The rafter's drawing shows the birdsmouth and says what it sits on, but gives no seat or plumb cut dimension. On site it is marked from the plate, but a drawing should still give it.
7. **A skew nail is not geometry.** A skew nail's penetration is a rule of thumb (two thirds of its length), and its fit is a count across the member's faces. Neither reads where the nail really goes, and the contact patch of members that cross at an angle is not computed.
8. **What the checks don't cover:**
   - Nail capacity: shear and withdrawal per nail against the load.
   - Racking under wind (the shed has no bracing or sheathing to resist it).
   - Uplift on the roof.
   - Notch shear at a birdsmouth.
   - Point loads on a span. The header carries a gable stud as a point load, so it has no span check.
9. **What the shed still lacks:**
   - Sheet goods: the floor deck, the cladding and the roof sheathing, and a sheet cut list for them.
   - Roofing felt, a door and its frame, and a window.
   - Preservative treatment and moisture content.
   - The order of erection.
   - A base or fixing to the ground.

## OpenCascade

No new OCCT issue. The large-tool problem (finding 1) is aicad's own guard, not an OCCT bug. Block 320-329 is unused.
