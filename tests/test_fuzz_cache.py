"""Fuzz the build cache's two static judgements: which aicad package files
its source digest keys (`aicad.cache.UNKEYED`, `_keyed`), and which source
modules import dynamically (`_is_dynamic_import`, which makes a part
uncacheable). `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import ast
import hashlib
import keyword
import tempfile
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from aicad.cache import _DYNAMIC_MODULES, _DYNAMIC_NAMES, UNKEYED, _is_dynamic_import, _keyed, _package_sources

SEGMENT = st.from_regex(r"[a-z][a-z0-9_]{0,8}", fullmatch=True)
EXTENSION = st.sampled_from([".py", ".md", ".toml", ".json", ""])
UNKEYED_FILES = [name for name in UNKEYED if not name.endswith("/")]
UNKEYED_DIRS = [name for name in UNKEYED if name.endswith("/")]


@st.composite
def package_files(draw) -> tuple[str, bool]:
    """`(a path relative to the package, whether the digest keys it)`."""
    tail = draw(st.lists(SEGMENT, min_size=1, max_size=3))
    ext = draw(EXTENSION)
    kind = draw(st.sampled_from(["unkeyed file", "unkeyed dir", "skill example", "keyed"]))
    if kind == "unkeyed file":
        return draw(st.sampled_from(UNKEYED_FILES)), False
    if kind == "unkeyed dir":
        prefix = draw(st.sampled_from(UNKEYED_DIRS))
        if prefix == "skills/" and len(tail) > 1 and tail[1] == "example":
            tail[1] = "examples"  # a skill's example/ is keyed: that is the next kind
        return prefix + "/".join(tail) + ext, False
    if kind == "skill example":
        return f"skills/{draw(SEGMENT)}/example/" + "/".join(tail) + ext, True
    rel = "/".join(tail) + ext
    if tail[0] in {name.rstrip("/") for name in UNKEYED_DIRS} or rel in UNKEYED_FILES:
        rel = "k" + rel  # not one of UNKEYED's after all
    return rel, True


def _digest(base: Path) -> str:
    digest = hashlib.sha256()
    for rel, data in _package_sources(base):
        digest.update(rel.encode() + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


@given(file=package_files(), data=st.binary(max_size=32))
def test_a_file_changes_the_package_digest_exactly_when_it_is_keyed(file, data):
    rel, keyed = file
    assert _keyed(rel) is keyed, rel
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "seed-file.py").write_bytes(b"seed")  # no drawn path has a dash
        before = _digest(base)
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"edited " + data)
        assert (_digest(base) != before) is keyed, rel


IDENT = st.from_regex(r"[a-z_][a-z0-9_]{0,10}", fullmatch=True).filter(
    lambda s: not keyword.iskeyword(s) and s != "__future__")
DYNAMIC_FORMS = ["import {m}", "import {m} as {a}", "import {m}.{n}", "import {m}.{n} as {a}", "from {m} import {n}",
                 "from {m} import {n} as {a}", "from {m}.{n} import {a}"]


def _flagged(source: str) -> bool:
    return any(_is_dynamic_import(node) is not None for node in ast.walk(ast.parse(source)))


@given(module=st.sampled_from(sorted(_DYNAMIC_MODULES)), form=st.sampled_from(DYNAMIC_FORMS), alias=IDENT,
       name=IDENT, nested=st.booleans())
def test_every_form_of_importing_a_dynamic_module_is_flagged(module, form, alias, name, nested):
    """At the top level or inside a function, aliased or not, a submodule
    or a name from one."""
    statement = form.format(m=module, a=alias, n=name)
    source = f"def f():\n    {statement}\n" if nested else statement + "\n"
    assert _flagged(source), source


@given(module=IDENT, name=IDENT, alias=IDENT)
def test_a_static_import_of_another_module_is_not_flagged(module, name, alias):
    words = {module, name, alias}
    if words & (_DYNAMIC_MODULES | _DYNAMIC_NAMES):
        return
    source = f"import {module}\nfrom {module} import {name} as {alias}\nvalue = {module}.{name}({alias})\n"
    assert not _flagged(source), source
