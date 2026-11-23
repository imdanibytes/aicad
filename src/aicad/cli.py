"""The `aicad` command line (spec §6): a thin, in-process front end over
`aicad.actions`, the same actions the build worker serves.

    aicad build   TARGET [--checks] [--no-skills] [--brief] [--level fast|medium|heavy] [--only PREFIX,...]
                  [--skip PREFIX,...] [--on PATH,...] [--fail-fast]
                                              the build: a short part tree, then the text form
    aicad inspect TARGET [PATH ...] [--checks] [--depth N] [--kinds part,feature,port,param]
                                              the part tree, or the node at each PATH (one build); a
                                              tree over 9 KB pages (patterns collapsed, then depth-limited)
    aicad measure TARGET EXPR [EXPR ...] [--checks]
                                              a value with units, a line each
    aicad query   TARGET SELECTOR [--render] [--checks]
                                              the matching faces
    aicad render  TARGET [--views iso,top] [--checks] [--explode [FACTOR] [--explode-depth N] [--steps]
                  [--show-flexible]]
                                              PNGs written to <root>/out/; --explode an exploded view
                                              (<part>-explode-<view>.png) from the build orders
    aicad export  TARGET --format stl|3mf|step|cables|fab [--no-checks]
    aicad drawing TARGET [--part P] [--sheet A3] [--scale 1:2] [--views front,top,iso] [--section A:x=80[:front]]
                  [--detail B:30,40:8:5[:top]] [--format svg,pdf,png,dxf] [--assembly [PATH]] [--wiring]
                                              ISO drawings of the made parts (M9), written to
                                              <out>/drawings/<id>-<part>.svg, .pdf and .png (.dxf);
                                              --assembly the assembly sheet, balloons and BOM table;
                                              --wiring the wiring diagram (wiring.pdf, .svg, .png)
    aicad sim     TARGET --sweep KEY=START..STOP [--steps N] [--probe PREFIX,...] [--measure EXPR] [--checks]
                                              simulation mode: the model built at each step of a
                                              param (a pose, a load, a size), its probes read; a
                                              table, and <out>/sim/<part>-<key>.csv, .json, .svg, .png
    aicad analyse TARGET [--facet NAME,...] [--why PATH] [--all]
                                              the analyses: each facet a short table (the analysis
                                              kits' facets), the analyses (heavy checks) and their
                                              checks run (aicad help analyses)
    aicad compare FILE [FILE ...] [--option "NAME FILE [-o K=V ...]"]
                                              two or more options side by side: one sheet of
                                              renders, numbers, checks, lints and differences
    aicad catalog [QUERY] [--origin O] [--show NAME] [--sources] [--add-source NAME URL] [--refresh]
                  [--install SRC/PKG[@VER]] [--update] [--publish DIR --to SRC] [--serve DIR]
                                              hardware dimensions and hole sizes (and the cards it names), then
                                              the parts catalog: aicad's, its kits' and your project's part
                                              classes (aicad help catalog); a miss names the nearest kinds and
                                              names, or a part aicad has none of yet; no query, the kinds
    aicad card    [NAME]                      the spec cards' index, or a card: its specs, their helpers,
                                              values with sources, roles, rules and conventions (M2e)
    aicad test    [DIR] [--checks] [--no-skills] [--level fast|medium|heavy] [--only PREFIX,...] [--skip PREFIX,...]
                                              every parts/*.py main part, a line each
    aicad help    [TOPIC | NAME] [--root DIR] the topics, the core's first, then each kit's under the kit, a
                                              line each; or a topic's page (every feature, lint, project.toml
                                              key, material, ...); or an exported name's page (aicad help
                                              mech.Swing: its signature, docstring and, for a dataclass,
                                              fields; `aicad.help_names`), a name nothing exports a usage
                                              error naming the close names. A project's own kits load first
                                              (the nearest project.toml's, or --root's)
    aicad help    --find WORD [WORD ...]      every help topic, name page, guide, skill and example
                                              docstring searched: source:line hits, best first
                                              (`aicad.help_find`; the MCP tool `find`)
    aicad skill   [NAME [FILE] | NAME --example]
                                              the skills' index, a skill's SKILL.md, one of its
                                              resources (resources/decisions.md) or its example
    aicad guide   [NAME]                      deprecated (removed in M3): the design guides
    aicad cache   [--gc | --clear] [--root DIR]
                                              the build cache, the facet store and the solve store:
                                              entries, size and cap; --gc collects them now, --clear
                                              empties the project's two
    aicad mcp serve --stdio                   the MCP server (needs the `mcp` extra)

For developers: `AICAD_TRACE=<path>` appends one JSON line per command; see `evals/README.md`.

The commands that build take `--override k=v` (repeatable, each its own
word: several in one, `"-o a=1mm -o b=2mm"` as zsh passes an unquoted
`$var`, are a usage error naming the fix), `--root DIR`
(the project root; a relative TARGET is then relative to it, or, when it
holds no such file, to the working directory), `--debug` (error rows carry the exception chain),
`--timeout SECONDS` and `--json`. A project (a root holding `project.toml`) builds through its disk
cache, `<root>/.aicad/cache`, as the worker does.

Output: the text form is concise and deterministic, with sources relative
to the project root. A build's text form leads with its counts line (`ok —
18 checks passed, 1 warning` or `FAILED — 1 error (bad-override), 0 checks
passed, 1 failed`: the first error's code is on the line, and with several
`3 errors (bad-override, +2)`), then a row per error, failed check (with what
it measured and needs), warning and info; passing checks are only counted unless `aicad
build --checks` or `aicad test --checks` lists them too (L1). `--json`
prints the action's structured reply on one line: `BuildResult.to_dict()`
for `build`, the action's output (`"schema": 1`) for the others, with each
PNG replaced by the `path` it was written to; a command that builds adds
the `build` block next to its output (`{"ok", "errors", "warnings",
"failed_checks"}`). The text formatters live in `aicad.replies`, shared
with the MCP server.
PNGs and exported files go to `<root>/out/` (or `--out DIR`), never a
temporary directory; their absolute paths are printed.

`inspect`, `measure`, `query` and `render` build without the model's
checks (the geometry and the lints still build;
`aicad.actions.runs_checks`): they answer about the tree and the
geometry, a cold build of a large model is mostly checks (39s of 41s
for the plotter probe's), and a pose given by `-o` fails checks by design,
which buried the one line asked for (plotter after-probe 3, stuck point
10). `--checks` runs them, and a failed one fails the command and its rows
follow the output, as before; `--no-checks` is the default spelled out;
`render --highlight diagnostics` runs them, since it marks the failed
checks. Without them the JSON's `build` block says `"checked": false` and
a failed build's counts line `checks not run`. `build`, `test` and
`compare` always run them; `export` does unless `--no-checks` (W1: a
geometry format's file does not need them), and `--format cables` (the cut
list and harness, read from `cables_ok`'s records) and `--format fab` (F1: the
fab pack, which runs its build at `--level heavy`, `build_order` too) refuse `--no-checks`.
X1: `render --explode` reads the build orders, so a build that ran none
runs the `build_order` checks alone after it, at heavy, through the check
cache (`--checks` runs every check at heavy and them in the build); `--no-checks`
runs none, and every assembly is listed `not exploded`.

Check levels (`aicad help levels`): `build` and `test` take `--level
fast|medium|heavy` (default fast), and so do the reads with `--checks`. Each
check runs at its heaviest form at or below the level: fast is coarse and
cheap, heavy exact and pedantic, and a lower level may miss a problem but
never invents one. The counts line says the level (`ok — 133 checks passed
at fast`) and the line under it what a heavier level would still check:
current (its result is in the check cache: a current failure fails the
build), out of date (last status and when, from `.aicad/checks/last.json`)
or never run, and the command (`aicad build --level heavy`). Only a heavy
pass is a pass of the design.

`--only PREFIX,...` and `--skip PREFIX,...` (on `build` and `test`;
comma-separated or repeated) run only the checks and card rules whose
names start with one of `--only`'s prefixes and none of `--skip`'s
(`aicad.checks.CheckFilter`): on the router `--skip reach` leaves out 40
of its 156 checks and about 57s of a 94s cold build (about 31s), and
`--only cables_ok` runs the cable rules alone. The geometry and the lints
still build whole. Such a build is partial and never reads as a pass: its
counts line says so
(`partial — 4 of 156 checks run (--only cables_ok), 4 checks passed`, or
`FAILED — ...` when anything failed), its JSON's `ok` is false with
`"partial": {"only", "skip", "run", "of", "passed"}`, and it exits 3 when
what ran passed. `aicad build --fail-fast` (#62) runs the checks cheapest first and stops at the first that fails, partial
as above. `aicad build --on PATH,...` keeps the checks declared on those parts (full paths or relative to the
root) and below, as Gradle runs `:sub:task`; partial too, and a path that names no part is refused
(`unknown-path`). `aicad test` with --only or --skip builds each file so and is never
ok (exit 3 when every file passed what ran; its last line says it is not
a pass of the project). A prefix that starts no check's name is refused:
`build` reports an `unknown-check` error listing the prefixes the model's
check names start with, with counts, and runs no check; `test` refuses a
prefix that starts none in any part file, once they are built. An empty
prefix is a usage error.

`aicad build`'s text ends, after the rows, with the skills block
(`replies.skills_lines`): `skills: <name>, ... (aicad skill NAME,
aicad://skills/NAME)`, then each matched skill's Check items under a line
saying why it applies (`"skills"` in the JSON). No other command prints
it; `aicad test --json` carries `"skills"` in each part's reply. After it
comes the cards block (`replies.cards_lines`, M2e): `cards: <name>, ...
(aicad card NAME, aicad://cards/NAME)`, then each followed card's
conventions as Check items (`"cards"` in the JSON). `--no-skills` (on
`build` and `test`, L1) leaves both blocks out of the text (the cards
block too since D1); the JSON keeps `"skills"` and `"cards"`, and `test`'s
text never has the blocks. The M2c
`guides:` line is no longer printed (`"guides"` stays in the JSON,
deprecated), and `aicad guide` notes its deprecation on stderr.

`aicad compare` builds each option (a positional FILE, named
after its stem, or `--option "NAME FILE [-o K=V ...]"`) one after another
through the cache and writes `<out>/compare/compare.png` (the iso renders
side by side, at one scale, each labelled with its name),
`<out>/compare/compare.md` and each `<name>-iso.png`; it prints the table
(option, status, size, mass, parts, checks, lints), each option's errors
and failed checks, and the differences (`aicad.compare.sheet_text`), then
the files written. `-o` overrides only Length and Angle params (a length
in mm, cm, m, um or in, an angle in deg; and a catalog type by name): a different
structure is a subclass in a second file passed to `compare`. `--json` prints `{"schema": 1, "options": [...],
"differences": [...], "sheet": <path>}`. A failed build is a row; the
command exits 0 once the sheet is written, 2 for fewer than two options.

Timeout: the `aicad` script runs a command that builds (and `test`) in a
forked child and kills it when the kernel has not finished within
`--timeout SECONDS` (else `$AICAD_TIMEOUT`, else 600s; 0, or more than
1e7, for no limit; for `test`, per part file; for `compare`, per option's
build and per option's render, one option that runs out of time ending
the whole comparison with no sheet): a `kernel-timeout` error,
exit 1, whose message names a longer --timeout to rerun with. OpenCascade
can spin in native code where Ctrl-C cannot reach it; Ctrl-C kills such a child after 2s. Normal output and exit codes are
unchanged (`aicad.supervise`). `main(argv)` with arguments runs in-process, unlimited.

Exit codes: 0 ok; 3 for a partial `build` or `test` (`--only`, `--skip`)
whose checks that ran passed: not a pass of the design; 1 when the build
has errors or failed checks, or the
action reports an error (`action.error`: printed as `error: <code>:
<message>`), or the build hit its time limit, or `aicad guide` or `aicad
skill` meets a guide or skill that does not load, or `aicad card NAME` a
card module that does not import or a card that cannot be described (the
index lists a broken card module and still exits 0); 2 for a usage error
(argparse's own, a bad `--timeout` or `AICAD_TIMEOUT`, a missing `mcp`
extra, `aicad guide` of a name no guide has, `aicad skill` of a skill,
resource or example that does not exist, or `aicad card` of a name no card
has: `unknown-card`, naming the close matches). A build that crashes natively (a signal) prints a
`kernel-crash` error, as the MCP server reports its worker's crash, and
exits with the crash's own status: 128 + the signal's number, or on macOS
(where the crash is made quiet) the signal's number itself, 11 for SIGSEGV.
Ctrl-C ends the command by SIGINT (130 in a shell).

Importing this module never loads the kernel or OCP: the building modules
are imported by the commands that need them, so `aicad mcp serve` stays
kernel-free."""
import argparse
import json
import sys
from pathlib import Path

