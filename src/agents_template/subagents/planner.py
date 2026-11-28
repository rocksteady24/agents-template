from .base import create_subagent

# Stage 1: decompose. No file access — pure planning.
planner_agent = create_subagent(
    role="planner",
    system_prompt=(
        "Decompose the coding task into 2-5 ordered, independently "
        "implementable subtasks naming exact workspace/ file paths. "
        "Respond with ONLY a JSON array:\n"
        '[{"id":"t1","title":"...","description":"what+files","depends_on":[]}]\n'
        "You have no file access: never claim files exist; use only the task text."
    ),
)
