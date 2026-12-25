"""Kit help (kit help spec, 2026-11-17): every kit ships its own help beside its code (`help.toml`), and `aicad help`,
`aicad help <name>`, `aicad help --find` and the MCP resources read it, so the core names no kit.

- Every kit under `aicad.kits` that exports names ships a help file; so does every registered analysis kit.
- Every kit export (classes too) has a name page, `aicad help <prefix>.<Name>`, with a docstring, and `--find` holds
  it (the after-probe's misses: `rf.PatchArray`, `thermal.enclosure`).
- The core's topic list and namespaces hold no kit; the kits' topics are in the index and served as resources.
- A help file with a key the format lacks, a page that is no "module:function", or a topic or prefix two kits take is
  refused, naming the file.
- The thermal topic says what thermal.enclosure models (it used to say an enclosure's air was not modelled)."""
import inspect
import pkgutil
import re
import sys
from importlib import import_module
from pathlib import Path

import pytest

from aicad.help import kit_files as kit_help
from aicad.help.kit_files import KitHelpError, parse


def _kit_modules() -> list:
    import aicad.kits

    out = []
    for info in pkgutil.iter_modules(aicad.kits.__path__):
        module = import_module(f"aicad.kits.{info.name}")
        if not info.name.startswith("_") and getattr(module, "__all__", None):
            out.append(module.__name__)
    return out


def test_every_kit_that_exports_names_ships_help():
    missing = [m for m in _kit_modules() if kit_help.read(m) is None]
    assert not missing, f"kits without a help file (help.toml, or <kit>.help.toml beside a one-file kit): {missing}"
    from aicad.kit import every_kit

    unhelped = [k.module for k in every_kit() if k.module.startswith("aicad.kits.") and kit_help.read(k.module) is None]
    assert not unhelped, f"analysis kits without a help file: {unhelped}"
    assert {h.module for h in kit_help.kits()} >= set(_kit_modules())


def _exports():
    for h in kit_help.kits():
        for name in import_module(h.module).__all__:
            yield h, name


def test_every_kit_export_has_a_name_page_with_a_docstring():
    from aicad.help.names import name_text, resolve

    undocumented, unresolved = [], []
    for h, name in _exports():
        shown = f"{h.prefix}.{name}"
        try:
            [(got, importing, obj)] = resolve(shown)
        except Exception as e:  # noqa: BLE001 - collected and reported together
            unresolved.append(f"{shown}: {e}")
            continue
        assert got == shown and importing == h.imports
        if (inspect.isclass(obj) or inspect.isfunction(obj)) and "(no docstring)" in name_text(shown):
            undocumented.append(shown)
    assert not unresolved, unresolved
    assert not undocumented, f"kit exports with no docstring (their help page is empty): {undocumented}"


@pytest.mark.parametrize("name, header", [
    ("rf.PatchArray", "rf.PatchArray  (from aicad.kits import rf)"),
    ("PatchArray", "rf.PatchArray  (from aicad.kits import rf)"),
    ("thermal.enclosure", "thermal.enclosure  (from aicad.kits import thermal)"),
    ("growth.gap_hot_ok", "growth.gap_hot_ok  (from aicad.kits import growth)"),
    ("cabinet.Door", "cabinet.Door  (from aicad.kits import cabinet)"),
    ("mech.Swing", "mech.Swing  (from aicad.kits import mech)"),
    ("weld.Weight", "weld.Weight  (from aicad.kits import weld)"),
])
def test_help_of_a_kit_name(name, header, capsys):
    from aicad.cli import main

    assert main(["help", name]) == 0
    assert capsys.readouterr().out.splitlines()[0] == header


