"""The design audit of 2026-11-08 (https://claude.ai/artifact/ETkmRFNLXu1fZWZxHU64A8) as tests: the red phase.

Two kinds of test, so the suite stays green while the code is not there yet:

- **Targets** are where the audit says the code should end up. Each is `xfail(strict=True)` while it fails: it
  shows as `x` in a normal run, and as soon as a refactor makes it pass the strict XPASS fails the run, which is the
  cue to delete its entry from `RED` below, so the target becomes a guard that keeps it true. See the red view with
  `uv run pytest tests/architecture --runxfail`.
- **Ceilings** (`test_ceiling`) cap the audit's counts at their recorded values in `ceilings.json`: they may only go
  down. After a refactor lowers one, record it with `uv run python tools/audit_ceilings.py`.

The targets are a first cut of the long-term shape, not a contract: revise a target's rule here (and its `RED`
entry) when the plan changes. The convention for check names (P2-2's three styles) is not codified yet: it waits on
Daniel's pick.
"""
from collections import Counter
import ast
import importlib
import json
import re
import sys
import tomllib
from importlib.metadata import packages_distributions
from pathlib import Path

import pytest

from tests.architecture import source as s

CEILINGS = Path(__file__).with_name("ceilings.json")

# target -> the audit finding it codifies; a target listed here is expected to fail today (strict xfail)
RED = {
    "test_foundation_imports_only_foundation": "P1-2: process and profile reach up to the process rules (phase 4)",
    "test_no_cycles_between_subpackages": "P1-2: kits<->parts, parts<->structure, core->... cycles",
    "test_module_names_are_unique": "P1-1: 35 file names reused across packages",
}


def _fail(what: str, items) -> None:
    items = sorted(items)
    assert not items, f"{what} ({len(items)}):\n  " + "\n  ".join(map(str, items[:40]))


