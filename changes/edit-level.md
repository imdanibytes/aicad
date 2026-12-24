### Added

- A check level below fast, `edit`: the checks about one part (a wall, a hole) or one joint (a fit, a screw, a clearance), in their fast form. A check about a whole assembly (a motion, stiffness, belts, wiring) does not run at edit and is never counted as passed: the line under the counts says it is out of date or never run, and a failure already known of this very model still fails the build.
- A kit's declaration says what it is about, `scope = "part"`, `"joint"` or `"assembly"` (`part` when it says nothing).

### Changed

- `aicad build`, the MCP `build` tool and the built-in task `build` run at `edit` unless told otherwise; `--level fast` gives what they did before. `aicad test`, `aicad export`, the reads with `--checks`, a project's own tasks and `aicad.build()` still run at fast.
- Setting up `turns_ok(self, [slide, ...])` over a machine reads what each slide moves once, not once for every pair of parts: a one-part edit of the router example builds in 22s at `edit` instead of 29s.
