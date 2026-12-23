### Fixed

- A project with a folder `lib` (or any name an installed package leaves as a bare folder, as Netgen's wheel does) loads whatever the process imported before. It failed with `No module named 'lib.…'`.
