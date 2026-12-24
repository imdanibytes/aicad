### Changed

- A build reads the making rules (`thin-wall`, `cnc-*`, `turn-*`, `cast-*`, ...) of the parts an edit changed and keeps the findings of the rest, whatever process they are made by. Before, only milled parts' were kept, and any edit to a file read every part in it again.
- A comment, or a part added above another, no longer runs any check or making rule again: kept results say the source line as it is now.
- A turned part or a gear is no longer read for a milled part's corners, pockets and setups, which were left out of its findings.
