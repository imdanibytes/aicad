# M2d Task 5 report: the five first skills, and the examples brought to them

## What was done

- **Five skills** in `src/aicad/skills/<name>/` (`SKILL.md`, `aicad.toml`,
  `resources/{decisions,numbers,sounds-like}.md` plus `intake.md` for
  designing-an-object, `example/` with a `.gitignore`):
  `designing-an-object`, `making-joints`, `mounting-and-bracing`,
  `fitting-parts`, `housing-electronics`. Each `SKILL.md` is 86 to 90 lines:
  the `## Check` list right after a short intro, then "Decide first" (a
  decision table), the steps with the aicad call for each, a short "Sounds
  like" table, what aicad does not check, and the resource list. The Check
  ids are the brief's, in its order; the matches are the brief's table.
- **Worked examples** (none of the proof loop's five parts):
  - designing-an-object: a printed J wall hook (intake marked given/assumed,
    two options and the choice, `load="down"` on the seat, a measured size,
    the departure from mounting-and-bracing explained);
  - making-joints: a 12mm plywood drawer, 300 x 250 x 90mm, four
    `wood.finger_joint` corners (with the reason a plywood corner needs) and
    a 6mm bottom in `wood.groove` in all four walls, 10mm up, 0.2mm clearance;
  - mounting-and-bracing: a printed headphone hanger modelled as mounted
    (z up) with `[fdm] print_direction = [0, 1, 0]` (on its side): plate,
    arm with a flat `rest` port `load="down"`, solid brace below meeting the
    arm past half its length, lip, a top screw within 15mm of the arm;
  - fitting-parts: a printed flange block for a 608: seat
    `fit(BEARING_608, "press")` 7mm deep, 16mm shoulder, sharp corner, M4
    `clearance()` holes, the press interference in a `check()`;
  - housing-electronics: a sensor box for a 50 x 25mm board with a USB-C
    socket on a long side: standoffs with inserts on the 44 x 19mm pattern,
    the board placed by its socket side, the wall thinned to 1.2mm in front
    of the socket, a `Plug(point=...)` cutting the opening, pointed 2mm vents
    on 4mm pitch, a lid with a lip screwed into inserts in 8mm corner bosses,
    a components envelope checked against the lid.
- **Examples**:
  - `examples/wall_bracket.py`: rewritten for a 120mm shelf. One keyed
    `Sketch.path` profile plus a gusset web on the bed face, modelled lying on
    its side as printed (the docstring says why); `shelf` port on the arm's
    top `load="-y"`, `wall` port `load="+y"`, M4 fixings port; 5 checks
    (arm 3/4 of the shelf, brace past half the arm, top screw within 15mm,
    heads clear the gusset, min_wall). No warnings, no allow().
  - `examples/enclosure`: `Pcb` declares its USB-C socket (a box) and the
    `usb` port (`Datum.frame` at the mouth, `hardware=USB_C`); the board is
    placed by its socket end (0.5mm), the left wall thinned to a 1.2mm web
    round the socket (a pointed recess from inside), a `Plug(clearance=0.3mm,
    point=tip/2 + 0.3mm)` jointed on the port and `self.usb = Cut(self.case,
    by=self.plug)`. `fits(..., margin=2mm)` became `no_interference(pcb,
    case)` (the socket now stands in the recess) plus `check()`s. The lid is
    unchanged (lip only); the docstring names that departure.
  - `examples/bookshelf`: now casework: two 18mm pine sides, a raised bottom
    shelf, three shelves (a pattern), a top, a 6mm plywood back; eight
    `wood.dado` (6mm = `dado_depth(18mm)`), the top in two `wood.rebate`s
    across the sides' ends, the back in two `wood.rebate`s (9mm x 6mm). Width
    780mm so the 744mm span meets the pine span rule.
- **README**: the kit transcript ends with the real skills block; the
  Skills section's sample block is the wall bracket's real header lines and
  names the five skills; the examples section says they follow skills, with
  new renders (M2c renders kept and labelled); the guides' "fuller pieces"
  line now lists the skills' examples; two Modelling bullets (joints between
  parts and the wood kit; loads, the four lints, `Plug`, `aicad help lints`);
  the tree lists `kits/`.
- **Task 4's note**: `tests/skill_blocks.py` writes the skills block out
  literally (the `skills:` and `check NAME (why):` lines exactly, each item
  by its binding id, so wording revisions in the proof loop do not break
  them); `tests/test_cli.py` (2 tests), `tests/test_examples.py` (2) and
  `tests/test_guide_pointers.py` (3, via a literal `SKILLS` table) use it.
