import argparse
import os
import sys

from langchain_core.messages import HumanMessage

from .supervisor import build_supervisor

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


def main() -> None:
    parser = argparse.ArgumentParser(description="Code-development agent pipeline")
    parser.add_argument("task", nargs="*", help="coding task (omit for demo)")
    parser.add_argument(
        "--resume", action="store_true", help="continue the last run from its checkpoint"
    )
    args = parser.parse_args()

    orchestrator = build_supervisor()
    config = {
        "configurable": {"thread_id": os.getenv("RUN_ID", "default")},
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
