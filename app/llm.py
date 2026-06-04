import os

from dotenv import load_dotenv

load_dotenv()

_PROVIDER = os.getenv("LLM_PROVIDER", "google").lower()
_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash")


def get_llm():
    """Return a chat model configured from environment variables.

    Swap the provider by setting LLM_PROVIDER in .env.
    Currently supports: google (default).
    """
    if _PROVIDER == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=_MODEL)
    raise ValueError(f"Unsupported LLM_PROVIDER: {_PROVIDER!r}. Set to 'google'.")
