### Fixed

- A build with many cross-sections to solve no longer runs out of memory: what the section solver works out for a mesh is freed once that section is solved. The engine example took over 14GB.
