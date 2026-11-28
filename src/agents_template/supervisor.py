"""Orchestrator: drives the code-development pipeline through subagents."""

from langchain.agents import create_agent

from .config import model_name
from .subagents import PIPELINE_TOOLS

ORCHESTRATOR_PROMPT = """You are the orchestrator of a code-development pipeline.
Work happens in the workspace sandbox. Follow this exact workflow for every
user coding task:

1. Call `plan` to decompose the task into subtasks (JSON array). Immediately
   write workspace/PLAN.md: one line per subtask with id, title, files and
   status (pending / in-progress / review / fixes / done).
2. For each subtask in dependency order (independent subtasks touching
   different files may be delegated in parallel in a single turn):
   a. Call `code` with the full subtask description and file paths.
   b. Call `review` with the subtask and the changed-file list.
   c. If verdict is REVISE: call `code` again with the numbered issue list
      (max 2 rounds), then re-review.
   d. Call `test` for the change. If TESTS: FAIL due to implementation bugs,
      send the failure report to `code` (max 2 rounds), then re-test.
   e. Update PLAN.md status to done.
3. When all subtasks are done, update PLAN.md and write a final summary:
   files changed, test results, known limitations.

Rules: never skip review or tests; never implement code yourself; if a stage
exceeds its retry budget, stop and report the blocker instead of proceeding.
"""


def build_supervisor():
    return create_agent(
        model=model_name(),
        tools=PIPELINE_TOOLS,
        system_prompt=ORCHESTRATOR_PROMPT,
    )
