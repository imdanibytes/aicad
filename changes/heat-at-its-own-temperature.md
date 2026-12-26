### Fixed

- The thermal kit works out what a part radiates from the part's own temperature. It was reckoned at the room's, so a part that little but radiation cools, in a vacuum or on Mars, read far too hot: a plate on the Moon that settles at 70.5°C read 131.7°C. Every temperature with radiation in it reads a little lower, and some far lower (#398).
- Still air is taken at the temperature of the air against each part's skin, not at 40°C for every part (#397).
- A part that declares `emissivity = 0` radiates nothing. It was given its material's.
