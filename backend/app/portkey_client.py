from __future__ import annotations

import os
from typing import Any, Optional


def build_portkey_client() -> Optional[Any]:
    """Build a Portkey client configured from .env / environment variables.

    Supports `PORTKEY_API_KEY` and optional `PORTKEY_BASE_URL` or `PORTKEY_REDIRECT_URL`.
    When using `@provider-slug/model` model strings, no virtual_key/config/provider is needed.
    """
    api_key = os.getenv("PORTKEY_API_KEY")
    if not api_key:
        return None

    base_url = os.getenv("PORTKEY_BASE_URL") or os.getenv("PORTKEY_REDIRECT_URL") or None
    virtual_key = os.getenv("PORTKEY_OPENAI_VIRTUAL_KEY") or None
    config = os.getenv("PORTKEY_CONFIG") or None
    provider = os.getenv("PORTKEY_PROVIDER") or None
    openai_key = os.getenv("OPENAI_API_KEY") or None

    try:
        from portkey_ai import Portkey

        kwargs: dict[str, Any] = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        if virtual_key:
            kwargs["virtual_key"] = virtual_key
        if config:
            kwargs["config"] = config
        if provider:
            kwargs["provider"] = provider
        if openai_key and not virtual_key and not openai_key.startswith("sk-your-"):
            kwargs["Authorization"] = f"Bearer {openai_key}"

        return Portkey(**kwargs)
    except Exception:
        return None
