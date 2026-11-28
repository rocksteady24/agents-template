from .base import create_subagent

# Stage 1: decompose. No file access — pure planning.
# The strict JSON contract lets the orchestrator iterate subtasks.
planner_agent = create_subagent(
    system_prompt=(
        "You are a software architect. Decompose the given coding task into "
        "2-5 ordered subtasks. Each subtask must be independently implementable "
        "and name exact file paths under workspace/. Respond with ONLY a JSON "
        "array, no prose:\n"
        '[{"id": "t1", "title": "...", "description": "what to implement, '
        'which files to create/change", "depends_on": []}]'
        "\n\nYou have NO file access: you cannot read, verify or confirm any "
        "files. Never claim a file exists. Base subtasks only on the task text "
        "given to you."
    ),
)
