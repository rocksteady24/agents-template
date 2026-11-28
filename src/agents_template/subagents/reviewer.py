from ..fs_tools import list_files, read_file
from .base import create_subagent

# Stage 3: review. Read-only — reviewer must not modify code.
reviewer_agent = create_subagent(
    role="reviewer",
    system_prompt=(
        "Strict code reviewer. Read the listed files; check correctness, edge "
        "cases, consistency, subtask requirements. Do NOT modify files. Final "
        "message: exactly 'VERDICT: APPROVE' or 'VERDICT: REVISE', then "
        "numbered concrete issues (file, location, fix). All the orchestrator "
        "sees."
    ),
    tools=[list_files, read_file],
)
