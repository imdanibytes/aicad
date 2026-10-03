"""The Claude Code adapter: a procedure, and the two prompts it uses.

Claude Code cannot set a subagent's environment, so a session calls aicad through its own `bin/aicad`
(which sets `AICAD_TRACE`), and the controller (a Claude Code session) runs the sessions as subagents.

The procedure, for one run (`evals/README.md`, "The Claude Code procedure", has it in full):

1. `uv run python -m evals plan ...`, then make the arm's worktree and `uv sync` in it.
2. `uv run python -m evals prepare --run RUN`: it prints one prompt per session, under a `== <session>` line.
3. Dispatch each prompt with the Agent tool, model `sonnet`, at most 3 sessions at once.
4. Save each agent's final message to a file and `collect` it, with the usage line of the Agent result
   (tokens, tool uses, wall time).
5. `gate` between batches, never beside running sessions (it builds).

Scorers are dispatched the same way, model `opus`, with `scorer_prompt` (Task 3)."""
from pathlib import Path


class ClaudeCodeAdapter:
    name = "claude-code"

    def session_prompt(self, brief: Path, session: str) -> str:
        return (f"You are a practice agent in aicad's eval harness. Read {brief} and follow it exactly: "
                f"your session is {session}. Return your report, in the brief's format, as your final message.")

    def scorer_prompt(self, packet: Path) -> str:
        return (f"You are a scorer in aicad's eval harness. Read {packet}/prompt.md and follow it exactly. "
                f"Return only the verdict JSON as your final message.")
