# Use with Claude Code

Installing aicad as a Claude Code plugin or as an MCP server, and the server's tools, resources and prompts. [Back to the guide](README.md)

The repository is a Claude Code plugin and its own marketplace: installing it gives Claude the skills and the MCP server together.

```sh
claude plugin marketplace add imdanibytes/aicad   # or the path of a local clone
claude plugin install aicad@aicad
```

The plugin runs the server with `uvx --from "aicad[mcp]==<the plugin's version>" aicad mcp serve --stdio`, the released package from PyPI, from the directory Claude Code starts it in, your CAD project. The skills exist once, in the package (`.claude-plugin/plugin.json` points at `src/aicad/skills/`). To add only the server instead:

```sh
claude mcp add aicad -- uvx --from "aicad[mcp]" aicad mcp serve --stdio
```

Run this from your CAD project, or pass `root` to the tools. The server finds the project root from the `file` argument or from its own working directory. The equivalent `.mcp.json`:

```json
{
  "mcpServers": {
    "aicad": {
      "command": "uvx",
      "args": ["--from", "aicad[mcp]", "aicad", "mcp", "serve", "--stdio"]
    }
  }
}
```

Working on aicad itself, run the server from your clone instead: `uv run --project /path/to/aicad --extra mcp aicad mcp serve --stdio` (`--project` leaves the working directory alone; `--directory` would change it to the clone).

The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `drawing`, `catalog`, `test`, `compare`, `run`; `aicad sim` is the command line's alone for now), `jobs` (`aicad jobs`: the runs `run` started with `async_=true`, listed, shown, waited on and cancelled), `feedback` (`aicad feedback`: an issue on aicad drafted in [ISSUES.md](../../ISSUES.md)'s format, scrubbed of private details and saved in the project; the tool can't send it, the person does with `aicad feedback send ID`; with `AICAD_FEEDBACK=off` the server has no such tool), and `find`, the search of `aicad help --find` over every reference page, exported name, skill, guide and example. Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images; `compare` builds two or more options of a design side by side (`aicad compare`). Its resources are `aicad://reference` (`aicad help`, the topics' index), `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`), `aicad://reference/lints`, `aicad://reference/levels` (`aicad help levels`), `aicad://reference/tasks` (`aicad help tasks`), `aicad://reference/jobs` (`aicad help jobs`), `aicad://reference/grow` (`aicad help grow`), `aicad://reference/layout` (`aicad help layout`), `aicad://reference/machines` (`aicad help machines`), `aicad://reference/cables` (`aicad help cables`), `aicad://reference/clips` (`aicad help clips`), `aicad://reference/electrics` (`aicad help electrics`), `aicad://reference/wiring` (`aicad help wiring`), `aicad://reference/fab` (`aicad help fab`), `aicad://reference/render` (`aicad help render`), `aicad://reference/drawing` (`aicad help drawing`), `aicad://reference/holes` (`aicad help holes`), `aicad://reference/threads`, `aicad://reference/fasteners` (`aicad help threads`), `aicad://reference/structure` (`aicad help structure`), `aicad://reference/stiffness` (`aicad help stiffness`), `aicad://reference/addressing` (`aicad help addressing`), `aicad://reference/api` (`aicad help api`), `aicad://reference/materials` (`aicad help materials`), `aicad://reference/traits` (`aicad help traits`), `aicad://reference/relations` (`aicad help relations`), `aicad://reference/catalog` (`aicad help catalog`), `aicad://reference/kits` (`aicad help kits`), `aicad://reference/project` (`aicad help project`), `aicad://reference/sim` (`aicad help sim`), `aicad://reference/analyses` (`aicad help analyses`), `aicad://reference/<topic>` for each kit's topics (`aicad help gears`, `thermal`, `rf`, ...: each kit ships its topics in its own `help.toml`, and `aicad help` lists them all), `aicad://skills` (`aicad skill`), `aicad://skills/<name>` (`aicad skill NAME`), `aicad://skills/<name>/resources/<file>` (`aicad skill NAME FILE`), `aicad://skills/<name>/example` (`aicad skill NAME --example`), `aicad://cards` (`aicad card`) and `aicad://cards/<name>` (`aicad card NAME`), and the deprecated `aicad://guides` (`aicad guide`) and `aicad://guides/<name>` (`aicad guide NAME`); its prompts are `design` and `review-structure`.

## Kits

