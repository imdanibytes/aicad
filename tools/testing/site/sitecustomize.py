"""Loaded by every Python subprocess of a `pytest --record-deps` run (the plugin
puts this directory on PYTHONPATH): records what the subprocess runs and
reads for the test file that started it (`tools/testing/deps_recorder.py`)."""
import os

if os.environ.get("AICAD_TESTDEPS_DIR") and os.environ.get("AICAD_TESTDEPS_TEST"):
    try:
        import importlib.util

        _path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "deps_recorder.py")
        _spec = importlib.util.spec_from_file_location("_aicad_deps_recorder", _path)
        _module = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_module)
        _recorder = _module.Recorder(os.path.join(os.environ["AICAD_TESTDEPS_DIR"], f"sub-{os.getpid()}.jsonl"))
        _recorder.switch(os.environ["AICAD_TESTDEPS_TEST"])
    except Exception:  # recording is best effort: never break the subprocess
        pass