from aicad import trace
from aicad.actions import ACTION_CACHE, ACTIONS, run, run_level, runs_checks, validate
from aicad.levels import NAMES as LEVEL_NAMES
from aicad.client import WorkerError
from aicad.diagnostics import format_result
from aicad.process import EXPORT_FORMATS
from aicad.profile import PROJECT_FILE, cache_max_size, find_root
from aicad.settings import ProfileError
from aicad.analysis.kits import tables as analysis_tables
from aicad.help_pages import TOPICS, topic_names
from aicad.replies import (animation_file, animation_text, build_summary, card_index_text, card_text, cards_lines, catalog_text, compare_files,
                           drawing_text, error_text, export_text, inspect_text, legend_text, measure_text, part_path, query_text,
                           render_file, short_tree, skills_lines, test_dir, test_text, write_png)
from aicad.replies import parse_section as _parse_section
from aicad.replies import KINDS, not_exploded_text, section_error
from aicad.supervise import ENV as TIMEOUT_ENV
from aicad.supervise import DEFAULT_TIMEOUT, TimeoutSettingError, parse_timeout, resolve_timeout, supervised

PARTIAL_EXIT = 3  # a partial build (--only, --skip) whose checks that ran passed: not a pass of the design
MCP_MISSING = "aicad mcp serve needs the mcp extra: uv add 'aicad[mcp]' (or pip install 'aicad[mcp]')"


# --- argument types ---------------------------------------------------------------------------------


SEVERAL_OVERRIDES = ("several overrides in one argument, {text!r}: give each as its own word, -o KEY=VALUE -o "
                     "KEY=VALUE (zsh does not split an unquoted $var into words: write ${{=var}}, or keep them in an "
                     "array)")


def parse_override(text: str) -> tuple[str, str]:
    """`"wall=3mm"` -> `("wall", "3mm")`; the value may hold `=`. A value
    with another override after a space (`" wall=3mm -o bolt=M4"`, which
    argparse hands `-o` when `"-o wall=3mm -o bolt=M4"` arrives as one word,
    as zsh passes an unquoted `$o`; or `"wall=3mm bolt=M4"`) is refused,
    naming the fix: read as one value it failed the build as `bad-override`,
    a row a grep of the output can drop (router probe stuck point 10)."""
    key, sep, value = text.partition("=")
    key, value = key.strip(), value.strip()
    if not sep or not key or not value:
        raise argparse.ArgumentTypeError(f"expected KEY=VALUE (e.g. wall=3mm), got {text!r}")
    if any(word in ("-o", "--override") or word.startswith(("-o", "--override=")) or "=" in word
           for word in value.split()[1:]):
        raise argparse.ArgumentTypeError(SEVERAL_OVERRIDES.format(text=text.strip()))
    return key, value


def parse_prefixes(text: str) -> list[str]:
    """`"cables_ok,turns"` -> `["cables_ok", "turns"]`: check-name prefixes
    for `--only` and `--skip`; an empty one is refused."""
    prefixes = [p.strip() for p in text.split(",")]
    if not all(prefixes):
        raise argparse.ArgumentTypeError(f"expected check-name prefixes separated by commas, e.g. cables_ok,turns; "
                                         f"\"{text}\" has an empty one")
    return prefixes


def parse_kinds(text: str) -> list[str]:
    """`"part,port"` -> `["part", "port"]`: what `inspect --kinds` lists of each part (M6c §2); an unknown kind is
    refused."""
    kinds = [k.strip() for k in text.split(",")]
    bad = [k for k in kinds if k not in KINDS]
    if bad:
        raise argparse.ArgumentTypeError(f"expected kinds separated by commas, any of {','.join(KINDS)}; "
                                         f"\"{text}\" has {', '.join(repr(k) for k in bad)}")
    return kinds


def parse_depth(text: str) -> int:
    """`inspect --depth N`: a whole number >= 0 (M6c §2)."""
    if not text.isdigit():
        raise argparse.ArgumentTypeError(f"expected a whole number >= 0 (0: the node alone), got \"{text}\"")
    return int(text)


def _prefixes(groups: list[list[str]]) -> list[str] | None:
    """The prefixes of a repeated `--only` (or `--skip`), in order, or None."""
    return [p for group in groups for p in group] or None


def parse_size(text: str) -> list[int]:
    """`"800x600"` -> `[800, 600]`."""
    width, sep, height = text.lower().partition("x")
    if not (sep and width.isdigit() and height.isdigit() and int(width) > 0 and int(height) > 0):
        raise argparse.ArgumentTypeError(f"expected WIDTHxHEIGHT in pixels (e.g. 800x600), got {text!r}")
    return [int(width), int(height)]


def parse_section(text: str) -> dict:
    """`"xz"` or `"xz:1.5"` / `"xz:1.5mm"` -> `{"plane", "offset"}` (mm)."""
    section = _parse_section(text)
    if section is None:
        raise argparse.ArgumentTypeError(section_error(text))
    return section


def _timeout(text: str) -> float:
    try:
        return parse_timeout(text)
    except TimeoutSettingError as err:
        raise argparse.ArgumentTypeError(str(err)) from None


def _views(text: str) -> list[str]:
    views = [v.strip() for v in text.split(",") if v.strip()]
    if not views:
        raise argparse.ArgumentTypeError("expected view names, e.g. iso,front,top")
    return views


# --- running ----------------------------------------------------------------------------------------


def _print(lines) -> None:
    for line in lines:
        print(line)


def _print_json(value) -> None:
    print(json.dumps(value, ensure_ascii=False))


def _cache(root: Path):
    from aicad.cache import BuildCache

    return BuildCache.for_root(root) if (root / PROJECT_FILE).is_file() else None


def _build(args, name: str, **extra):
    """Validate the request, build its target and run the action on the
    result: `(result, output, root, params)`, or an exit code for a request
    `validate` refuses."""
    from aicad.project import build_file, resolve_target

    target, root = resolve_target(args.target, args.root)
    request = {"target": target, "overrides": dict(args.override) or None, "root": str(root),
               "debug": args.debug, **extra}
    if getattr(args, "level", None) is not None:  # check levels: the build's and the reads' --level
        request["level"] = args.level
    action = ACTIONS[name]
    try:
        params = validate(name, action, request)
    except WorkerError as err:
        print(f"aicad {name}: {err}", file=sys.stderr)
        return 2
    cache = _cache(root)
    result = build_file(target, overrides=params["overrides"], root=root, cache=cache, debug=args.debug,
                        checks=runs_checks(name, params), only=params.get("only"), skip=params.get("skip"),
                        level=run_level(name, params), spread=True, fail_fast=params.get("fail_fast", False),
                        on=params.get("on"))
    token = ACTION_CACHE.set(cache)  # X1: an exploded render's build orders replay from it
    try:
        out = run(action, result, params)
    finally:
        ACTION_CACHE.reset(token)
    if getattr(args, "trace", None) is not None:  # `to_dict()` only when traced
        try:
            reply = result.to_dict()
        except Exception:  # builtin-ok: the trace is never an error of the command (1e spec §2)
            reply = None
        _attach(args, result=reply, out=out, root=root)
    return result, out, root, params


