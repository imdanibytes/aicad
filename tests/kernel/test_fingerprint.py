"""Geometry fingerprinting (spec §5.4): a sha256 over a canonical
description of every solid in a built tree, stable across builds and
processes, and sensitive to any change in the geometry it built."""
import runpy
import subprocess
import sys
import textwrap
from pathlib import Path

from aicad.core.features import Box
from aicad.core.part import Part
from aicad.core.units import Length, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.fingerprint import describe, fingerprint

REPO_ROOT = Path(__file__).parents[2]
EXAMPLES = REPO_ROOT / "examples"
FIXTURE_PROJECTS = REPO_ROOT / "tests" / "fixtures" / "projects"


class Block(Part):
    width: Length = 40 * mm
    depth: Length = 20 * mm
    height: Length = 5 * mm

    def build(self):
        self.body = Box(self.width, self.depth, self.height)


class Enclosure(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.lid = Block()


def test_fingerprint_is_stable_across_two_builds():
    a = fingerprint(evaluate(Block()))
    b = fingerprint(evaluate(Block()))
    assert a == b


def test_fingerprint_changes_when_a_param_changes():
    a = fingerprint(evaluate(Block()))
    b = fingerprint(evaluate(Block(height=6 * mm)))
    assert a != b


def test_fingerprint_is_stable_for_a_nested_tree():
    a = fingerprint(evaluate(Enclosure()))
    b = fingerprint(evaluate(Enclosure()))
    assert a == b


def test_describe_names_the_part_path_volume_and_bounds():
    built = evaluate(Block())
    [entry] = describe(built)
    assert entry["path"] == "block"
    assert entry["volume"] == 40 * 20 * 5
    assert entry["bounds"] == [-20.0, -10.0, 0.0, 20.0, 10.0, 5.0]


def test_describe_lists_faces_sorted_with_surface_area_centroid_normal_and_tags():
    built = evaluate(Block())
    [entry] = describe(built)
    faces = entry["faces"]
    assert len(faces) == 6
    assert faces == sorted(faces, key=lambda f: (f["surface"], f["area"], f["centroid"], f["tags"]))
    for face in faces:
        assert face["surface"] == "GeomAbs_Plane"
        assert face["normal"] is not None
        assert isinstance(face["tags"], list) and face["tags"] == sorted(face["tags"])
    top = next(f for f in faces if f["tags"] == ["block.body.end"])  # canonical names (M2a Task 4)
    assert top["normal"] == [0.0, 0.0, 1.0]
    assert top["area"] == 40 * 20


def test_negative_zero_is_normalised_to_zero():
    class Centered(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    built = evaluate(Centered())
    [entry] = describe(built)
    for face in entry["faces"]:
        for value in [*face["centroid"], *(face["normal"] or [])]:
            assert value == 0.0 or not str(value).startswith("-0.0")
            assert str(value) != "-0.0"


def test_fingerprint_is_the_same_across_every_example():
    for path in sorted(EXAMPLES.glob("*.py")):
        module = runpy.run_path(str(path), run_name="__not_main__")
        part_classes = [
            v for v in module.values()
            if isinstance(v, type) and issubclass(v, Part) and v.__module__ != Part.__module__ and v is not Part
        ]
        for cls in part_classes:
            fp1 = fingerprint(evaluate(cls()))
            fp2 = fingerprint(evaluate(cls()))
            assert fp1 == fp2, f"{path.name}:{cls.__name__} is not deterministic"


def test_fingerprint_is_the_same_across_every_fixture_part():
    from aicad.project import build_file

    targets = [
        ("parts/pcb.py", FIXTURE_PROJECTS / "enclosure"),
        ("parts/enclosure.py", FIXTURE_PROJECTS / "enclosure"),
    ]
    for target, root in targets:
        result1 = build_file(target, root=root)
        result2 = build_file(target, root=root)
        assert result1.ok and result2.ok
        assert fingerprint(result1.built) == fingerprint(result2.built)


def test_fingerprint_is_independent_of_the_process():
    script = textwrap.dedent("""
        from aicad.core.features import Box
        from aicad.core.part import Part
        from aicad.core.units import mm
        from aicad.kernel.evaluate import evaluate
        from aicad.kernel.fingerprint import fingerprint

        class Block(Part):
            def build(self):
                self.body = Box(40 * mm, 20 * mm, 5 * mm)

        print(fingerprint(evaluate(Block())))
        """)
    out = subprocess.run(
        [sys.executable, "-c", script], cwd=REPO_ROOT, capture_output=True, text=True, check=True,
    ).stdout.strip()
    in_process = fingerprint(evaluate(Block(width=40 * mm, depth=20 * mm, height=5 * mm)))
    assert out == in_process
