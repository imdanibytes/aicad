"""`tests.code_blocks`: the fenced blocks of a Markdown page that the docs tests build."""
import pytest

from tests.code_blocks import CodeBlock, code_blocks, project_blocks


SAMPLE = """# Sample

```python
from aicad import Box
```

```python fragment
self.body = Box(1 * mm, 1 * mm, 1 * mm)
```

```toml project.toml
[project]
process = "none"
```

Text.

```text
plain
lines
```
"""


def test_code_blocks_reads_each_fence():
    assert code_blocks(SAMPLE) == [
        CodeBlock("python", "", "from aicad import Box\n", 3),
        CodeBlock("python", "fragment", "self.body = Box(1 * mm, 1 * mm, 1 * mm)\n", 7),
        CodeBlock("toml", "project.toml", '[project]\nprocess = "none"\n', 11),
        CodeBlock("text", "", "plain\nlines\n", 18),
    ]


def test_an_unclosed_fence_after_the_sample_is_an_error():
    with pytest.raises(ValueError, match="unclosed code fence at line 23"):
        code_blocks(SAMPLE + "\n```python\nx = 1\n")


def test_an_unclosed_fence_names_its_line():
    with pytest.raises(ValueError, match="unclosed code fence at line 3"):
        code_blocks("a\n\n```python\nx = 1\n")


def test_a_longer_fence_holds_a_shorter_one():
    blocks = code_blocks("````text\n```python\nx\n```\n````\n")
    assert blocks == [CodeBlock("text", "", "```python\nx\n```\n", 1)]


PROJECT = """```python
first = 1
```

```toml project.toml
[project]
process = "fdm"
```

```python
second = 2
```

```python fragment
skipped = 3
```

```toml project.toml
[project]
process = "none"
```

```python
third = 3
```
"""


def test_project_blocks_pairs_each_building_block_with_its_project():
    pairs = [(block.code, project) for block, project in project_blocks(PROJECT)]
    assert pairs == [
        ("first = 1\n", None),
        ("second = 2\n", '[project]\nprocess = "fdm"\n'),
        ("third = 3\n", '[project]\nprocess = "none"\n'),
    ]


def test_tilde_fences_and_what_is_not_a_fence():
    text = ("~~~python\nx = 1\n```\n~~~\n"
            "```inline``` code at line start\n"
            "    ```python\n    indented code\n"
            "   ```text\n   three spaces\n   ```\n")
    assert code_blocks(text) == [CodeBlock("python", "", "x = 1\n```\n", 1),
                                 CodeBlock("text", "", "three spaces\n", 8)]


def test_an_info_string_with_a_backtick_opens_no_fence():
    assert code_blocks("``` a`b\nx\n") == []


def test_an_unclosed_fence_names_its_file(tmp_path):
    with pytest.raises(ValueError) as caught:
        code_blocks("~~~python\nx = 1\n```\n", tmp_path / "g.md")
    assert str(caught.value) == f"{tmp_path / 'g.md'}: unclosed code fence at line 1"
    with pytest.raises(ValueError, match="g.md: unclosed"):
        project_blocks("```python\n", "g.md")
