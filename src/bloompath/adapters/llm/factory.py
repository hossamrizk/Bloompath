from langchain_openai import ChatOpenAI

from bloompath.infra.config import Settings


def build_llm(settings: Settings) -> ChatOpenAI:
    """Chat model for any OpenAI-compatible endpoint (OpenAI, Groq, OpenRouter, Gemini's compatibility API)."""
    if settings.llm_api_key is None:
        raise ValueError("LLM_API_KEY is not set")
    return ChatOpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        temperature=0,
        timeout=30,
        max_retries=2,
    )
