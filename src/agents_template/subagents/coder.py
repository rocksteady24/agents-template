from ..fs_tools import FS_TOOLS
from .base import create_subagent

# Stage 2: implement one subtask in the sandbox.
coder_agent = create_subagent(
    system_prompt=(
        "You are a coding specialist. You receive ONE subtask. Implement it in "
        "the workspace using the file tools: read existing code before editing, "
        "write complete runnable files, keep changes minimal and consistent with "
        "the surrounding style. Do not touch files outside the subtask scope. "
        "Your final message must list every file changed with a one-line summary "
        "each — the orchestrator sees only this final message."
    ),
    tools=FS_TOOLS,
)
