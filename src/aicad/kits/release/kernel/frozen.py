"""A release written to its file, and read back: one part's STEP (AP242) with its sizes, datums and tolerances, named by
its number, its revision in the product's version and its material and process in the product's description."""
import re
from pathlib import Path
from types import SimpleNamespace

from aicad.errors import AicadError
from aicad.kernel.export import _step, _with_bodies, _write
from aicad.kernel.pmi import bodies, marks_of, read, taken
from aicad.kits.release import file_of, number_of
from aicad.process import process_of

_PRODUCT = re.compile(r"(PRODUCT\('[^']*',\s*'[^']*',\s*)'([^']*)'")
_VERSION = re.compile(r"(PRODUCT_DEFINITION_FORMATION\w*\()'[^']*'")


def made_of(part, profile) -> str:
    """What a part is made of and how, as its release says it: `steel, turn`."""
    return f"{part.material}, {process_of(part, profile).value}"


def text_of(node, number, profile) -> str:
    """The STEP text that `node`'s part is released as."""
    name = f"{number.number} {number.revision}"
    data = _step([(SimpleNamespace(part=SimpleNamespace(path=number.number)), node.local_body)], name, marks_of(node))
    text = data.decode("latin-1")
    text = _PRODUCT.sub(lambda m: f"{m.group(1)}'{made_of(node.part, profile)}'", text)
    return _VERSION.sub(lambda m: f"{m.group(1)}'{number.revision}'", text)


def freeze(result) -> list:
    if not (result.ok and result.passed):
        raise AicadError("a release is of a build whose checks ran and passed: fix what failed, then release it",
                         code="bad-release")
    written, seen = [], {}
    for node in _with_bodies(result.built):
        number = number_of(node.part)
        if number is None or number.frozen is not None:
            continue
        text, key = text_of(node, number, result.profile), (number.number, number.revision)
        if key in seen:
            if seen[key] != text:
                raise AicadError(f"{node.part.path} and another part are both {' '.join(key)} and are not alike: give "
                                 "one of them its own number", code="bad-release")
            continue
        seen[key] = text
        path = Path(result.root) / file_of(*key)
        if path.exists():
            raise AicadError(f"{path} is there already: a release is never written over", code="bad-release")
        _write(path, text.encode("latin-1"))
        written.append(str(path))
    return written


def thawed(path: str) -> tuple:
    """`(body, its marks, what it is made of and how)`, of the release at `path`."""
    found = read(path)
    if found is None:
        raise AicadError(f"{path} cannot be read as STEP", code="bad-release")
    doc, reader = found
    marks, _ = taken(doc, reader.ChangeReader().StepModel())
    (_, shape), = bodies(doc)
    return shape, tuple(*marks.values() or [()]), _PRODUCT.search(Path(path).read_text(encoding="latin-1")).group(2)
