# The CLI

Every `aicad` command, the options the building ones share, and the spec cards; each help topic is `uv run aicad help <topic>`. [Back to the guide](README.md)

```sh
uv run aicad build   parts/enclosure.py                 # part tree, diagnostics, checks, skills
uv run aicad inspect parts/enclosure.py enclosure.lid   # params, ports, features with source lines
uv run aicad inspect parts/router.py --depth 1 --kinds part   # the tree one level down, child parts only
uv run aicad measure parts/enclosure.py "distance(enclosure.pcb.board.bottom, enclosure.case.standoffs[0].top)"
uv run aicad query   parts/enclosure.py "faces(enclosure.lid, normal=-z)" --render
uv run aicad render  parts/enclosure.py --views iso,top --section xz:0 --labels
uv run aicad render  parts/chair.py --animate folding --views front  # a GIF a view: a motion port's range, out and back
uv run aicad render  parts/engine.py --animate cycle --section xz:0 --ghost head  # every frame cut, the head see-through
uv run aicad render  parts/drone.py --pose landing_pad --views iso   # at a pose its checks name; also on measure and export
uv run aicad measure parts/drone.py --pose fold=90deg "bbox(drone)"  # or at a motion port's value
uv run aicad export  parts/enclosure.py --format stl --part lid      # refused while errors remain
uv run aicad export  parts/router.py --format stl --no-checks         # skip the checks for stl, 3mf, step
uv run aicad export  parts/router.py --format step                   # an assembly's STEP: a product per part class, an instance per placement
uv run aicad export  parts/router.py --format cables                 # cables' cut list and WireViz harness
uv run aicad export  parts/router.py --format fab                    # the fab pack: BOM, shop files, hole tables, cuts, build order (aicad help fab)
uv run aicad compare parts/enclosure.py --option "thick parts/enclosure.py -o enclosure.wall=3mm"
                                                        # options side by side: renders, numbers, differences
uv run aicad sim     parts/valve.py --sweep inlet=1bar..8bar --steps 15
                                                        # simulation mode: the probes over a sweep, CSV and chart (aicad help sim)
uv run aicad mutate  parts/router.py --count 20          # would the checks notice a mistake: small breaks, each built in a copy (aicad help trials)
uv run aicad fuzz    parts/plotter.py --vary x_travel=0mm..50mm
                                                        # where it stops working: other parameter values, the smallest change that fails
uv run aicad canary  parts/router.py --out canary/first.toml
                                                        # what to read on the first one made, and in what order (aicad help canary)
uv run aicad canary  canary/first.toml                  # what the readings say of the design
uv run aicad catalog nut                                # hardware dimensions and hole sizes
uv run aicad catalog                                    # the kinds, each with its count and a query to try
uv run aicad card                                       # the spec cards (VESA, NEMA, ...); aicad card NAME shows one
uv run aicad build   parts/router.py --brief           # the counts line, failures and warnings: no tree
uv run aicad build   parts/router.py --only cables_ok   # only the checks named cables_ok...: partial, never a pass
uv run aicad test    examples/enclosure                 # every parts/*.py; exits 1 on any failure
uv run aicad help                                       # the help topics, a line each
uv run aicad help    features                           # every feature and sketch: roles, aliases, frames
uv run aicad help    frames                             # how u, v and n are chosen
uv run aicad help    layout                             # Stack, xyz, what measures take, print direction
uv run aicad help    gears                              # the gear kit: spur, helical, worm, rack, trains
uv run aicad help    threads                            # modelled threads: thread.metric, Thread, threads_mate
uv run aicad help    project                            # every project.toml key: its default, what reads it
uv run aicad help    mech.Swing                         # an exported name: its signature, docstring and fields
uv run aicad help    --find nut trap                    # one search of every topic, name, guide, skill, example
uv run aicad skill   designing-an-object                # a skill
```

The commands that build also take `-o KEY=VALUE` (a what-if override such as `-o enclosure.wall=3mm`, with no file edits; a length takes `mm`, `cm` or `in` as in `-o slat_t=1.5in`, an angle `deg`, a force `N` or `kN`, a pressure `bar`, `psi`, `kPa` or `MPa`, a torque `Nm`), `--root DIR`, `--debug`, `--timeout SECONDS` and `--json`. A command the kernel has not finished in 600s (`--timeout`, or `AICAD_TIMEOUT`; 0 for no limit; the MCP server builds under the same 600s) is stopped with a `kernel-timeout` error naming a longer `--timeout` to rerun with, so an OpenCascade hang never spins on; `test`, `compare` and `sim` give each file, option or step that long. Images and exports go to `<root>/out/`, or to `--out DIR`. `inspect`, `measure`, `query` and `render` do not run the model's checks (the geometry and the lints still build): they answer about the tree and the geometry, a cold build of a large model is mostly checks, and the verdict is `build`'s. `--checks` runs them and prints the failures after the output (MCP `checks=true`); `render --highlight diagnostics` runs them to mark the failed ones. Their JSON's `build` block then says `"checked": false`.

