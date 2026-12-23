"""The release kit, `from aicad.kits import release`: part numbers, revisions, and what a change to a released part breaks.

    class Cap(Part):
        def build(self):
            ...
            release.part_number(self, "RD-012", "B", was="A")

    class Reducer(Assembly):
        def checks(self):
            yield release.revisions_ok(self)

A release is the STEP file the workshop got (AP242: shape, sizes, datums and tolerances), kept in the project as
`releases/RD-012-A.step`: `release.freeze(result)` writes one for each numbered part that has none. From then on the
file is what revision A is, and the model is compared with it.

`revisions_ok` reads every numbered part below its assembly:

- a released revision must still be what was released;
- a new revision must do wherever the old one did: every surface another part meets (the assembly's relations) is where
  it was and reaches as far, every size's limits and every tolerance zone lie within the old ones, and the material is
  the same. Every part made to the new revision is then one the old revision allowed, so no assembly needs asking. A
  part that fails this is another part, and takes a new number.

Pure Python: never imports OCP or `aicad.kernel`."""
import re
from dataclasses import dataclass

from aicad.analysis.kits import Code
from aicad.checks import Declaration, Measured, declares
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.records import Record, note, records_of
from aicad.core.units import value_text
from aicad.errors import AicadError, caller_source
from aicad.kit import Kit, function, register

FOLDER = "releases"
_NUMBER, _REVISION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._]*(-[A-Za-z0-9._]+)*"), re.compile(r"[A-Z]{1,2}|[0-9]{1,3}")


@dataclass(frozen=True)
class PartNumber(Record):
    """A part's `number` and `revision`, the one it `was`, and the `(file, sha256)` each was released as: None where the
    revision is not released yet (and for `was`, where there was none)."""

    number: str
    revision: str
    was: str | None
    frozen: tuple | None
    earlier: tuple | None


def file_of(number: str, revision: str) -> str:
    """Where a release is kept, below the project's root: `releases/RD-012-A.step`."""
    return f"{FOLDER}/{number}-{revision}.step"


def _released(number: str, revision: str) -> tuple | None:
    from aicad.project import project_file  # the loader imports the model layer

    try:
        return project_file(file_of(number, revision))
    except AicadError:
        return None


def part_number(part, number: str, revision: str, *, was: str | None = None) -> None:
    """`release.part_number(self, "RD-012", "B", was="A")`, in `build()`: this part's number and revision, and the
    released revision it replaces. `bad-release` for a second number, or a `was` that was never released."""
    source = caller_source()

    def bad(message: str) -> ModelError:
        return ModelError(message, path=part.path, code="bad-release", source=source)

    if not isinstance(number, str) or not _NUMBER.fullmatch(number):
        raise bad(f"release.part_number number is letters, digits, dots and dashes (\"RD-012\"), got {value_text(number)}")
    for name, rev in (("revision", revision), ("was", was)):
        if not (name == "was" and rev is None) and not (isinstance(rev, str) and _REVISION.fullmatch(rev)):
            raise bad(f"release.part_number {name} is one or two capital letters or a number (\"B\"), got {value_text(rev)}")
    if was == revision:
        raise bad(f"revision {revision} cannot replace itself")
    if any(isinstance(r, PartNumber) for r in part._records):
        raise bad("release.part_number is said once in a part")
    earlier = None if was is None else _released(number, was)
    if was is not None and earlier is None:
        raise bad(f"{number} {was} was never released: there is no {file_of(number, was)}")
    note(PartNumber(number, revision, was, _released(number, revision), earlier, source=source))


def number_of(part) -> PartNumber | None:
    """What `part`'s `build()` said of its number."""
    return next(iter(records_of(part, PartNumber)), None)


def freeze(result) -> list:
    """Release every numbered part of `result` (a build whose checks ran and passed) that has no release yet: writes its
    file, never over one that is there, and returns the paths written."""
    return function("aicad.kits.release.kernel.frozen:freeze")(result)


@dataclass(frozen=True, eq=False)
class RevisionsOk(Declaration):
    """`release.revisions_ok(self)`."""

    measured_by = Measured("aicad.kits.release.kernel.compared:run")
    levels = ("medium",)
    reads_world = False

    of: object = None

    def default_name(self) -> str:
        return f"release.revisions_ok({self.of.path})"


@declares
def revisions_ok(of, *, name: str | None = None, runs_at: str | None = None) -> RevisionsOk:
    """`yield release.revisions_ok(self)`: every numbered part in `of` is what its revision was released as, or, not
    released yet, does wherever the revision it replaces did (the kit's own page says how that is decided).
    `release-changed`: a released revision was changed. `release-breaks`: a new revision that is another part."""
    source = caller_source()
    if not isinstance(of, Part):
        raise ModelError(f"release.revisions_ok takes a part or an assembly, got {value_text(of)}", code="bad-check-args",
                         source=source)
    return RevisionsOk(of, name=name, source=source)


KIT = register(Kit(
    name="release", module=__name__, requires=("gdt",),
    summary="part numbers and revisions: a released part stays as released, and a new revision does where the old one did",
    codes=(Code("release-changed", "release.revisions_ok: a released revision is no longer what was released",
                analysis_only=False),
           Code("release-breaks", "release.revisions_ok: a new revision does not do wherever the old one did",
                analysis_only=False)),
    stops=("bad-release",),  # a number, a revision or a release refused at its line
))

__all__ = ["KIT", "PartNumber", "RevisionsOk", "file_of", "freeze", "number_of", "part_number", "revisions_ok"]
