"""The MCP resources `aicad://guides`, `aicad://guides/{name}` and
`aicad://reference/frames`, and the prompts `design` and `review-structure`
(M2c Task 4). The server runs in-process, as in `tests/test_reference.py`."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")

import anyio  # noqa: E402
from mcp.server.mcpserver.exceptions import ResourceError  # noqa: E402

from aicad import guides  # noqa: E402
from aicad.guides import GuideError, guide_text, index_text  # noqa: E402
from aicad.mcp_server import FRAMES_URI, GUIDE_TEMPLATE, GUIDES_URI, INSTRUCTIONS, create_server  # noqa: E402
from aicad.prompts import design_prompt, review_structure_prompt  # noqa: E402
from aicad.reference import frames_text  # noqa: E402

FIXTURE = (Path(__file__).parent / "fixtures" / "guides").resolve()


@pytest.fixture(autouse=True)
def fixture_guides(monkeypatch):
    monkeypatch.setattr(guides, "GUIDE_DIRS", [FIXTURE])
    monkeypatch.setattr(guides, "REGISTERED", [])
    monkeypatch.setenv("AICAD_GUIDE_DIRS", str(FIXTURE))
    monkeypatch.setenv("AICAD_GUIDE_DIRS_ONLY", "1")


@pytest.fixture(scope="module")
def server():
    return create_server()


def run(fn, *args):
    return anyio.run(fn, *args)


def read(server, uri: str):
    [content] = list(run(server.read_resource, uri))
    return content


# --- resources --------------------------------------------------------------------------------------


def test_the_uris():
    assert (FRAMES_URI, GUIDES_URI, GUIDE_TEMPLATE) == ("aicad://reference/frames", "aicad://guides",
                                                         "aicad://guides/{name}")


def test_the_resources_are_listed_with_their_mime_types(server):
    resources = {str(r.uri): r for r in run(server.list_resources)}
    assert {uri: resources[uri].mime_type for uri in
            ("aicad://reference/features", FRAMES_URI, GUIDES_URI)} == {
        "aicad://reference/features": "text/plain", FRAMES_URI: "text/plain", GUIDES_URI: "text/plain"}
    assert "default-pose frames" in resources[FRAMES_URI].description
    assert "aicad guide" in resources[GUIDES_URI].description
    templates = {t.uri_template: t for t in run(server.list_resource_templates)}
    assert templates[GUIDE_TEMPLATE].mime_type == "text/markdown"
    assert templates[GUIDE_TEMPLATE].description.startswith("one design guide")


def test_the_frames_resource_is_the_cli_text(server):
    content = read(server, FRAMES_URI)
    assert content.content == frames_text()
    assert content.mime_type == "text/plain"


def test_the_guides_resource_is_the_index(server):
    content = read(server, GUIDES_URI)
    assert content.content == index_text()
    assert "alpha" in content.content and "beta" in content.content


def test_one_guide_is_its_text(server):
    content = read(server, "aicad://guides/beta")
    assert content.content == guide_text("beta")
    assert content.content.startswith("# Beta woodwork")
    assert content.mime_type == "text/markdown"


def test_an_unknown_guide_is_a_resource_error_listing_the_guides(server):
    with pytest.raises(ResourceError) as info:
        run(server.read_resource, "aicad://guides/nope")
    assert isinstance(info.value, GuideError)
    assert "nope" in str(info.value)
    assert "alpha, beta, topic" in str(info.value)


def test_the_resource_texts_are_the_cli_texts(capsys):
    from aicad.cli import main

    server = create_server()
    assert main(["help", "frames"]) == 0
    assert capsys.readouterr().out.rstrip("\n") == read(server, FRAMES_URI).content.rstrip("\n")
    assert main(["guide"]) == 0
    assert capsys.readouterr().out.rstrip("\n") == read(server, GUIDES_URI).content
    assert main(["guide", "alpha"]) == 0
    assert capsys.readouterr().out.rstrip("\n") == read(server, "aicad://guides/alpha").content


# --- prompts ----------------------------------------------------------------------------------------


def test_the_prompts_are_listed_with_their_arguments(server):
    prompts = {p.name: p for p in run(server.list_prompts)}
    assert {(a.name, a.required) for a in prompts["design"].arguments} == {
        ("object", True), ("process", False), ("material", False)}
    assert {(a.name, a.required) for a in prompts["review-structure"].arguments} == {("file", True)}
    assert prompts["design"].description and prompts["review-structure"].description


def prompt_text(server, name: str, arguments: dict) -> str:
    result = run(server.get_prompt, name, arguments)
    [message] = result.messages
    assert message.role == "user"
    return message.content.text


def test_the_design_prompt_with_process_and_material(server):
    text = prompt_text(server, "design", {"object": "a bookshelf", "process": "none", "material": "pine"})
    assert text == design_prompt("a bookshelf", "none", "pine")
    assert text.startswith("Design a bookshelf with aicad.\n\n1. Process and material. "
                           "Use process none and material pine. The process decides the structure")
    assert "Use process none and material pine." in text


def test_the_design_prompt_text_exactly():
    assert design_prompt("a hook") == """Design a hook with aicad.

