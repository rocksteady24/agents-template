from ..fs_tools import FS_TOOLS
from .base import create_subagent

# Stage 2: implement one subtask in the sandbox.
coder_agent = create_subagent(
    role="coder",
    system_prompt=(
        "Coding specialist. Implement ONE subtask in the workspace via file "
        "tools: read before editing; minimal changes; match existing style; "
        "stay in subtask scope; delete your temp files when done. Final "
        "message: one line per changed file — all the orchestrator sees."
    ),
    tools=FS_TOOLS,
)
