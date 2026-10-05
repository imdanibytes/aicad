# M2e: spec cards and `follows()` — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give aicad cards of sourced values, helpers, measurable rules and convention items for common standards, a `follows()` declaration that makes the build check a feature against a card, and evidence from 1e's harness that agents design better with them.

**Architecture:** A pure package `aicad.cards` holds the card machinery (`Source`, `Sourced`, `Spec`, `Role`, `Rule`, `Convention`, the registry) and one module per card. `Part.follows()` records bindings at record time. After evaluation, a kernel module (`aicad.kernel.cards`) runs each bound spec's rules through a measuring interface built on the measure engine (`kernel/measure_expr.py`); each rule gives a `CheckResult`. The build reply lists followed cards with their conventions. `aicad card` and the MCP resources serve the cards, and a `card-available` hint points at a card a part file names but does not follow.

**Tech Stack:** Python 3, build123d/OCP (kernel only), the existing aicad CLI and MCP server, pytest, and 1e's eval harness (`evals/`).

**Spec:** `docs/superpowers/specs/2026-10-05-aicad-m2e-spec-cards-design.md` (approved 2026-10-05, Decisions 1–9).

## File structure

- `src/aicad/cards/__init__.py`: the public surface. It lazily exposes card modules (`from aicad.cards import vesa`) and re-exports `Source`, `Sourced`, `card_index()`, `find_cards()` and `get_card()`.
- `src/aicad/cards/_core.py` (pure): the machinery.
  - `Source`, `Sourced`, `Role`, `Rule`, `Outcome`, `Convention`, `Spec`, `Card`, `rule()`;
  - the comparison helpers `at_most`, `at_least`, `within` and `equal`;
  - the `Measure` protocol;
  - the registry `CARDS`.
- `src/aicad/cards/vesa.py`, `nema_wd6.py`, `iso_1222.py`, `arca.py`, `cells.py`, `wood_screws.py`, `timber.py`, `nema_motor.py`, `gridfinity.py`: one module per card (Tasks 5–10).
- `src/aicad/core/part.py`: `Part.follows()`, which records a `Follows` record per call.
- `src/aicad/tree.py`: the tree's additive `follows` key per node.
- `src/aicad/kernel/cards.py` (kernel): `KernelMeasure` (the `Measure` implementation) and `run_follows(built, profile) -> list[CheckResult]`.
- `src/aicad/_build.py`: runs `run_follows` after `run_checks`. It sets `BuildResult.cards` and emits `card-available`.
- `src/aicad/replies.py`: the cards block in the build text, and `card_text`.
- `src/aicad/actions.py`, `cli.py`, `mcp_server.py`: `aicad card [NAME]` and the resources `aicad://cards`, `aicad://cards/{name}`; `catalog` names matching cards.
- `src/aicad/diagnostics.py`: the codes `bad-follows` (stopping) and `card-available` (advisory info).
- `src/aicad/skills/__init__.py`: the `Match` key `follows`. `skills/working-to-a-standard/aicad.toml`, `SKILL.md` and `resources/` gain the cards section and lose the tables moved into cards.
- Tests:
  - `tests/cards/` (machinery, recording, rules, discovery, each card);
  - `tests/test_cards_sources.py` (the every-value-sourced meta-test).
- Research notes: `docs/superpowers/research/cards/<card>.md`, one per card: its sources, the values taken, and conflicts and how they were settled.
- Eval:
  - `evals/tasks/m2e/` (the new held-out set, Task 11);
  - `evals/tasks.py` (`SETS` gains `m2e`);
  - `evals/model.py` (`ARMS` gains `cards`);
  - `evals/metrics.py` and `evals/report.py` (the card measures of spec §7.4).

## Global Constraints

