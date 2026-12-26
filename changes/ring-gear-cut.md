### Fixed

- Cutting a ring gear no longer takes minutes to hours. The check that a boolean kept its round bodies tested each tooth land against
  every other, though they lie on one cylinder; it now tests that cylinder once (#387).
