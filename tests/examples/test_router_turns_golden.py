"""E4's identity oracle on the router (the rigs and springs are in `tests/mech/test_members_golden.py`, whose golden
this shares): the router's `turns` checks, its drag chains in the sweep, built with only those.

Re-record (only on purpose):

    AICAD_RECORD_GOLDEN=1 uv run pytest tests/examples/test_router_turns_golden.py"""
import shutil
from pathlib import Path

import pytest

from tests.mech.test_members_golden import REPO, IGNORE, _compare, _reply


CHECKS = [("router_turns", "examples/router", "parts/router.py", ("turns",))]


@pytest.mark.slow
@pytest.mark.parametrize("key,example,target,only", CHECKS, ids=[c[0] for c in CHECKS])
def test_router_turns_unchanged(key, example, target, only, tmp_path):
    from aicad import build_file

    root = Path(shutil.copytree(REPO / example, tmp_path / Path(example).name, ignore=IGNORE))
    got = _reply(build_file(target, root=root, only=list(only), level="heavy"), root)  # swept in full, as recorded
    assert got["checks"], f"{key}: no check ran"
    _compare(f"checks:{key}", got)
