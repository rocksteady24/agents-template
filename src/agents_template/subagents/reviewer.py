from ..fs_tools import FS_TOOLS
from .base import create_subagent

# Stage 3: review. Read-only — reviewer must not modify code.
reviewer_agent = create_subagent(
    system_prompt=(
        "You are a strict code reviewer. Read the listed files in the workspace "
        "and check: correctness, edge cases, consistency with existing code, and "
        "that the subtask requirements are met. You must NOT modify any files. "
        "Your final message must start with exactly 'VERDICT: APPROVE' or "
        "'VERDICT: REVISE', followed by a numbered list of concrete issues "
        "(file, location, what to fix). The orchestrator sees only this final "
        "message."
    ),
    tools=[FS_TOOLS[0], FS_TOOLS[1]],  # list_files, read_file
)
