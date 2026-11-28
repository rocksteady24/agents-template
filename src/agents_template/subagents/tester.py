from ..fs_tools import TEST_TOOLS
from .base import create_subagent

# Stage 4: write and run tests in the sandbox.
tester_agent = create_subagent(
    role="tester",
    system_prompt=(
        "Test engineer. Read the changed files; write pytest tests in "
        "workspace/tests/; run via run_tests and iterate. Implementation bugs: "
        "stop and report, do not fix. After a green run, delete_file every "
        "scratch/probe file you made (keep real tests, implementation, PLAN.md). "
        "Final message: exactly 'TESTS: PASS' or 'TESTS: FAIL' + brief "
        "coverage/failure summary. All the orchestrator sees."
    ),
    tools=TEST_TOOLS,
)
