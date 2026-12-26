"""Help discovery (the A1 after-probe 3's stuck points 8 and 11, its failed `aicad help`): `aicad help` alone lists
the topics, a line each, and the MCP server serves the same; `aicad help project` lists every key project.toml takes
(the parser's own, each with its default and what reads it); `aicad help api` gives any_of's signature and a call."""
import dataclasses
import inspect
import re
import tomllib

import anyio
import pytest

from aicad import Assembly, any_of, build, mm, reach
from aicad.core.surroundings import Surroundings
from aicad.analysis.kits import material_properties
from aicad.cli import _filled, main, parser
from aicad.help.pages import ANY_OF_EXAMPLE, TOPICS, api_text, help_index_text, project_text, topic_text
from aicad.kits import mech
from aicad.profile import (_CACHE_KEYS, _CATALOG_KEYS, _DRAWING_KEYS, _EXTENDS, _FITS_ALLOWANCES, _MATERIAL_KEYS,
                           _PROJECT_KEYS, Profile, gear_backlash_for, load_profile, read_value)
from aicad.settings import keys, section_names, sections
from aicad.strength import data
from aicad.tasks import DEFAULT_KEYS as TASK_KEYS
from tests.reach.test_reach_positions_and_holes import Block, Roof


def _help_choices() -> tuple:
    """The topics `aicad help --help` names: the argument takes an exported name too (quick fix 6), so it has no
    choices; its help lists the topics (filled in as it prints: `cli._filled`)."""
    [sub] = [a for a in parser()._actions if a.dest == "command"]
    [topic] = [a for a in sub.choices["help"]._actions if a.dest == "topic"]
    assert topic.choices is None
    listed = re.search(r"aicad help alone lists them: ([\w, ]+)\)", _filled(topic.help)).group(1)
    return tuple(listed.split(", "))


def test_help_alone_lists_every_topic(capsys):
    assert main(["help"]) == 0
    out = capsys.readouterr().out
    assert out == help_index_text() + "\n"
    names = [name for name, _, _ in TOPICS]
    assert tuple(names) == _help_choices() and "project" in names
    for name, _, summary in TOPICS:  # the core's a level in, a kit's two under its kit (open core O6)
        assert re.search(rf"^  (  )?{name} +{re.escape(summary)}$", out, re.MULTILINE), name


@pytest.mark.parametrize("name", [name for name, _, _ in TOPICS])
def test_each_topic_prints_its_page(name, capsys):
    assert main(["help", name]) == 0
    assert capsys.readouterr().out == topic_text(name) + "\n"


def test_the_mcp_serves_the_index_and_every_topic():
    """The reference resources are the topics, made from them (open core O6): one per topic, with its description,
    and none other."""
    from aicad.help.pages import topic_resources
    from aicad.mcp_server import INSTRUCTIONS, REFERENCE_URI, create_server

    server = create_server()
    listed = {str(r.uri): r for r in anyio.run(server.list_resources)}
    served = set(listed)
    assert {u for u in served if u.startswith(REFERENCE_URI + "/")} == {f"{REFERENCE_URI}/{n}" for n, _, _ in TOPICS}
    assert [(n, listed[f"{REFERENCE_URI}/{n}"].description) for n, _ in topic_resources()] == list(topic_resources())
    [index] = list(anyio.run(server.read_resource, REFERENCE_URI))
    assert index.content == help_index_text() and REFERENCE_URI in INSTRUCTIONS
    for name, _, _ in TOPICS:
        uri = f"{REFERENCE_URI}/{name}"
        assert uri in served, uri
        [page] = list(anyio.run(server.read_resource, uri))
        assert page.content == topic_text(name), name
    assert f"{REFERENCE_URI}/project" in INSTRUCTIONS


# --- aicad help project ---------------------------------------------------------------------------------------------

def _page_keys(text: str) -> dict[str, dict[str, str]]:
    """The page's `[section]` headers and, under each, its `  key = value` lines (the value up to two spaces)."""
    sections: dict[str, dict[str, str]] = {}
    current = None
    for line in text.splitlines():
        header = re.match(r"^\[([\w.<>]+)\]", line)
        if header:
            current = sections.setdefault(header.group(1), {})
            continue
        key = re.match(r"^  (\w+) = (.+?)(?:  |$)", line)
        if key and current is not None:
            current[key.group(1)] = key.group(2)
    return sections


def _parser_keys() -> dict[str, set[str]]:
    """Every key load_profile accepts, by section, from the parser's own tables and each kit's settings class."""
    return {"project": set(_PROJECT_KEYS), **{s: set(keys(cls)) for s, cls in sections().items()},
            "drawing": set(_DRAWING_KEYS), "surroundings": {f.name for f in dataclasses.fields(Surroundings)},
            "fits": {*Profile().fits, *_FITS_ALLOWANCES}, "materials": {_EXTENDS, *_MATERIAL_KEYS, *material_properties()},
            "material": set(_MATERIAL_KEYS), "cache": set(_CACHE_KEYS), "catalog": set(_CATALOG_KEYS),
            "tasks": set(TASK_KEYS)}


