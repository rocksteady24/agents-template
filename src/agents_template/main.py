import argparse
import os
import sqlite3
import sys
from datetime import datetime, timezone

from langchain_core.messages import HumanMessage

from .supervisor import CHECKPOINT_DB, build_supervisor

DEFAULT_TASK = (
    "Create a small Python library in workspace/src/textutils/: a module with "
    "slugify(text) and truncate(text, limit) functions plus tests, runnable "
    "with pytest."
)

RESUME_TASK = (
    "Continue the pipeline from where it stopped. First read workspace/PLAN.md "
    "YOURSELF with the read_file tool and resume from the recorded statuses: "
    "delegate only the remaining subtasks following the workflow. Do not call "
    "plan."
)


def _latest_thread() -> str:
    try:
        conn = sqlite3.connect(CHECKPOINT_DB)
        row = conn.execute(
            "SELECT thread_id FROM checkpoints ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
        return row[0] if row else "default"
    except sqlite3.Error:
        return "default"


def main() -> None:
    parser = argparse.ArgumentParser(description="Code-development agent pipeline")
    parser.add_argument("task", nargs="*", help="coding task (omit for demo)")
    parser.add_argument(
        "--resume", action="store_true", help="continue the last run from its checkpoint"
    )
    args = parser.parse_args()

    orchestrator = build_supervisor()
    if args.resume:
        # default to the most recent thread: resuming a stale one by accident
        # is worse than picking the wrong fresh one
        thread_id = os.getenv("RUN_ID") or _latest_thread()
    else:
        # every new task gets its own clean thread; name one with RUN_ID
        thread_id = os.getenv("RUN_ID") or datetime.now(timezone.utc).strftime(
            "run-%Y%m%d-%H%M%S"
        )
    config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": int(os.getenv("RECURSION_LIMIT", "150")),
    }
    content = RESUME_TASK if args.resume else (" ".join(args.task) or DEFAULT_TASK)

    try:
        for chunk in orchestrator.stream(
            {"messages": [HumanMessage(content=content)]},
            config,
            stream_mode="values",
        ):
            chunk["messages"][-1].pretty_print()
    except Exception as e:
        print(f"\n[run interrupted] {type(e).__name__}: {e}")
        print("State is checkpointed. Resume with: uv run agent --resume")
        sys.exit(1)


if __name__ == "__main__":
    main()
