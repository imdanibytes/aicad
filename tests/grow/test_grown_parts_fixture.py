"""The grown bodies after-probe's example (`tests/fixtures/grown_parts`): a cast aluminium bell crank and a three-arm spider,
each grown from a brief by `Grow`. Each builds with every check passing (grown_ok's frame and plane-stress reads,
its holes' walls and the cast lints), and the spider, whose brief turns onto itself every 120deg, comes out 3-fold
symmetric (grown_ok's symmetry error 0)."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file

PROBE = Path(__file__).parent.parent / "fixtures" / "grown_parts"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(PROBE, tmp_path_factory.mktemp("p") / "probe_grow", ignore=IGNORE))


@pytest.mark.parametrize("part", ["parts/bellcrank.py", "parts/spider.py"])
def test_it_builds_with_every_check_passing(root, part):
    result = build_file(part, root=root)
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [(c.name, c.message) for c in bad]
    errors = [d for d in result.diagnostics if d.level == "error" and d.suppressed_reason is None]
    assert not errors, [(d.code, d.message[:200]) for d in errors]
    assert any(c.name.startswith("grown_ok") for c in result.checks)


def test_the_spider_is_three_fold_symmetric(root):
    result = build_file("parts/spider.py", root=root)
    [grown] = [c for c in result.checks if c.name.startswith("grown_ok")]
    text = f"{grown.measured} {grown.message}"
    m = re.search(r"symmetr\w*[^0-9]*([0-9.]+)\s*%", text)
    assert m, text
    assert float(m.group(1)) == 0.0