- **Tests**: `tests/test_skills.py` (36) and `tests/test_m2d_examples.py`
  (24), as the brief lists. TDD order: the examples were prototyped first to
  find what aicad accepts (several misfires below), then the tests were
  written and the skills completed against them; the tests were not seen to
  fail before the skills existed, except through the 5 `bad-skill` warnings
  the empty skill folders gave every build.

## Sanctioned edits used

- **Edit 8** (`tests/test_m2c_examples.py`, wall bracket): the check-name
  list (5 checks); "ok — 5 checks passed" (two tests); the gusset tests now
  assert the gusset drawn on the bed plane and below the arm (renamed
  `test_the_gusset_is_drawn_on_the_bed_plane`,
  `test_the_gusset_is_below_the_arm_on_the_bed_face`); the plank test
  (120mm plank, offset along the arm's u, on the arm's top, flush with the
  wall); the script test has no allowed notes now. No enclosure assertion in
  that file needed a change.
- **Task 4's note** (above): `tests/test_cli.py:131,164`,
  `tests/test_examples.py:42,209`, `tests/test_guide_pointers.py` helpers.

## An edit outside the sanctioned list (please review)

The brief requires the bookshelf to use dados and rebates and the enclosure
to gain a `Plug`. `tests/test_m2a_examples.py`, `tests/test_m2b_bookshelf.py`
and `tests/test_m2c_measure.py` assert the old models exactly (tapered posts,
children `pcb, case, lid`, masses, cache-miss lists, the back's bbox): 34
failures and 20 errors. Following the precedent of
`tests/fixtures/projects/examples_1d/`, the M2c bookshelf and enclosure are
frozen, byte for byte from HEAD, in `tests/fixtures/projects/examples_m2c/`,
and those three tests' path constants point there (one line each; nothing
else in them changed). They test the M2a to M2c language features on a fixed
model, which still holds.

## The guides decomposed

| guide section | new home |
|---|---|
| woodwork: Structure, casework (sides, shelves, back, racking) | making-joints (joints: decisions.md "Bottoms, backs and panels", "Shelves"); carcass layout stays in the guide for `building-shelves-and-cabinets` (Task 9) |
| woodwork: Grain | making-joints decisions.md ("By material"; grain not checked) |
| woodwork: Frames and boxes (box, sliding lid) | making-joints (Decide table, decisions.md "Sliding lids") |
| woodwork: Frames (picture frame), Tables, tapered legs | no home yet: stays in the guide (Task 9) |
| woodwork: Joinery and fasteners table | making-joints Decide table and decisions.md |
| woodwork: Rules of thumb (spans, dado, back, sliding lid, movement) | making-joints numbers.md |
| woodwork: Rules of thumb (frame rebate, tenon, CNC dog-bones) | no home yet: stays in the guide |
| woodwork: In aicad (one Part per board, levels, mirror pair, faces) | making-joints Steps (the kit replaces "the side cuts its own dados"); designing-an-object (pieces) |
| woodwork: the housed bookcase example | `examples/bookshelf` (now kit-cut) |
| fdm: Print orientation, flat face on the bed | mounting-and-bracing (orientation under load); designing-an-object numbers; the rest for `designing-for-fdm` (Task 9) |
| fdm: An enclosure (case, lid, board) | housing-electronics |
| fdm: Uniform walls, ribs, solid base under a hollow | housing-electronics (walls); ribs and hollows stay for `designing-for-fdm` |
| fdm: Joinery and fasteners (inserts, clearance holes, lid with lip, snaps, press fits, countersinks) | fitting-parts (decisions.md, numbers.md); the screwed lid in housing-electronics |
| fdm: Rules of thumb: walls, overhangs, bridges, round tops, bed chamfer | housing-electronics numbers.md (walls, overhangs, round tops, bed chamfer); bridges stay for `designing-for-fdm` |
| fdm: holes print undersize, boss, insert depth, lid lip, connector reach | fitting-parts and housing-electronics numbers.md |
| fdm: working to a standard (Gridfinity) | no home yet: stays in the guide |
| fdm: In aicad (process, print orientation, Shell first, board jointed by pattern, vents, rounded corners, Datum seats, allow) | housing-electronics Steps; designing-an-object "In aicad" (allow on=) |
| fdm: the board enclosure example | housing-electronics example (a different board and socket side) |
| fdm: the desk holder example | no home yet: stays in the guide |

## Renders (looked at; each reads as the conventional design)