Everything outside aicad's core (mechanisms, CNC, wood, welding, sheet cabinets, the analyses, ...) is a kit: a
package that ends with one declaration, `KIT = register(Kit(name=, module=__name__, summary=, requires=, parts=,
...))` (`from aicad.kit import Kit, register`), and ships its help in a `help.toml` beside its code. `requires=`
names the kits it builds on (the kits whose packages it imports); the registry loads them first and refuses a missing
one or a cycle by name. A kit is found three ways: built in (one file, `aicad/builtin_kits/<name>.kit`, holding its
module's name), installed (a package's `aicad.kits` entry point, `<name> = "<module>"`), or a project's own
(`project.toml`'s `[project] kits = ["my_kit"]`). [Writing a kit](kits.md) walks through one; `aicad help analyses` says what an analysis kit declares; the
contract is `aicad.kit` (open core spec `docs/superpowers/specs/2026-11-19-aicad-open-core-design.md` §4.2).

A kit adds a manufacturing process with `processes=(Process(...),)` (`from aicad.process import Process`): its `kind`
(what a part's `process = "..."` names; one kit owns it), a description, its `project.toml` section (or None), and the
hooks the core calls by `"module:function"` string, never by name: `lints` with `lints_module` (a module with `CODES`
and `lint(code)`, each lint `(shape, part, names, sources, profile) -> diagnostics`) and `lint_infos`
(`aicad.lints.LintInfo`: what `aicad help lints` says; `scopable` the codes `allow(on=)` narrows), `features`
(`("module:Class", "module:apply")`, apply called as `(feature, body, datums, roles)`), `drawing` (a part's sheet
notes), `view` (an extra view), `blank` and `bom` (the BOM's words and rows), `pack` (a fab-pack file: `INDEX`,
`README`, `pack(root, bom, out, profile)`), `exports`, `build`, and plain fields (`machined`, `printed`, `plate`,
`part_file`, `colour`, `places`, ...). Keep the `Process(...)` in a light module of the kit (no OCP, no
`aicad.kernel`) and its hooks in the kit's kernel modules, read on first use. `aicad.process.Process`'s docstring
says what each hook is called with; `tests/kits_toy/pottery` is a worked one (a `slipcast` process from outside
`src/`).

A kit adds a `project.toml` section with `settings=(KilnSettings,)` (`from aicad.settings import Settings, setting`):
a frozen dataclass whose `section` names it (one kit owns it; the core's `[project]`, `[fits]`, `[drawing]`,
`[materials]`, `[material]`, `[cache]` and `[catalog]` are refused) and whose fields are each a `setting(default,
shown, help, unit=, check=, read=, values=)`. aicad reads the table with one reader (an unknown key or bad value is
`bad-profile` naming `section.key`), the kit's code reads it as `profile.settings("kiln")`, and `aicad help project`
shows it from the declaration. A process names its section in `Process(..., settings="kiln")`; `aicad.settings`'s
docstring is the contract.

## The shell: zsh on macOS

Claude Code runs commands in zsh, and on a Mac the tools are BSD's. Nine design-agent runs lost about 44 calls to the same few mistakes (`docs/superpowers/practice/probe-metrics/FINDINGS.md`, theme 11):

- **Quote globs.** Write `grep -rn Swing docs src --include='*.md'`. Unquoted, zsh expands `--include=*.md` itself and aborts the whole command: "no matches found".
- **Edit files with the Edit tool, or with Python.** BSD `sed -i` takes a suffix argument, so on macOS write `sed -i '' 's/old/new/' FILE`. GNU's `sed -i 's/old/new/' FILE` fails with "extra characters at the end of p command".
- **Separate outputs with `echo ----`, never `echo ====`.** zsh reads `=word` as the path of the command `word`: "==== not found".
- **zsh doesn't split `$var` into words.** After `o="-o a=1mm -o b=2mm"`, `aicad build FILE $o` passes one word, which aicad refuses. Give each `-o KEY=VALUE` separately, or use an array (`o=(-o a=1mm -o b=2mm)`, then `$o`) or `${=o}`.
- **No `sleep N; cmd`.** Claude Code blocks it. Run a long build in the background (Bash's `run_in_background`) and wait for it with Monitor, or keep the build short with `--only` and `--skip` (`aicad build FILE --only cables_ok`).
- **`aicad measure` takes several expressions, `aicad inspect` one path.** `aicad measure FILE "bbox(base)" "mass(base)"` answers both from one build; run `inspect` once for each path. `--no-skills` is for `build` and `test` only.