def test_every_other_material_property_is_on_the_materials_page():
    """`[materials.<name>]` takes every declared property: the project page lists `extends`, density and the parsed
    ones, and points to `aicad help materials` for the rest, which lists each with its unit."""
    from aicad.help.pages import materials_text
    from aicad.materials import properties

    text = materials_text()
    assert all(f"  {p.name} ({p.unit or 'no unit'}" in text for p in properties().values())
    assert "any other declared material property by its name (aicad help materials" in project_text()


def test_help_project_lists_every_key_the_parser_accepts():
    text = project_text()
    page = _page_keys(text)
    by_section = {name.split(".")[0]: keys for name, keys in page.items()}  # [materials.fr4] is [materials.<name>]
    accepted = _parser_keys()
    assert set(accepted) == set(section_names())
    assert "[printer]" not in text  # no old name: one name a section
    for section, keys in accepted.items():
        assert section in by_section, f"[{section}] is missing from aicad help project"
        missing = keys - set(by_section[section])
        assert not missing, f"[{section}] {sorted(missing)} missing from aicad help project"
        unknown = set(by_section[section]) - keys
        assert not unknown, f"[{section}] {sorted(unknown)} on the page, but the parser refuses them"


def test_help_projects_values_load_as_the_defaults(tmp_path):
    """The page's `key = value` lines, gathered into one project.toml, load; each one the page calls a default is."""
    page = _page_keys(project_text())
    toml = "\n".join(f"[{section}]\n" + "\n".join(f"{k} = {v}" for k, v in keys.items())
                     for section, keys in page.items())
    tomllib.loads(toml)  # the values are TOML as written
    (tmp_path / "project.toml").write_text(toml)
    loaded, default = load_profile(tmp_path / "project.toml"), Profile(process="fdm")
    for name in ("fdm.nozzle", "fdm.layer_height", "fdm.min_wall", "fdm.max_overhang", "fdm.max_round_top",
                 "fdm.print_direction", "fdm.build_volume", "fdm.walls", "fdm.infill", "fdm.skin", "fits", "hole_allowance",
                 "thread_clearance", "nut_allowance", "density"):
        assert read_value(loaded, name) == read_value(default, name), name
    assert gear_backlash_for(loaded) == gear_backlash_for(default)
    assert loaded.settings("fdm").safety == (data.SF_SHORT.value, data.SF_SUSTAINED.value)


def test_help_projects_process_line_lists_every_process_in_registry_order():
    """Review: the `[project] process` line had dropped cut and sewn; it is written from the registry, wrapped as the
    page is."""
    from aicad.help.pages import PAGE_WIDTH
    from aicad.process import processes

    text = project_text()
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith('  process = "fdm"'))
    end = next(i for i in range(start + 1, len(lines)) if not lines[i].startswith("    "))
    said = " ".join(line.strip() for line in lines[start:end])
    kinds = list(processes())
    assert f"{', '.join(kinds[:-1])} or {kinds[-1]}." in said, said
    assert all(len(line) <= PAGE_WIDTH for line in lines[start:end])


def test_help_project_names_what_reads_each_section():
    text = project_text()
    for words in ("thin-wall", "potential-overhang", "exceeds-build-volume", "load-across-layers", "min_wall()",
                  "max_overhang()", "holds", "screw_fits", "clearance(", "fit(", "hole.nut_trap", "mass(",
                  "aicad help lints", "bad-profile"):
        assert words in text, words


# --- aicad help api: any_of ------------------------------------------------------------------------------------------

def test_help_api_gives_any_of_its_signature_under_the_checks():
    lines = api_text().splitlines()
    [checks] = [i for i, line in enumerate(lines) if line.startswith("checks (")]
    assert "any_of" in lines[checks]
    note = "\n".join(lines[checks + 1:checks + 4])
    assert list(inspect.signature(any_of).parameters) == ["positions"] and "any_of(positions)" in note
    assert ANY_OF_EXAMPLE in note


class _Covered(Assembly):
    """The block's M3 pilot under a roof 10mm over it, the roof on a slide along x (tests/reach/test_reach_without.py)."""

    def build(self):
        self.block = Block()
        self.cover = Roof()
        self.slide = mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm), at=0 * mm)

    def checks(self):
        # the page's own example line, a constant of aicad.help.pages: it builds as printed
        yield eval(ANY_OF_EXAMPLE.removeprefix("yield "), {"reach": reach, "any_of": any_of, "mm": mm},
                   {"self": self})


def test_the_any_of_example_builds_and_passes():
    [c] = [c for c in build(_Covered()).checks if c.name.startswith("reach")]
    assert c.passed and "each in one position at least" in c.message, c.message
