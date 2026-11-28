"""Subagent registry for the code-development pipeline.

Stages: plan -> code -> review (loop) -> test (loop) -> integrate.
Single source of truth for names, descriptions and tools; the
orchestrator prompt and this registry must stay in sync.
"""

from .base import as_tool
from .coder import coder_agent
from .planner import planner_agent
from .reviewer import reviewer_agent
from .tester import tester_agent

SUBAGENTS = {
    "plan": planner_agent,
    "code": coder_agent,
    "review": reviewer_agent,
    "test": tester_agent,
}

SUBAGENT_SPECS = {
    "plan": "Decompose a coding task into ordered file-scoped subtasks (JSON).",
    "code": "Implement one subtask in the workspace; returns changed-file summary.",
    "review": "Review changed files; returns VERDICT: APPROVE/REVISE + issue list.",
    "test": "Write and run pytest for the change; returns TESTS: PASS/FAIL report.",
}

PIPELINE_TOOLS = [
    as_tool(SUBAGENTS[name], name=name, description=description)
    for name, description in SUBAGENT_SPECS.items()
]

__all__ = ["SUBAGENTS", "SUBAGENT_SPECS", "PIPELINE_TOOLS"]
