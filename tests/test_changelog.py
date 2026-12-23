"""`tools/changelog.py`: the changes' fragments read, and joined at a release."""
import pytest

from tools import changelog

LOG = "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- one\n\n### Fixed\n\n- old bug\n\n## [0.1.0] - 2026-12-19\n\n- first\n"


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "changes").mkdir()
    (tmp_path / "CHANGELOG.md").write_text(LOG, encoding="utf-8")
    (tmp_path / "changes" / "b.md").write_text("### Fixed\n\n- b's\n", encoding="utf-8")
    (tmp_path / "changes" / "a.md").write_text("### Added\n- a's\n  over two lines\n\n### Fixed\n- a's fix\n", encoding="utf-8")
    return tmp_path


def test_every_fragment_here_reads():
    for path in changelog.fragments(changelog.REPO):
        changelog.read(path.read_text(encoding="utf-8"), path.name)


def test_a_release_joins_the_fragments_under_one_heading_each(repo):
    changelog.release(repo, "0.2.0", "2027-01-15")
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8") == (
        "# Changelog\n\n## [Unreleased]\n\n## [0.2.0] - 2027-01-15\n\n### Added\n\n- one\n- a's\n  over two lines\n\n"
        "### Fixed\n\n- old bug\n- a's fix\n- b's\n\n## [0.1.0] - 2026-12-19\n\n- first\n")
    assert changelog.fragments(repo) == []


@pytest.mark.parametrize("text, why", [("- a line\n", "above the first heading"), ("## Added\n- x\n", "is none of"),
                                       ("### New\n- x\n", "is none of"), ("### Added\n", "no line under")])
def test_a_fragment_that_does_not_read_is_refused(text, why):
    with pytest.raises(changelog.BadFragment, match=why):
        changelog.read(text)
