### Added

- Geometric tolerances said once on the part (kit `gdt`): its drawing frames them, a STEP file (AP242) carries them, and a stack-up across the assembly adds them up, worst case and likely (`aicad help gdt`).
- STEP files of other systems are read as source with their sizes, datums and tolerances; what aicad has no word for is a note.
- Releases (kit `release`): a released revision must equal its file, and a new one must fit wherever the last did, or take a new part number (`aicad help release`).
- Kits add to drawings and STEP files (`Kit(drawing_marks=, step_marks=, step_lines=)`).

### Fixed

- A face bounded by an offset curve (a drafted ellipse's) was left out of the STEP file without a word; every file's faces are now counted against the model's.
- A STEP file with an unnamed part or assembly crashed the reader.
- `StepFile(faces=)` with many named faces took minutes.
