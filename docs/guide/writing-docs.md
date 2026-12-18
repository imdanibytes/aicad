# Writing docs

The documentation standards for aicad: the voice, guide pages, docstrings of public names, kit help, example headers and design specs. They are written from what the repository already does, so a new page reads like the old ones. [Back to the guide](README.md)

aicad's readers are people and agents alike. An agent reads `aicad help`, a name's docstring or a guide page and then acts on it with no one to ask, so every page says exactly what is true, in words it can act on: the name to import, the call to write, the command that shows it, the code of the diagnostic it will see.

## The voice

- **Plain, full sentences.** Write as an engineer explains a drawing to a colleague. No marketing words ("powerful", "seamless", "blazing"), no exclamation marks, no emoji.
- **Say what is, not what will be.** Describe the code as it stands. A thing not done yet is named as a gap, with where it is tracked.
- **One thought per sentence.** Use a colon to give the detail of what came before it ("a bought BOM row with its designation and source: `DIN 988 42x52x0.3 shim ring, steel`"). Use parentheses for an aside or an example. Do not chain clauses with dashes.
- **Concrete before abstract.** Lead with a real call, a real number or a real part (`hole.tapped(M5)`, "the router's 1170 checks", "a 0.5mm wall"), then the rule behind it.
- **Numbers carry units, with no space** (`3mm`, `48V`, `1.24g/cm³`, `45deg`), and code carries units as aicad spells them (`3 * mm`, `-o wall=0.5mm`).
- **Every value has a source or a label.** A number from a standard or a maker's sheet names it (ISO 273, Hubs' CNC guide, Gates' tension table); a rule of thumb says "typical". The catalogue, the kits and the skills all follow this, and the docs do too.
- **Spelling is British** (aluminium, colour, centre, catalogue, mould), except where a name or a command is spelled otherwise (`aicad catalog`, `examples/tire`).
- **Name things by their path and code.** A face is `bracket.base.top`, a check is `min_wall`, a lint is `thin-wall`, a diagnostic code is `bad-point`. Write them in backticks, exactly as aicad prints them.
- **Keep internal detail out of user docs.** User-facing pages (the README, `docs/guide/`, the skills and guides under `src/aicad/`) do not name private machines, people, chat sessions or file paths outside the repository. Timings name the kind of machine they were measured on, not its hostname.

## Guide pages

A guide page lives in `docs/guide/`, is listed in [the guide's index](README.md) in reading order, and has this shape:

1. **A title** that names the subject as a reader would look for it: `# Holes`, `# An assembly`, `# Ball screws and a router`.
2. **A one-paragraph summary** of what the page covers, ending with the `aicad help` topic that holds the full reference where there is one, then the back-link to this index. [Holes](holes.md) opens: "... sized for the part's process; the full reference is `uv run aicad help holes`. [Back to the guide](README.md)".
3. **The body**, from the common case to the rare one. Short pages are paragraphs; longer ones use `##` sections, and a run of rules uses a list whose items start with a bold lead (`**Face frames.**`).
4. **A worked example** from `examples/` where one exists, linked relatively: `[examples/reducer/](../../examples/reducer/)`.
5. **Links onward** to the pages that carry the subject further.

Code blocks are tested, so write them to run:

- A ` ```python ` block is a whole part file. The test suite writes it to `parts/block.py` in a fresh project and builds it; it must build clean, with no error, no failing check and no `deprecated` diagnostic.
- A ` ```toml project.toml ` block before it is that project's `project.toml`.
- A ` ```python fragment ` block is compiled but not built: use it for an excerpt, or for a file that imports another part file.
- An output block (` ``` ` with no language) shows what a command prints, copied from a real run, never typed by hand. Where a test compares it (the README's and [A part](parts.md)'s), it must match line for line.
- A `check NAME (...)` line followed by `  [ ] id: text` lines quotes a skill's Check items word for word, or ends `, ...` to quote a prefix.

Every relative link in the README, the changelog and the guide must point at a file that exists; `tests/toplevel/test_doc_links.py` checks it. Images live under `docs/images/`, rendered with `aicad render` at the default 800x600 or larger.

## Docstrings of public names

