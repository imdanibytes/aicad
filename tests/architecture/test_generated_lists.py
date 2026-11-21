"""Open core O6 (spec `docs/superpowers/specs/2026-11-19-aicad-open-core-design.md` §4.8): the lists that used to be
kept by hand are made from the registries and the file system, so a kit or an example added later is in every one of
them with no edit. These tests fail when a hand-kept list comes back:

- a diagnostic code the core lists (`aicad.diagnostics`) that only a kit raises: it is the kit's `Kit(warnings=)` or
  `Kit(stops=)`; and each kit's codes are raised in the kit;
- an MCP reference resource registered by hand: `aicad.mcp_server` serves one per `aicad help` topic, made from
  `aicad.help_pages.topic_resources()`;
- a test spelling out the registry's whole list of processes or `project.toml` sections (it goes stale with the next
  kit): read `process_kinds()` and `section_names()`.

The help index's grouping (core topics, then each kit's under the kit) is tests/test_kit_help.py's; the kit lists
tests read (`tests/architecture/test_audit.py`'s) come from `aicad.kit.builtin_files()`; the examples list is
tests/test_m2c_examples.py's, found on disk."""
import re
from pathlib import Path

from aicad import diagnostics
from aicad import kit as registry
from aicad.process import process_kinds
from aicad.settings import section_names

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src" / "aicad"
TESTS = REPO / "tests"

# a core code only a kit's source names, with why it stays the core's
CORE_ALLOWED = {
    "not-a-sheet": "an internal code (`INTERNAL`): its reason reaches the AI only inside the sheet kit's sheet-unfold "
                   "lint or a fab-pack gap, never as a diagnostic of its own",
}


def _sources() -> dict:
    return {p: p.read_text(encoding="utf-8") for p in SRC.rglob("*.py") if p != SRC / "diagnostics.py"}


def _naming(code: str, sources: dict) -> list:
    """The source files that name `code` as a string literal."""
    return [p for p, text in sources.items() if f'"{code}"' in text or f"'{code}'" in text]


def _kit_package(module: str) -> Path:
    return SRC.parent.joinpath(*module.split("."))


def test_no_core_code_is_raised_only_by_a_kit():
    sources = _sources()
    only_kits = {}
    for code in sorted(diagnostics.core_codes()):
        files = _naming(code, sources)
        if files and all(p.relative_to(SRC).parts[0] == "kits" for p in files):
            only_kits[code] = sorted({p.relative_to(SRC).parts[1] for p in files})
    stale = {c: kits for c, kits in only_kits.items() if c not in CORE_ALLOWED}
    assert not stale, f"codes the core lists that only kits raise: declare each in its kit's Kit(warnings=) or " \
                      f"Kit(stops=) and drop it from aicad.diagnostics: {stale}"
    assert set(CORE_ALLOWED) <= set(only_kits), "an allowance no longer needed: drop it"


def test_each_kits_codes_are_raised_in_the_kit():
    sources = _sources()
    missing = []
    for kit in registry.kits():
        if not kit.module.startswith("aicad.kits."):
            continue
        package = _kit_package(kit.module)
        for code in (*kit.warnings, *kit.stops):
            if not [p for p in _naming(code, sources) if package in p.parents or p == package.with_suffix(".py")]:
                missing.append((kit.name, code))
    assert not missing, f"a kit's declared code its source never names: {missing}"


def test_the_kits_codes_are_known_and_stopping_ones_stop():
    stops = {c for k in registry.kits() for c in k.stops}
    assert {"bad-gear", "bad-belt", "bad-seal", "bad-winding"} <= stops  # the mech, fluid and composite kits'
    assert stops <= diagnostics.stopping() and not stops & diagnostics.STOPPING
    assert not stops & set(diagnostics.allowable())
    warns = {c for k in registry.kits() for c in k.warnings}
    assert {"belt-mesh", "stall-thrust", "weld-acute"} <= warns and warns <= set(diagnostics.allowable())


def test_the_mcp_registers_no_reference_topic_by_hand():
    from aicad import mcp_server

    source = Path(mcp_server.__file__).read_text(encoding="utf-8")
    registered = re.findall(r"server\.resource\((\w+)", source)
    by_hand = [name for name in registered if str(getattr(mcp_server, name, "")).startswith("aicad://reference/")]
    assert not by_hand, f"reference resources registered by hand (made from help_pages.topic_resources()): {by_hand}"


def test_no_test_spells_out_the_registrys_lists():
    kinds = process_kinds().removesuffix(", none")
    sections = ", ".join(section_names())
    here = Path(__file__).resolve()
    found = [str(p.relative_to(REPO)) for p in TESTS.rglob("*.py") if p.resolve() != here
             and (kinds in (text := p.read_text(encoding="utf-8")) or sections in text)]
    assert not found, f"tests spelling out every process or section (read process_kinds(), section_names()): {found}"
