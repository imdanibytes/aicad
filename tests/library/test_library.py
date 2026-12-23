"""The parts catalog, phase 1 (`aicad.library`, `aicad help catalog`): one catalog over aicad's rows, the part classes
aicad and its kits export, and the project's own part classes, searched and used the same way."""
import json
import textwrap
from collections import Counter

import pytest

from aicad import library
from aicad.cli import main
from aicad.library import builtin
from aicad.profile import load_profile
from aicad.settings import ProfileError

KNOB = "examples/knob"


def _project(tmp_path, files: dict, toml: str = "[project]\nprocess = \"fdm\"\n"):
    (tmp_path / "project.toml").write_text(toml)
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text))
    return tmp_path


PARTS = {
    "parts/a.py": '''
        """Module summary."""
        from aicad import Assembly, Length, Part, mm
        from aicad.catalog import Bolt, M3
        from aicad.kits.mech import Nema


        class Base(Part):
            """A base plate."""
            width: Length = 40 * mm
            bolt: Bolt = M3
            note: str = "not a param"


        class Child(Base):
            depth: Length = 2 * mm + 1 * mm


        class Motor(Nema):
            """A motor of my own."""


        class Pair(Assembly):
            """Two plates."""


        class Plain:
            width: Length = 1 * mm
        ''',
    "lib/b.py": '''
        from parts.a import Child


        class Grandchild(Child):
            pass
        ''',
}


def test_the_sources_are_the_rows_the_kits_and_the_project_in_order():
    assert [s.name for s in library.sources()] == ["rows", "parts", "project", "remote"]
    assert [s.origin for s in library.sources()] == ["builtin", "builtin", "local", "remote"]


def test_every_kit_part_class_and_kit_row_is_an_entry():
    """A kit is in the catalog by its `__all__` alone: every Part class each kit module exports, and its rows."""
    from aicad.core.part import Part

    ids = {e.id for e in builtin.parts()}
    from importlib import import_module

    for module in builtin.kit_modules():
        mod = import_module(module)
        for attr in getattr(mod, "__all__", ()) or ():
            value = getattr(mod, attr, None)
            if isinstance(value, type) and issubclass(value, Part) and value.__module__.startswith(module):
                assert f"{module}:{attr}" in ids or any(e.ref == f"{module}:{attr}" for e in builtin.parts()) or \
                    any(getattr(builtin.get(e), "__name__", None) == value.__name__ for e in builtin.parts()), attr
    assert "aicad.kits.cabinet:GLAND_M16" in ids
    assert "aicad.kits.cabinet:KIT" not in ids  # a kit's registration is no row


def test_every_catalogue_row_has_a_name_of_its_own():
    """#142: two ball nuts of one display name, so `get` by name could reach neither."""
    names = Counter(e.name for source in library.sources() if source.name == "rows" for e in source.entries())
    assert [name for name, count in names.items() if count > 1] == []


def test_every_registered_analysis_kit_module_is_walked():
    from aicad.kit import every_kit

    walked = builtin.kit_modules()
    assert all(k.module in walked for k in every_kit() if k.name != "declared")


def test_a_part_class_entry_names_its_params_and_the_line_that_uses_it():
    e = library.find("cabinet.Cabinet")
    assert e.kind == "assembly" and e.origin == "builtin" and e.source == "aicad.kits.cabinet"
    assert [n for n, _ in e.params] == ["spec", "door_angle"]
    assert e.use.startswith("from aicad.kits import cabinet")
    nema = library.find("Nema")  # a kit part by its bare class name (open core O5: the mech kit's)
    assert nema.name == "mech.Nema" and nema.use == "from aicad.kits import mech  # mech.Nema"
    assert library.find("ShoulderBolt").use == "from aicad.parts import ShoulderBolt"


def test_get_gives_the_class_of_a_part_and_the_row_of_a_row():
    from aicad.catalog import M3
    from aicad.kits import cabinet
    from aicad.kits.mech import Nema

    assert library.get("Nema") is Nema
    assert library.get("bolt:M3") is M3
    assert library.get("cabinet.Cabinet") is cabinet.Cabinet
    assert library.get("cabinet.GLAND_M16") is cabinet.GLAND_M16
    assert library.get("Cabinet") is cabinet.Cabinet  # a kit part's bare class name, when one entry has it


def test_a_name_no_entry_has_is_refused_with_the_close_ones():
    with pytest.raises(library.LibraryError) as err:
        library.find("Nemma")
    assert err.value.code == "bad-catalog" and "Nema" in str(err.value)


def test_the_project_source_reads_part_classes_without_running_them(tmp_path):
    files = dict(PARTS)
    files["parts/boom.py"] = 'raise SystemExit("never run")\nfrom aicad import Part\n\n\nclass Boom(Part):\n    pass\n'
    root = _project(tmp_path, files)
    local = {e.name: e for e in library.entries(root, origin="local")}
    assert set(local) == {"Base", "Child", "Motor", "Pair", "Grandchild", "Boom"}
    assert local["Base"].params == (("width", "40mm"), ("bolt", "M3"))
    assert local["Child"].params == (("depth", "2mm + 1mm"),)
    assert local["Pair"].kind == "assembly" and local["Motor"].kind == "part"
    assert local["Base"].summary == "A base plate." and local["Child"].summary == "Module summary."
    assert local["Grandchild"].use == "from lib.b import Grandchild" and local["Grandchild"].file == "lib/b.py"
    assert local["Base"].id == "project:parts/a.py:Base"