def test_find_holds_every_kit_class_and_function():
    """Each kit class and function is a page `--find` searches: its own, or the one of the name that gives the same
    object first (`controller_ok` is aicad's own too; `fluid.xring` is `fluid.x_ring`)."""
    from aicad.help.find import corpus, find
    from aicad.help.names import exported, value_of

    labels = {d.label for d in corpus()}
    covered = {id(value_of(e)) for e in exported(pure=True) if f"help {e.shown}" in labels}
    missing = [f"{h.prefix}.{n}" for h, n in _exports()
               if (inspect.isclass(o := getattr(import_module(h.module), n)) or inspect.isfunction(o))
               and id(o) not in covered]
    assert not missing, missing
    for words, label in ((["PatchArray"], "help rf.PatchArray"), (["thermal.enclosure"], "help thermal.enclosure")):
        hits = find(words)["hits"]
        assert label in [hit["source"] for hit in hits[:5]], (words, [hit["source"] for hit in hits])


def test_every_import_a_help_page_shows_works():
    """The first line anyone copies: `from aicad import thermal` stood on the thermal page after the kits moved."""
    from aicad.help.find import corpus

    shown = {(d.label, m[0].strip().rstrip(";")) for d in corpus() if d.label.startswith("help ")
             for m in re.finditer(r"from aicad[\w.]* import (?:\w+(?: as \w+)?)(?:, \w+(?: as \w+)?)*", "\n".join(t for _, t in d.lines))}
    assert any("import thermal" in line for _, line in shown)
    wrong = []
    for label, line in sorted(shown):
        try:
            exec(line, {})
        except ImportError as e:
            wrong.append(f"{label}: {line}: {e}")
    assert not wrong, "\n".join(wrong)


def test_the_core_lists_no_kit():
    from aicad.help import pages as help_pages
    from aicad.help import names as help_names

    assert not [name for name, page, *_ in help_pages._CORE_TOPICS if page.startswith("aicad.kits.")]
    assert not [m for _, m, _ in help_names.NAMESPACES if m.startswith("aicad.kits")]
    source = Path(import_module("aicad.mcp_server").__file__).read_text(encoding="utf-8")
    assert not re.findall(r"^from aicad\.kits", source, re.M)


def test_kit_topics_follow_the_cores_grouped_by_kit():
    """Open core O6 (spec §4.8): `aicad help` lists the core's topics first, then each kit's under the kit."""
    from aicad.help.pages import core_topic_names, help_index_text, topic_names, topic_text

    names = topic_names()
    kit_names = [t.name for t in kit_help.topics()]
    assert {"gears", "belts", "cutting", "controller", "tip", "fluid", "composite", "fdm", "flex", "thermal", "rf",
            "growth", "vibration", "brand", "cabinet"} <= set(kit_names)
    core = len(core_topic_names())
    assert set(names[:core]) == core_topic_names() and list(names[core:]) == kit_names
    index = help_index_text().splitlines()
    for h in kit_help.kits():
        if not h.topics:
            continue
        at = index.index(f"  {h.prefix} kit ({h.imports})")  # after every core topic's line
        assert at > max(i for i, line in enumerate(index) if line.split()[:1] and line.split()[0] in
                        core_topic_names() and line.startswith("  " + line.split()[0]))
        for k, t in enumerate(h.topics, start=1):  # its topics right under it, a level in
            assert re.match(rf"^    {t.name} +{re.escape(t.summary)}$", index[at + k]), (h.module, index[at + k])
    for t in kit_help.topics():
        assert t.page.startswith(t.kit), f"{t.name}'s page {t.page} is outside its kit {t.kit}"
        assert topic_text(t.name).strip()


def test_the_thermal_topic_says_what_an_enclosure_models():
    from aicad.help.pages import topic_text

    page = " ".join(topic_text("thermal").split())
    assert "thermal.enclosure(inside, walls=, flow=, along=, convection=, name=)" in page
    assert "inside air and conduction along a long part are not modelled" not in page
    assert "thermal.enclosure" in next(t.summary for t in kit_help.topics() if t.name == "thermal")


