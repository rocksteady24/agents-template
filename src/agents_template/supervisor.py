"""Orchestrator: drives the code-development pipeline through subagents.

A sqlite checkpointer persists every run: if the process dies, rerun with
--resume and the same thread continues from its last checkpoint.
"""

import os
import sqlite3

from langchain.agents import create_agent
from langgraph.checkpoint.sqlite import SqliteSaver

from .config import model_name
from .fs_tools import list_files, read_file
from .subagents import PIPELINE_TOOLS

CHECKPOINT_DB = os.getenv("CHECKPOINT_DB", ".checkpoints.sqlite")
_conn = None
_saver = None


def get_checkpointer() -> SqliteSaver:
    global _conn, _saver
    if _saver is None:
        _conn = sqlite3.connect(CHECKPOINT_DB, check_same_thread=False)
        _saver = SqliteSaver(_conn)
    return _saver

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

State inspection exception: you may use list_files/read_file yourself to check
workspace state (PLAN.md, file lists, verifying results). This is coordination,
not implementation. PLAN.md is the only file you may write (status updates).

Resume rule: on a "continue" instruction, FIRST read workspace/PLAN.md yourself
and resume from the recorded statuses. If PLAN.md exists, never call `plan` —
the plan is already made; delegate only the remaining subtasks.
"""


def build_supervisor():
    return create_agent(
        model=model_name(),
        tools=[*PIPELINE_TOOLS, list_files, read_file],
        system_prompt=ORCHESTRATOR_PROMPT,
        checkpointer=get_checkpointer(),
    )
