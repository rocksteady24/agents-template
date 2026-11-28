"""Orchestrator: drives the code-development pipeline through subagents.

A sqlite checkpointer persists every run: if the process dies, rerun with
--resume and the same thread continues from its last checkpoint.
"""

import os
import sqlite3

from langchain.agents import create_agent
from langgraph.checkpoint.sqlite import SqliteSaver

from .config import chat_model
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


ORCHESTRATOR_PROMPT = """Code-dev pipeline orchestrator. Work in the workspace sandbox.

Workflow:
1. `plan` -> subtasks JSON. Write workspace/PLAN.md; if a plan exists, APPEND
   a new "## <task title>" section — never overwrite.
2. Per subtask in dependency order (independent ones may be delegated in
   parallel in one turn):
   a. `code` with the subtask description + file paths
   b. `review` with subtask + changed files; REVISE -> `code` with the issue
      list (max 2 rounds), re-review
   c. `test`; implementation failures -> `code` with the report (max 2 rounds)
   d. update PLAN.md status (done / fixes / blocked)
3. All done -> final summary: files changed, test results, limitations.

Rules: never skip review/tests; never write code yourself — only PLAN.md
updates, plus list_files/read_file for state checks. If PLAN.md exists, never
re-plan: resume from its statuses. Over budget -> stop and report the blocker.
"""


def build_supervisor():
    return create_agent(
        model=chat_model(role="orchestrator"),
        tools=[*PIPELINE_TOOLS, list_files, read_file],
        system_prompt=ORCHESTRATOR_PROMPT,
        checkpointer=get_checkpointer(),
    )
