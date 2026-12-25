"""Multi-provider AI router foundation (Primary + Backup keys)."""

from typing import Dict, List

from app.core.config import Settings, get_settings


def get_configured_ai_providers(settings: Settings | None = None) -> List[str]:
    """Return ordered list of AI providers that currently have an API key set."""
    cfg = settings or get_settings()
    key_map: Dict[str, str] = {
        "gemini": cfg.gemini_api_key,
        "openai": cfg.openai_api_key,
        "groq": cfg.groq_api_key,
        "anthropic": cfg.anthropic_api_key,
    }
    return [provider for provider in cfg.ai_provider_chain if key_map.get(provider, "").strip()]
