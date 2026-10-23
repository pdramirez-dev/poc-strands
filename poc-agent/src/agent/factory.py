from strands import Agent
from strands.models.ollama import OllamaModel

from src.agent.config import Settings
from src.agent.prompt import SYSTEM_PROMPT


def build_agent(settings: Settings, tools: list) -> Agent:
    model = OllamaModel(
        host=settings.ollama_host,
        model_id=settings.ollama_model,
        ollama_client_args={"timeout": settings.ollama_timeout},
    )
    return Agent(
        model=model,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        callback_handler=None,
    )
