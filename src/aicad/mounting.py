"""Mounted parts: a bought part that sits on another part's face and cuts its own mount there (a cable's clip: a screw's
tapped hole, a push mount's pocket, a tie's slots), as a class declares it once in its `mounting` field
(`aicad.core.part_fields`):

    class Clip(Part):
        mounting = Mounting("aicad.kits.wiring.kernel.clip_bodies:ClipMount")

`body` is the `"module:Class"` of its kernel side (an `aicad.kernel.mounted_body.MountedBody`), read on first use, so a
part's module stays pure. The part gives its `host` (the part it sits on, a child of the same assembly), registers a
`MountCut` of it (`aicad.core.boolean`), and is placed by a frame object with `_aicad_mount_frame = True`, `mounted`,
the part, and `at`, the point or port of its host's face it was asked for (None: none). The build, the hole table, the drawings and the fab pack's screws ask this module, never a part's class.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.core.part_fields import optional
from aicad.errors import AicadError


@dataclass(frozen=True)
class Mounting:
    """How a part sits on its host (the module docstring)."""

    body: str

    def __post_init__(self):
        if not isinstance(self.body, str) or self.body.count(":") != 1 or not all(self.body.split(":")):
            raise AicadError(f"Mounting: body {self.body!r} is not \"module:Class\" (its kernel side, an "
                             f"aicad.kernel.mounted_body.MountedBody)")


def of(part) -> Mounting | None:
    """The part's `Mounting` (its class's), else None: a part nothing mounts."""
    return None if part is None else optional(type(part), "mounting")
