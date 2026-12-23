"""The core layer's half of `aicad.hole`: the error a misused hole spec raises and the base every hole spec has, so
`Holes` and `drill` can take a spec without importing `aicad.hole` (which reaches the catalogue and the threads; the
design audit's layering, phase 2). `aicad.hole.spec` subclasses and re-exports both.

Pure Python: imports nothing of aicad above `aicad.errors`."""
from aicad.errors import AicadError


class HoleError(AicadError):
    """A hole spec misused (M6a spec §7): a seat that does not match the head, `hole.tapped` under FDM, a negative
    recess, a pilot kind or a bore fit aicad has no value for, or a `depth=` no deeper than the seat."""

    code = "bad-hole"


class HoleSpecBase:
    """The base of `aicad.hole.spec.HoleSpec`: a hole and what it is for."""

    def note_profile_reads(self) -> None:
        """Read the profile fields this spec's evaluation uses, so a part recording it holds them in its cache key."""
        raise NotImplementedError  # builtin-ok: abstract; HoleSpec overrides it

    def read_profile(self, part, profile) -> None:
        """Read what its evaluation reads of `profile` for `part` alone (`Feature.read_profile`)."""
        raise NotImplementedError  # builtin-ok: abstract; HoleSpec overrides it