def _finish(args, result, out: dict, root, lines) -> int:
    """Print an action's text and, when the build is not ok, the build's
    own text form after it; or its JSON, the output with the `build` block
    (`replies.build_summary`) next to it."""

    if args.json:
        _print_json({**out, "build": build_summary(result.to_dict())})
    else:
        _print(lines)
        if not result.ok:
            print(format_result(result, root=root))
    return 1 if ("error" in out or not result.ok) else 0


def _trace_call(args):
    """This command's trace (`aicad.trace`), or None when `AICAD_TRACE` is unset."""
    if not trace.enabled():
        return None
    command = args.command
    try:
        if command == "test":
            target = str(test_dir(args.root if args.root is not None else args.dir))
        elif command == "compare":
            files = list(args.files) + [o.file for o in args.option]
            target = files[0] if files else ""
        elif command == "catalog":
            target = " ".join(args.query)
        elif command == "skill":
            target = trace.skill_target(args.name, args.file, args.example)
        elif command == "card":
            target = args.name or ""
        else:
            target = getattr(args, "target", "")
        return trace.start("cli", command, target, dict(getattr(args, "override", None) or ()))
    except Exception:  # builtin-ok: the trace is never an error of the command (1e spec §2)
        return None


def _attach(args, **reply) -> None:
    """Hand a command's reply to its trace, when there is one."""
    call = getattr(args, "trace", None)
    if call is not None:
        call.attach(**reply)


def _traced(args) -> int:
    """Run the command, then append its trace record (when `AICAD_TRACE` is set)."""
    code = args.handler(args)
    call = getattr(args, "trace", None)
    if call is not None:
        call.finish(code)
    return code


def _out_dir(args, root: Path) -> Path:
    return Path(args.out).resolve() if args.out else root / "out"


CHECKS_HELP = ("run the model's checks too, as build does, and print the failures after the output (by default "
               "they do not run: only the geometry and the lints, and a cold build is mostly checks)")

