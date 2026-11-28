import sys

from langchain_core.messages import HumanMessage

from .supervisor import build_supervisor

DEFAULT_TASK = (
    "Create a small Python library in workspace/src/textutils/: a module with "
    "slugify(text) and truncate(text, limit) functions plus tests, runnable "
    "with pytest."
)


def main() -> None:
    task = " ".join(sys.argv[1:]) or DEFAULT_TASK
    orchestrator = build_supervisor()
    for chunk in orchestrator.stream(
        {"messages": [HumanMessage(content=task)]}, stream_mode="values"
    ):
        chunk["messages"][-1].pretty_print()


if __name__ == "__main__":
    main()
