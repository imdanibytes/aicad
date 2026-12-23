### Fixed

- A range no longer passes a limit in silence because of a peak inside the band it rests on (#325). Where a plugin doesn't say that its result only rises or only falls with a value, that value is read at eight places across its band, the range allows for what lies between them, and a result that changes too fast between two of them is doubted. The check's record says such a range was tried, not proven.
- A result that rests on more than five separate uncertain values is doubted (#326), for not every combination of them is tried. One whose analysis says that it only rises or only falls with them is bounded by two solves, however many there are.
- `thermal.paths` no longer says that heat flow rises with heat: it rises at one end of a path and falls at the other.
