import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

load_dotenv()


def model_name() -> str:
    """Model string for init_chat_model(), e.g. "openrouter:z-ai/glm-5.2"."""
    return os.getenv("AGENT_MODEL", "openai:gpt-4o-mini")


def chat_model(role: str = ""):
    """Chat model instance with provider-specific reasoning settings.

    Effort resolution: REASONING_EFFORT_<ROLE> -> REASONING_EFFORT -> unset.
    Roles: orchestrator, planner, coder, reviewer, tester.
    Values are provider/model-specific pass-through strings (DeepSeek on
    OpenRouter: low|high|max; OpenAI: minimal|low|medium|high).

    Mapping per provider:
    - openrouter: reasoning={"effort": ...} (native ChatOpenRouter field)
    - openai:     reasoning_effort=...
    - anthropic:  thinking={"type": "enabled", "budget_tokens": REASONING_BUDGET_TOKENS}
    Other providers: reasoning unset (pass kwargs here if needed).
    """
    name = model_name()
    provider, _, _ = name.partition(":")
    kwargs = {}
    effort = os.getenv(f"REASONING_EFFORT_{role.upper()}") or os.getenv(
        "REASONING_EFFORT"
    )
    if effort:
        if provider == "openrouter":
            kwargs["reasoning"] = {"effort": effort}  # native ChatOpenRouter field
        elif provider == "openai":
            kwargs["reasoning_effort"] = effort
        elif provider == "anthropic":
            kwargs["thinking"] = {
                "type": "enabled",
                "budget_tokens": int(os.getenv("REASONING_BUDGET_TOKENS", "4096")),
            }
    return init_chat_model(name, **kwargs)
