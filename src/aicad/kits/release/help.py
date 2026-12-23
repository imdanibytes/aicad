"""`aicad help release`: the release kit's page, the text the CLI prints and the MCP resource `aicad://reference/release`
serves. Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad release: part numbers, revisions, and what a change to a released part breaks (from aicad.kits import release)",
    "",
    "  release.part_number(self, \"RD-012\", \"A\")   in a part's build(): its number and revision",
    "  release.part_number(self, \"RD-012\", \"B\", was=\"A\")   a new revision, and the released one it replaces",
    "  release.freeze(result)   from Python, on a build whose checks passed: writes releases/RD-012-A.step for each "
    "numbered part that has none, never over one that is there. The file is what the workshop got: AP242, with sizes, "
    "datums and tolerances. Keep it in version control",
    "  yield release.revisions_ok(self)   in checks(): reads every numbered part below",
    "    release-changed: a released revision is no longer what was released: give it a new revision",
    "    release-breaks: a new revision may not do where the old one did, so it is another part and takes a new number",
    "",
    "A new revision does wherever the old one did when every surface another part meets is where it was and reaches as "
    "far, every size's limits and tolerance zones lie within the old ones, and the material and process are the same. "
    "A tighter revision passes, and says that parts already made to the old one may not do for it.",
    "",
    "Not in aicad yet: strength (run the assembly's own checks), a revision table on the drawing, approval and dates",
)


def release_text() -> str:
    """The text of `aicad help release` and of `aicad://reference/release` (no trailing newline)."""
    return "\n".join(_LINES)