1. Process and material. Choose the process and the material that suit it, and say why. The process decides the structure: a printed part, a CNC part and a piece of furniture of the same size are built differently.
2. Read the guide. Read aicad://guides and the guide for that process and material, then aicad://reference/features and aicad://reference/frames. Follow the guide's structure, joinery and rules of thumb.
3. Decide the pieces before modelling. One Part per physical piece (a board, a leg, a lid), each with its own process and material; an Assembly places them (.at, .on, joint) and holds the checks between them. Write the piece list with each piece's material and how it joins its neighbours.
4. Model. A param for every size someone would change; datums for shared levels; patterns for repeats; sketches and operations for shapes. Build after every edit and read the diagnostics.
5. Check. Add checks(): min_wall for printed parts; fits, no_interference and gap between parts; check() for the design's own rules. Measure the dimensions that matter and render iso and a section.
6. Iterate until the build is ok and every check passes. Then say where the design departs from the guide's conventions, and why."""  # noqa: E501


def test_the_design_prompt_without_process_or_material(server):
    text = prompt_text(server, "design", {"object": "a bookshelf"})
    assert text == design_prompt("a bookshelf")
    assert "Choose the process and the material that suit it, and say why." in text


def test_the_design_prompt_with_only_one(server):
    text = prompt_text(server, "design", {"object": "a box", "process": "fdm"})
    assert text == design_prompt("a box", "fdm")
    assert "Use process fdm; choose the material and say why." in text
    text = prompt_text(server, "design", {"object": "a box", "material": "oak"})
    assert text == design_prompt("a box", material="oak")
    assert "Use material oak; choose the process and say why." in text


def test_the_review_structure_prompt(server):
    text = prompt_text(server, "review-structure", {"file": "parts/bookshelf.py"})
    assert text == review_structure_prompt("parts/bookshelf.py")
    assert text == """Review the structure of parts/bookshelf.py against aicad's design guides.

1. Call build on parts/bookshelf.py. Its reply ends with the guides that match its processes and materials (guides: ...). Read each one.
2. Call inspect on parts/bookshelf.py for the part tree: the parts, each one's process and material, how each is placed, and its features.
3. Compare the model with the guide. Is each physical piece its own Part, in an Assembly? Does the structure follow the conventional design (continuous posts rather than stacked segments; a pocket over a solid base rather than a shell of everything)? Are the joints, fasteners and rules of thumb respected?
4. List each departure from convention: what the model does, what the guide expects, and the edit that would fix it. Say which departures are deliberate and sound.

Do not edit the file: report only."""  # noqa: E501


def test_instructions_point_to_the_guides():
    assert " ".join(INSTRUCTIONS.split()).endswith(  # the text wraps at 120 columns
        "Before modelling, read aicad://guides and the guide for the part's process and material (a build's reply "
        "lists the matching ones), and aicad://reference/frames for how u, v and n are chosen; the design prompt "
        "walks through the workflow.")


def test_no_old_spellings():
    texts = [INSTRUCTIONS, design_prompt("x"), design_prompt("x", "fdm", "pla"), review_structure_prompt("f.py")]
    assert not any("mate(" in t for t in texts)


# --- the kernel stays out ---------------------------------------------------------------------------


def test_serving_the_new_resources_and_prompts_never_loads_the_kernel():
    # the child inherits AICAD_GUIDE_DIRS(_ONLY): the fixture guides
    code = f"""
import sys, anyio
from aicad.mcp_server import create_server
server = create_server()
async def go():
    for uri in ("aicad://reference/features", "aicad://reference/frames", "aicad://guides", "aicad://guides/beta"):
        list(await server.read_resource(uri))
    await server.get_prompt("design", {{"object": "a shelf"}})
    await server.get_prompt("review-structure", {{"file": "parts/a.py"}})
anyio.run(go)
assert 'OCP' not in sys.modules and 'aicad.kernel' not in sys.modules, sorted(sys.modules)
"""
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr


def test_a_guide_that_does_not_load_is_a_resource_error_naming_the_file(tmp_path, monkeypatch):
    broken = tmp_path / "broken.md"
    broken.write_text("no front matter\n")
    monkeypatch.setenv("AICAD_GUIDE_DIRS", os.pathsep.join([str(FIXTURE), str(tmp_path)]))  # the fixtures and the broken one, nothing installed
    server = create_server()
    with pytest.raises(ResourceError) as info:
        run(server.read_resource, "aicad://guides/broken")
    assert not isinstance(info.value, guides.UnknownGuideError)
    assert str(broken) in str(info.value)
    assert read(server, "aicad://guides/alpha").content == guide_text("alpha")  # the others still serve
