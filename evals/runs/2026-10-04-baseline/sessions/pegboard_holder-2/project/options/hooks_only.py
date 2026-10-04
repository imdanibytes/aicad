"""Option 3 for the pegboard holder: the same holder with no lower pegs, hung on its two hooks alone."""
from parts.pegboard_holder import Holder


class HooksOnly(Holder):
    pegs = False


__main_part__ = HooksOnly
