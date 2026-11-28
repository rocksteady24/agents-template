"""Subagent factory + wrapping a subagent as a tool (tool-per-agent pattern).

Each pipeline stage runs isolated: it gets only its subtask query, does
its work in its own context window and returns a final report. Trace
prints show delegation in both directions.
"""

import os

from langchain.agents import AgentState, create_agent
from langchain.tools import ToolRuntime, tool

from ..config import chat_model


def create_subagent(system_prompt: str, tools: list | None = None, role: str = ""):
    """Create a stateless subagent. Memory stays with the orchestrator."""
    return create_agent(
        model=chat_model(role), tools=tools or [], system_prompt=system_prompt
    )


def as_tool(subagent, name: str, description: str, mode: str = "isolated"):
    """Wrap a subagent as a tool callable by the orchestrator.

    mode: "isolated" -> subagent gets only the query (default).
          "forked"   -> subagent gets the parent's full message history.
    """

    @tool(name, description=description)
    def call_subagent(query: str, runtime: ToolRuntime[None, AgentState]):
        print(f"\n=== [orchestrator -> {name}] {query[:140]}")
        if mode == "forked":
            subagent_input = list(runtime.state["messages"])
        else:
            subagent_input = [{"role": "user", "content": query}]
        config = {"recursion_limit": int(os.getenv("SUBAGENT_RECURSION_LIMIT", "80"))}
        result = subagent.invoke({"messages": subagent_input}, config)
        content = result["messages"][-1].content
        print(f"=== [{name} -> orchestrator] {str(content)[:200]}")
        return content

    return call_subagent
