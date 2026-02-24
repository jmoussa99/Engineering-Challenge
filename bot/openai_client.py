"""
OpenAI / Azure OpenAI client helper. Uses Azure when AZURE_OPENAI_* env vars are set.
"""

import os
from openai import AsyncOpenAI, AsyncAzureOpenAI


def get_async_client() -> AsyncOpenAI:
    """Return AsyncAzureOpenAI client for Azure or standard AsyncOpenAI."""
    endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT", "").strip()
    api_key = os.environ.get("AZURE_OPENAI_API_KEY", "").strip()
    if endpoint and api_key:
        return AsyncAzureOpenAI(
            api_key=api_key,
            azure_endpoint=endpoint.rstrip("/"),
            api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2025-01-01-preview"),
        )
    return AsyncOpenAI(api_key=os.environ.get("OPENAI_API_KEY"))


def get_chat_deployment() -> str:
    """Return model/deployment name for chat (LLM)."""
    if os.environ.get("AZURE_OPENAI_ENDPOINT", "").strip() and os.environ.get("AZURE_OPENAI_API_KEY", "").strip():
        return os.environ.get("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME", "gpt-4o")
    return "gpt-4o-mini"


def get_analysis_model() -> str:
    """Return model/deployment name for transcript analysis."""
    if os.environ.get("AZURE_OPENAI_ENDPOINT", "").strip() and os.environ.get("AZURE_OPENAI_API_KEY", "").strip():
        return os.environ.get("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME", "gpt-4o")
    return "gpt-4o"
