"""`aicad help analyses` (analysis layer spec §2.7) is made from the registry, and the registry's readers are the
code's: every facet, fallback and reading check is on the page, and every module that reads a temperature or a
modulus through the layer is one a `READERS` entry names."""
import ast
from pathlib import Path

from aicad.analysis import FACETS, FALLBACKS, READERS
from aicad.analysis.help import analyses_text
from aicad.help.pages import TOPICS, topic_text

SRC = Path(__file__).resolve().parents[2] / "src" / "aicad"
READS = {"part_temperature", "cable_temperature", "cable_reading", "air_reading", "solved_reading", "part_modulus",
         "service_temp", "material_at"}
RULES = {"aicad.kernel.connections"}  # the shared service_temp rule: it reads for the modules that call it


def test_the_page_lists_the_registry():
    page = analyses_text()
    assert ("analyses", "aicad.analysis.help:analyses_text") in [(n, w) for n, w, _ in TOPICS]
    assert topic_text("analyses") == page
    for f in FACETS.values():
        assert f"{f.name}[{'|'.join(f.per)}]  {f.unit}" in page
    for name in FALLBACKS:
        assert f"{name} (v{FALLBACKS[name].version})" in page
    for r in READERS:
        assert f"{r.check}: {', '.join(r.facets)}" in page


def _readers() -> set:
    found = set()
    for path in SRC.rglob("*.py"):
        parts = path.relative_to(SRC.parent).with_suffix("").parts
        module = ".".join(parts[:-1] if parts[-1] == "__init__" else parts)
        if module.startswith("aicad.analysis") or module in RULES:
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                if name in READS:
                    found.add(module)
    return found


def test_every_module_that_reads_through_the_layer_is_a_listed_reader():
    listed = {m for r in READERS for m in r.modules}
    assert _readers() == listed
