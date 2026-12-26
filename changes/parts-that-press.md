### Added

- `overload.push` and `overload.carries_ok` take several parts, which press and rub on each other as they bend and yield: a clip pushed past its catch, a hook on its pin, a clamp on a tube (#406). An answer in which two parts pass into each other is refused, and one in which two sharp edges slide over each other is not shown to hold.
- `push_used`, a fourth figure of `overload.push`: the most of its strength that a part uses along the way. A printed part is read too: it is held to its strength along its layers and across them, which turn with it as it bends.
- [examples/snap_clip/](examples/snap_clip/): a printed snap fit, pushed home and pulled out.
- How far the stiffness of printed PLA and ABS goes from one printer to another, from published tests, in the range of a push.

### Changed

- `overload.carries_ok` refuses an answer in which a part has passed through itself.