def test_every_package_the_source_imports_is_declared():
    """A package another dependency happens to bring in goes when that one drops it (#150): what `src/aicad` imports is
    in `pyproject.toml`, the MCP server's and a kit's in their extras."""
    project = tomllib.loads((s.SRC.parents[1] / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    def plain(name: str) -> str:
        return re.match(r"[\w.-]+", name)[0].lower().replace("-", "_")

    asked = {plain(d) for d in (*project["dependencies"], *(d for extra in project["optional-dependencies"].values()
                                                             for d in extra))}
    known = {top for top, dists in packages_distributions().items() if asked & set(map(plain, dists))}
    known |= {*sys.stdlib_module_names, "aicad", ""}
    known |= {"annotationlib",  # the standard library's from Python 3.14, imported only there
              "imageio_ffmpeg"}  # tried where the machine has no ffmpeg: its absence is said, with what to install
    loose = {f"{top} (imported by {m.name})" for m in s.modules().values()
             for top in {name.partition(".")[0] for name in m.top | m.lazy} - known}
    _fail("packages imported and not declared in pyproject.toml", loose)


# --- ceilings ---------------------------------------------------------------------------------------------------


def _ceilings() -> dict:
    return json.loads(CEILINGS.read_text())


@pytest.mark.parametrize("measure", sorted(_ceilings()))
def test_ceiling(measure):
    now, cap = s.measures()[measure], _ceilings()[measure]
    assert now <= cap, (f"{measure} rose to {now} (ceiling {cap}): the audit's counts may only go down "
                        "(tests/architecture/test_audit.py)")


def test_every_measure_has_a_ceiling():
    assert set(s.measures()) == set(_ceilings()), "record with: uv run python tools/audit_ceilings.py"


def test_every_red_entry_is_a_test():
    assert set(RED) <= {name for name in globals() if name.startswith("test_")}


# --- P1-2 layering -------------------------------------------------------------------------------------------------

# The layers, bottom up (phase 2's layer order). The foundation is pure vocabulary and settings every layer reads:
# errors and diagnostics, the process and material registry, the project profile and the kits' settings sections, the
# measure grammar, face tags and
# the run context. Core is the model (parts, features, the check protocol); everything else sits above it.
FOUNDATION = ("aicad.errors", "aicad.diagnostics", "aicad.process", "aicad.profile", "aicad.settings", "aicad.measure_parse",
              "aicad.refs", "aicad.store_gc", "aicad.check_run", "aicad.run_context", "aicad.levels",
              "aicad.check_index")
# core modules that import nothing of aicad above the foundation, which the foundation may use
CORE_LEAVES = ("aicad.core.units", "aicad.core.wording", "aicad.core.vec", "aicad.core.part_fields")


def _within(name: str, prefixes) -> bool:
    return any(name == p or name.startswith(p + ".") for p in prefixes)


def test_core_imports_only_core():
    """The core layer imports only itself and the foundation, lazily or not."""
    _fail("core imports from above it", {
        (m.name, i) for m in s.modules().values() if m.name.startswith("aicad.core")
        for i in s.internal(m.top | m.lazy) if not _within(i, ("aicad.core", *FOUNDATION))})


def test_foundation_imports_only_foundation():
    """The foundation imports only itself and core's leaves, lazily or not."""
    _fail("foundation imports from above it", {
        (m.name, i) for m in s.modules().values() if _within(m.name, FOUNDATION)
        for i in s.internal(m.top | m.lazy) if not _within(i, (*FOUNDATION, *CORE_LEAVES))})


def test_no_cycles_between_subpackages():
    _fail("subpackages that import each other (counting function-local imports)", s.cycles(s.package_graph()))


# --- P1-1 / P2-4 domain layout ---------------------------------------------------------------------------------------


def test_module_names_are_unique():
    """One name, one module: `cable_checks.py` is not in both `parts/` and `kernel/` (`help.py` excepted)."""
    _fail("file names used in more than one package", s.reused_basenames().items())


def test_each_process_lives_in_one_package():
    """A process's own modules (its rules, lints, fab writer, part check, blank) share a package below `aicad` that is
    not `aicad.kernel`: `aicad.<domain>.<process>`, say. A module several processes name (`aicad.kits.formed.mould`) is
    shared, not one's own."""
    from aicad.process import processes

    mods = s.modules()
    own = {kind: {p.lints_module, p.pack, *(f.split(":")[0] for f in (p.part_check, p.blank) if f)}
           for kind, p in processes().items()}
    uses = Counter(name for names in own.values() for name in names)
    bad = []
    for kind, names in own.items():
        named = {name for name in names if uses[name] == 1}
        if f"aicad.{kind}_rules" in mods:
            named.add(f"aicad.{kind}_rules")
        named.discard(None)
        if len(named) < 2:
            continue
        parts = [n.split(".") for n in named]
        common = []
        for level in zip(*parts):
            if len(set(level)) > 1:
                break
            common.append(level[0])
        if ".".join(common) in ("", "aicad", "aicad.kernel"):
            bad.append((kind, sorted(named)))
    _fail("processes spread across packages", bad)


def test_kernel_is_under_a_quarter_of_the_source():
    """kernel/ keeps evaluation, ops, measurement and render; domain OCP code lives with its domain."""
    assert s.measures()["kernel_line_share_pct"] <= 25


# --- P1-3 part protocols -------------------------------------------------------------------------------------------

PARTISH = {"part", "node.part", "n.part", "child.part", "built.part", "self.part", "owner", "type(part)",
           "part.__class__"}


# predicates that say what kind of part a part is (a port's or a circuit's predicates are not about parts)
PART_PREDICATES = {"is_clip", "is_sheath", "is_cable", "is_wiring"}


def test_kernel_classifies_parts_by_traits():
    """The kernel asks a part's traits (`aicad.traits.has`), not its catalogue class or an `is_*` predicate."""
    from aicad.core.part import Part

    bad = []
    for m in s.modules().values():
        if not m.name.startswith("aicad.kernel"):
            continue
        imported = {}
        for node in ast.walk(m.tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith(("aicad.parts", "aicad.kits")):
                imported.update({a.asname or a.name: (node.module, a.name) for a in node.names})

        def part_class(name):
            module, attr = imported[name]
            obj = getattr(importlib.import_module(module), attr, None)
            return isinstance(obj, type) and issubclass(obj, Part)

        for node in ast.walk(m.tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                continue
            if node.func.id == "isinstance" and len(node.args) == 2:
                t = node.args[1]
                for e in t.elts if isinstance(t, ast.Tuple) else [t]:
                    if isinstance(e, ast.Name) and e.id in imported and part_class(e.id):
                        bad.append((m.name, node.lineno, f"isinstance(..., {e.id})"))
            elif node.func.id in PART_PREDICATES and node.func.id in imported:
                bad.append((m.name, node.lineno, f"{node.func.id}()"))
    _fail("kernel part classification by class or predicate", bad)


def test_part_attributes_read_are_declared():
    """`getattr(part, "x", default)` reads only fields `Part` (or `Assembly`) declares; a catalogue or kit part's own
    optional fields are declared once in `aicad.core.part_fields.OPTIONAL` and read with `optional(part, "x")`.
    (Private `_x` state of one class is left out.)"""
    from aicad.core.part import Assembly

    def declared(name):
        return any(name in vars(k) or name in getattr(k, "__annotations__", {}) for k in Assembly.__mro__)

    _fail("undeclared part attributes read with a default", {
        (mod, expr, name) for mod, expr, name in s.getattr_defaults()
        if expr in PARTISH and not name.startswith("_") and not declared(name)})


def test_optional_part_fields_are_declared():
    """Every `optional(part, "x")` names a field `OPTIONAL` declares, and every declared field is read somewhere."""
    from aicad.core.part_fields import OPTIONAL

    read = {(m.name, node.args[1].value) for m in s.modules().values() for node in ast.walk(m.tree)
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "optional" and len(node.args) == 2
            and isinstance(node.args[1], ast.Constant)}
    _fail("optional() of undeclared fields", {r for r in read if r[1] not in OPTIONAL})
    _fail("declared optional fields nothing reads", set(OPTIONAL) - {name for _, name in read})


# --- P2-1 module size ----------------------------------------------------------------------------------------------


def test_no_module_over_1500_lines():
    _fail("modules over 1,500 lines", {(m.name, m.lines) for m in s.modules().values() if m.lines > 1500})


def test_part_has_at_most_30_methods():
    tree = s.modules()["aicad.core.part"].tree
    part = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Part")
    n = sum(isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) for b in part.body)
    assert n <= 30, f"Part defines {n} methods"


CHECKS_FOREIGN = {"Spin", "Shift", "Roll", "Rotate", "Planar", "Composed", "Moved", "combine", "sum_shifts",
                  "screw_fits", "ScrewFits"}


def test_checks_holds_only_the_protocol():
    """`aicad.checks` is the declaration protocol; motions and the screw-fit domain live elsewhere (re-exported)."""
    _fail("domain code in aicad.checks", {d.name for d in s.defs(s.modules()["aicad.checks"]) if d.name in CHECKS_FOREIGN})


# --- P2-2 names ----------------------------------------------------------------------------------------------------

def _kits() -> tuple:
    """Every built-in kit's module (`aicad.kit.installed`, one per `aicad/builtin_kits/<name>.kit`: found, not
    listed, open core O6), and `aicad.structure`, whose names read as a kit's."""
    from aicad.kit import builtin, installed

    return (*(m for name, m in installed().items() if builtin(name)), "aicad.structure")


KITS = _kits()


def _public(module: str) -> dict:
    mod = importlib.import_module(module)
    names = getattr(mod, "__all__", None) or [n for n in vars(mod) if not n.startswith("_")]
    return {n: getattr(mod, n) for n in names if hasattr(mod, n)}


def test_no_kit_shadows_an_aicad_name():
    """A kit's name means what `aicad`'s does, or is another name: `mech.LinkPin` is not `aicad.Pin`."""
    import aicad

    bad = set()
    for kit in KITS:
        for name, obj in _public(kit).items():
            module = aicad._LAZY.get(name)
            if module and getattr(importlib.import_module(module), name) is not obj and not isinstance(obj, type(aicad)):
                bad.add((kit, name, module))
    _fail("kit names that shadow aicad's", bad)


# The part tests the spec's §4.2 names (they say what they check and fill no role a kit's check does), and the bundles a
# kit yields from in one go (`wood.checks(self)`, `weld.frame_checks(...)`)
PRIMITIVES = {"check", "min_wall", "max_overhang", "no_interference", "apart", "fits", "gap", "smooth", "screw_fits",
              "threads_mate", "reach"}


def test_every_check_ends_in_ok():
    """Phase 5 (Daniel, 2026-11-13): a check a part yields is named `<what>_ok` (`holds_ok`, `mech.turns_ok`), so a
    check reads as one; the old names are gone."""
    bad = set()
    for ns in ("aicad", *KITS):
        for name, obj in _public(ns).items():
            if (callable(obj) and getattr(obj, "__declares__", False) and not name.endswith("_ok")
                    and name not in PRIMITIVES and name != "checks" and not name.endswith("_checks")):
                bad.add((ns, name))
    _fail("checks not named <what>_ok", bad)


def test_public_class_names_are_unique():
    """Each public class name names one class across aicad (five `Load`s are five meanings).

    The skills' example projects (`aicad.skills.<skill>.example...`) are left out: they are user projects shipped
    beside a skill, not library classes, and a project's `Plate` or `Stand` is the user's own name to pick."""
    seen = {}
    for m in s.modules().values():
        if m.name.startswith("aicad.skills.") and ".example" in m.name:
            continue
        for d in s.defs(m, ast.ClassDef):
            if not d.name.startswith("_"):
                seen.setdefault(d.name, []).append(m.name)
    _fail("class names defined in more than one module", {(k, tuple(v)) for k, v in seen.items() if len(v) > 1})


def test_no_module_redefines_a_unit():
    """Units come from `aicad.core.units`; a kit does not mint its own `bar`."""
    units = {n for n in vars(importlib.import_module("aicad.core.units")) if not n.startswith("_")}
    bad = set()
    for m in s.modules().values():
        if m.name == "aicad.core.units":
            continue
        for node in m.tree.body:
            if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                    and getattr(node.value.func, "id", None) == "Quantity"):
                bad |= {(m.name, t.id) for t in node.targets if isinstance(t, ast.Name) and t.id in units}
    _fail("units redefined outside aicad.core.units", bad)


# --- P2-3 copied helpers -------------------------------------------------------------------------------------------



def test_no_copied_functions():
    """A helper is written once and imported: no function body is the same in two modules (shared homes:
    `aicad.core.vec`, `aicad.core.wording`, `aicad.core.graph`, `aicad.kernel.common`)."""
    _fail("functions copied between modules", {tuple(g) for g in s.copied_functions()})


# --- P3 tidy-ups ---------------------------------------------------------------------------------------------------

RUN_CONTEXT = {"aicad.run_context"}  # every ContextVar, the check run's among them


def test_context_vars_live_in_the_run_context():
    _fail("ContextVars outside the run context", set(s.context_var_modules()) - RUN_CONTEXT)


def test_no_milestone_tags_in_source():
    """Provenance ("R2 fix D", "batch 9", "probe b") belongs in git and the specs, not the code."""
    _fail("milestone tags", s.milestone_tags().items())


def test_missing_aicad_name_is_attribute_error():
    import aicad

    with pytest.raises(AttributeError) as err:
        aicad.no_such_name_here  # noqa: B018
    assert type(err.value).__name__ in ("AttributeError",), type(err.value).__name__