`aicad build --brief` prints only the counts line, the failures and the warnings, each in full, and the slowest-checks line of a long build: no part tree, no info rows, no allowed warnings (the counts line says how many), no skills or cards blocks; the exit code and `--json` are unchanged. Use it rather than filtering the output with `grep`, `tail` or `cut -c1-300`, which cut the fix off a long message. (`aicad test` already prints a line a file and rows only for failures; the MCP `build` tool has no `brief`.)

`aicad build` and `aicad test` take `--only PREFIX,...` and `--skip PREFIX,...` (comma-separated or repeated; MCP `build`'s `only` and `skip`): only the checks and card rules whose names start with one of `--only`'s prefixes and none of `--skip`'s run, once every part's `checks()` has declared; the geometry and the lints build whole. On the router (156 checks) a cold full build took about 94s, `--skip reach` (116 checks) about 31s and `--only turns` (4) about 28s ([when to build](../../src/aicad/skills/designing-an-object/resources/when-to-build.md) has the table). Such a build is partial and never reads as a pass: its counts line says `partial — 4 of 156 checks run (--only cables_ok), 4 checks passed at edit` (`FAILED — ...` when one fails), its JSON's `ok` is false with `"partial": {"only", "skip", "run", "of", "passed"}`, and it exits 3 when what ran passed; `aicad test` with them is never ok and exits 3 when every file passed what ran. A prefix that starts no check's name is refused with an `unknown-check` error listing, with counts, the prefixes the model's check names start with (`aicad test`: no name in any part file). A partial build runs its checks each time: only a full build's results are cached. The results are cached by source, not by the environment: a part file that reads an environment variable is served stale results when only the variable changes (a probe got `ok — 60 checks passed at edit` in 1.1s for another `ONLY=`), so vary a build with `-o` overrides and choose its checks with `--only` and `--skip`.

**A large model.** A reply's part tree has a 9 KB budget (about 3,000 tokens). `aicad build`'s tree and `aicad inspect`'s print in full while they fit. Past it, pattern instances alike but for their index print once as a range (`part machine_scale.base_screws[0-39] (CapScrew x40)`); if that is still too long, each part lists less (`--kinds`) and then the tree is cut at the deepest depth that fits, each cut part ending `(+N parts below: inspect PATH)`. The last line says which (`tree: 300 parts, patterns collapsed, ... : inspect PATH, --depth N, --kinds part,feature,port,param`), an assembly's inspect has a count line (`parts 300 (12 classes, 250 in patterns)  features 602  ports 0`), and a paged tree counts each class before its last line (`classes: CapScrew x152, Washer x40, ...`, most first). Every node stays reachable: `aicad inspect FILE PATH` (an instance inside a range too: `machine_scale.carriages[3].screws[2]`), `--depth N` (the levels of parts below the path, 0 the node alone) and `--kinds part,feature,port,param` (what each part lists); MCP `inspect` takes `depth` and `kinds`. The JSON is never cut: a range is `"collapsed"`, a cut part's count `"below"`, the class counts `"classes"`. Diagnostics alike but for a pattern index print once with their range and `(16 alike)`, and a check failing on many pairs names the first three and counts the rest. `aicad export --format step` of an assembly writes a structured STEP, as the fab pack's is: a product per part class and body, named `<Class> <first instance path>`, an instance per placement named by its path, and a product per alike sub-assembly (eight alike carriages are one product placed eight times, its components named relative to it, `.screws[2]`), so a pattern of 40 screws stores one screw's solid; a single part's STEP stays flat. `aicad cache` reports the project's build cache (`<root>/.aicad/cache`: its entries, size and cap) and collects it.

A part made to a standard starts from its spec card when aicad has one. `aicad card` lists the cards with their keywords (`aicad catalog QUERY` names them too), and `aicad card NAME` shows one: each spec's helpers (the methods that make its holes and outlines, with their signatures), its values with their sources, the roles a part binds, the rules the build checks and the conventions to answer (`--json` for the data). Follow a spec in `build()`, `self.follows(spec, pad=self.web.front, holes=self.vesa_holes)`, and every build checks its rules (a failed rule is a failed check) and ends, after the skills, with a `cards:` block listing its conventions as Check items. A part file that names a card's standard in its docstring or comments without following it gets the info `card-available`, naming the card and the `follows()` line to add.
