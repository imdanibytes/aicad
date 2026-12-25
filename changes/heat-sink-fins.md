### Added

- `thermal.network(insulated=)`: a part, an assembly or a face that gives no heat off, under foam or against a wall (#352).

### Fixed

- `thermal.network` lets still air through a part's own gaps only as freely as their width and height allow: 62 fins 1mm apart no longer pass as cooler than 11 (#350). A coefficient of your own (`thermal.convection`) is taken as it is.
- `thermal.network` radiates to the room only from what sees it: fins and hollows no longer count the heat they send to each other as lost (#351).
- `aicad help thermal` shows the import that works, and a test runs every import a help page shows (#354).
