"""R3 plan Decision 2: the solve store (`aicad.kernel.solve_store`), the sections' and the plates' persistent cache:
where it lives (`$AICAD_CACHE_DIR`, else the platform's user cache), one file per key under `sections/` or `plates/`,
written atomically and read leniently (a corrupt, truncated or unreadable entry is a miss, never an error), and the
suite's own store (tests/conftest.py), never the user's."""
import os
from pathlib import Path

import numpy as np
import pytest

from aicad.kernel import solve_store


def test_the_suite_never_touches_the_users_cache():
    """tests/conftest.py points the store at a session temp dir before any test runs."""
    here = Path(os.environ["AICAD_CACHE_DIR"])
    assert solve_store.store_dir() == here and here.is_dir()
    assert here != Path.home() / ".cache" / "aicad" and here != Path.home() / "Library" / "Caches" / "aicad"


@pytest.mark.parametrize("platform, xdg, expected", [
    ("darwin", None, ("Library", "Caches", "aicad")),
    ("linux", None, (".cache", "aicad")),
    ("linux", "xdg", ("xdg", "aicad")),
], ids=["macOS", "linux", "XDG_CACHE_HOME"])
def test_the_store_defaults_to_the_platforms_user_cache(monkeypatch, tmp_path, platform, xdg, expected):
    monkeypatch.delenv("AICAD_CACHE_DIR")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(solve_store.sys, "platform", platform)
    if xdg is None:
        monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    else:
        monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / xdg))
    assert solve_store.store_dir() == tmp_path.joinpath(*expected)


def test_an_empty_cache_dir_setting_is_unset(monkeypatch, tmp_path):
    monkeypatch.setenv("AICAD_CACHE_DIR", "")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "x"))
    monkeypatch.setattr(solve_store.sys, "platform", "linux")
    assert solve_store.store_dir() == tmp_path / "x" / "aicad"


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("AICAD_CACHE_DIR", str(tmp_path / "store"))
    return tmp_path / "store"


def test_a_value_round_trips_by_kind_and_key(store):
    key = solve_store.digest("a section", b"\x01\x02")
    value = {"j": 29350.25, "elements": 636, "source": "a warping solve", "K": np.arange(12.0).reshape(3, 4)}
    assert solve_store.get("sections", key) is None
    solve_store.put("sections", key, value)
    got = solve_store.get("sections", key)
    assert set(got) == set(value) and got["j"] == value["j"] and got["elements"] == 636
    assert got["source"] == "a warping solve" and isinstance(got["source"], str)
    np.testing.assert_array_equal(got["K"], value["K"])
    assert [p.relative_to(store).as_posix() for p in store.rglob("*") if p.is_file()] == [f"sections/{key}.npz"]
    assert solve_store.get("plates", key) is None  # the kinds are apart


def test_the_digest_names_its_inputs():
    a = solve_store.digest("v1", b"polygon")
    assert a == solve_store.digest("v1", b"polygon") and len(a) == 64 and int(a, 16) >= 0
    assert a != solve_store.digest("v2", b"polygon") and a != solve_store.digest("v1", b"polygon2")
    assert solve_store.digest("ab", "c") != solve_store.digest("a", "bc")  # the parts are delimited


@pytest.mark.parametrize("damage", [b"", b"not an npz at all", "truncated"])
def test_a_corrupt_entry_is_a_miss(store, damage):
    key = solve_store.digest("corrupt")
    solve_store.put("sections", key, {"j": 1.0})
    path = store / "sections" / f"{key}.npz"
    path.write_bytes(path.read_bytes()[:20] if damage == "truncated" else damage)
    assert solve_store.get("sections", key) is None
    solve_store.put("sections", key, {"j": 2.0})  # and a fresh solve replaces it
    assert solve_store.get("sections", key) == {"j": 2.0}


def test_an_unreadable_store_is_a_miss(store):
    store.parent.mkdir(exist_ok=True)
    store.write_text("a file where the store's directory should be")
    key = solve_store.digest("unreadable")
    assert solve_store.get("sections", key) is None
    solve_store.put("sections", key, {"j": 1.0})  # a store it cannot write is skipped, never an error
    assert solve_store.get("sections", key) is None


def test_a_write_is_atomic(store, monkeypatch):
    """A write lands whole or not at all: a temp file beside it, renamed over it; a failed rename leaves no file."""
    key = solve_store.digest("atomic")

    def fail(src, dst):
        raise OSError("disk full")

    with monkeypatch.context() as m:
        m.setattr(solve_store.os, "replace", fail)
        solve_store.put("plates", key, {"K": np.eye(6)})
    assert solve_store.get("plates", key) is None and not any(p.is_file() for p in store.rglob("*"))
    solve_store.put("plates", key, {"K": np.eye(6)})
    assert [p.name for p in (store / "plates").iterdir()] == [f"{key}.npz"]


@pytest.mark.parametrize("kind, key", [("section", "ab" * 32), ("sections", "../escape"), ("sections", "AB" * 32),
                                       ("plates", "ab")])
def test_a_bad_kind_or_key_is_refused(store, kind, key):
    with pytest.raises(ValueError):
        solve_store.get(kind, key)
    with pytest.raises(ValueError):
        solve_store.put(kind, key, {"j": 1.0})


def test_a_value_is_plain_data(store):
    """No pickles: a value is numbers, strings and arrays (a store file is read with allow_pickle=False)."""
    with pytest.raises(TypeError):
        solve_store.put("sections", solve_store.digest("object"), {"j": object()})