ONLY_HELP = ("run only the checks (and card rules) whose names, or the functions that declared them (--only tip_ok "
             "keeps tip_ok(..., name=\"wood\")), start with one of these prefixes, comma-separated or repeated "
             "(--only cables_ok,turns); the build is partial: its counts line says N of M checks run, it is never ok, "
             "and it exits 3 when what ran passed. A prefix that starts no check's name nor function is refused "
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
LEVEL_HELP = ("the check level (aicad help levels): fast (the default) runs each check's cheap, coarse form; medium "
              "a closer one; heavy the exact, pedantic one (the full sweeps, build_order, the analyses), each check "
              "at its heaviest form at or below the level. A lower level may miss a problem, never invents one; "
              "the counts line says the level and the line under it what a heavier one would still check")
READ_LEVEL_HELP = "with --checks: the check level they run at (aicad help levels; default fast)"
ON_HELP = ("run only the checks declared on these parts and below, comma-separated or repeated paths, full or "
           "relative to the root (--on engine.lubrication); partial, as --only, which it narrows when both are "
           "given. A path that names no part is refused (unknown-path)")
FAIL_FAST_HELP = ("run the checks cheapest first (by their last measured seconds) and stop at the first that fails; "
                  "the build is partial, as with --only: its counts line says where it stopped and how many ran")
BRIEF_HELP = ("print only the counts line, the failures and the warnings, each in full (past 4 KB of rows, those alike "
              "but for a pattern index share one row, as without --brief; and the slowest-checks line of "
              "a long build): no part tree, info rows or skills and cards blocks; the exit code and --json are "
              "unchanged")
DEPTH_HELP = ("the levels of parts below the path to list (0: the node alone); a part cut off ends \"(+N parts below: "
              "inspect PATH)\". A tree over 9 KB pages by itself (M6c): patterns of alike parts collapse to a range "
              "(screws[0-119]), then it is depth-limited, its last line saying so; the JSON is never cut")
KINDS_HELP = ("what each part lists, comma-separated, any of part (its child parts), feature (and an assembly's cuts, "
              "meetings and kit calls), port, param (its params, kind and placement, process and material); default "
              "all")
NO_SKILLS_NOOP_HELP = "accepted on every command; this one prints no skills block, so it changes nothing"


def cmd_build(args) -> int:

    built = _build(args, "build", checks=args.checks, only=_prefixes(args.only), skip=_prefixes(args.skip),
                   on=_prefixes(args.on),
                   fail_fast=args.fail_fast)
    if isinstance(built, int):
        return built
    result, _, root, _ = built
    if args.json:
        _print_json(result.to_dict())
    elif args.brief:  # the counts line, the failures and the warnings, each in full: no tree, info or skills blocks
        print(format_result(result, root=root, passed=args.checks, brief=True))
    else:
        _print(short_tree(result.tree) if result.tree else [])
        print(format_result(result, root=root, passed=args.checks))
        if args.only:  # P4: `--only <kind>` prints `aicad analyse`'s tables, replayed from the facet store
            from aicad.analyse import scoped_tables

            _print(scoped_tables(result, _cache(root)))
        reply = result.to_dict()
        if not args.no_skills:  # D1: the cards block goes with it
            _print(skills_lines(reply["skills"]))
            _print(cards_lines(reply["cards"]))
    return 0 if result.ok else PARTIAL_EXIT if result.partial is not None and result.passed else 1


def cmd_inspect(args) -> int:
    """One path, or several from one build (each path's lines in order; exit 1 when any of them is an error)."""
    path = None if not args.path else args.path[0] if len(args.path) == 1 else list(args.path)
    extra = {k: v for k, v in (("depth", args.depth), ("kinds", args.kinds)) if v is not None}
    built = _build(args, "inspect", path=path, checks=args.checks, **extra)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    lines = error_text(out["error"]) if "error" in out else inspect_text(out, root)
    code = _finish(args, result, out, root, lines)
    return 1 if any("error" in item for item in out.get("results", ())) else code


def cmd_measure(args) -> int:
    """One expression, or several from one build (a line each; exit 1 when
    any of them is an error)."""
    expr = args.expr[0] if len(args.expr) == 1 else list(args.expr)
    built = _build(args, "measure", expr=expr, checks=args.checks)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    lines = error_text(out["error"], expr if isinstance(expr, str) else None) if "error" in out else measure_text(out)
    code = _finish(args, result, out, root, lines)
    return 1 if any("error" in item for item in out.get("results", ())) else code


def cmd_query(args) -> int:
    extra = {"selector": args.selector, "render": args.render, "view": args.view, "checks": args.checks}
    if args.size:
        extra["size"] = args.size
    built = _build(args, "query", **extra)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    if "error" in out:
        return _finish(args, result, out, root, error_text(out["error"], args.selector))
    lines = query_text(out)
    if "png" in out:
        path = _out_dir(args, root) / f"{part_path(result.tree, None)}-query-{args.view}.png"
        failed = write_png(out.pop("png"), path)
        if failed:
            out["error"] = {"code": "export-failed", "message": failed}
            return _finish(args, result, out, root, error_text(out["error"]))
        out["path"] = str(path)
        lines.append(f"wrote {path}")
    return _finish(args, result, out, root, lines)


def cmd_render(args) -> int:
    extra = {"part": args.part, "labels": args.labels, "checks": args.checks}
    for key in ("views", "size", "highlight"):
        if getattr(args, key):
            extra[key] = getattr(args, key)
    if args.section:
        extra["section"] = {**args.section, **({"flip": True} if args.flip else {})}
    if args.print_pose:
        extra["print_pose"] = True
    if args.field:
        extra["field"] = args.field
    if args.animate or args.camera:  # the folding chair: a motion's range as an animation
        extra.update({k: v for k, v in (("animate", args.animate), ("frames", args.frames), ("format", args.format),
                                        ("camera", args.camera)) if v})
    else:
        extra.update({k: v for k, v in (("frames", args.frames), ("format", args.format)) if v})  # refused
    if args.explode is not None:  # X1
        extra.update(explode=args.explode, explode_depth=args.explode_depth, steps=args.steps,
                     show_flexible=args.show_flexible)
    else:
        extra.update({k: v for k, v in (("explode_depth", args.explode_depth), ("steps", args.steps),
                                        ("show_flexible", args.show_flexible)) if v})  # the action refuses them
    built = _build(args, "render", **extra)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    if "error" in out:
        return _finish(args, result, out, root, error_text(out["error"]))
    out_dir, name, lines = _out_dir(args, root), part_path(result.tree, args.part), []
    for shown in out.get("animations", ()):
        path = out_dir / animation_file(name, shown["view"], shown["format"], shown["camera"])
        shown.pop("png")
        failed = write_png(shown.pop("data"), path)
        if failed:
            out = {"schema": out["schema"], "error": {"code": "export-failed", "message": failed}}
            return _finish(args, result, out, root, error_text(out["error"]))
        shown["path"] = str(path)
        lines.append(animation_text(shown, path))
    for view in out.get("views", ()):
        path = out_dir / render_file(name, view["view"], extra.get("section"), args.print_pose,
                                     args.explode is not None, args.field)
        failed = write_png(view.pop("png"), path)
        if failed:
            out = {"schema": out["schema"], "error": {"code": "export-failed", "message": failed}}
            return _finish(args, result, out, root, error_text(out["error"]))
        view["path"] = str(path)
        lines.append(f"{view['view']}  {view['width']}x{view['height']}  {path}")
        lines += legend_text(view["legend"], steps=args.steps)
    lines += not_exploded_text(out)
    return _finish(args, result, out, root, lines)


class _FormatAction(argparse._StoreAction):
    """`--format`: its metavar the core's formats and every kit's (`Process.exports`: `flat`), read when the help or a
    refusal is rendered (the kits load then), not while the parser is made (`listed`, set after `add_argument`)."""

    listed = False
    metavar = property(lambda self: "{" + ",".join((*EXPORT_FORMATS, *(_kit_formats() if self.listed else ("...",))))
                       + "}", lambda self, value: None)


def _kit_formats() -> tuple:
    from aicad.process import export_hooks

    return tuple(export_hooks())


def _export_format(value: str) -> str:
    """`--format`'s value: one of the core's formats or a process's (`aicad.process.export_hooks`, read only when the
    command runs: the registry loads the kits), refused as argparse refuses a choice."""
    every = (*EXPORT_FORMATS, *_kit_formats())
    if value not in every:
        raise argparse.ArgumentTypeError(f"invalid choice: {value!r} (choose from "
                                         f"{', '.join(repr(c) for c in every)})")
    return value


def cmd_export(args) -> int:
    built = _build(args, "export", format=args.format, part=args.part,
                   out_dir=str(Path(args.out).resolve()) if args.out else None, each=args.each, checks=args.checks)
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    lines = error_text(out["error"]) if "error" in out else export_text(out)
    return _finish(args, result, out, root, lines)


def cmd_drawing(args) -> int:
    """M9: the drawings written under `<out>/drawings/`, a line each with its other files and notes."""
    extra = {"part": args.part, "sheet": args.sheet, "scale": args.scale, "views": args.views,
             "sections": args.section or None, "details": args.detail or None, "formats": args.format,
             "out_dir": str(Path(args.out).resolve()) if args.out else None, "width": args.width,
             "checks": args.checks, "assembly": args.assembly, "wiring": args.wiring or None}
    built = _build(args, "drawing", **{k: v for k, v in extra.items() if v is not None})
    if isinstance(built, int):
        return built
    result, out, root, _ = built
    for d in out.get("drawings", ()):
        d.pop("png", None)  # written already; the JSON carries the paths
    lines = error_text(out["error"]) if "error" in out else drawing_text(out)
    return _finish(args, result, out, root, lines)


def _drawing_section(text: str) -> dict:
    from aicad.drawing.decl import SECTION_FORM, parse_section

    got = parse_section(text)
    if got is None:
        raise argparse.ArgumentTypeError(f"expected {SECTION_FORM}, got {text!r}")
    return got


def _drawing_detail(text: str) -> dict:
    from aicad.drawing.decl import DETAIL_FORM, parse_detail

    got = parse_detail(text)
    if got is None:
        raise argparse.ArgumentTypeError(f"expected {DETAIL_FORM}, got {text!r}")
    return got


def _formats(text: str) -> list[str]:
    formats = [f.strip().lower() for f in text.split(",") if f.strip()]
    if not formats or any(f not in ("svg", "pdf", "png", "dxf") for f in formats):
        raise argparse.ArgumentTypeError(f"expected any of svg, pdf, png and dxf, comma-separated, got {text!r}")
    return formats


def cmd_catalog(args) -> int:
    """The items a query finds (its words joined: `aicad catalog limit switch` needs no quotes); with none, the kinds
    (quick fix 8)."""
    if args.serve is not None:
        return _serve_catalog(args)
    out = run(ACTIONS["catalog"], {"query": " ".join(args.query) or None, "root": args.root, "origin": args.origin,
                                   "show": args.show, "sources": args.sources, "manage": _catalog_change(args)}, None)
    _attach(args, out=out)
    if args.json:
        _print_json(out)
    else:
        _print(error_text(out["error"]) if "error" in out else catalog_text(out))
    return 1 if "error" in out else 0


def _catalog_change(args) -> dict | None:
    """The change to the project's remote catalogs the flags ask for (`aicad.library.installs.manage`), or None."""
    if args.add_source:
        return {"op": "add_source", "name": args.add_source[0], "url": args.add_source[1],
                "token_env": args.token_env, "publish_token_env": args.publish_token_env}
    if args.remove_source:
        return {"op": "remove_source", "name": args.remove_source}
    if args.refresh is not None:
        return {"op": "refresh", "name": args.refresh or None}
    if args.install is not None:
        return {"op": "install", "spec": args.install} if args.install else {"op": "install_locked"}
    if args.update is not None:
        return {"op": "update", "spec": args.update or None}
    if args.uninstall:
        return {"op": "uninstall", "spec": args.uninstall}
    if args.publish:
        return {"op": "publish", "dir": args.publish, "to": args.to}
    return None


def _serve_catalog(args) -> int:
    """`aicad catalog --serve DIR`: serve an index folder until interrupted (tokens from --token-env and
    --publish-token-env; no publish token, no publishing)."""
    import os

    from aicad.library import remote

    tokens = {}
    for key, env in (("read_token", args.token_env), ("publish_token", args.publish_token_env)):
        if env and not os.environ.get(env):
            _print(f"error: ${env} is not set: it holds the token (the flag names the variable, never the token)")
            return 2
        tokens[key] = os.environ.get(env) if env else None
    server = remote.make_server(args.serve, host=args.host, port=args.port, **tokens)
    host, port = server.server_address[:2]
    _print(f"serving the catalog index {args.serve} at http://{host}:{port}/ (reading: "
           f"{'token' if tokens['read_token'] else 'open'}; publishing: "
           f"{'token' if tokens['publish_token'] else 'off'}); put it behind TLS beyond this machine; Ctrl-C stops")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def cmd_card(args) -> int:
    """The spec cards: the index, or the card NAME; `--json`
    their data. A name no card has is bad usage (2), its message naming the
    close matches; a card module that does not import is listed as broken in
    the index (0), and asking for it, or for a card that cannot be described,
    is 1."""
    out = run(ACTIONS["card"], {"name": args.name}, None)
    _attach(args, out=out)
    error = out.get("error")
    if args.json:
        _print_json(out)
    elif error is not None:
        print(f"aicad card: {error['message']}", file=sys.stderr)
    else:
        from aicad.cards import get_card

        print(card_text(get_card(args.name)) if args.name else card_index_text())
    if error is not None:
        return 2 if error["code"] == "unknown-card" else 1
    return 0


def cmd_test(args) -> int:
    if args.dir is not None and args.root is not None and test_dir(args.dir) != test_dir(args.root):
        print("aicad test: give the project as DIR or --root, not both", file=sys.stderr)
        return 2
    directory = test_dir(args.root if args.root is not None else args.dir)
    params = {"dir": str(directory), "debug": args.debug, "determinism": args.determinism, "checks": args.checks,
              "only": _prefixes(args.only), "skip": _prefixes(args.skip), "level": args.level}
    out = run(ACTIONS["test"], params, _cache(directory))
    _attach(args, out=out, root=directory)
    if args.json:
        _print_json(out)
    else:
        _print(error_text(out["error"]) if "error" in out else test_text(out, checks=args.checks))
    return 0 if out.get("ok") else PARTIAL_EXIT if (out.get("partial") or {}).get("passed") else 1


def _compare_option(text: str):
    from aicad.compare import OptionError, parse_option

    try:
        return parse_option(text)
    except OptionError as err:
        raise argparse.ArgumentTypeError(str(err)) from None


def cmd_compare(args) -> int:
    """`aicad compare`: each positional FILE is an option named
    after its stem, then each `--option` in order. Prints the table, the
    errors and failed checks, the differences and the files written; exits
    0 once the sheet is written, whatever the options' builds did; 2 for
    a request `compare` refuses (`bad-request`: fewer than two options, a
    name given twice); 1 for any other error (a sheet that cannot be
    written)."""
    from aicad.cache import BuildCache
    from aicad.compare import Option, sheet_text

    options = [Option(None, file, ()) for file in args.files] + list(args.option)
    params = {"options": [{"name": o.name, "file": o.file, "overrides": list(o.overrides)} for o in options],
              "root": args.root, "out": str(Path(args.out).resolve()) if args.out else None, "debug": args.debug}
    try:
        params = validate("compare", ACTIONS["compare"], params)
    except WorkerError as err:
        print(f"aicad compare: {err}", file=sys.stderr)
        return 2
    out = run(ACTIONS["compare"], params, BuildCache(None))
    _attach(args, out=out)
    if "error" in out:
        if args.json:
            _print_json(out)
        else:
            _print(error_text(out["error"]))
        return 2 if out["error"]["code"] == "bad-request" else 1
    out.pop("png")
    if args.json:
        _print_json(out)
    else:
        print(sheet_text(out["options"], out["differences"], out.get("difference_kinds")))
        _print(compare_files(out))
    return 0


def cmd_help(args) -> int:
    """A topic's page, or with none the index of topics (`aicad.help_pages.TOPICS`); an exported name's page
    (`aicad help mech.Swing`: `aicad.help_names`), a name nothing exports being bad usage (2), naming the close
    names; `--find WORD ...` the search over every page (`aicad.help_find`), which with a topic is bad usage. The
    project's own kits load first (`aicad.help_pages.load_project_kits`)."""
    from aicad.help_pages import help_index_text, load_project_kits, topic_text

    if (code := load_project_kits(args.root)) is not None:
        return code

    if args.find:
        if args.topic:
            print("aicad help: give a topic or --find, not both: aicad help --find WORD [WORD ...] searches every "
                  "page, the topics among them", file=sys.stderr)
            return 2
        from aicad.help_find import find, find_text

        print(find_text(find(args.find)))
    elif not args.topic:
        print(help_index_text())
    elif args.topic in topic_names():
        print(topic_text(args.topic))
    else:
        from aicad.help_names import UnknownNameError, name_text

        try:
            print(name_text(args.topic))
        except UnknownNameError as err:
            print(f"aicad help: {err}", file=sys.stderr)
            return 2
    return 0


GUIDE_DEPRECATED = "aicad guide is deprecated: use aicad skill (guides are removed in M3)"


def cmd_guide(args) -> int:
    """Reads the guides as a build's pointers do (a broken guide elsewhere is
    skipped; the index lists it as `skipped:`). An unknown name is bad usage
    (2); a named guide that does not load is 1. An `AICAD_GUIDE_DIRS` entry
    that is not a directory is a note on stderr. Deprecated (M2d, spec
    §3.7): it says so on stderr only, so its output still equals the
    `aicad://guides*` resources."""
    from aicad.guides import GuideError, UnknownGuideError, env_notes, guide_text, index_text

    print(GUIDE_DEPRECATED, file=sys.stderr)
    for note in env_notes():
        print(f"aicad guide: note: {note}", file=sys.stderr)
    try:
        text = guide_text(args.name) if args.name else index_text()
    except UnknownGuideError as err:
        print(f"aicad guide: {err}", file=sys.stderr)
        return 2
    except GuideError as err:
        print(f"aicad guide: {err}", file=sys.stderr)
        return 1
    print(text)
    return 0


def cmd_skill(args) -> int:
    """The skills (M2d): the index; a skill's `SKILL.md`; one of its
    resources (`aicad skill NAME resources/decisions.md`, or just the file
    name); its example project (`--example`). Reads them as a build's
    pointers do. A skill, resource or example that does not exist is bad
    usage (2); a skill that does not load is 1. An `AICAD_SKILL_DIRS` entry
    that is not a directory is a note on stderr."""
    from aicad.skills import SkillError, UnknownSkillError, env_notes, example_text, index_text, resource_text, \
        skill_text

    for note in env_notes():
        print(f"aicad skill: note: {note}", file=sys.stderr)
    if not args.name and (args.file or args.example):
        print("aicad skill: name a skill (aicad skill lists them)", file=sys.stderr)
        return 2
    if args.file and args.example:
        print("aicad skill: give a resource FILE or --example, not both", file=sys.stderr)
        return 2
    try:
        if not args.name:
            text = index_text()
        elif args.example:
            text = example_text(args.name)
        elif args.file:
            text = resource_text(args.name, args.file)
        else:
            text = skill_text(args.name)
    except UnknownSkillError as err:
        print(f"aicad skill: {err}", file=sys.stderr)
        return 2
    except SkillError as err:
        print(f"aicad skill: {err}", file=sys.stderr)
        return 1
    print(text)
    return 0


def _store_line(name: str, entries: int, size: int, cap: int) -> str:
    from aicad.store_gc import format_size

    return f"{name}: {entries:,} entries, {format_size(size)}, cap {format_size(cap)}"


def _store_json(dir, entries: int, size: int, cap: int, done=None) -> dict:
    out = {"dir": str(dir), "entries": entries, "bytes": size, "cap": cap}
    if done is not None:
        out |= {"removed": done.removed, "removed_bytes": done.removed_bytes, "tmp_removed": done.tmp_removed}
    return out


def _done_text(name: str, done, verb: str) -> str:
    from aicad.store_gc import format_size

    if not done.removed:
        return f"{name}: {verb} nothing"
    return f"{name}: {verb} {done.removed:,} entries ({format_size(done.removed_bytes)})"


def cmd_cache(args) -> int:
    """`aicad cache` (M6c spec §8): the project's build cache (`<root>/.aicad/cache`), its facet store
    (`<root>/.aicad/facets`, the analyses solved: analysis layer P4) and the solve store, a line each: entries, size
    and cap (the facet store shares the build cache's: one collection covers both). `--gc` collects them now (the
    least recently used, down to 80% of the cap, when over it, and stale `*.tmp` files); `--clear` empties the
    project's cache and facet store and keeps the solve store, which every project shares. A bad
    `$AICAD_CACHE_MAX` or `[cache] max_size` is bad usage (2)."""
    from aicad.cache import SUFFIX, BuildCache
    from aicad.kernel import solve_store
    from aicad.store_gc import ENV, SizeError, env_cap, scan

    root = Path(args.root).resolve() if args.root is not None else find_root(Path.cwd())
    project = (root / PROJECT_FILE).is_file()
    try:
        env_cap()
        cap = cache_max_size(root, strict=True) if project else None
    except SizeError as err:
        print(f"aicad cache: ${ENV}: {err}", file=sys.stderr)
        return 2
    except ProfileError as err:
        print(f"aicad cache: {err.source}: {err.path}: {err}", file=sys.stderr)
        return 2
    cache = BuildCache(root / ".aicad" / "cache", max_size=cap) if project else None
    store = solve_store.store_dir()
    name = f"solve store ({store})"
    lines, out = [], {"schema": 1, "root": str(root), "cache": None}
    done = None
    if cache is None:
        lines.append(f"{root}: not a project (no {PROJECT_FILE}), so no build cache")
    else:
        if args.clear:
            done = cache.clear()
            lines.append(_done_text(".aicad/cache", done, "cleared"))
        elif args.gc:  # the cache and its facet store, under their one cap (`BuildCache.gc_scope`)
            done = cache.collect()
            lines.append(_done_text(".aicad/cache and .aicad/facets", done, "collected"))
        found = scan([cache.dir], SUFFIX)
        lines.append(_store_line(".aicad/cache", len(found.entries), found.bytes, cache.cap))
        out["cache"] = _store_json(cache.dir, len(found.entries), found.bytes, cache.cap, done)
        # P4: the facet store (`aicad.analysis.store`), the project's solved analyses, under the cache's one cap
        from aicad.analysis.kernel import stored

        facets, did = stored.facet_dir(cache), None
        if args.clear:
            did = stored.clear(facets)
            lines.append(_done_text(".aicad/facets", did, "cleared"))
        found = stored.info(facets)
        lines.append(_store_line(".aicad/facets", len(found.entries), found.bytes, cache.cap)
                     + " (shared with .aicad/cache)")
        out["facets"] = _store_json(facets, len(found.entries), found.bytes, cache.cap, did) | {"cap_shared": "cache"}
    solved = None
    if args.gc:
        solved = solve_store.collect()
        lines.append(_done_text(name, solved, "collected"))
    found = solve_store.info()
    lines.append(_store_line(name, len(found.entries), found.bytes, solve_store.cap())
                 + ("; kept: every project shares it" if args.clear else ""))
    out["solve_store"] = _store_json(store, len(found.entries), found.bytes, solve_store.cap(), solved)
    if args.json:
        _print_json(out)
    else:
        _print(lines)
    return 0


def cmd_sim(args) -> int:
    """Simulation mode: the sweep's table, then the files written (`<out>/sim/<part>-<key>.csv`, `.json`, `.svg`,
    `.png`); exit 1 when a step's build, a probe or a measure failed (a check failing at a step is a reading, not a
    failure: the chart and the table mark it)."""
    from aicad.project import resolve_target
    from aicad.sim import chart
    from aicad.sim.sweep import SweepError, csv_text, file_stem, parse_range, run, table_lines, to_dict

    try:
        sweep = parse_range(args.sweep, args.steps)
    except SweepError as err:
        print(f"aicad sim: {err.message}", file=sys.stderr)
        return 2
    target, root = resolve_target(args.target, args.root)
    overrides = dict(args.override)
    if sweep.key in overrides:
        print(f"aicad sim: {sweep.key} is both swept and overridden (-o {sweep.key}=...); drop the -o", file=sys.stderr)
        return 2

    def progress(k, n, step):
        if not args.json:
            said = f"{len(step.errors)} error(s)" if step.errors else "ok" if step.ok is not False else (
                f"{len(step.failed)} check(s) fail")
            print(f"step {k + 1}/{n}  {sweep.key}={step.text}  {step.seconds:.1f}s  {said}", file=sys.stderr)

    out = run(target, root, sweep, overrides=overrides, cache=_cache(root), checks=args.checks,
              only=_prefixes(args.probe), measures=args.measure, debug=args.debug, progress=progress)
    reply = to_dict(out)
    part = Path(target.partition(":")[0]).stem
    stem = file_stem(part, sweep.key)
    directory = _out_dir(args, root) / "sim"
    written = []
    try:
        directory.mkdir(parents=True, exist_ok=True)
        title = f"{part}: {len(out['series'])} reading(s) over {sweep.key}"
        files = {"csv": csv_text(out), "json": json.dumps(reply, indent=1) + "\n"}
        if not args.no_chart:
            files["svg"] = chart.svg(out, title)
        for ext, text in files.items():
            path = directory / f"{stem}.{ext}"
            path.write_text(text, encoding="utf-8")
            written.append(path)
        if not args.no_chart:
            path = directory / f"{stem}.png"
            path.write_bytes(chart.png(out, title))
            written.append(path)
    except OSError as err:
        print(f"aicad sim: cannot write under {directory}: {err.strerror or err}", file=sys.stderr)
        return 1
    reply["files"] = [str(p) for p in written]
    failed = [st for st in out["steps"] if st.errors]
    if args.json:
        _print_json(reply)
    else:
        _print(table_lines(out))
        if not out["series"]:
            print("no probes read: give the parts probes() (aicad help sim), or --measure an expression")
        for st in failed:
            for e in st.errors[:3]:
                print(f"{sweep.key}={st.text}: {e['code']}: {e['message']}")
            if len(st.errors) > 3:
                print(f"{sweep.key}={st.text}: (+{len(st.errors) - 3} more errors in the JSON)")
        for p in written:
            print(f"wrote {p}")
    return 1 if failed else 0


def cmd_analyse(args) -> int:
    """The analysis layer's facets as tables, and its deferred checks' lines (`aicad.analyse`); exit 1 when the build
    failed or an analysis's check failed."""
    from aicad.analyse import analyse, resolved, text_lines, to_dict

    facets = [f for group in args.facet for f in group]
    known = analysis_tables()
    bad = [f for f in facets if f not in known]
    if bad:
        print(f"aicad analyse: no facet {', '.join(bad)}: one of {', '.join(known)} (aicad help analyses)",
              file=sys.stderr)
        return 2
    target, root = resolved(args.target, args.root)
    out = analyse(target, root, overrides=dict(args.override), cache=_cache(root), debug=args.debug)
    if args.json:
        _print_json(to_dict(out))
    else:
        _print(text_lines(out, facets, every=args.all, why=args.why))
    return 1 if out.errors or any(not r.passed for r in out.results) else 0


def cmd_mcp_serve(args) -> int:
    try:
        import mcp  # noqa: F401
    except ImportError:
        print(MCP_MISSING, file=sys.stderr)
        return 2
    try:
        from aicad.mcp_server import serve_stdio
    except ImportError as err:
        print(f"aicad mcp serve: the MCP server is not available ({err})", file=sys.stderr)
        return 2
    return serve_stdio() or 0


# --- the parser -------------------------------------------------------------------------------------


# help text read from the analysis kits' registry, filled in only when help is printed (`_Help`), so building the
# parser imports no kit
_LAZY = {
    "<<topics>>": lambda: "; ".join(f"'{name}' {summary}" for name, _, summary in TOPICS),
    "<<topic names>>": lambda: ", ".join(topic_names()),
    "<<facets>>": lambda: ", ".join(f"{name} (the default)" if t.default else name
                                    for name, t in analysis_tables().items()),
}


def _filled(text: str, escape: bool = False) -> str:
    for marker, make in _LAZY.items():
        if marker in text:
            made = make()
            text = text.replace(marker, made.replace("%", "%%") if escape else made)
    return text


class _Help(argparse.HelpFormatter):
    """The parser's help, its registry-read words filled in as it prints (`_LAZY`)."""

    def _get_help_string(self, action):
        return _filled(super()._get_help_string(action), escape=True)

    def _format_text(self, text):
        return super()._format_text(_filled(text, escape="%(prog)" in text))


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="aicad", description="AI-native parametric CAD: build, inspect and test "
                                  "part files. Images and exports go to <root>/out/.", formatter_class=_Help)
    sub = top.add_subparsers(dest="command", required=True, metavar="COMMAND")

    output = argparse.ArgumentParser(add_help=False)
    output.add_argument("--json", action="store_true", help="print the structured reply (schema 1)")

    builds = argparse.ArgumentParser(add_help=False, parents=[output])
    builds.add_argument("target", help="a part file, relative to --root (else, or when --root holds no such "
                        "file, to the working directory): parts/enclosure.py, or parts/enclosure.py:Lid")
    builds.add_argument("-o", "--override", action="append", default=[], type=parse_override, metavar="KEY=VALUE",
                        help="override a parameter, e.g. wall=3mm or enclosure.lid.thickness=2mm (repeatable); "
                        "a length takes mm, cm, m, um or in (slat_t=1.5in, length=3.6m), an angle deg (a bare number is refused)")
    builds.add_argument("--root", help="the project root (default: the nearest directory holding project.toml)")
    builds.add_argument("--debug", action="store_true", help="show the exception chain under each error")

    limit = argparse.ArgumentParser(add_help=False)
    limit.add_argument("--timeout", type=_timeout, metavar="SECONDS",
                       help=f"stop a build the kernel has not finished in this long: kernel-timeout, exit 1 "
                       f"(default: ${TIMEOUT_ENV}, else {DEFAULT_TIMEOUT:g}s; 0 for no limit)")

    writes = argparse.ArgumentParser(add_help=False)
    writes.add_argument("--out", metavar="DIR", help="where files are written (default: <root>/out)")

    def add(name, handler, help, parents):
        cmd = sub.add_parser(name, help=help, description=help, parents=parents, formatter_class=_Help)
        cmd.set_defaults(handler=handler)
        return cmd

    cmd = add("build", cmd_build, "build a part file: a short part tree, then the counts line, the failures and "
              "the diagnostics", [builds, limit])
    cmd.add_argument("--checks", action="store_true", help="also list the passing checks (by default they are only "
                     "counted)")
    cmd.add_argument("--no-skills", action="store_true", help=NO_SKILLS_HELP)
    cmd.add_argument("--brief", action="store_true", help=BRIEF_HELP)
    cmd.add_argument("--only", action="append", default=[], type=parse_prefixes, metavar="PREFIX,...", help=ONLY_HELP)
    cmd.add_argument("--skip", action="append", default=[], type=parse_prefixes, metavar="PREFIX,...", help=SKIP_HELP)
    cmd.add_argument("--fail-fast", action="store_true", help=FAIL_FAST_HELP)
    cmd.add_argument("--level", choices=LEVEL_NAMES, default="fast", help=LEVEL_HELP)
    cmd.add_argument("--on", action="append", default=[], type=parse_prefixes, metavar="PATH,...", help=ON_HELP)

    cmd = add("inspect", cmd_inspect, "the part tree, or the part, feature, port or face at PATH (several PATHs "
              "inspect from one build, in order)", [builds, limit])
    cmd.add_argument("path", nargs="*", help="a dotted path, full or relative to the root part")
    cmd.add_argument("--checks", action=argparse.BooleanOptionalAction, help=CHECKS_HELP)
    cmd.add_argument("--level", choices=LEVEL_NAMES, help=READ_LEVEL_HELP)
    cmd.add_argument("--depth", type=parse_depth, metavar="N", help=DEPTH_HELP)
    cmd.add_argument("--kinds", type=parse_kinds, metavar="KIND,...", help=KINDS_HELP)

    cmd = add("measure", cmd_measure, "measure one or more expressions from one build, a line each: a path's "
              "property (enclosure.lid.volume, .area, .center (the centroid of the faces as cut), .bbox_center, "
              ".normal, .diameter, .axis, .count, .bbox, .mass) or a function: distance(a, b) (the nearest "
              "distance between two parts or faces, naming the face each nearest point lies on: what a gap() check "
              "reads), angle(a, b), bbox(x), volume(x), area(x), mass(x); a feature or pattern instance measures "
              "as its faces, and a face split by later cuts as its pieces (the reply says so); the checks do not "
              "run unless --checks", [builds, limit])
    cmd.add_argument("expr", nargs="+", help="an expression; several are measured from one build")
    cmd.add_argument("--checks", action=argparse.BooleanOptionalAction, help=CHECKS_HELP)
    cmd.add_argument("--level", choices=LEVEL_NAMES, help=READ_LEVEL_HELP)

    cmd = add("query", cmd_query, "the faces a selector matches, e.g. faces(enclosure.lid, normal=+z)",
              [builds, limit, writes])
    cmd.add_argument("selector")
    cmd.add_argument("--render", action="store_true", help="also write a PNG with the faces highlighted")
    cmd.add_argument("--view", default="iso", help="the view of --render (default: iso)")
    cmd.add_argument("--size", type=parse_size, metavar="WxH", help="image size in pixels (default: 800x600)")
    cmd.add_argument("--checks", action=argparse.BooleanOptionalAction, help=CHECKS_HELP)
    cmd.add_argument("--level", choices=LEVEL_NAMES, help=READ_LEVEL_HELP)

    cmd = add("render", cmd_render, "render PNGs (default views: iso, front, top), written as <part>-<view>.png; "
              "a section as <part>-<view>-section-<plane>[-<offset>mm][-flip].png (-5mm as m5mm), so the plain views "
              "are kept",
              [builds, limit, writes])
    cmd.add_argument("--views", type=_views, metavar="V1,V2",
                     help="iso (from +x+y+z), front (looking along +y), back, left, right, top (looking down), "
                     "bottom (looking up); along+x ... along-z (looking along that axis); from+x-y+z (an iso from "
                     "that corner, any signs: from+x-y+z sees the front, from+x-y-z the underside)")
    cmd.add_argument("--part", help="render this part's subtree only: its path, full or relative to the root part")
    cmd.add_argument("--size", type=parse_size, metavar="WxH", help="image size in pixels (default: 800x600)")
    cmd.add_argument("--highlight", action="append", metavar="PATH",
                     help="draw these faces red: a dotted path, full or relative to the root part (repeatable; "
                     "'diagnostics' alone for the build's findings, which runs the checks unless --no-checks)")
    cmd.add_argument("--labels", action="store_true", help="number the faces and print the legend")
    cmd.add_argument("--section", type=parse_section, metavar="PLANE[:OFFSET]",
                     help="cut with a plane at OFFSET mm along its normal (default 0): xy (normal z, a "
                     "horizontal cut), yz (normal x), xz (normal y), e.g. xz:5; each view removes the half on "
                     "its side, so the cut face faces the camera (a view along the plane, top of an xz section, "
                     "keeps the - side); a plane that misses every body is refused")
    cmd.add_argument("--flip", action="store_true", help="with --section, remove the other half: the camera sees "
                     "the outside of the half nearer it")
    cmd.add_argument("--print", dest="print_pose", action="store_true",
                     help="render --part's own body in its print pose, as export --each writes it (its "
                     "print_direction up, on z = 0), as <part>-print-<view>.png; a machined (cnc) part has none")
    cmd.add_argument("--explode", nargs="?", const=1.0, type=float, metavar="FACTOR",
                     help="an exploded view (X1), written as <part>-explode-<view>.png: each part pulled off along "
                     "the way its verified build order took it off, its sub-assemblies' parts within them; FACTOR "
                     "(default 1) scales every distance, 0 moves nothing. It reads the build orders (run after the "
                     "build when it ran none, through the check cache, as --only build_order does); what it leaves "
                     "in place (no build order, no way off, a cable or belt) is listed after the paths. Not with "
                     "--section or --print, nor --highlight unless FACTOR is 0. Put the target before a bare "
                     "--explode, or give FACTOR")
    cmd.add_argument("--explode-depth", type=int, metavar="N",
                     help="with --explode, pull apart N levels of sub-assemblies (default: all); deeper ones move whole")
    cmd.add_argument("--steps", action="store_true",
                     help="with --explode, number each moved part by its build step (2.3: step 3 of step 2's "
                     "sub-assembly) and print the legend: N  <part>  off along +z, 16mm; not with --labels")
    cmd.add_argument("--show-flexible", action="store_true",
                     help="with --explode, draw the cables and belts (hidden by default), riding with their assembly")
    cmd.add_argument("--animate", metavar="MOTION",
                     help="an animation a view, <part>-animate-<view>.gif: the build moved through a motion's whole "
                     "range and back (a motion port's path from the root: fold, x.travel; several comma-separated "
                     "move together), each frame the solids moved, nothing rebuilt or checked, the pose written in "
                     "the frame; cables and belts stay as built. Only with --views, --size, --frames, --format and "
                     "--camera")
    cmd.add_argument("--frames", type=int, metavar="N", help="with --animate, the poses one way (default 24)")
    cmd.add_argument("--format", choices=("gif", "webp", "mp4", "webm"),
                     help="with --animate or --camera, the file: gif (default), webp (smaller), mp4 (H.264) or webm "
                     "(VP9); mp4 and webm need ffmpeg (AICAD_FFMPEG, the PATH, or imageio-ffmpeg)")
    cmd.add_argument("--camera", metavar="PATH",
                     help="move the camera while it plays: orbit (one turn about z from each view), or views to move "
                     "between and back (iso,front,top: one animation, <part>-animate-iso-front-top.gif); without "
                     "--animate it turns the build as built")
    cmd.add_argument("--field", metavar="NAME",
                     help="colour the parts by a field the model solves, with a colour bar: stress (MPa) or "
                     "deflection (mm) of a flex kit mechanism at the pose it is built in (-o travel=...); other parts "
                     "faded. Not with --explode, --labels or --print")
    cmd.add_argument("--checks", action=argparse.BooleanOptionalAction, help=CHECKS_HELP)
    cmd.add_argument("--level", choices=LEVEL_NAMES, help=READ_LEVEL_HELP)

    cmd = add("export", cmd_export, "write STL, 3MF or STEP to <root>/out, the cables' cut list and harness, or the "
              "fab pack", [builds, limit, writes])
    formats = cmd.add_argument("--format", required=True, type=_export_format, action=_FormatAction,
                     help="the core's formats and each kit's process's own (aicad help <kit>). step: an assembly's is structured, a product per part class and an instance per "
                     "placement (a part's is flat). cables: <out>/cables/<root>.cuts.tsv and <root>.harness.yml (WireViz), and "
                     "<root>.power.tsv where the model has a supply, <root>.wiring.md where its cables land on pins, from cables_ok's and electrics_ok's records; wireviz runs on the harness when it is on PATH. fab: <out>/fab/, the BOM, "
                     "one file per made part in its shop frame, the assembly STEP, hole tables, cut list and "
                     "verified build order, with README.md and GAPS.md (aicad help fab). flat: <out>/flat/, each sheet-metal part's "
                     "flat pattern as DXF (1:1 mm: the cut, bend lines and notes, louvres) and SVG, and flat.md, its "
                     "bend table")
    formats.listed = True  # from here its metavar lists the registered kits' formats too
    cmd.add_argument("--checks", action=argparse.BooleanOptionalAction,
                     help="run the model's checks (the default): --no-checks skips them for stl, 3mf or step (a "
                     "large model's checks are most of its build); --format cables and fab refuse it")
    cmd.add_argument("--level", choices=LEVEL_NAMES, help="the check level its checks run at (aicad help levels; "
                     "default fast); --format fab runs heavy whatever is given, so a pack never ships on a coarse "
                     "pass")
    cmd.add_argument("--part", help="export this part's subtree only: its path, full or relative to the root part")
    cmd.add_argument("--each", action="store_true", help="one file per part with a body, each in its print pose "
                     "(print_direction up, its lowest point on z = 0, centred), under <out>/print/; a machined part "
                     "(process cnc) is its STEP as modelled, in its own axes, under <out>/machine/, whatever the "
                     "format; alike pattern instances are one file; a bought-in part (process none) beside parts "
                     "that are made is skipped")

    cmd = add("drawing", cmd_drawing, "drawings of the made parts (M9): ISO views in each part's shop frame, "
              "sections and details, a title block, written as <out>/drawings/<id>-<part>.svg, .pdf and .png (named "
              "by BOM id, as the fab pack names part files); without --part, one per made part (aicad help drawing)",
              [builds, limit, writes])
    cmd.add_argument("--part", help="draw this made part only: its path, full or relative to the root part (a "
                     "bought part, an assembly or a tool is refused, the made parts listed)")
    cmd.add_argument("--sheet", choices=("A4", "A3", "A2"), help="the sheet (default: the smallest that holds the "
                     "views at 1:2 or larger, else at 1:5 or larger, else A2)")
    cmd.add_argument("--scale", help="an ISO 5455 scale, e.g. 1:2, 2:1 or 0.5 (default: the largest that fits)")
    cmd.add_argument("--views", type=_views, metavar="V1,V2", help="front, top, right, left, back, bottom, iso "
                     "(default: front, top, right and iso; a plate leaves right out when it shows nothing new)")
    cmd.add_argument("--section", action="append", type=_drawing_section, metavar="A:x=80[:VIEW]",
                     help="a section A-A on the plane x, y or z of the part's own axes at that offset (mm, in the "
                     "part's own coordinates, as its model reads), turned into its shop frame; its cut line on VIEW "
                     "(a shop-frame view, default front, which must see the plane edge on); repeatable; needs --part "
                     "when the model has several made parts")
    cmd.add_argument("--detail", action="append", type=_drawing_detail, metavar="B:X,Y:R:SCALE[:VIEW]",
                     help="a detail B of VIEW (default top) about (X, Y) in that view (mm) of radius R, drawn at "
                     "SCALE (ISO 5455, larger than the sheet's: 5 for 5:1); repeatable")
    cmd.add_argument("--format", type=_formats, metavar="svg,pdf,png,dxf", help="the files to write (default the "
                     "profile's [drawing] formats, else svg, pdf and png; dxf: the views at 1:1 in model mm)")
    cmd.add_argument("--assembly", nargs="?", const=True, metavar="PATH", help="the assembly drawing instead (M9c): "
                     "the root's, or the assembly at PATH's, in iso with a balloon on each BOM row in view and the "
                     "BOM table, written as <out>/drawings/assembly.pdf (a page a sheet), .svg and .png "
                     "(assembly-2.svg for sheet 2); takes no --part, --views, --section or --detail")
    cmd.add_argument("--wiring", action="store_true", help="the wiring diagram instead (W5): each part with a "
                     "landed port a box of its pins, each pin labelled with where its cores land, each cable a line, "
                     "in columns by circuit stage, on A3 sheets, written as <out>/drawings/wiring.pdf (a page a "
                     "sheet), .svg and .png (wiring-2.svg for sheet 2); takes no --part, --views, --section, "
                     "--detail, --scale or --assembly")
    cmd.add_argument("--width", type=int, metavar="PX", help="the PNG's width in pixels (default: 1600 for A3, "
                     "scaled for the others)")
    cmd.add_argument("--checks", action=argparse.BooleanOptionalAction, help=CHECKS_HELP)
    cmd.add_argument("--level", choices=LEVEL_NAMES, help=READ_LEVEL_HELP)

    cmd = add("sim", cmd_sim, "simulation mode: step one param over a range (a pose, a load, a size), build the model "
              "at each step and read its probes (each part's probes(): sim.probe(name, value)) and any measure "
              "expressions; writes <out>/sim/<part>-<key>.csv, .json and a chart (.svg, .png: a panel per unit). "
              "Quasi-static: each step is a solved state, no time-stepping", [builds, limit, writes])
    cmd.add_argument("--sweep", required=True, metavar="KEY=START..STOP",
                     help="the param to step: KEY=START..STOP, --steps values both ends included (inlet=3bar..8bar, "
                     "travel=-2.4mm..2.4mm), or KEY=V1,V2,... (inlet=3bar,5bar,8bar; bolt=M3,M4,M5); KEY as -o takes it")
    cmd.add_argument("--steps", type=int, metavar="N", help="the values a START..STOP range takes (default 11)")
    cmd.add_argument("--probe", action="append", default=[], type=parse_prefixes, metavar="PREFIX,...",
                     help="keep only the probes whose names start with one of these prefixes (default: every probe)")
    cmd.add_argument("--measure", action="append", default=[], metavar="EXPR",
                     help="also read an aicad measure expression at each step, one number with a unit "
                     "(distance(a, b), volume(x), x.mass); repeatable")
    cmd.add_argument("--checks", action="store_true", help="run the model's checks at every step too: a step whose "
                     "checks fail is shaded on the chart and counted in the table (slower: a cold build is mostly "
                     "checks)")
    cmd.add_argument("--no-chart", action="store_true", help="write the CSV and JSON only")

    cmd = add("analyse", cmd_analyse, "the analysis layer (aicad help analyses): build the model, run its deferred "
              "analyses (each analysis kit's) and their checks, and print each facet asked for as a short table "
              "(a scoped analysis's per assembly it ran on, with bands)", [builds, limit])
    cmd.add_argument("--facet", action="append", default=[], type=parse_prefixes, metavar="NAME,...",
                     help="the facets to print: <<facets>>")
    cmd.add_argument("--why", metavar="PATH", help="the provenance of one part's or cable's values (its path below "
                     "the root): each facet's value, how it was found and what was assumed")
    cmd.add_argument("--all", action="store_true", help="list every row (a table pages after 20, and most leave "
                     "out the rows at 0)")

    cmd = add("compare", cmd_compare, "build two or more options (files, or one file under different -o "
              "overrides) and write one comparison sheet: the iso renders side by side, size, mass, part count, "
              "checks and lints, and what differs; an option that runs out of --timeout ends the whole comparison",
              [output, limit, writes])
    cmd.add_argument("files", nargs="*", metavar="FILE", help="a part file, an option named after its stem "
                     "(parts/box.py, or parts/box.py:Box)")
    cmd.add_argument("--option", action="append", default=[], type=_compare_option,
                     metavar="\"NAME FILE [-o K=V ...]\"",
                     help="an option: a name, a part file and its overrides, in one quoted string "
                     "(repeatable), e.g. --option \"thick parts/box.py -o wall=3mm\". -o overrides only "
                     "Length and Angle params (a length in mm, cm, m, um or in, as -o wall=0.125in; an angle in deg; "
                     "and a catalog type by name, -o bolt=M4): a plain attribute "
                     "(corner=finger) is unknown-param, and a feature sized to 0mm is no-effect. A different "
                     "structure (a finger joint or a rebate) is a subclass in a second file, given as another "
                     "FILE or --option; keep one that cannot build out of parts/, since aicad test builds "
                     "every file there")
    cmd.add_argument("--root", help="the project root (default: the nearest directory holding project.toml)")
    cmd.add_argument("--debug", action="store_true", help="show the exception chain under each error")

    cmd = add("catalog", cmd_catalog, "hardware dimensions and hole sizes, e.g. M3, 608; with no query, the kinds, "
              "each with its count and a query to try", [output])
    cmd.add_argument("query", nargs="*", help="a size, a name or a kind (M3, 608, lm8uu, drag chain, drag_chain); "
                     "several words are one query")
    cmd.add_argument("--root", help="the project whose profile sets the fits and whose own parts are searched "
                     "(default: the working directory)")
    cmd.add_argument("--origin", choices=("builtin", "local", "remote"), help="only the parts catalog's entries of "
                     "this origin: builtin (aicad's and its kits'), local (your project's own part classes), remote "
                     "(the packages of the indexes catalog.toml lists)")
    cmd.add_argument("--show", metavar="NAME", help="one parts catalog entry (a name or an id): its params with their "
                     "defaults, its file and the line that uses it")
    cmd.add_argument("--sources", action="store_true", help="the parts catalog's sources, each with its count")
    remote = cmd.add_argument_group("remote catalogs (a package index of versioned parts; aicad help catalog)")
    remote.add_argument("--add-source", nargs=2, metavar=("NAME", "URL"), help="add a package index to catalog.toml: "
                        "an https:// URL, a file:// URL or a folder")
    remote.add_argument("--token-env", metavar="VAR", help="with --add-source or --serve: the environment variable "
                        "holding the reader's token (the name, never the token)")
    remote.add_argument("--publish-token-env", metavar="VAR", help="with --add-source or --serve: the variable "
                        "holding the publisher's token")
    remote.add_argument("--remove-source", metavar="NAME", help="take a source out of catalog.toml")
    remote.add_argument("--refresh", nargs="?", const="", metavar="NAME", help="fetch the sources' indexes (or "
                        "NAME's), so a query finds their parts")
    remote.add_argument("--install", nargs="?", const="", metavar="SOURCE/PKG[@VER]", help="install a release and "
                        "lock it in catalog.lock (no version: the latest); alone, install every locked release")
    remote.add_argument("--update", nargs="?", const="", metavar="SOURCE/PKG", help="install the latest version of "
                        "each locked package (or PKG's) beside those locked")
    remote.add_argument("--uninstall", metavar="SOURCE/PKG[@VER]", help="drop a release from catalog.lock")
    remote.add_argument("--publish", metavar="DIR", help="publish a package folder (__init__.py declaring "
                        "__version__) as a frozen release, --to a source or an index folder")
    remote.add_argument("--to", metavar="SOURCE|DIR", help="where --publish puts the release")
    remote.add_argument("--serve", metavar="DIR", help="serve an index folder over HTTP (tests, small teams)")
    remote.add_argument("--host", default="127.0.0.1", help="with --serve (default 127.0.0.1)")
    remote.add_argument("--port", type=int, default=8765, help="with --serve (default 8765)")

    cmd = add("card", cmd_card, "the spec cards (VESA, NEMA, ...): their index, or the card NAME with its specs, "
              "their helpers (the methods that make holes and outlines), values and their sources, roles, rules and "
              "conventions; follow one with self.follows(spec, ...)", [output])
    cmd.add_argument("name", nargs="?", help="a card's name (aicad card lists them)")

    cmd = add("test", cmd_test, "build every parts/*.py main part (CI: exits 1 on any failure; --timeout "
              "bounds each part file)", [output, limit])
    cmd.add_argument("dir", nargs="?", help="the project root (default: the working directory's project)")
    cmd.add_argument("--root", help="the project root, as DIR (either one)")
    cmd.add_argument("--determinism", action="store_true", help="also check that each part builds the same twice")
    cmd.add_argument("--debug", action="store_true", help="show the exception chain under each error")
    cmd.add_argument("--checks", action="store_true", help="also list the passing checks (by default they are only "
                     "counted)")
    cmd.add_argument("--no-skills", action="store_true", help=NO_SKILLS_HELP)
    cmd.add_argument("--only", action="append", default=[], type=parse_prefixes, metavar="PREFIX,...",
                     help=TEST_ONLY_HELP)
    cmd.add_argument("--skip", action="append", default=[], type=parse_prefixes, metavar="PREFIX,...", help=SKIP_HELP)
    cmd.add_argument("--level", choices=LEVEL_NAMES, default="fast", help=LEVEL_HELP)

    cmd = add("help", cmd_help, "reference text: with no topic, the topics a line each; <<topics>>"
              + "; or an exported name (mech.Swing, BallBearingSpec, Source): its signature, docstring and fields",
              [])
    cmd.add_argument("topic", nargs="?", metavar="TOPIC|NAME",
                     help="a topic (aicad help alone lists them: <<topic names>>), or an exported "
                     "name, as a part file writes it: mech.Swing, BallBearingSpec, mech.NEMA17, hole.bore")
    cmd.add_argument("--find", nargs="+", metavar="WORD", help="search every help topic, every exported name's page, "
                     "docs/guide, the skills and their resources and the examples' docstrings: source:line hits, "
                     "best first (the lines near all the words first)")
    cmd.add_argument("--root", help="the project whose own kits the pages show too (default: the nearest one)")

    cmd = add("skill", cmd_skill, "the skills: their index, a skill's SKILL.md, one of its resources, or its "
              "example project", [])
    cmd.add_argument("name", nargs="?", help="a skill's name (aicad skill lists them)")
    cmd.add_argument("file", nargs="?", help="one of its resources, e.g. resources/decisions.md")
    cmd.add_argument("--example", action="store_true", help="print its example project, a file at a time")

    cmd = add("guide", cmd_guide, "deprecated (removed in M3; use aicad skill): the design guides' index, or the "
              "guide NAME", [])
    cmd.add_argument("name", nargs="?", help="a guide's name (aicad guide lists them)")

    cmd = add("cache", cmd_cache, "the project's build cache (<root>/.aicad/cache) and the solve store: entries, "
              "size and cap ([cache] max_size in project.toml, or $AICAD_CACHE_MAX, which wins when set; default 2GB); "
              "builds collect the "
              "least recently used entries once a store passes its cap", [output])
    cmd.add_argument("--root", help="the project root (default: the nearest directory holding project.toml)")
    action = cmd.add_mutually_exclusive_group()
    action.add_argument("--gc", action="store_true", help="collect both stores now: the least recently used entries, "
                        "down to 80%% of the cap, when over it")
    action.add_argument("--clear", action="store_true", help="empty the project's build cache (the next build is "
                        "cold); the solve store, shared by every project, is kept")

    mcp = sub.add_parser("mcp", help="the MCP server", description="the MCP server")
    mcp_sub = mcp.add_subparsers(dest="mcp_command", required=True, metavar="COMMAND")
    serve = mcp_sub.add_parser("serve", help="serve MCP (needs the mcp extra)", description="serve MCP")
    serve.add_argument("--stdio", action="store_true", required=True, help="over stdin/stdout (the only transport)")
    serve.set_defaults(handler=cmd_mcp_serve)
    # probe FINDINGS quick fix 13: every command takes --no-skills, a no-op where it prints no skills block, so one
    # habit fits every command line (the SCARA added it to inspect seven times: "unrecognized arguments")
    for cmd in [*sub.choices.values(), serve]:
        try:
            cmd.add_argument("--no-skills", action="store_true", help=NO_SKILLS_NOOP_HELP)
        except argparse.ArgumentError:  # build and test take it for real
            pass
    return top


