import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

from google import genai

import config
import credentials_store

logger = logging.getLogger("sentinel.gemini")


class GeminiClient:
    def __init__(self, api_key: str | None = None):
        resolved_key = (api_key or credentials_store.get_api_key() or "").strip()
        if not resolved_key:
            raise RuntimeError(
                "Gemini API key not configured. Open Settings to enter your personal API key."
            )
        self._client = genai.Client(api_key=resolved_key)
        self._primary_model = config.GEMINI_MODEL
        self._fallback_models = list(config.GEMINI_FALLBACK_MODELS)
        self._executor = ThreadPoolExecutor(max_workers=2)

    async def chat(self, messages, temperature=None, stop=None):
        system_prompt = None
        contents = []

        for msg in messages:
            if msg["role"] == "system":
                system_prompt = msg["content"]
            else:
                contents.append(msg["content"])

        user_text = "\n".join(contents) if contents else ""

        config_kwargs = {}
        if system_prompt:
            config_kwargs["system_instruction"] = system_prompt
        if temperature is not None:
            config_kwargs["temperature"] = temperature

        loop = asyncio.get_running_loop()
        models_to_try = [self._primary_model]
        for m in self._fallback_models:
            if m not in models_to_try:
                models_to_try.append(m)

        last_exc = None
        for i, model in enumerate(models_to_try):
            try:
                response = await loop.run_in_executor(
                    self._executor,
                    lambda m=model: self._client.models.generate_content(
                        model=m,
                        contents=user_text,
                        config=config_kwargs,
                    ),
                )
                return response.text or ""
            except Exception as exc:
                last_exc = exc
                logger.warning("Model %s failed (%s)", model, type(exc).__name__)
                if i < len(models_to_try) - 1:
                    await asyncio.sleep(0.4)
                    continue

        if last_exc:
            raise last_exc
        raise RuntimeError("All Gemini models exhausted or unavailable")

    async def check_health(self):
        models = [self._primary_model] + [
            m for m in self._fallback_models if m != self._primary_model
        ]
        loop = asyncio.get_running_loop()
        for model in models:
            try:
                response = await loop.run_in_executor(
                    self._executor,
                    lambda m=model: self._client.models.generate_content(
                        model=m,
                        contents="ping",
                    ),
                )
                if response and response.text:
                    return True
            except Exception:
                continue
        return False

    def close(self):
        self._executor.shutdown(wait=False)