- `docs/images/m2d/skills/designing-an-object-front.png` (the J hook in profile), `designing-an-object-iso.png`
- `docs/images/m2d/skills/making-joints-iso.png` (finger joints at the corners), `making-joints-section-right.png` (the bottom in its grooves, 10mm up)
- `docs/images/m2d/skills/mounting-and-bracing-front.png` (plate, arm with the band on it, lip, brace below), `mounting-and-bracing-iso.png`
- `docs/images/m2d/skills/fitting-parts-section-iso.png` (the 608 in its seat on the shoulder, the flange holes)
- `docs/images/m2d/skills/housing-electronics-iso.png`, `housing-electronics-section-right.png` (board on standoffs, socket into the thinned wall, vent, lid lip), `housing-electronics-case-back.png` (the pointed opening)
- `docs/images/m2d/examples/wall-bracket-bottom.png` (the profile: arm on top, gusset below), `wall-bracket-iso.png`, `enclosure-iso.png`, `enclosure-left.png` (the pointed opening, the socket behind it), `bookshelf-iso.png`, `bookshelf-section-front.png`

## Concerns

1. **The out-of-list test edit** above (three path constants, frozen fixtures).
2. **`port-obstructed` misfires on a round pocket's floor**: the lint takes a
   pocket's outline from its square tool box, so the corners outside the
   circle count as covered (37% for a 21.9mm seat in a 32mm boss). A
   bearing seat drawn as an `Extrude(circle, cut=True)` pocket with its floor
   as a port warns. The fitting-parts example avoids it by drawing the boss,
   seat and shoulder as one `Revolve` and cutting the shoulder bore exactly
   the flange's thickness; the skill names the misfire and the `allow(on=)`
   workaround. Proof-loop agents building a bearing seat or a round boss
   seat may hit it; worth a lint fix (clip the outline to the face's own
   original outline).
3. **The `Plug`'s semantics and connector reach.** The tip box runs from the
   socket's mouth outward, so the case in front of the mouth is cut, but the
   socket body behind the mouth is not: to get the mouth within ~1mm of the
   outside, both examples thin the wall from inside (a pointed recess, a
   1.2mm web = `min_wall`) and the Plug cuts the web. The mouth is 1.2mm from
   the outside, and `connector-flush` says "about 1mm, or the wall thinned
   there". `opening-too-small` only fires when the recess exceeds the tip
   length (6.65mm), so the 1mm convention itself is a Check item plus a
   `check()`, not a lint.
4. **`insert-boss` wording**: the brief's "a boss wall at least one hole
   diameter" is the research's rule for self-tapping bosses; for heat-set
   inserts the reviewed M2c guide says about 2mm round the insert (an 8 to
   9mm boss for M3). The item states both, which is what `housing-electronics`'s
   `lid` item (8 to 9mm bosses) also needs.
5. **The repo enclosure keeps a friction lid** (no screws, no vents) to stay
   a short project example; its docstring names the departure and points to
   the skill's example. A scorer applying housing-electronics' `lid` and
   `vents` items to it would mark them as departures.
6. **Matching breadth**: `making-joints` matches any part with process none
   or cnc and a wood, so the README's kit (an oak veneer panel) and the 1d
   wall bracket's insert (`fitting-parts`) list skills that only half apply;
   designing-an-object's `explained` item covers it, but the build lists are
   longer than a beginner may expect.
- Suite: 5601 passed in 873.48s (uv run pytest -q, once).

## Fix round 1

Commits 4935dc4 (kernel, kit, catalog, spec) and 6ef0670 (skills, examples,
README, tests).

- **I1, `port-obstructed` on a round pocket's floor.** A tool that does not
  fill its box now keeps its solid when its feature carries a face port
  (`evaluate._shared_tool_solids`, `ported`); `_obstructed` counts a sample
  only inside the port feature's own tools (`_OwnOutline`: a cut's tool over
  its floor, an add's under its end, a box tool by its box), and
  `_standing_area` clips its exact share the same way. On a cut's floor the
  features before the cut no longer stand there (they were cut away), so the
  base is not named beside a pin. Tests: round, hex and slot pocket floors
  silent with and without a jointed ring; a pin under the ring fires at
  pi·2²/pi·10.95² (3.3%, measured on the circle); a pin merged with the
  pocket's wall fires with nothing jointed. Every earlier `m2d_lints` test is
  unchanged and passes. The fitting-parts "known limits" misfire note is gone.
  The cache format is unchanged (8): an entry may hold more tool solids, and
  the key already holds the aicad source digest.
