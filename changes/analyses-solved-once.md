### Changed

- Checks that read one analysis in one run wait for it instead of each solving it again in a process of its own.

### Fixed

- On a first build, a part whose file is the first to name a kit such as `mech` or `solid` had another cache key than in the processes that check beside it, so its analyses were solved twice.
