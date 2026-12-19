"""Every relative link in the user docs (the README, the changelog, CONTRIBUTING.md when there is one, and the
guide, docs/guide/*.md) resolves to a file or folder in the repository: a Markdown link `[text](path)` or image, and
the README's HTML `src=` and `href=`. Links out (http, https, mailto) and anchors within a page are not followed; a
link's own anchor (`page.md#section`) is dropped before the path is checked.
Code (fenced blocks and inline spans) is not read."""
import re
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
DOCS = [REPO / "README.md", REPO / "CHANGELOG.md", REPO / "CONTRIBUTING.md", REPO / "ISSUES.md",
        *sorted((REPO / "docs" / "guide").glob("*.md"))]

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,}).*?^ {0,3}\1[`~]*[ \t]*$", re.M | re.S)
SPAN = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)", re.S)
MARKDOWN = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HTML = re.compile(r"""\b(?:src|srcset|href)\s*=\s*["']([^"']+)["']""")
OUTSIDE = ("http://", "https://", "mailto:", "#")


def _prose(text: str) -> str:
    """`text` without its fenced code blocks and inline code spans."""
    return SPAN.sub("", FENCE.sub("", text))


def links(text: str) -> list[str]:
    """The relative targets `text` links to, in order, anchors dropped."""
    prose = _prose(text)
    found = [m.group(1) for m in MARKDOWN.finditer(prose)] + [m.group(1) for m in HTML.finditer(prose)]
    return [target.split("#", 1)[0] for target in found if not target.startswith(OUTSIDE)]


def test_links_are_read_from_prose_only():
    text = ("[a](a.md) ![b](img/b.png \"title\") [c](https://x.org) [d](#here) [e](e.md#part) `[f](f.md)`\n"
            "<img src=\"g.png\"> <a href=\"h/\">h</a>\n```\n[i](i.md)\n```\n")
    assert links(text) == ["a.md", "img/b.png", "e.md", "g.png", "h/"]


@pytest.mark.parametrize("path", [p for p in DOCS if p.is_file()], ids=lambda p: str(p.relative_to(REPO)))
def test_every_relative_link_resolves(path):
    broken = [target for target in links(path.read_text(encoding="utf-8"))
              if target and not (path.parent / target).exists()]
    assert not broken, f"{path.relative_to(REPO)} links to missing files: {broken}"
