"""The repository's root conftest: loads the suite's plugin (named test groups
as markers, and `--record-deps` for `tools/affected_tests.py`)."""
pytest_plugins = ["tools.testing.plugin"]
