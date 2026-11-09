"""Marks the audit's red targets (`test_audit.RED`) strict xfail."""
import pytest


def pytest_collection_modifyitems(config, items):
    from tests.architecture.test_audit import RED

    for item in items:
        reason = RED.get(getattr(item, "originalname", item.name))
        if reason and item.module.__name__.endswith("test_audit"):
            item.add_marker(pytest.mark.xfail(strict=True, reason=f"audit {reason}"))
