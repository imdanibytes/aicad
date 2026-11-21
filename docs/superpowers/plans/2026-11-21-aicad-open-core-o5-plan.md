# Open core O5 plan: traits, the catalog split, the flexible-body hook, electrics catalogues

Spec: `docs/superpowers/specs/2026-11-19-aicad-open-core-design.md` §2 ("Traits", "Catalog", "Electrics and cables",
"Flexible bodies"), §4.6, §4.7, §5 row O5. OCCT block 730-739. Branch `claude/project-thread-4hwpxp`. Master at
start: bd267d5.

Rules as before: no shims, aliases or deprecations; every caller moves (src, tests, examples, docs, help, skills,
`"module:function"` strings) and the old path is deleted. Behaviour unchanged: the goldens stay identical;
`help.json.gz` re-recorded only for order or moved names, diff in the report.

## T1. Traits as a registry (main tree)

- `Trait` registry kits add to: `Kit.traits` with a section handler (one owner per trait name). The core keeps `seal`,
  `spring`, `foot`, `section`, `cable`, `belt` and the flexible body, plus any trait a core check needs that is not
  a machine role (list them with why).
- Machine roles (`rail`, `carriage`, `ball-screw`, `ball-nut`, `screw-support`, `drive`, `cutter`, `tool-holder`,
  `cable-carrier`, `slotted`, `slot-nut`, and the other machine roles in `traits.TRAITS`) move to `mech` or `cnc`.
- A generic check needing a kit's role asks the registry by capability (a trait declares capabilities such as
  `guide`; "any trait declaring `guide`") instead of a name.
- The toy kit adds a trait (e.g. `kiln-shelf`) used by its part; its trait test unskipped.

## T2. The catalog split (main tree, after T1)

`aicad.parts` keeps fasteners, inserts, pins, washers and nuts (and other joining hardware every process uses). Motion
parts (steppers, bearings, belts, pulleys, lead screws, rails...) to `kits.mech`; CNC and frame parts (spindles, drag
chains, extrusions, the CNC board...) to `kits.cnc`; tires to the tire example (or a tire kit if a kit already reads
them); LEGO to its example. The pseudo-materials (`aicad.materials.pseudo`) move with the parts that use them, into
those kits. The catalog (`aicad.library`) still finds every part class (kit parts via `Kit.parts`). The CNC-word
ratchet's catalog allowances (`tests/architecture/test_cnc_out_of_core.py`) go to 0.

## T3. The flexible-body hook, drag chains, electrics catalogues (worktree, in parallel)

- One core hook, "re-solve this part at each sweep pose" (a trait capability or a part method declared once), used by
  belts, cables, sheaths and drag chains; `kernel/chains.py`'s drag-chain re-solves in the five sweep modules go
  through it; drag chains move to the cnc kit.
- The device and mains catalogues (`aicad.electrics` device/mains data) and the grbl pull-up default
  (`electrics/circuits.py:36-43`) move into kits (the cnc kit for grbl; a device catalogue where its users are). The
  rest of electrics and cables stays (milestone B).

## T4. Docs and ratchets

Spec §4.6-4.7 "Landed in O5"; guides, skills and help for moved parts (`from aicad.kits.mech import Nema`...);
`aicad help` part pages; the word ratchet's catalog allowances at 0.

## Review and merge

A reviewer per task, fix batches re-reviewed, affected tests, goldens, merge `--no-ff` to master, push.
