"""Optional LLM provider abstraction (None / Local Ollama / Cloud Groq with privacy guard)."""

from typing import Optional

import httpx

from app.core.config import get_settings


class LLMProvider:
    """Optional LLM client that gracefully degrades when no LLM is configured."""

    def __init__(self):
        self.settings = get_settings()

    @property
    def active_provider(self) -> str:
        return self.settings.LLM_PROVIDER.lower().strip()

    def is_available(self) -> bool:
        if self.active_provider == "ollama":
            return True
        if self.active_provider == "groq":
            return bool(self.settings.GROQ_API_KEY and self.settings.ALLOW_EXTERNAL_LLM_DATA_TRANSMISSION)
        return False

    def generate(self, system_prompt: str, user_prompt: str, timeout: float = 15.0) -> Optional[str]:
        """Generate text from configured LLM, or return None if unavailable/blocked."""
        provider = self.active_provider
        if provider == "none":
            return None

        if provider == "ollama":
            try:
                resp = httpx.post(
                    f"{self.settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat",
                    json={
                        "model": self.settings.OLLAMA_MODEL,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "stream": False,
                    },
                    timeout=timeout,
                )
                if resp.status_code == 200:
                    return resp.json().get("message", {}).get("content")
            except Exception:
                return None

        if provider == "groq":
            if not self.settings.ALLOW_EXTERNAL_LLM_DATA_TRANSMISSION or not self.settings.GROQ_API_KEY:
                return None
            try:
                resp = httpx.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.GROQ_API_KEY}"},
                    json={
                        "model": self.settings.GROQ_MODEL,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.2,
                    },
                    timeout=timeout,
                )
                if resp.status_code == 200:
                    choices = resp.json().get("choices", [])
                    if choices:
                        return choices[0].get("message", {}).get("content")
            except Exception:
                return None

        return None