- `aicad.cards` and every card module are pure Python: they never import OCP or `aicad.kernel` (as `aicad.catalog`). A meta-test enforces it.
- Every value a card exposes is a `Sourced` with a `Source`, or is derived in code from `Sourced` values. Every rule and convention names its `Source`. `Source.kind` is one of `standard`, `maker`, `public`, `typical`. `public` is allowed only where the card's research note records that no `standard` or `maker` source was open.
- Cards record dimensions and rules with citations. They never reproduce a standard's text (spec Principles; Decision 4).
- A rule failure is a failed check, `CheckResult(code="follows-rule")` (Decision 2). A convention is a Check item, never a rule (Decision 3). `card-available` is info and advisory (Decision 5).
- The reply schema stays 1: `tree.follows` and `BuildResult.cards` are additive keys (spec §4.3's rule for additive keys).
- The CLI and MCP give the same answers (front-end parity, as every earlier milestone).
- Fence:
  - Card and machinery implementers never read `evals/tasks/held-out/`, `evals/tasks/modification/`, `evals/tasks/m2e/` or `evals/runs/`.
  - They may read `evals/tasks/fresh/*/reference.md`, which are researched sources, and `evals/findings/2026-10-05/FINDINGS.md`.
  - The task writers of Task 11 never read `src/aicad/cards/`, the card tests or the card research notes. They are told only the card names and what each covers (spec §5's table).
- Commit locally only, never push. Run one full suite at a time (`uv run pytest -q`). Kill only your own processes. Use `uv run python tools/quiet.py` for crash-prone probes. Add a `docs/superpowers/occt-issues.md` entry for any OpenCascade misbehaviour met.
- Each commit message ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

---

### Task 1: The card machinery (pure)

**Files:**
- Create: `src/aicad/cards/__init__.py`, `src/aicad/cards/_core.py`, `tests/cards/__init__.py`, `tests/cards/test_core.py`, `tests/test_cards_sources.py`.
- Modify: `src/aicad/__init__.py` (lazy export `cards`), `tests/test_meta.py` (`aicad.cards` among the pure modules, if the meta-test lists them).

**Interfaces:**
- *Produces* (all in `aicad.cards._core`, re-exported from `aicad.cards`):
  - `Source(title: str, where: str, kind: str, url: str | None = None, note: str | None = None)`, frozen. `kind` must be in `SOURCE_KINDS = ("standard", "maker", "public", "typical")`, else `CardError("bad-card")`. `str()` gives `"<title>, <where>"`.
  - `Sourced(value: float, dim: str, *, source: Source, tolerance: tuple[Quantity, Quantity] | None = None, typical: bool = False)`, a frozen subclass of `aicad.core.units.Quantity`. `source`, `tolerance` and `typical` are `compare=False`, so a `Sourced` equals its plain quantity. Arithmetic returns plain `Quantity`. The convenience constructor is `sourced(q: Quantity, source, tolerance=None, typical=False) -> Sourced`.
  - `Role(name: str, kind: str, doc: str, optional: bool = False)`, frozen. `kind` is one of `ROLE_KINDS = ("face", "pattern", "feature", "part")`.
  - `Outcome(ok: bool, measured: object, expected: object)`, frozen.
  - `Rule(id: str, text: str, source: Source, needs: tuple[str, ...], fn)`, frozen. The decorator `rule(id, text, *, source, needs)` wraps `fn(m: Measure, spec) -> Outcome`.
  - `Convention(id: str, text: str, source: Source)`, frozen.
  - `class Spec`: the base of every spec, a frozen dataclass. Class attributes:
    - `card: ClassVar[str]`;
    - `roles: ClassVar[tuple[Role, ...]]`;
    - `rules: ClassVar[tuple[Rule, ...]]`;
    - `conventions: ClassVar[tuple[Convention, ...]]`.

    Instance `label: str` (e.g. `"MIS-D 100"`). `str(spec)` gives `"<card> <label>"`. `values() -> dict[str, Sourced]` gives the instance's `Sourced` fields.
  - `Card(name: str, title: str, summary: str, keywords: tuple[str, ...], specs: tuple[str, ...], module: str)`, frozen. `specs` names the module's spec constructors. Registered with `register_card(card)`, which raises on a duplicate name.
  - `CARDS: dict[str, Card]`. `card_index() -> list[Card]` (sorted by name) imports every module in `CARD_MODULES = ("vesa", "nema_wd6", "iso_1222", "arca", "cells", "wood_screws", "timber", "nema_motor", "gridfinity")` that exists. `find_cards(query: str) -> list[Card]` matches a case-insensitive substring of name, title or a keyword. `get_card(name) -> Card` raises `CardError("unknown-card")`, naming close matches.
  - The comparison helpers, each returning `Outcome`:
    - `at_most(measured: Quantity, limit: Quantity)`;
    - `at_least(measured, limit)`;
    - `within(measured, lo, hi)`;
    - `equal(measured, expected, tol: Quantity)`.

    Each puts the limit's text in `expected` (e.g. `"<= 115mm"`).
  - `class Measure(Protocol)`: the interface rules use. Every method takes a role name and returns world-space values, as placed:
    - `extent(role) -> tuple[Quantity, Quantity]`: a planar face set's two in-plane extents, larger first;
    - `bbox(role) -> dict` (`{"min", "max", "size"}` of three `Quantity` each);
    - `area(role) -> Quantity`;
    - `normal(role) -> tuple[float, float, float]`;
    - `center(role) -> tuple[Quantity, Quantity, Quantity]`;
    - `diameter(role) -> Quantity`;
    - `points(role) -> list[tuple[Quantity, Quantity, Quantity]]`: a pattern's hole centres on the face they pierce;
    - `distance(a, b) -> Quantity`;
    - `angle(a, b) -> Quantity`;
    - `inside(face_role, point) -> bool`;
    - `bound(role) -> bool`: whether an optional role was bound;
    - `path(role) -> str`.

    It raises `CardError("not-measurable")` with a plain message when a value cannot be measured.
  - `CardError(AicadError)`.

- [ ] **Step 1: Write the failing tests.** In `tests/cards/test_core.py`, using a toy card defined in the test module, check that:
  - a `Sourced(100, "length", source=S)` equals `100 * mm`, adds and compares like a quantity, and keeps `.source`;
  - `Source(kind="rumour")` raises `CardError` with code `bad-card`;
  - a `Spec` subclass's `values()` returns only its `Sourced` fields;
  - `at_most(129 * mm, 115 * mm)` is `Outcome(False, 129mm, "<= 115mm")`, and `within` and `equal` behave at their bounds;
  - `register_card` refuses a duplicate name;
  - `find_cards("vesa")` finds by keyword and `get_card("vsea")` raises naming `vesa`. Use the toy card registered under a test-only name, cleaned up by a fixture.

  In `tests/test_cards_sources.py`, for every card in `card_index()` and every spec constructor's default instance (each constructor exposes `EXAMPLES: tuple[Spec, ...]`), check that:
  - every `values()` entry is `Sourced` with a valid `Source`;
  - every rule and convention has a `Source`;
  - no `Source.kind == "public"` unless the card module sets `PUBLIC_ONLY: frozenset[str]` naming that value;
  - every role a rule `needs` is in the spec's `roles`.

  With no cards yet it must pass vacuously on `CARD_MODULES` that do not exist.
- [ ] **Step 2: Run them and see them fail:** `uv run pytest tests/cards/test_core.py tests/test_cards_sources.py -q` gives `ModuleNotFoundError: aicad.cards`.
- [ ] **Step 3: Implement** `_core.py` and `__init__.py`. The core of `Sourced`:

  ```python
  @dataclass(frozen=True)
  class Sourced(Quantity):
      """A quantity with the source it was taken from: equal to, and computing as, its plain quantity."""

      source: Source = field(default=None, compare=False, kw_only=True)
      tolerance: tuple[Quantity, Quantity] | None = field(default=None, compare=False, kw_only=True)
      typical: bool = field(default=False, compare=False, kw_only=True)

      def __post_init__(self):
          if not isinstance(self.source, Source):
              raise CardError(f"{self} has no Source: every card value names where it comes from", code="bad-card")
  ```

  If `Quantity` defines `__post_init__`, chain it.

  `rule()`:

  ```python
  def rule(id: str, text: str, *, source: Source, needs: tuple[str, ...]):
      def wrap(fn):
          return Rule(id, text, source, tuple(needs), fn)
      return wrap
  ```

  `__init__.py` uses `__getattr__` to import `aicad.cards.<name>` for names in `CARD_MODULES`.
- [ ] **Step 4: Run the task tests;** expect them to pass. Then run `uv run pytest tests/test_meta.py -q`.
- [ ] **Step 5: Commit:** `git commit -m "M2e Task 1: the card machinery: Source, Sourced, Spec, roles, rules, conventions, the registry"`.

---

### Task 2: `follows()`: recording and the tree

**Files:**
- Modify:
  - `src/aicad/core/part.py` (`Part.follows`, the `Follows` record and the `follows` property);
  - `src/aicad/tree.py` (the per-node `follows` list);
  - `src/aicad/diagnostics.py` (`bad-follows` in `STOPPING`);
  - the main spec §3 (a `follows()` line) and §4.2 (the `bad-follows` code), as the meta-tests require.
- Test: `tests/cards/test_follows_record.py`.

**Interfaces:**
- *Consumes:* `Spec`, `Role` and `ROLE_KINDS` (Task 1); `_allow_owner` and `_recording` (`core/part.py`); `Port.kind`; `Holes`.
- *Produces:*
  - `Follows(spec: Spec, roles: dict[str, object], source: str | None)`, frozen, in `core/part.py`.
  - `Part.follows(spec: Spec, **roles) -> Follows`, inside `build()` only.
  - `Part.follows_records: list[Follows]`, a property, recorded.
  - The tree node key `"follows": [{"card": str, "spec": str, "roles": {role: path}, "source": str}]`.

**Design:**
- **Who may call it.** `follows()` raises `bad-follows` when it is called outside the part's own `build()` (the `_recording` check `allow()` uses), or when `spec` is not a `Spec`.
- **Binding checks.** Each keyword must be a role of the spec: an unknown role is `bad-follows` with close matches. Each value must match its role's kind:
  - `face`: a face `Ref`, or a `Port` of kind `face`;
  - `pattern`: a `Holes` feature (a pattern, or one hole), or a `Port` of kind `pattern`;
  - `feature`: a `Feature` or `FeatureInstance`;
  - `part`: a `Part` that is this part or one of its children.
- **Ownership.**
  - A part may bind only its own features, refs and ports (`_allow_owner(value) is self`).
  - An `Assembly` may bind its own ports, or a direct child's ports and the child itself, which its encapsulation already allows.

  Anything else is `bad-follows`, naming whose it is.
- **Required roles.** A required role left unbound is `bad-follows`, naming the role and its doc.
- **Repeats.** One part may call `follows()` several times.
- **The tree.** `part_tree` writes `follows` for a node only when the list is non-empty. Each entry's `roles` maps each role to `str(value)`, a path.
- The `bad-follows` message names the spec (`str(spec)`) and the fix.

- [ ] **Step 1: Write the failing tests** in `tests/cards/test_follows_record.py`. Use a toy spec, defined in the test, with roles `pad` (face), `holes` (pattern) and `stem` (part, optional). Each case builds through `aicad.build`:
  - a correct binding records one `Follows` and the tree's `follows` entry has the paths;
  - calling it outside `build()`, an unknown role (with a close-match hint), a wrong kind (a `Holes` passed as `pad`), a ref of another part, and a missing required role each give `bad-follows` at the `follows()` line;
  - an assembly binding a child's face port records it;
  - two `follows()` calls record two entries;
  - without `follows()` the tree has no `follows` key, so earlier replies are unchanged.
- [ ] **Step 2: Run them** (`uv run pytest tests/cards/test_follows_record.py -q`) and see them fail on the missing method.
- [ ] **Step 3: Implement** as designed, then update the spec §3 and §4.2 lines.
- [ ] **Step 4: Run** the task tests and `tests/test_tree.py tests/test_schema.py tests/test_codes.py tests/test_meta.py`; expect them to pass.
- [ ] **Step 5: Commit:** `git commit -m "M2e Task 2: follows(): roles bound and checked at record time; the tree's follows"`.

---

### Task 3: Rules run in the build

**Files:**
- Create: `src/aicad/kernel/cards.py`, `tests/cards/test_rules_run.py`.
- Modify:
  - `src/aicad/_build.py` (`run_follows` after `run_checks`);
  - `src/aicad/diagnostics.py` (the text form of a `follows-rule` check, if `format_result` needs it);
  - the main spec §4.2 (`follows-rule`) and §4.3 (the check's fields).

**Interfaces:**
- *Consumes:* `Follows` and `Part.follows_records` (Task 2); `Rule`, `Outcome`, `Measure` and `CardError` (Task 1); `kernel.measure_expr._Evaluator`, `parse` and `_Target`; `Built`, `paths.resolve`; `CheckResult`.
- *Produces:*
  - `aicad.kernel.cards.KernelMeasure(built: Built, profile: Profile, follows: Follows)`, implementing `Measure`;
  - `aicad.kernel.cards.run_follows(built: Built, profile: Profile) -> list[CheckResult]`.

**Design:**
- **`KernelMeasure`.** It builds each value from the measure engine on the role's path (`follows.roles[role]` → `str()`), through `_Evaluator(built, profile).expr(parse(text))`, and converts the plain dicts to `Quantity`:
  - `extent` is the two largest dimensions of `bbox(<path>)`, for a planar face, larger first;
  - `normal` is `<path>.normal`;
  - `center` is `<path>.center`;
  - `diameter` is `<path>.diameter`;
  - `distance` and `angle` are the functions;
  - `points` gives each hole's axis point where it pierces the face. Use the evaluator's hole targets (`_hole_target`, the `<path>[i]` form `measure` already reads, e.g. `flange.bolts[0]`), and test it on a 4-hole square.
  - `inside(face, point)` uses the face set's shape (`BRepClass_FaceClassifier`, or the distance from the point to the face being under 1e-6mm).

  An `AicadError` from the evaluator becomes `CardError("not-measurable")`, carrying its message.
- **Running the rules.** `run_follows` walks the `Built` tree parent first, as `run_checks` does. For each part's `follows_records` and each `Rule` of the spec:
  - if a role in `rule.needs` is optional and unbound, skip the rule;
  - otherwise call `rule.fn(KernelMeasure(...), spec)` and turn its `Outcome` into a `CheckResult`:
    - `name = f"{spec}: {rule.text}"`;
    - `path` = the part's path;
    - `status` from `ok`;
    - `measured` and `expected` from the `Outcome`;
    - `source` = the `follows()` line;
    - `code = "follows-rule"`;
    - `message`: on a pass, `rule.text`; on a fail, `f"{rule.text}: measured {measured}, expected {expected} ({rule.source})"`.
  - A `CardError` or any `AicadError` raised by a rule is a failed `CheckResult` with that code and its message, so one rule's fault never stops the others.
- **In `_build.py`.** After `checks = run_checks(...)`, do `checks += run_follows(built, profile)` inside its own `try`. Its exceptions are handled the way `run_checks` failures are, so a fault in the card machinery becomes a diagnostic and never loses the other checks.

- [ ] **Step 1: Write the failing tests** in `tests/cards/test_rules_run.py`. Use a toy spec with three rules:
  - "the pad is at most 60mm wide" (`extent`);
  - "four holes on a 40mm square, centred on the pad" (`points`, `center`);
  - an optional-role rule.

  Build three plates:
  - one that passes every rule: three passing `follows-rule` checks, build ok;
  - one with a 70mm pad: exactly that rule fails, with measured 70mm, expected `<= 60mm` and the source in the message, the build is not ok, and `aicad test` exits 1;
  - one whose pattern is off-centre: only the centring rule fails.

  Also check that:
  - an optional role left unbound skips its rule (no result);
  - a rule that raises gives a failed check with code `not-measurable` and does not stop the other rules;
  - an assembly-level `follows()` measures across two children's ports;
  - the text form prints the failure line as spec §3 shows;
  - the JSON reply has the checks with `code: "follows-rule"`.
- [ ] **Step 2: Run them;** expect the rules not to run (no `follows-rule` checks).
- [ ] **Step 3: Implement** `kernel/cards.py` and the `_build.py` hook, then the spec lines.
- [ ] **Step 4: Run** the task tests and `tests/test_build.py tests/test_gap_check.py tests/test_measure.py`.
- [ ] **Step 5: Commit:** `git commit -m "M2e Task 3: card rules run after the checks, as follows-rule checks citing their source"`.

---

### Task 4: Finding cards: `aicad card`, the reply, `card-available`, skill routing

**Files:**
- Create: `tests/cards/test_card_cli.py`, `tests/cards/test_card_available.py`, `tests/cards/test_card_reply.py`.
- Modify:
  - `src/aicad/actions.py` (the `card` action; `_catalog` adds matching cards);
  - `src/aicad/cli.py` (`aicad card [NAME]`);
  - `src/aicad/mcp_server.py` (the resources `aicad://cards`, `aicad://cards/{name}`, and the server instructions line naming them);
  - `src/aicad/replies.py` (`card_text(card) -> str`, `card_index_text() -> str`, `cards_lines(cards: list[dict]) -> list[str]` in the build text after the skills block);
  - `src/aicad/_build.py` (`BuildResult.cards`, `card-available`);
  - `src/aicad/diagnostics.py` (`card-available` in `ADVISORY`);
  - `src/aicad/skills/__init__.py` (the `Match` key `follows: bool`; `_facts` reads the tree's `follows`);
  - `src/aicad/skills/working-to-a-standard/aicad.toml` (`follows = true`, `lints = ["card-available"]`);
  - `src/aicad/skills/working-to-a-standard/SKILL.md` (a "Cards first" section: look for a card with `aicad card`, follow it, then the research method for a standard with no card);
  - `src/aicad/trace.py` (`card` in `TRACED`, target the card name);
  - `README.md`, the CLI and MCP sections;
  - the main spec §4.2, §4.3 and §6.

**Interfaces:**
- *Consumes:* `card_index`, `get_card`, `find_cards`, `Spec.roles/rules/conventions`, `Spec.EXAMPLES` (Task 1); the tree's `follows` (Task 2).
- *Produces:*
  - `BuildResult.cards: list[dict] | None`, and the reply key `"cards"`: `[{"name": card, "specs": [str(spec)], "why": [f"follows on {path}"], "checks": [{"id", "text", "source"}]}]`, sorted by name. The checks are the followed specs' conventions, deduplicated by id.
  - The info diagnostic `card-available`: `path` = the root part's path, `source` = the part file and line where the keyword appears, message `"<file>:<line> names <keyword>: aicad has the card '<name>' (aicad card <name>); follow it with self.follows(<module>.<example>, ...) so the build checks it"`.
  - `aicad card` prints the index (one line per card: name, title, keywords). `aicad card NAME` prints the card:
    - title and summary;
    - for each spec constructor, its signature and examples;
    - for each example's values, `name = value  (source)`;
    - the roles (name, kind, doc);
    - the rules (id, text, source);
    - the conventions (id, text, source).

    `--json` gives the same as structured data.
  - The MCP resources `aicad://cards` (`text/plain`, the index) and `aicad://cards/{name}` (`text/markdown`, the card), with the same text as the CLI.
  - The `catalog` reply gains `"cards": [{"name", "title"}]` for cards whose keywords match the query, and its text ends with `cards: vesa (aicad card vesa)`.

**Design of `card-available`:**
- It reads the text of the part files the build loaded (the root part's module file and any `parts/*.py` it imported, from the build's recorded sources). It matches each card keyword as a whole word, case-insensitively, in docstrings, comments and string constants (`tokenize`, so code identifiers do not match).
- It fires once per card when no node's `follows` names that card. It never reads the model.
- It skips keywords shorter than 3 characters, and generic words a card lists in `WEAK_KEYWORDS` (a keyword that only counts next to a strong one).

- [ ] **Step 1: Write the failing tests:**
  - `test_card_cli.py`:
    - `aicad card` lists the toy card (registered by a fixture through the plugin directory used for skill tests, or by monkeypatching `CARD_MODULES`);
    - `aicad card toy` prints values with sources, roles, rules and conventions;
    - `--json` is structured;
    - an unknown name exits 2, naming close matches;
    - the MCP resources return the same text;
    - `aicad catalog toy` names the card.
  - `test_card_reply.py`:
    - a part following the toy spec has `"cards"` in its reply with the conventions as checks;
    - the text ends with a `cards:` block after `skills:`;
    - the skills list includes `working-to-a-standard` with why `follows ...`;
    - without `follows()` there is no `cards` entry (an empty list) and the earlier output is unchanged apart from that key.
  - `test_card_available.py`:
    - a part file whose docstring says "made to the TOY 100 pattern" and that does not follow gets one `card-available` info, and `working-to-a-standard` is listed with why `lint card-available`;
    - the same file with `follows()` gets none;
    - an identifier `toy_width` does not trigger it;
    - `allow("card-available")` is refused (`cannot-allow`, advisory).
- [ ] **Step 2: Run them;** expect them to fail.
- [ ] **Step 3: Implement** in the order: action, CLI, MCP, reply, `card-available`, skill match, trace, README, spec. Keep each front end's text identical.
- [ ] **Step 4: Run** the task tests plus `tests/test_cli.py tests/test_mcp.py tests/test_mcp_skills.py tests/test_skills.py tests/test_skill_pointers.py tests/test_catalog.py tests/test_schema.py tests/test_trace.py tests/test_meta.py tests/test_plugin.py`.
- [ ] **Step 5: Commit:** `git commit -m "M2e Task 4: aicad card, cards in the build reply, the card-available hint, working-to-a-standard listed"`.

---

### Tasks 5–10: The cards

Each card task follows the same contract. The contract is repeated here so each task can be read on its own.

**The contract for a card task:**

1. **Research first.** Write `docs/superpowers/research/cards/<card>.md`:
   - every source consulted, with title, section or table, URL and kind, and the date read;
   - each value taken, from which source;
   - each conflict between sources, and how it was settled (Decision 4: the value most makers' drawings agree on, said so).

   Paywalled standards are cited by their section from public summaries and makers' drawings that quote them. The standard's text is never copied. `evals/tasks/fresh/*/reference.md` may be read: they are researched sources from 1e. The fence of the Global Constraints holds.
2. **The module** `src/aicad/cards/<card>.py` holds:
   - `register_card(Card(...))`;
   - `Source` constants;
   - `Sourced` values, one per line, each with its source;
   - spec dataclasses subclassing `Spec`, with roles, rules (using `at_most`, `at_least`, `within` and `equal` over `Measure` calls) and conventions, each sourced;
   - spec constructors with `EXAMPLES`;
   - helpers that return aicad objects: hole lists for `Holes(at=)`, catalog `Bolt`s or new catalog items, `Sketch`es;
   - `PUBLIC_ONLY` where needed.
3. **Tests** `tests/cards/test_<card>.py`:
   - a conforming model, built with the card's helpers and `follows()`, passes every rule;
   - for each rule, a model that breaks exactly that rule fails exactly that rule, and the message cites the source;
   - each helper's output is checked against the research note's values;
   - `aicad card <card>` shows them.
4. **The suite meta-test** (`tests/test_cards_sources.py`) passes with the card in `CARD_MODULES`.
5. **Commit:** `M2e Task N: the <card> card: <specs>`.

The values below are starting points from 1e's research. The research note confirms each value or corrects it, with a source.

### Task 5: The `vesa` card

- **Specs:**
  - `vesa.MIS_D(75)` and `vesa.MIS_D(100)`: four M4 holes on the square; the mounting pad at most 115 × 115mm with rounded corners; holes 5mm in the pad; screws reaching about 10mm into the display; a pad about 2.6mm thick at the holes;
  - `vesa.MIS_E(200, 100)` and `vesa.MIS_F(200, 200)`: M4 or M6 per the family.
- **Roles:** `pad` (face, the bracket face that bears on the display), `holes` (pattern), and the optional `screw_seat` (face, where the screw heads bear, for the reach rule).
- **Rules:**
  - `pattern`: four holes on the square, within ±0.25mm;
  - `centred`: the pattern is centred on the pad, within 1mm;
  - `pad-size`: the pad's extent is within the limit;
  - `hole`: the hole diameter is within the family's clearance;
  - `reach`, with `screw_seat`: plate thickness at the holes plus engagement fits the family's screw length.
- **Conventions:**
  - the bracket touches the display only on the pad;
  - state the install order and reach each screw;
  - the display's flat area round the pattern stays clear.
- **Helpers:**
  - `spec.pattern()` gives the hole centres for `Holes(at=)`;
  - `spec.screw` is the catalog `M4` or `M6`;
  - `spec.pad_outline()` gives a `Sketch` of the largest pad with its corners.

### Task 6: The `nema_wd6` card

- **Specs:** `nema_wd6.single_gang("toggle" | "duplex" | "decora", size="standard" | "midway" | "jumbo")`. Starting points:
  - standard toggle plate outline 2.75 × 4.50in;
  - toggle plate screw centres 2.375in, where box-mount centres are 3.281in: the trap 1e found;
  - toggle opening 0.406 × 0.938in nominal (the research settles it against the published table);
  - #6-32 oval-head screws with an 82° countersink.
- **Roles:** `outline` (face, the front face), `screws` (pattern), `opening` (face or feature, the device opening), and the optional `back_rim` (face).
- **Rules:**
  - `outline`: the extent matches within the published tolerance;
  - `screw-centres`;
  - `opening`: at least its size, plus the project's clearance allowance;
  - `countersink`: the seat is a cone of the oval head's angle, not a flat counterbore.
- **Conventions:**
  - a skirt whose rim and screw pads lie in one plane and seat on the wall;
  - print face down;
  - the front edge is bevelled or rounded;
  - tighten snug;
  - a printed plate is not a listed noncombustible faceplate (NEC 404.9(C)).
- **Helpers:** `spec.screw_points()` and `spec.opening_sketch(allowance)`. `spec.screw` is a new catalog `Bolt` `"6-32"` with ISO-style clearances; add it to `catalog/data.py` with its source, and `aicad catalog 6-32` must find it.

### Task 7: The `iso_1222` and `arca` cards

- **`iso_1222`:**
  - Specs: `iso_1222.camera_screw("1/4-20" | "3/8-16")`. Starting points: protrusion 4.5mm (with its tolerance), socket depth 5.5mm, a bearing face with no recess over 12mm, and an anti-twist pin 4mm at 14mm (the research confirms each).
  - Roles: `bearing_face` (face), `screw_seat` (face, the head's seat), `screw` (part, optional: a modelled screw).
  - Rules: `protrusion` (screw tip over the bearing face), `bearing-face` (planar; no recess over its limit), `pin-offset` (when a `pin` role is bound).
  - Conventions: a captive screw; a slot for positioning.
  - Helpers: new catalog `Bolt`s `"1/4-20"` and `"3/8-16"`.
- **`arca`** (a de facto standard; `Source.kind = "maker"`):
  - Specs: `arca.dovetail()`. Starting points: 38mm at the clamp face, 45° bevels narrowing toward the load face to about 32.8mm, a dovetail edge about 5mm tall.
  - Roles: `clamp_face` (face, the wide face the jaws close on), `load_face` (face, the camera or load side), `bevels` (face).
  - Rules:
    - `widest-at-clamp`: the clamp face is wider than the load face. This catches 1e's inverted plates.
    - `width`: within the clamps' accepted range.
    - `bevel-angle`.
    - `edge-height`.
  - Conventions: removable stop screws at both ends; anti-twist lip or pin; a slot for the camera screw.
  - Helpers: `arca.dovetail().profile(length)` gives the section `Sketch` in the right orientation.

### Task 8: The `cells` card and battery contacts

- **Specs:**
  - `cells.cell("AA" | "AAA" | "C" | "D")`: IEC 60086 maximum and minimum diameter and length, and the positive terminal's size.
  - `cells.holder(cell, count, contact)`: the bay for a cell between two contacts.
- **Catalog contacts:** a new catalog kind `Contact` (with its `kind` and aliases) holds Keystone-style battery contacts:
  - spring, flat and dual;
  - panel thickness, free and working lengths, contact force, and pitch for a dual.

  Each item is sourced to its maker's drawing. Add them to `catalog/data.py`, so `aicad catalog contact` finds them.
- **Roles:** `bay` (feature or face, the cradle), `negative_contact` and `positive_contact` (part or face), `panel` (face, optional).
- **Rules:**
  - `bay-diameter`: at least the cell's maximum diameter plus clearance;
  - `bay-length`: the length between contact faces holds the cell at minimum and maximum length within the spring's travel;
  - `panel`: the contact's panel thickness, when `panel` is bound.
- **Conventions:**
  - reversal ribs at the positive end (an opening of 5.5 to 7mm for AA);
  - polarity marks;
  - the box is not sealed, so cells can vent;
  - a chamfered wire exit with strain relief;
  - series cells alternate.
- **Helpers:** `cells.cell("AA").envelope()` gives a `Part` to place as context; the bay length calculation.

### Task 9: The `wood_screws` and `timber` cards

- **`wood_screws`:**
  - Specs: `wood_screws.screw(gauge or diameter, length, head="countersunk" | "pan")`. ISO 1478/US gauges #6 to #12: shank, clearance, pilot in softwood and hardwood, head diameter and countersink angle. Embedment is at least about 7 shank diameters into the holding piece. Withdrawal values come from the Wood Handbook, with its formula and inputs as sourced values.
  - Roles: `clearance_hole` and `pilot_hole` (pattern), `holding_piece` (part), `seat` (face, optional).
  - Rules: `clearance`, `pilot`, `embedment` (pilot depth into the holding piece), and `countersink` when `head="countersunk"` and `seat` is bound.
  - Conventions: countersunk flush on a carried or handled object; pilot every hole near an end.
  - Helpers: catalog `Bolt`-like items for wood screws, so `clearance()` works, and `spec.pilot(species)`.
- **`timber`:**
  - Specs: `timber.dimensional("2x4", standard="PS 20")`, `timber.metric(38, 89)` (EN 336), and `timber.plywood(thickness)`. Actual sections, and design values for SPF No.2 and C16 bending, are sourced (NDS supplement, EN 338).
  - Roles: `board` (part).
  - Rules: `section` (the board's cross-section matches within 0.5mm).
  - Conventions:
    - a cut list in stock lengths;
    - a beam bears on wood, not on bolts in shear;
    - brace in both planes;
    - a hardwood dowel, pinned, for a carried handle;
    - the tipping force of a free-standing object.
  - Helpers: `spec.stock_lengths`; `spec.fb` (allowable bending).

### Task 10: The `nema_motor` and `gridfinity` cards, moved from `working-to-a-standard`

- **`nema_motor`:**
  - Specs: `nema_motor.face(17 | 23)`: pilot, bolt square, screw and shaft, from `skills/working-to-a-standard/resources/numbers.md`'s rows and their sources.
  - Roles: `pilot` (feature), `holes` (pattern).
  - Rules: `pilot-fit`, `bolt-square`.
- **`gridfinity`:**
  - Specs: `gridfinity.bin(units_x, units_y, units_z)` and `gridfinity.baseplate(...)`.
  - Roles: `footprint` (face), `feet` (feature).
  - Rules: `grid` (footprint = units × 42mm − the clearance), `height` (units × 7mm, plus the lip).
  - Conventions: a stacking lip; magnet pockets optional.
- **Moving the tables.** `numbers.md` keeps its flange tables and points to the cards for what moved. `SKILL.md`'s "Decide first" table names the cards. The working-to-a-standard example (`example/parts/motor_plate.py`) is rewritten to use `nema_motor` and `follows()`, and still builds (its test in the suite).
- **Commit:** `M2e Task 10: the nema_motor and gridfinity cards; working-to-a-standard's tables moved; its example follows the card`.

---

### Task 11: The M2e held-out set

**Files:**
- Create: `evals/tasks/m2e/<task>/task.md`, `reference.md` and `task.toml` for six tasks; `evals/tasks/m2e/README.md`; `evals/tasks/m2e/LEAK-CHECK.md`.
- Modify:
  - `evals/tasks.py` (`SETS` gains `"m2e"`; a task's `task.toml` may carry `cards = [...]`, the cards that apply);
  - `evals/report.py` (the headline counts `m2e` as a held-out set);
  - `evals/tests/test_tasks.py`, `evals/tests/test_task_suite.py`.

**Design:**
- **The tasks.** Six tasks, as for 1e's fresh set (Decision 37; `evals/tasks/fresh/README.md` describes the process):
  - at least four touch a carded standard, in an object unlike the 1e fresh tasks. Candidates: a monitor-arm adapter plate (VESA 75 to 100); a two-cell AA torch or remote holder (cells); a Gridfinity bin with a divider (gridfinity); a workbench or step stool from dimensional lumber with screws (timber, wood_screws); a NEMA 17 motor mount (nema_motor); a duplex outlet plate (nema_wd6);
  - at least two touch no card, for example a bike-light mount on a handlebar or a cable chain link.
- **Who writes them.** Each task is researched and written by a fresh agent, as in 1e Task 11a. Its research note and `reference.md` list must-haves and the conventional design, with sources. The writers never read `src/aicad/cards/`, the card tests or `docs/superpowers/research/cards/`. They are given only spec §5's table of card names and scopes.
- **`cards = [...]`.** The controller fills it in after writing, from that table.
- **The leak check.** A fresh reviewer compares each task with `examples/`, every skill's example and text, and every card's examples. A task passes when no example or card example is the task's object or a near copy. Using a carded standard is expected, not a leak. The verdicts go in `LEAK-CHECK.md`.

- [ ] **Steps:**
  - `SETS` and the tests first (`uv run pytest evals/tests/test_tasks.py evals/tests/test_task_suite.py -q`);
  - then the tasks, one agent each, the leak check, and `task_suite` passing;
  - commit `M2e Task 11: the m2e held-out set: six tasks researched and written, the leak check passed`.

---

### Task 12: The arm, the baseline and the measures

**Files:**
- Modify:
  - `evals/model.py` (`ARMS` gains `"cards"`: the brief is unchanged, and the checkout has the cards);
  - `evals/metrics.py` (per session: `cards_applicable`, `cards_followed`, `follows_failed_last`, `follows_fixed`);
  - `evals/report.py` (`report --against` adds the spec §7.4 lines);
  - `evals/tests/test_metrics.py`, `evals/tests/test_report.py`, `evals/README.md`.

**Design of the measures:**
- **`cards_applicable`:** the task's `task.toml` `cards`.
- **`cards_followed`:** the cards named in the final gated build's tree `follows` (from `gates.json`'s build tree).
- **`follows_failed_last`:** `follows-rule` checks failing in the final build.
- **`follows_fixed`:** `follows-rule` failures seen in the trace's build records (the trace's `checks`) that pass in the final build. If the trace's check records do not carry the code, add `code` to the trace's per-check entry (a product change to `trace.py`, with its test) in this task.
- **The report adds:**
  - must-haves met on carded tasks against uncarded tasks, arm and baseline;
  - the follow rate (sessions on a carded task that followed at least one applicable card);
  - the fix rate (`follows_fixed` over the failures seen).

- [ ] **Steps:** tests first, then the code, the README, and `uv run pytest evals/tests -q`; then commit `M2e Task 12 (harness): the cards arm, card measures in metrics and the report`.

---

### Task 13: The runs and the adoption decision (controller-run)

- **The checkouts.**
  - `.worktrees/m2e-baseline` at master `8e312da` (before M2e; no cards);
  - `.worktrees/m2e-cards` at the `m2e` head after Task 12.
- **The runs.**
  - `plan --set m2e --attempts 2 --arm baseline --checkout .worktrees/m2e-baseline`, and the same with `--arm cards --checkout .worktrees/m2e-cards`.
  - prepare, run the sessions (sonnet, as in 1e), collect, gate (`--strict-aicad .worktrees/1e-arm-strict`), score (opus, with second scorers and rechecks), `metrics`, and the agreement (ask the user before accepting a shortfall).
  - `report --run <date>-cards --against <date>-baseline`.
- **The decision.** The 1e spec §7.3 rule decides. Record it in `evals/ADOPTION-m2e.md` with the spec §7.4 measures. If M2e does not ship, report what the card measures show before reverting anything; the user decides.
- **The findings.** `evals/findings/<date>/FINDINGS.md` covers what carded sessions still missed, and whether agents found and followed the cards.

### Task 14: Close M2e

- The M2e spec's status and outcome. The project spec §10's M2e row, and a "Milestone M2e: done" paragraph. The roadmap row. Friction items 151 and 154 resolved. The ledger.
- The final whole-branch review (opus), its fixes, one full suite, then `superpowers:finishing-a-development-branch`.

## Success criteria → their tests or measures

| Spec §7 | Where |
|---|---|
| 1. `follows()` binds and refuses; every rule passes and fails; failures read as specified; `aicad card` and MCP serve every card | Tasks 2–4 tests; each card task's tests |
| 2. Every card value has a source; `public` only where nothing else was open | `tests/test_cards_sources.py`; the research notes |
| 3. The new held-out set: ≥4 carded, ≥2 uncarded, leak-checked | Task 11, `LEAK-CHECK.md`, `evals/tests/test_task_suite.py` |
| 4. Fresh baseline and the arm; the adoption rule; carded vs uncarded, follow rate, fix rate | Tasks 12–13 |
| 5. No regression | the full suite at each task's end of fix round, and at close |

## Decisions this plan makes where the spec is silent

1. **`Sourced` subclasses `Quantity`.** Card values drop into any length param or arithmetic without unwrapping. The source travels with the constant, and is lost only after arithmetic, as derived values need no citation of their own.
2. **Rules measure through the measure engine's evaluator, by path.** That gives one measuring code path, so what a rule measures is what `aicad measure` shows the agent. No new OCP code goes in rules.
3. **The cards arm's brief is the baseline's.** The cards must be found through the product (the hint, the skill, the catalog), because that is what users get.
4. **New catalog items (6-32, 1/4-20, 3/8-16, contacts, wood screws) go in `aicad.catalog`,** sourced in comments as the existing items are, so `clearance()` and ports work with them. The cards reference them.
5. **The baseline checkout is master at `8e312da`.** It has the reverts and no cards, so the arm differs only by M2e.

## Self-review

- **Spec coverage.**
  - §1 card anatomy: Task 1, Tasks 5–10.
  - §2 `follows()`, including assemblies: Task 2.
  - §3 rules as checks and the text form: Task 3.
  - §4 discovery (`aicad card`, MCP, catalog, the reply, `card-available`, routing): Task 4.
  - §5 the cards: Tasks 5–10.
  - §6 exclusions: nothing in the plan does them.
  - §7: Tasks 11–14.
  - Decisions 1–9: the Global Constraints and the tasks.
- **Placeholders.** Card values are starting points, with research required by the contract, not left blank. Each task names its tests and commit.
- **Type consistency.** These names are the same in every task: `Follows`, `follows_records`, `run_follows`, `KernelMeasure`, `Measure`, `Outcome`, `Rule`, `Role`, `Spec.EXAMPLES`, `BuildResult.cards`, `card-available`, `follows-rule`, `bad-follows`.
