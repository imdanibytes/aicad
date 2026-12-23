"""The changelog's fragments: each change writes `changes/<its own name>.md`, so two changes never edit one file.

    uv run python tools/changelog.py                    # the unreleased changes, as the release will list them
    uv run python tools/changelog.py release 0.2.0 2027-01-15   # joined into CHANGELOG.md, the fragments deleted

A fragment holds what a changelog section does: one or more of the headings `### Added`, `### Changed`,
`### Removed`, `### Fixed`, each over its lines."""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FOLDER = "changes"
HEADINGS = ("Added", "Changed", "Removed", "Fixed")
UNRELEASED = "## [Unreleased]"


class BadFragment(ValueError):
    """A fragment that is not headings over lines."""


def read(text: str, where: str = "a fragment") -> dict:
    """heading -> its lines, blank ones dropped."""
    out: dict = {}
    lines = None
    for line in text.splitlines():
        if line.startswith("#"):
            heading = line.removeprefix("### ").strip()
            if heading not in HEADINGS or not line.startswith("### "):
                raise BadFragment(f"{where}: {line!r} is none of {', '.join('### ' + h for h in HEADINGS)}")
            lines = out.setdefault(heading, [])
        elif line.strip():
            if lines is None:
                raise BadFragment(f"{where}: a line above the first heading: {line!r}")
            lines.append(line.rstrip())
    if not any(out.values()):
        raise BadFragment(f"{where}: no line under a heading")
    return out


def fragments(root: Path) -> list:
    return sorted((root / FOLDER).glob("*.md"))


def joined(parts: list) -> str:
    """The sections `read` gave, one after another under each heading."""
    return "\n\n".join(f"### {h}\n\n" + "\n".join(line for p in parts for line in p.get(h, ()))
                       for h in HEADINGS if any(p.get(h) for p in parts))


def unreleased(root: Path) -> str:
    """What the next release lists: the changelog's own Unreleased section, then the fragments'."""
    _, _, after = (root / "CHANGELOG.md").read_text(encoding="utf-8").partition(UNRELEASED)
    standing = after.partition("\n## ")[0]
    parts = [read(standing, "CHANGELOG.md")] if standing.strip() else []
    return joined([*parts, *(read(p.read_text(encoding="utf-8"), p.name) for p in fragments(root))])


def release(root: Path, version: str, date: str) -> None:
    path = root / "CHANGELOG.md"
    before, _, after = path.read_text(encoding="utf-8").partition(UNRELEASED)
    _, bar, older = after.partition("\n## ")
    path.write_text(f"{before}{UNRELEASED}\n\n## [{version}] - {date}\n\n{unreleased(root)}\n{bar}{older}",
                    encoding="utf-8")
    for p in fragments(root):
        p.unlink()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("release", nargs="*", metavar="release VERSION DATE")
    args = parser.parse_args(argv).release
    try:
        if not args:
            print(unreleased(REPO))
        elif len(args) == 3 and args[0] == "release":
            release(REPO, *args[1:])
        else:
            parser.error("give nothing, or: release VERSION DATE")
    except BadFragment as err:
        print(err, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