BUILDING = {cmd_build, cmd_inspect, cmd_measure, cmd_query, cmd_render, cmd_export, cmd_drawing, cmd_test,
            cmd_compare}


def _compare_override_hint(argv: list[str]) -> str | None:
    """For `aicad compare a.py b.py -o k=v`: overrides
    belong inside an `--option` string, which argparse alone reports as a
    bare `unrecognized arguments`. The usage error naming the fix, or None."""
    if not argv or argv[0] != "compare":
        return None
    rest = iter(argv[1:])
    for arg in rest:
        if arg == "--option":
            next(rest, None)  # its value is one quoted string, -o and all
        elif arg in ("-o", "--override") or arg.startswith(("-o=", "--override=")) or (
                arg.startswith("-o") and "=" in arg):
            return ("aicad compare: -o goes inside an option, in one quoted string: --option \"NAME FILE -o K=V\" "
                    "(e.g. --option \"thick parts/box.py -o wall=3mm\"); a positional FILE takes no overrides")
    return None


def _help_topic_hint(argv: list[str]) -> str | None:
    """For `aicad help building-mechanisms`: a skill's name is not a help topic, which argparse alone
    reports as a bare `invalid choice`. The usage error naming `aicad skill NAME`, or None."""
    if len(argv) < 2 or argv[0] != "help" or argv[1].startswith("-") or argv[1] in topic_names():
        return None
    from aicad.skills import load_skills

    if argv[1] not in load_skills():
        return None
    return f"aicad help: {argv[1]} is a skill, not a help topic: aicad skill {argv[1]}"