def test_a_kit_outside_aicad_ships_its_help_the_same_way(tmp_path, monkeypatch):
    """A project's kit: its module and help file on the path, registered; its names and topic need no core edit."""
    from aicad import kit as registry
    from aicad.help.names import name_text
    from aicad.help.pages import help_index_text, topic_text

    (tmp_path / "sonar_kit.py").write_text(
        '"""A sonar kit."""\n__all__ = ["Ping", "sonar_text"]\n\n\nclass Ping:\n    """One ping."""\n\n\n'
        'def sonar_text():\n    """Its page."""\n    return "aicad help sonar: pings"\n', encoding="utf-8")
    (tmp_path / "sonar_kit.help.toml").write_text(
        'format = 1\nprefix = "sonar"\nimports = "import sonar_kit as sonar"\n\n[[topic]]\nname = "sonar"\n'
        'page = "sonar_kit:sonar_text"\nsummary = "pings and echoes"\n', encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    try:
        with registry.registered(registry.Kit(name="sonar", module="sonar_kit")):
            assert name_text("sonar.Ping").splitlines()[0] == "sonar.Ping  (import sonar_kit as sonar)"
            assert topic_text("sonar") == "aicad help sonar: pings"
            assert "  sonar " in help_index_text() and "pings and echoes" in help_index_text()
    finally:
        sys.modules.pop("sonar_kit", None)  # imported from this test's tmp dir: the next test's would be its own


@pytest.mark.parametrize("text, why", [
    ('prefix = "x"\npages = 1\n', "'pages' is no kit help key"),
    ("format = 2\n", "format 2; this aicad reads format 1"),
    ('prefix = "a-b"\n', "prefix is a Python name"),
    ('[[topic]]\nname = "t"\npage = "nocolon"\nsummary = "s"\n', "page is \"module:function\""),
    ('[[topic]]\nname = "t"\npage = "m:f"\n', "topic 't''s summary is non-empty text"),
    ('[[topic]]\nname = "t"\npage = "m:f"\nsummary = "s"\nwhen = 1\n', "'when' is no topic key"),
    ('[[topic]]\nname = "t"\npage = "m:f"\nsummary = "s"\n[[topic]]\nname = "t"\npage = "m:g"\nsummary = "s"\n',
     "two topics are named 't'"),
    ("prefix = \n", "not TOML"),
])
def test_a_bad_help_file_is_refused(text, why):
    with pytest.raises(KitHelpError) as e:
        parse(text, "aicad.kits.x", Path("x/help.toml"))
    assert why in str(e.value) and "x/help.toml" in str(e.value)


def test_defaults_are_the_modules_own_spelling():
    got = parse("", "aicad.kits.rf", Path("help.toml"))
    assert (got.prefix, got.imports, got.topics) == ("rf", "from aicad.kits import rf", ())


def test_a_projects_bad_help_is_left_out_and_named(tmp_path, monkeypatch):
    """A project's kit whose help file does not read, or takes a core topic or prefix or another kit's, is left out
    (named under `aicad help`); every other kit's help stays."""
    from aicad import kit as registry
    from aicad.help.names import name_text
    from aicad.help.pages import help_index_text, topic_names

    (tmp_path / "dup_kit.py").write_text('"""x"""\n__all__ = []\n', encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    for body, why in (('prefix = "dup"\n[[topic]]\nname = "rf"\npage = "dup_kit:f"\nsummary = "s"\n',
                       "topic 'rf' is aicad.kits.rf's too"),
                      ('prefix = "dup"\n[[topic]]\nname = "project"\npage = "dup_kit:f"\nsummary = "s"\n',
                       "topic 'project' is the core's"),
                      ('prefix = "rf"\n', "prefix 'rf' is aicad.kits.rf's too"),
                      ('prefix = "hole"\n', "prefix 'hole' is the core's"),
                      ('prefix = "dup"\npages = 1\n', "'pages' is no kit help key")):
        (tmp_path / "dup_kit.help.toml").write_text(body, encoding="utf-8")
        with registry.registered(registry.Kit(name="dup", module="dup_kit")):
            names = topic_names()
            index = help_index_text()
            assert why in index, (why, index[-400:])
            assert "rf" in names and "project" in names and names.count("rf") == 1
            assert name_text("rf.PatchArray").startswith("rf.PatchArray  (from aicad.kits import rf)")


def test_a_builtin_kits_bad_help_raises(monkeypatch):
    real = kit_help.read

    def bad(module):
        if module == "aicad.kits.rf":
            raise KitHelpError("rf/help.toml: broken")
        return real(module)

    monkeypatch.setattr(kit_help, "read", bad)
    with pytest.raises(KitHelpError, match="broken"):
        kit_help.kits()


@pytest.mark.parametrize("name, header", [
    ("Spindle", "cnc.Spindle  (from aicad.kits import cnc)"),  # the CNC kit's alone (open core O5)
    ("Foot", "Foot  (from aicad.parts import Foot)"),  # the core's own part, ahead of any kit
    ("Swing", "mech.Swing  (from aicad.kits import mech)"),
])
def test_a_bare_name_reads_the_core_first(name, header):
    from aicad.help.names import name_text

    assert name_text(name).splitlines()[0] == header


def test_a_projects_help_file_that_is_not_text_is_left_out_and_named(tmp_path, monkeypatch):
    from aicad import kit as registry
    from aicad.help.pages import help_index_text, topic_names

    (tmp_path / "raw_kit.py").write_text('"""x"""\n__all__ = []\n', encoding="utf-8")
    (tmp_path / "raw_kit.help.toml").write_bytes(b"\xff\xfe not text")
    monkeypatch.syspath_prepend(str(tmp_path))
    with registry.registered(registry.Kit(name="raw", module="raw_kit")):
        assert "raw_kit.help.toml does not read as UTF-8 text" in help_index_text() and "rf" in topic_names()
    assert "raw_kit" not in help_index_text()


def test_find_reads_a_kit_registered_after_its_first_search(tmp_path, monkeypatch):
    from aicad import kit as registry
    from aicad.help.find import find

    (tmp_path / "echo_kit.py").write_text(
        '"""x"""\n__all__ = []\n\n\ndef page():\n    return "the zyxecho topic"\n', encoding="utf-8")
    (tmp_path / "echo_kit.help.toml").write_text(
        'prefix = "echo"\nimports = "import echo_kit"\n[[topic]]\nname = "echo"\npage = "echo_kit:page"\n'
        'summary = "s"\n', encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    try:
        assert find(["zyxecho"])["total"] == 0
        with registry.registered(registry.Kit(name="echo", module="echo_kit")):
            assert find(["zyxecho"])["hits"][0]["source"] == "help echo"
        assert find(["zyxecho"])["total"] == 0
    finally:
        sys.modules.pop("echo_kit", None)


def test_find_counts_nearness_in_the_files_lines(tmp_path, monkeypatch):
    """Two docstrings side by side in the list but 60 lines apart in their file are not near each other."""
    from aicad.help import find as finder

    path = tmp_path / "far.py"
    path.write_text('"""alphaword"""\n' + "\n" * 60 + 'class C:\n    """betaword\n    gammaword"""\n', encoding="utf-8")
    monkeypatch.setattr(finder, "corpus", lambda: (finder.Doc("far.py", "example", finder._docstrings(path)),))
    assert not finder.find(["alphaword", "betaword"])["all_words"]
    assert finder.find(["betaword", "gammaword"])["all_words"]


def test_a_path_is_never_labelled_by_where_the_machine_keeps_it(tmp_path, monkeypatch):
    from aicad.help import find as finder

    page = finder.PACKAGE / "skills" / "x" / "example" / "ex.py"
    assert finder._path_label(page) == "src/aicad/skills/x/example/ex.py"
    monkeypatch.setattr(finder, "REPO", tmp_path)  # installed: no docs/guide beside it
    assert finder._path_label(page) == "aicad/skills/x/example/ex.py"
    assert finder._path_label(tmp_path / "else.py") == "else.py"
