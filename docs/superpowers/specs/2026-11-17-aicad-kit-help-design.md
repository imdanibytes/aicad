# Kit help: each kit ships its own help (2026-11-17)

Daniel (2026-11-17): "each kit provides its help bundled with it and the cli uses its data. So we need like a standard
help format." The after-probe of the kit system (P9, `docs/superpowers/practice/kits-after-findings/FINDINGS.md`,
fix 1) found `aicad help rf.PatchArray`, `--find PatchArray` and `--find thermal.enclosure` all missing, and the
thermal topic saying an enclosure's inside air was not modelled after `thermal.enclosure` landed: the agent believed
it and spent about six calls on a wrong path. The cause was two lists in the core: `help_names.NAMESPACES` (the
namespaces whose names have pages; no analysis kit was on it) and `help_pages._CORE_TOPICS` (which held the older
kits' topics), plus `AnalysisKit.topic` for the newer ones and hand-written MCP resources for each kit topic.

## 1. The format

One TOML file per kit, beside its code: `help.toml` in a kit package (`aicad/kits/rf/help.toml`), or
`<module>.help.toml` beside a one-file kit (`aicad/kits/fdm.help.toml`). Data, not prose: the pages stay functions
in the kit.

```toml
format = 1                                # the format's version
prefix = "rf"                             # how a part file writes its names (default: the module's last part)
imports = "from aicad.kits import rf"     # the import that gives the prefix (default: from <parent> import <last>)

[[topic]]                                 # none or several
name = "rf"                               # aicad help rf, aicad://reference/rf
page = "aicad.kits.rf.help:rf_text"       # "module:function" printing the page, inside the kit
summary = "antennas: rf.PatchArray, ..."  # its line in `aicad help`
resource = "antennas: ..."                # the MCP resource's description (default: the summary)
```

Every name in the kit module's `__all__` gets a name page (`aicad help rf.PatchArray`, classes included) and is
searched by `--find`. Refused (`KitHelpError`, naming the file): a key the format lacks, a format other than 1, a
prefix that is no Python name, a page that is no "module:function", a topic without a summary, two topics of one
name; across kits, a prefix the core has (parts, hole, thread, structure, cards), one prefix or topic taken by a kit
before it, or a topic the core has. A built-in kit's refusal raises (its tests catch it); a project's kit's help is
left out and `aicad help` names why, so one bad file never takes every kit's help down.

## 2. How the core reads it

`aicad.kit_help` (pure): `kits()` is every kit's help, the built-in kits found by file name under `aicad/kits/`
(never importing a kit), then each registered analysis kit's module (a project's own kit too) that ships a file;
`topics()` every kit topic; `of(module)` one kit's. Readers:

- `help_pages.TOPICS`: the core's topics (`_CORE_TOPICS`, which now names no kit) with every kit's spliced in after
  `analyses`, kit by kit; `aicad help` and the CLI's choices follow.
- `help_names.namespaces()`: the core's (`NAMESPACES`: aicad's own, parts, hole, thread, structure, cards), then
  every kit's (prefix, module, import line), so a bare name the core re-exports (`Spindle`) reads as the examples
  import it. `aicad help <name>`, `--find` and the close-name
  suggestions read it.
- `help_pages.api_text`: each kit's `__all__` after the core's subpackages.
- The MCP server: a resource per kit topic, `aicad://reference/<topic>`, described by its `resource`.
- `aicad help analyses` and `aicad help project`: a kit's first topic, from its help file.

`AnalysisKit.topic` and `analysis.kits.Topic` are gone: a kit declares its help in one place, whatever kind of kit it
is (an analysis kit, a domain kit, a one-file kit like `fdm`).

## 3. What moved

Help files for all 18 kits that export names: brand, cabinet, cnc (cutting, controller, tip), composite,
electrics_facets, electronics, fdm, flex, fluid, framing, growth, mech (gears, belts), rf, sewn, thermal, vibration,
weld, wood. *(Since open core O2, 2026-11-19: the processes' new kits ship one too, `cast`, `cut`, `machining`,
`mould` and `sheet`, 23 in all; `sheet.Flange` and `mould.Rib`, `mould.Mould`, `mould.Parting` are their pages, no
longer top-level names.)* The hand-written kit resources in `mcp_server.py` (gears, belts, cutting, tip, controller, fdm, flex,
fluid, composite) are now the loop over `kit_help.topics()`; `docs/guide/claude-code.md` lists kit topics as
`aicad://reference/<topic>` instead of one entry per kit, so a new kit edits neither. Four exports had no docstring
(`cnc.collet`, `cnc.end_mill`, `cnc.spindle`, `electrics_facets.PartKey`) and have one. The thermal topic now says
what `thermal.enclosure` models (one well-mixed air node, walls half in and half out, the flow's ρ·c_p·V̇) and what it
does not (a fan's own heat and curve, solar load, stratified air).

## 4. Tests

`tests/test_kit_help.py`: every kit module under `aicad.kits` with an `__all__`, and every registered analysis kit,
ships a help file; every kit export resolves as `<prefix>.<Name>` with a docstring; `--find` holds every kit class and
function, and finds `rf.PatchArray` and `thermal.enclosure`; the core's topic list, namespaces and MCP server import
no kit; the kit topics sit after `analyses` in the index with their pages inside their kits; a kit outside aicad
(a module and its `.help.toml` on the path, registered) gets name pages and a topic with no core edit; refusals.
`tests/test_fuzz_kit_help.py` (`ci` and `fuzz` profiles): any file reads or is refused by name; a valid file reads
back the same. OCCT IDs 660-669: none used.

## Outcome

Landed on master (the merge commit is in §10 of the main spec's record via CLAUDE.md). Carry-overs: the other shared
lists the after-probe named (fix 2: the main spec's diagnostic codes, `test_kit_contract.py`'s lists) could be read
from the registry the same way; a kit's topic page is still hand-written prose, so a test that a page names each of
the kit's user-facing exports (not its declaration classes) would catch the next stale line.