def test_catalog_local_narrows_the_folders(tmp_path):
    root = _project(tmp_path, PARTS, "[catalog]\nlocal = [\"lib\"]\n")
    # lib alone: Grandchild's base, Child, is not read, so nothing says it is a part
    assert [e.name for e in library.entries(root, origin="local")] == []
    (root / "project.toml").write_text("[catalog]\nlocal = [\"lib\", \"parts/a.py\"]\n")
    assert sorted(e.name for e in library.entries(root, origin="local")) == ["Base", "Child", "Grandchild", "Motor",
                                                                              "Pair"]


def test_a_bad_catalog_key_is_refused_by_the_profile(tmp_path):
    (tmp_path / "project.toml").write_text("[catalog]\nlocal = \"parts\"\n")
    with pytest.raises(ProfileError, match="catalog.local"):
        load_profile(tmp_path / "project.toml")
    (tmp_path / "project.toml").write_text("[catalog]\nremote = []\n")
    with pytest.raises(ProfileError, match="catalog.remote"):
        load_profile(tmp_path / "project.toml")


def test_a_local_part_is_got_as_its_class(tmp_path):
    root = _project(tmp_path, PARTS)
    cls = library.get("Child", root)
    assert cls.__name__ == "Child" and cls._param_specs["depth"][2].value == 3.0


def test_a_name_two_entries_share_is_refused_naming_their_ids(tmp_path):
    root = _project(tmp_path, {"parts/n.py": "from aicad import Part\n\n\nclass ShoulderBolt(Part):\n    pass\n"})
    with pytest.raises(library.LibraryError) as err:
        library.find("ShoulderBolt", root)
    assert "aicad.parts:ShoulderBolt" in str(err.value) and "project:parts/n.py:ShoulderBolt" in str(err.value)
    assert library.find("project:parts/n.py:ShoulderBolt", root).origin == "local"


def test_search_puts_a_whole_name_first_then_the_rows_lookup_finds():
    hits = library.search("cabinet")
    assert hits[0].id == "aicad.kits.cabinet:Cabinet"
    m3 = library.search("m3")
    assert m3[0].id == "bolt:M3"  # lookup's rules: m3 is the socket head
    assert all(all(w in e.haystack() for w in ("gland", "m16")) for e in library.search("gland m16")
               if e.ref != "row" or e.source.startswith("aicad.kits"))
    assert [e.origin for e in library.search("knob", KNOB, origin="local")] == ["local"]


def test_a_registered_source_joins_with_no_core_edit(tmp_path):
    entry = library.Entry(id="toy:Widget", name="Widget", kind="part", origin="local", source="toy",
                          summary="a toy widget", use="from toy import Widget", ref="toy")
    library.register(library.Source("toy", "local", lambda root: [entry], "a test's", lambda e, root: "WIDGET"
                                    if e.source == "toy" else None))
    try:
        assert library.search("toy widget") == [entry]
        assert library.get("Widget") == "WIDGET"
        with pytest.raises(library.LibraryError):
            library.register(library.Source("toy", "local", lambda root: []))
    finally:
        library.unregister("toy")
    assert not library.search("toy widget")


def test_a_source_giving_no_entry_is_refused():
    library.register(library.Source("bad", "builtin", lambda root: ["not an entry"]))
    try:
        with pytest.raises(library.LibraryError, match="not an Entry"):
            library.entries()
    finally:
        library.unregister("bad")


def test_cli_lists_the_parts_after_the_rows(capsys):
    assert main(["catalog", "knob", "--root", KNOB]) == 0
    out = capsys.readouterr().out
    assert "parts catalog: 1 entry" in out and "part Knob (local: your project)" in out
    assert "use: from parts.knob import Knob" in out


def test_cli_shows_one_entry(capsys):
    assert main(["catalog", "--show", "Knob", "--root", KNOB]) == 0
    out = capsys.readouterr().out
    assert "id: project:parts/knob.py:Knob" in out and "params: radius=15mm" in out


def test_cli_sources_as_json(capsys):
    assert main(["catalog", "--sources", "--json", "--root", KNOB]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [s["name"] for s in out["sources"]] == ["rows", "parts", "project", "remote"]
    assert out["sources"][2]["count"] == 1


def test_cli_a_name_no_entry_has_is_an_error(capsys):
    assert main(["catalog", "--show", "Nemma", "--root", KNOB]) == 1
    captured = capsys.readouterr()
    assert "no catalog entry is named 'Nemma'" in captured.out + captured.err


def test_help_catalog_is_a_topic_and_find_reads_the_catalog():
    from aicad.help.find import find
    from aicad.help.pages import topic_names, topic_text

    assert "catalog" in topic_names() and "library.search" in topic_text("catalog")
    hits = find(["GLAND_M16"], limit=None)["hits"]
    assert any(h["source"] == "catalog cabinet.GLAND_M16" for h in hits)