Every name a user imports (from `aicad`, `aicad.parts`, a kit's `__all__`) has a docstring, and `aicad help <name>` prints it as the name's page. So a docstring is user documentation:

- **Open with the call as it is written**, in backticks, then a colon and what it is: `` `Box(dx, dy, dz)` is `Extrude(Sketch.rect(dx, dy), dz)` ``; `` `mech.Belt(wraps, *, ends=None, ...)`: a GT2 belt ... ``. A class's first line says what one instance is: "Holes drilled into a planar face, at `at` offsets (u, v) from the face centre".
- **Then each argument**, in backticks, with its unit, its default and what it changes, and the faces or roles the result names (`Faces: top/bottom (end/start) and right, left, back, front`).
- **Name the failure**: the diagnostic code a misuse gives and where it is reported ("Errors are `bad-belt`, at this line").
- **Point onward**: the `aicad help` topic for more, the spec section the behaviour comes from (`(G2b spec §2)`), and an example that uses it.
- **A module's docstring** says what the module is for and its limits, ending with what it may import where that is a rule ("Pure Python: never imports OCP or `aicad.kernel`").
- Lines wrap at 120 characters, as the code does.

## Kit help

Each kit ships its help beside its code, as data, so a new kit edits no doc in the core. A kit package has a `help.toml` (a one-file kit has `<module>.help.toml` beside it):

```toml
# aicad kit help (aicad.kit_help): what aicad help, aicad help <name>, --find and the MCP resources read of this kit
format = 1
prefix = "wood"

[[topic]]
name = "grow_wood"
page = "aicad.kits.wood.wood_rules:grow_text"
summary = "a grown wooden part's rules: the declared grain, EN 338 along and across it, the bit's size"
resource = "a grown wooden part's rules: the declared grain, EN 338 along and across it, the bit's size (the text of aicad help grow_wood)"
```

- `prefix` is how a part file writes the kit's names (`wood.mortise_tenon`); every name in the kit's `__all__` becomes a name page from its docstring.
- Each `[[topic]]` is one `aicad help <name>` page. `page` is a `"module:function"` inside the kit that returns the page's text. `summary` is its line in `aicad help`'s index: the subject, a colon, then the names it covers (`"GT2 belt drives: mech.Belt, belt_ok, hole.belt_clamp, drives, sag, lifts"`). `resource` is the MCP resource's description, usually the summary with a little more, ending `(the text of aicad help <name>)`.
- A topic page opens with one line saying what it is and the import that gives its names, then the vocabulary with each call's signature and a line on what it does, then the checks and their fixes. `aicad help holes` is a good model.

[Writing a kit](kits.md) has the rest of a kit's declaration, and `aicad.kit_help`'s docstring is the format's contract.

## Example headers

Each file under `examples/` opens with a module docstring that a reader (or an agent following the `designing-an-object` skill) can check the design against:

- **What it is**, in one sentence with its size, process and material: "A mini-ITX desktop (HTPC) case in 1mm galvanised steel sheet: aicad's sheet-metal example."
- **The intake**: its purpose, what it holds or carries, and its constraints, each marked given or assumed.
- **The options considered**, the one chosen and why, with numbers where `aicad compare` gave them.
- **How it is modelled and made**: the idiom it shows (a revolve of a half-section, steps of `attach()`), which face lies on the bed or the table, and the skills it follows.
- **How to build it**, as commands indented in the docstring:

  ```
      uv run aicad build examples/monitor_stand.py
  ```

Each class in it has a one-line docstring saying what the piece is and how it meets its neighbours ("The base plate, the rail's two M5 taps on its left."). A new example also gets a line in [The examples](examples.md) and a test that builds it.

## Design specs

A feature of any size starts with a spec in `docs/superpowers/specs/`, named `YYYY-MM-DD-aicad-<subject>-design.md`, and a plan beside it in `docs/superpowers/plans/`. These are the design record: they are kept as written, dated, and not edited to match later code.

- **The title** says what the feature is, then a colon and what it does: `# Relations as data: what two parts are to each other, recorded once and read by every check`.
- **A header line** gives the date, the status (`in progress`, then `landed YYYY-MM-DD`), the OpenCascade issue IDs reserved for it, and the GitHub issues it closes.
- **Numbered sections**, starting with `## 1. The problem` (what a user or an agent could not do, with the evidence), then what changes, the design of each piece, how it is proved, the tests, and what is out of scope.
- **`## Outcome`**, added when the feature lands: what landed, by name; behaviour that changed on purpose; numbers measured; and the carry-overs, each with where it is tracked. A closed spec always ends with it.

Probes and after-probes go in `docs/superpowers/practice/`, research in `docs/superpowers/research/`, and each OpenCascade misbehaviour in `docs/superpowers/occt-issues.md` with a repro test.

## The changelog

[CHANGELOG.md](../../CHANGELOG.md) follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/): the next release at the top, dated `Unreleased` until it ships, then one section per release, grouped by area. Each line names what a user can now do, with the name or command that does it, in the same voice as the guide.
