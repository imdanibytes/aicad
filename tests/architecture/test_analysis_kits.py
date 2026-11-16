"""Analysis kits out of the core (analysis layer spec §2.8): the core iterates the kit registry and never names a
kit. Outside `aicad.kits`, the kit list (`aicad.analysis.builtin_kits`) and the old paths kept as alias shims, no
module names an analysis kit's module, codes, plugins or words (`thermal`, `temps_ok`, `heat`, `too-hot`, ...), in
code, strings, docstrings or comments, but for the exceptions recorded here, each with why: the same English word in
another sense (a contactor's thermal current, a material's heat deflection temperature).

Each count is the one recorded, exactly: one that rises fails (make the core generic, or move the code into its kit);
one that falls fails too, so the record is lowered with it. `tools/audit_ceilings.py`'s `core_kit_terms` caps the
total from the source alone."""
from tests.architecture import source

# module: (count, why it stays)
ALLOWED = {
    "aicad.catalog_kinds": (1, "a 3D printer's heat bed among the catalogue kinds' synonyms"),
    "aicad.catalog_search": (1, "a search's example: \"m3 heat\" finds M3_HEATSET (a heat-set insert)"),
    "aicad.electrics.elec_help": (1, "the electrics page's advice on an enclosure's heat (cables_ok's ambient=)"),
    "aicad.electrics.mains_catalogue": (2, "a contactor's thermal current Ith, from its datasheet"),
    "aicad.fab.declare": (1, "a step note's example: heat a bearing on an induction heater"),
    "aicad.sim": (1, "the sim page's list of what a probe may read (flow or heat)"),
    "aicad.structure.data": (2, "printed materials' heat deflection temperature (HDT)"),
}


def _registry_terms() -> list:
    """Every built-in kit's terms as the registry has them (`kits.words()`: module, codes, plugin names, words), the
    core's own `declared` kit aside."""
    from aicad.analysis.kits import kits, words

    found = words()
    return [t for k in kits() if k.module.startswith("aicad.kits.") for t in found[k.name]]


def test_the_core_names_no_analysis_kit_but_its_recorded_exceptions():
    got = source.kit_term_counts(_registry_terms())
    allowed = {name: n for name, (n, _) in ALLOWED.items()}
    new = {name: n for name, n in got.items() if name not in allowed}
    assert not new, f"analysis kits' terms in the core (make it read the registry, aicad.analysis.kits): {new}"
    changed = {name: (got.get(name, 0), n) for name, n in allowed.items() if got.get(name, 0) != n}
    assert not changed, f"counts that moved (got, recorded): lower ALLOWED with them, or move the words: {changed}"


def test_the_named_words_are_named():
    """`thermal`, `temps_ok`, `heat` and `too-hot` are among the terms (the analysis layer's first kits')."""
    terms = {t.lower() for t in _registry_terms()}
    assert {"thermal", "temps_ok", "heat", "too-hot", "aicad.kits.thermal", "thermal.network",
            "electrics.losses"} <= terms


def test_the_source_reading_finds_what_the_registry_has():
    """The audit's measure (`source.kit_terms`, read without importing aicad) covers each kit's module, codes and
    words as the registry declares them."""
    from aicad.analysis.kits import kits

    read = source.kit_terms()
    for k in kits():
        if k.module.startswith("aicad.kits."):
            assert set(read[k.name]) == {k.module, *(c.code for c in k.codes), *k.words}, k.name


def test_every_exception_says_why():
    assert all(why.strip() for _, why in ALLOWED.values())


def test_a_core_module_naming_a_kit_is_caught():
    pattern = source.term_pattern(["thermal", "heat", "too-hot"])
    assert len(pattern.findall("from aicad import thermal  # Thermal: too-hot, heat")) == 4
    assert not pattern.findall("M3_HEATSET heat-set printed-near-heat too-hotter overheat")
