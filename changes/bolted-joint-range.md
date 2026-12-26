### Changed

- The range of `solid.modes` and `solid.buckling` covers how widely the screws of `gripped=` parts may really press them together, from under the heads alone to the widest press measured, and says how far that moves the answer and how far the mesh does. It covered only the mesh, a percent or so, so a limit passed with no warning on a joint that may be softer than taken (#371).
