## How to work

- Work in your project folder (below), an aicad project. Run aicad with `uv run aicad ...` from the repo root `/home/user/aicad-after`, passing your part files by path, or `cd` into the project.
- **Experiments go in `scratch/`, not `parts/`.** `aicad test` builds every file in `parts/`. Keep trial parts in `project/scratch/` and build them by path.
- **Search before you grep.** `aicad help --find WORD [WORD ...]` searches every help page, guide, skill and example. `aicad help NAME` prints a name's signature, docstring and fields. `aicad catalog` lists the hardware kinds. `aicad skill` lists the skills.
- **Run only the checks you are working on.** `aicad build FILE --only PREFIX,...` / `--skip PREFIX,...`. Such a build is partial; build the whole file at checkpoints. `inspect`, `measure` and `render` run no checks, so they are fast: settle each edit with them.
- **Time limits.** A build stops after 600s unless you give `--timeout SECONDS`. Run anything over ~4 minutes in the background (Bash `run_in_background`) and wait for its notification; never `sleep`.
- **Don't truncate aicad's output** with `cut` or `head -c`: fixes are often at the end of a message.
- The shell is bash on Linux (GNU tools). The machine has 4 CPUs and other agents are working on it at the same time, so absolute times are inflated; still note what was slow.
- Don't edit anything under `src/`, `tests/` or `examples/`: you are a user of aicad, not its developer. If aicad is wrong or missing something, work around it and record it.
- Don't commit anything with git.

## Off limits

You may read any example, guide or skill, and copy small snippets, but don't copy an example wholesale and adapt it. No example in the repo solves this brief.

## The report

Write your report to `REPORT.md` in your probe folder (next to `project/`), and give the same text as your final message, in six sections:
1. **What I built:** the parts (made and bought), how it works, and the numbers aicad checked (with the check names).
2. **Geometry I got wrong first:** each modelling mistake you made (a feature in the wrong place, a wrong orientation, a cut that missed, a part that didn't fit), and how you found out (render, measure, a check, or you didn't until late). This matters most: we want to know where building with aicad goes wrong.
3. **Stuck points:** each with what you wanted, what you had to do instead, and what would have helped. Rank them by how much they cost you.
4. **Slow steps:** the slowest commands you ran (command, seconds, what you were waiting for), and how many full builds you ran in total.
5. **Commands that failed:** each, with the error's first line and what fixed it.
6. **Renders and exports**, saved inside the project under `renders/` and `exports/`. Look at your renders and say honestly whether the object looks right.

Aim for a complete, honest design rather than a perfect one: stop when it builds with its checks passing, or when you have spent about 150 tool calls, whichever comes first, and report what is left.
