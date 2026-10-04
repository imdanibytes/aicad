"""The Claude Code adapter: a procedure, and the two prompts it uses.

Claude Code cannot set a subagent's environment, so a session calls aicad through its own `bin/aicad`
(which sets `AICAD_TRACE`), and the controller (a Claude Code session) runs the sessions as subagents.

The procedure, for one run (`evals/README.md`, "The Claude Code procedure", has it in full):

1. `uv run python -m evals plan ...`, then make the arm's worktree and `uv sync` in it.
2. `uv run python -m evals prepare --run RUN`: it prints one prompt per session, under a `== <session>` line.
3. Dispatch each prompt with the Agent tool, model `sonnet`, at most 3 sessions at once.
4. Save each agent's final message to a file and `collect` it, with the usage line of the Agent result
   (tokens, tool uses, wall time). A subagent's final message arrives as the `message` of its
   `SubagentHandback` tool call; `handback_text` (or `uv run python -m evals.adapters.claude_code
   TRANSCRIPT OUT`) takes it from the agent's transcript file, so nobody copies a report by hand.
5. `gate` between batches, never beside running sessions (it builds).

Scorers are dispatched the same way, model `opus`, with `scorer_prompt` (Task 3)."""
import json
import sys
from pathlib import Path


class ClaudeCodeAdapter:
    name = "claude-code"

    def session_prompt(self, brief: Path, session: str) -> str:
        return (f"You are a practice agent in aicad's eval harness. Read {brief} and follow it exactly: "
                f"your session is {session}. Return your report, in the brief's format, as your final message.")

    def scorer_prompt(self, packet: Path) -> str:
        return (f"You are a scorer in aicad's eval harness. Read {packet}/prompt.md and follow it exactly. "
                f"Return only the verdict JSON as your final message.")


def handback_text(transcript: Path) -> str:
    """The last `SubagentHandback` message in a Claude Code subagent's transcript (JSON Lines), which is
    the agent's final message: a session's report or a scorer's verdict. A resent message (after a refused
    verdict) is the last one, so it wins. Raises ValueError when there is none."""
    found = None
    for line in Path(transcript).read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        content = (record.get("message") or {}).get("content") if isinstance(record, dict) else None
        for block in content if isinstance(content, list) else ():
            if (isinstance(block, dict) and block.get("type") == "tool_use"
                    and block.get("name") == "SubagentHandback"):
                message = (block.get("input") or {}).get("message")
                if isinstance(message, str) and message.strip():
                    found = message
    if found is None:
        raise ValueError(f"{transcript}: no SubagentHandback message")
    return found


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m evals.adapters.claude_code TRANSCRIPT OUT", file=sys.stderr)
        return 2
    try:
        text = handback_text(Path(argv[0]))
    except (OSError, ValueError) as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    Path(argv[1]).write_text(text, encoding="utf-8")
    print(f"wrote {len(text)} characters to {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
