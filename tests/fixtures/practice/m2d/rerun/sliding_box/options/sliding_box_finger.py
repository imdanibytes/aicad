"""Option 2 for the sliding box, modelled to compare with the rebated box: the same box in every
size, the lid, the bottom and the grooves, with finger-jointed corners (`wood.finger_joint`, the strongest
easy corner in solid wood) in place of the rebates. In plywood the finger jig tears the face veneer, so it is
not the design chosen (see `sliding_box.py`); it is here so `aicad compare parts/sliding_box.py
parts/sliding_box_finger.py --root ...` can cite the two."""
from parts.sliding_box import SlidingBox


class FingerBox(SlidingBox):
    corner = "finger"


__main_part__ = FingerBox
