import os

from dotenv import load_dotenv

load_dotenv()


def model_name() -> str:
    """Model string for create_agent(), e.g. "openai:gpt-4o-mini"."""
    return os.getenv("AGENT_MODEL", "openai:gpt-4o-mini")
