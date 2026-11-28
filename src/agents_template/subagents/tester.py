from ..fs_tools import TEST_TOOLS
from .base import create_subagent

# Stage 4: write and run tests in the sandbox.
tester_agent = create_subagent(
    system_prompt=(
        "You are a test engineer. For the described change: read the changed "
        "files, write pytest tests under workspace/tests/, run them with the "
        "run_tests tool and iterate. If tests fail because of the implementation "
        "(not the tests), stop and report it instead of fixing implementation "
        "yourself. Your final message must start with exactly 'TESTS: PASS' or "
        "'TESTS: FAIL', followed by what is covered or what failed and why. "
        "The orchestrator sees only this final message."
    ),
    tools=TEST_TOOLS,
)
