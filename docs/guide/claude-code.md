# Use with Claude Code

Installing aicad as a Claude Code plugin or as an MCP server, and the server's tools, resources and prompts. [Back to the README](../../README.md#documentation)

The repository is a Claude Code plugin and its own marketplace: installing it gives Claude the skills and the MCP server together.

```sh
claude plugin marketplace add /path/to/aicad     # or owner/repo on GitHub
claude plugin install aicad@aicad
```

The plugin runs the server with `uv run --project <the plugin's directory> --extra mcp aicad mcp serve --stdio`, from the directory Claude Code starts it in, your CAD project. The skills exist once, in the package (`.claude-plugin/plugin.json` points at `src/aicad/skills/`). To add only the server instead:

```sh
claude mcp add aicad -- uv run --project /path/to/aicad --extra mcp aicad mcp serve --stdio
```

Run this from your CAD project, or pass `root` to the tools. The server finds the project root from the `file` argument or from its own working directory, which `--project` leaves alone (`--directory` would change it to the aicad repo). The equivalent `.mcp.json`:

```json
{
  "mcpServers": {
    "aicad": {
      "command": "uv",
      "args": ["run", "--project", "/path/to/aicad", "--extra", "mcp", "aicad", "mcp", "serve", "--stdio"]
    }
  }
}
```

The server has one tool per CLI command (`build`, `inspect`, `measure`, `query`, `render`, `export`, `drawing`, `catalog`, `test`, `compare`; `aicad sim` is the command line's alone for now), and `find`, the search of `aicad help --find` over every reference page, exported name, skill, guide and example. Each tool returns the CLI's text form and its JSON as structured content, and `render` also returns PNG images; `compare` builds two or more options of a design side by side (`aicad compare`). Its resources are `aicad://reference` (`aicad help`, the topics' index), `aicad://reference/features` (`aicad help features`), `aicad://reference/frames` (`aicad help frames`), `aicad://reference/lints` (`aicad help lints`), `aicad://reference/layout` (`aicad help layout`), `aicad://reference/gears` (`aicad help gears`), `aicad://reference/belts` (`aicad help belts`), `aicad://reference/screws` (`aicad help screws`), `aicad://reference/cutting` (`aicad help cutting`, the CNC kit's), `aicad://reference/machines` (`aicad help machines`), `aicad://reference/tip` (`aicad help tip`, the CNC kit's), `aicad://reference/cables` (`aicad help cables`), `aicad://reference/clips` (`aicad help clips`), `aicad://reference/electrics` (`aicad help electrics`), `aicad://reference/wiring` (`aicad help wiring`), `aicad://reference/controller` (`aicad help controller`), `aicad://reference/fab` (`aicad help fab`), `aicad://reference/render` (`aicad help render`), `aicad://reference/drawing` (`aicad help drawing`), `aicad://reference/holes` (`aicad help holes`), `aicad://reference/threads` (`aicad help threads`), `aicad://reference/fluid` (`aicad help fluid`), `aicad://reference/composite` (`aicad help composite`), `aicad://reference/fdm` (`aicad help fdm`), `aicad://reference/structure` (`aicad help structure`), `aicad://reference/stiffness` (`aicad help stiffness`), `aicad://reference/addressing` (`aicad help addressing`), `aicad://reference/api` (`aicad help api`), `aicad://reference/materials` (`aicad help materials`), `aicad://reference/traits` (`aicad help traits`), `aicad://reference/catalog` (`aicad help catalog`), `aicad://reference/project` (`aicad help project`), `aicad://reference/flex` (`aicad help flex`), `aicad://reference/sim` (`aicad help sim`), `aicad://reference/analyses` (`aicad help analyses`), `aicad://reference/thermal` (`aicad help thermal`: `thermal.network`, `thermal.temps_ok`, `thermal.source`), `aicad://reference/growth` (`aicad help growth`: free thermal expansion and hot clearances), `aicad://reference/rf` (`aicad help rf`: `rf.PatchArray`, `rf.pattern`, `rf.beam_ok`, `rf.patch`, `rf.detune_ok`), `aicad://reference/vibration` (`aicad help vibration`: `vibration.modes`, `vibration.mode_ok`), `aicad://reference/brand` (`aicad help brand`: `brand.Brand`, `brand.GRAPHITE`, `brand.style_ok`), `aicad://reference/cabinet` (`aicad help cabinet`: `cabinet.shell`, `cabinet.Cabinet`, `cabinet.sealed_ok`), `aicad://skills` (`aicad skill`), `aicad://skills/<name>` (`aicad skill NAME`), `aicad://skills/<name>/resources/<file>` (`aicad skill NAME FILE`), `aicad://skills/<name>/example` (`aicad skill NAME --example`), `aicad://cards` (`aicad card`) and `aicad://cards/<name>` (`aicad card NAME`), and the deprecated `aicad://guides` (`aicad guide`) and `aicad://guides/<name>` (`aicad guide NAME`); its prompts are `design` and `review-structure`.

## The shell: zsh on macOS

Claude Code runs commands in zsh, and on a Mac the tools are BSD's. Nine design-agent runs lost about 44 calls to the same few mistakes (`docs/superpowers/practice/probe-metrics/FINDINGS.md`, theme 11):

- **Quote globs.** Write `grep -rn Swing docs src --include='*.md'`. Unquoted, zsh expands `--include=*.md` itself and aborts the whole command: "no matches found".
- **Edit files with the Edit tool, or with Python.** BSD `sed -i` takes a suffix argument, so on macOS write `sed -i '' 's/old/new/' FILE`. GNU's `sed -i 's/old/new/' FILE` fails with "extra characters at the end of p command".
- **Separate outputs with `echo ----`, never `echo ====`.** zsh reads `=word` as the path of the command `word`: "==== not found".
- **zsh doesn't split `$var` into words.** After `o="-o a=1mm -o b=2mm"`, `aicad build FILE $o` passes one word, which aicad refuses. Give each `-o KEY=VALUE` separately, or use an array (`o=(-o a=1mm -o b=2mm)`, then `$o`) or `${=o}`.
- **No `sleep N; cmd`.** Claude Code blocks it. Run a long build in the background (Bash's `run_in_background`) and wait for it with Monitor, or keep the build short with `--only` and `--skip` (`aicad build FILE --only cables_ok`).
- **`aicad measure` takes several expressions, `aicad inspect` one path.** `aicad measure FILE "bbox(base)" "mass(base)"` answers both from one build; run `inspect` once for each path. `--no-skills` is for `build` and `test` only.