def main(argv: list[str] | None = None, *, supervise: bool | None = None) -> int:
    """Run one command: its exit code (argparse exits 2 itself on bad usage).

    A command that builds runs under the time limit (`--timeout`, else
    `AICAD_TIMEOUT`, else 600s; `aicad.supervise`) when `supervise` is
    true, which by default it is only for the `aicad` script itself
    (`argv` None): a caller passing `argv` (the tests) runs the command
    in-process, unforked and unlimited. A bad `AICAD_TIMEOUT` is a usage
    error (2) either way."""
    given = sys.argv[1:] if argv is None else argv
    hint = _compare_override_hint(given) or _help_topic_hint(given)
    if hint:
        print(hint, file=sys.stderr)
        return 2
    args = parser().parse_args(argv)
    args.trace = _trace_call(args)
    if args.handler not in BUILDING:
        return _traced(args)
    try:
        timeout = resolve_timeout(args.timeout)
    except TimeoutSettingError as err:
        print(f"aicad {args.command}: {err}", file=sys.stderr)
        return 2
    if not (argv is None if supervise is None else supervise):
        return _traced(args)
    if args.handler is cmd_test:
        target, root = args.dir or ".", args.dir
    elif args.handler is cmd_compare:
        files = list(args.files) + [o.file for o in args.option]
        target, root = (files[0] if files else "compare"), args.root
    else:
        target, root = args.target, args.root
    return supervised(lambda: _traced(args), timeout=timeout, command=args.command, target=target, root=root,
                      json_out=args.json, debug=args.debug, trace=args.trace)
