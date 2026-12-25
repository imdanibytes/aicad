"""The `aicad` command line's option help (`aicad.cli`'s parser): the text of the options several commands share,
the checks' (--checks, --level, --only, --skip, --on, --fail-fast) and the reads' (--brief, --depth, --kinds)."""


CHECKS_HELP = ("run the model's checks too, as build does, and print the failures after the output (by default "
               "they do not run: only the geometry and the lints, and a cold build is mostly checks)")

ONLY_HELP = ("run only the checks (and card rules) whose names, or the functions that declared them (--only tip_ok "
             "keeps tip_ok(..., name=\"wood\")), start with one of these prefixes, comma-separated or repeated "
             "(--only cables_ok,turns); the build is partial: its counts line says N of M checks run, it is never ok, "
             "and it exits 3 when what ran passed. A check heavier than --level that it names runs, at its lightest "
             "form (--only build_order). A prefix that starts no check's name nor function is refused "
             "(unknown-check), listing the prefixes the names start with and the functions")
TEST_ONLY_HELP = ("build each part file running only the checks (and card rules) whose names, or the functions that "
                  "declared them (--only tip_ok), start with one of these prefixes, comma-separated or repeated "
                  "(--only cables_ok,turns): each build is partial, and so is the test, never ok (exit 3 when what "
                  "ran passed). A prefix that starts no check's name nor function in any part file is refused "
                  "(unknown-check), listing the prefixes the names start with and the functions")
SKIP_HELP = ("do not run the checks (and card rules) whose names, or the functions that declared them (--skip tip_ok), "
             "start with one of these prefixes, comma-separated or repeated (--skip reach); partial, as --only, which "
             "it narrows when both are given")

NO_SKILLS_HELP = ("leave the skills block (each skill's Check items) and the cards block out of the text; the JSON "
                  "keeps \"skills\" and \"cards\" (aicad test's text never has the blocks)")
LEVEL_HELP = ("the check level (aicad help levels): edit (the default) runs the checks about one part or one joint; fast "
              "every check, in its cheap, coarse form; medium a closer one; heavy the exact, pedantic one (the full sweeps, build_order, the analyses), each check "
              "at its heaviest form at or below the level. A lower level may miss a problem, never invents one; "
              "the counts line says the level and the line under it what a heavier one would still check")
TEST_LEVEL_HELP = LEVEL_HELP.replace("edit (the default)", "edit").replace("; fast every", "; fast (the default) every")
READ_LEVEL_HELP = "with --checks: the check level they run at (aicad help levels; default fast)"
ON_HELP = ("run only the checks declared on these parts and below, comma-separated or repeated paths, full or "
           "relative to the root (--on engine.lubrication; a pattern's name, every instance's: --on engine.blocks); "
           "partial, as --only, which it narrows when both are "
           "given. A path that names no part is refused (unknown-path)")
FAIL_FAST_HELP = ("run the checks cheapest first (by their last measured seconds) and stop at the first that fails; "
                  "the build is partial, as with --only: its counts line says where it stopped and how many ran")
BRIEF_HELP = ("print only the counts line, the failures and the warnings, each in full (past 4 KB of rows, those alike "
              "but for a pattern index share one row, as without --brief; and the slowest-checks line of "
              "a long build): no part tree, info rows, allowed warnings or skills and cards blocks; the exit code and --json are "
              "unchanged")
DEPTH_HELP = ("the levels of parts below the path to list (0: the node alone); a part cut off ends \"(+N parts below: "
              "inspect PATH)\". A tree over 9 KB pages by itself (M6c): patterns of alike parts collapse to a range "
              "(screws[0-119]), then it is depth-limited, its last line saying so; the JSON is never cut")
KINDS_HELP = ("what each part lists, comma-separated, any of part (its child parts), feature (and an assembly's cuts, "
              "meetings and kit calls), port, param (its params, kind and placement, process and material); default "
              "all")
NO_SKILLS_NOOP_HELP = "accepted on every command; this one prints no skills block, so it changes nothing"