- **I2, connector reach.** One rule, documented in the spec (§4.2,
  `opening-too-small`), `aicad help lints`, both skills' decisions and
  numbers: the mouth no deeper behind where a cable's overmold stops than the
  connector's `max_recess` (a new `Connector` field, default 1mm, `USB_C`
  1mm, typical: the research's "flush with, or just short of", "within about
  1 mm"), or the cut part's `min_wall` where that is larger and its process
  has `thin-wall` (a web thinned in front of the socket prints no thinner:
  1.2mm in both projects). Message: `... seats 2.50mm inside box.wall's
  outer face: the plug's tip enters only 4.15mm of its 6.65mm when a cable's
  overmold stops on the wall; the mouth must be within about 1.00mm of the
  outside (USB_C's max_recess, typical): thin the wall ..., or counterbore
  the outside with the plug (Plug(connector=USB_C,
  counterbore=USB_C.tip_length))`. A plug deeper than its tip without a
  counterbore keeps the old overmold warning only (one diagnostic).
  - (b) `Plug(counterbore=L)` (a `Length`: Part params cannot be bools)
    runs the overmold's box L over the tip; `counterbore=USB_C.tip_length`
    counterbores the outside down to the mouth, so a socket flush with the
    board's edge (mouth 2.5mm in) has no web left to be thin. With
    `point > 0` the counterbore's roof is a full 45deg point (a flat top
    there drew `potential-overhang`). Probed on the sensor box with the
    board flush: no thin-wall, no overhang, no opening-too-small.
    housing-electronics has the decision rows (within 1mm; a socket past the
    edge: a min_wall web; flush: the counterbore) and step 4 split the same
    way.
  - (c) `connector-flush` now asks for the mouth within about 1mm (a
    min_wall web counts), measured with `distance(pcb.usb,
    case.body.<face>)` and checked by a `gap()`, or the counterbore.
  - (d) Both examples have a socket face port and an `outside` port, and a
    `gap(..., at_most=max(USB_C.max_recess, web))` named "the socket's mouth
    within about 1mm of the outside ...". Tests: the measured distance is
    1.2mm and the gap passes in both; the reviewer's probe (sensor box with
    `pcb.overhang=-1.5mm`, mouth 4mm in) fails the gap and warns
    `opening-too-small`. The enclosure's hard-coded 0.8mm is `wall - web`.
- **I3.** The drawer is 12mm pine (finger joints, no reason), a 6mm plywood
  bottom, the jig reason gone. The bottom reaches the groove's depth less
  the 0.2mm clearance, which the kit cuts at the floor too: `numbers.md` now
  has a plywood row (this, plywood does not move) and a solid-wood row (about
  1mm short a side, the research's checklist); the kit grows a groove
  uniformly, so it cannot leave 1mm at the floor and 0.2mm on the faces.
- **I4.** mounting-and-bracing items worded by object (a bracket's or hook's
  arm, a braced bracket's brace, a wall-mounted object's fixings, a shelf
  bracket's shelf); `print-orientation` says FDM, and SLS or MJF is
  near-isotropic with the orientation the service's (also in decisions.md).
  `skills-answered` and designing-an-object's step 5 allow "not applicable,
  with the reason".
- **Minors.** The drift claim is replaced by removal notches (decisions.md,
  the step, the example: two notches through the shoulder onto the outer
  ring, with a check; render updated); `seat_round` now fillets the seat's
  corner (tests: the floor ends `seat_round` inside the seat; 0.4mm fails the
  chamfer check); dovetails: tails on a drawer's sides, pins on the front;
  the wall bracket's docstring says why its gusset is on the bed face;
  making-joints decisions and numbers gain a sliding lid's finger notch, and
  butt hinges, piano hinges and lid stays (rules and checks only, labelled
  typical, no research source); a test keeps every README `[ ] id: text`
  line equal to the skill's item (or a prefix, ending `, ...`), and the
  README's lines were synced; per-example assertions: the mouth distance,
  the hanger's brace below the arm and past half way, the drawer's groove in
  all four walls (4.2 x 6.4mm, 9.8mm up) and its materials.
- Suite: 5632 passed in 768.66s (uv run pytest -q, once).
- TDD: the lint, plug and README tests were seen failing first; the example
  tests were written after the examples, then checked to fail against the
  previous examples (3 of 5; the drawer's groove test passes on both, as its
  geometry is unchanged).

### Concerns

1. The 1.2mm examples pass through the `min_wall` arm of the rule, not the
   1mm one; a scorer reading "about 1mm" literally may still question 1.2mm.
2. The counterbore cuts a window this plug's overmold plus clearance (13 x
   7.1mm, with a full-point roof about 10mm above the socket's axis): a
   bigger cable's overmold may not pass, and the window needs headroom (in a
   probe of a short box it reached the lid's lip, which `opening-too-small`
   reported).
3. Hinge, lid-stay and finger-notch numbers have no research source; they
   are labelled typical and say so.
