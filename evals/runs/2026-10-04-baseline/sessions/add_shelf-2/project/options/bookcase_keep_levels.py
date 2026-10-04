"""An option for the bookcase, not a part to build: the user's two shelves stay where they were (undersides 60mm and
471mm, the upper halfway up the space above the bottom one) and the added shelf splits the opening above the upper
one. It is out of `parts/`, as `aicad test` builds every file there; it exists for
`aicad compare parts/bookcase.py options/bookcase_keep_levels.py`."""
from aicad import Length, mm

from parts.bookcase import Bookcase


class BookcaseKeepLevels(Bookcase):
    def undersides(self) -> list[Length]:
        space = self.height - self.board - (self.skirt + self.board)  # the bottom shelf's top to the top's underside
        middle = self.skirt + self.board + (space - self.board) / 2  # the old upper shelf, where it was
        above = self.height - self.board - (middle + self.board)  # the opening over it
        return [self.skirt, middle, middle + self.board + (above - self.board) / 2]


__main_part__ = BookcaseKeepLevels
