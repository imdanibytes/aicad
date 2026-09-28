"""Indexing shared by every pattern (spec §3.5): instances are 0-based in
list order, `x[i]` is one instance, and `x[a:b]` a list of them. Poses come
in a later task. Pure Python."""
from aicad.errors import UnknownRoleError, caller_source


class PatternMixin:
    """A pattern of `count` instances. A subclass defines `count`,
    `_instance(i)` (what `x[i]` returns) and `_NOUN` (`"datums"`)."""

    _NOUN = "instances"

    @property
    def count(self) -> int:
        raise NotImplementedError

    def _instance(self, i: int):
        raise NotImplementedError

    def indices(self) -> list[int]:
        return list(range(self.count))

    def _range_text(self) -> str:
        n = self.count
        noun = self._NOUN if n != 1 else self._NOUN.removesuffix("s")
        return f"{n} {noun} (0-{n - 1})" if n > 1 else f"{n} {noun} (0)"

    def __getitem__(self, index):
        if isinstance(index, slice):
            return [self._instance(i) for i in range(self.count)[index]]
        if isinstance(index, bool) or not isinstance(index, int):
            raise UnknownRoleError(
                f"{self.path} is indexed by an int or a slice, got {index!r}; it has {self._range_text()}",
                source=caller_source(),
            )
        i = index + self.count if index < 0 else index
        if not 0 <= i < self.count:
            raise UnknownRoleError(
                f"{self.path}[{index}]: {self.path} has {self._range_text()}", source=caller_source()
            )
        return self._instance(i)
