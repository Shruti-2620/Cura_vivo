"""Hugging Face Inference Providers through the OpenAI-compatible router.

The original chatbot already used the OpenAI client with a configurable base URL,
so the same client and message format are kept and pointed at Hugging Face.
Any provider with the same format works by changing HF_BASE_URL and the model names, for example Groq.
"""
import logging
import os
import re
import time

import openai

logger = logging.getLogger("cura.llm")

REASONS = {
    "not_configured": "No AI token is set on the server.",
    "invalid_key": "The AI token was rejected.",
    "no_credit": "The AI account has no credit left.",
    "rate_limited": "The free AI limit is reached for now.",
    "loading": "The model is still loading or temporarily unavailable.",
    "network": "The AI service could not be reached.",
    "empty": "The model returned an empty answer.",
    "error": "The model returned an error.",
}


last_problem = ""  # why the most recent call failed, so the screen never claims the AI is working when it is not


class AIUnavailable(Exception):
    def __init__(self, reason: str):
        global last_problem
        last_problem = self.reason = reason
        super().__init__(REASONS[reason])


def settings() -> dict:
    return {
        "token": os.getenv("HF_TOKEN", "").strip(),
        "base_url": os.getenv("HF_BASE_URL") or "https://router.huggingface.co/v1",
        "models": [os.getenv("HF_MODEL") or "meta-llama/Llama-3.3-70B-Instruct",
                   os.getenv("HF_FALLBACK_MODEL") or "openai/gpt-oss-20b"],
    }


def provider(cfg: dict) -> str:
    return "Groq" if "groq.com" in cfg["base_url"] else "Hugging Face"


def make_client(cfg: dict) -> openai.OpenAI:
    return openai.OpenAI(api_key=cfg["token"], base_url=cfg["base_url"], timeout=25, max_retries=0)


def _classify(exc: Exception) -> str:
    if isinstance(exc, (openai.AuthenticationError, openai.PermissionDeniedError)):
        return "invalid_key"
    if isinstance(exc, openai.RateLimitError):
        return "rate_limited"
    if isinstance(exc, openai.APIConnectionError):  # includes timeouts
        return "network"
    if isinstance(exc, openai.APIStatusError):
        if exc.status_code == 402:
            return "no_credit"
        if exc.status_code >= 500:
            return "loading"
    return "error"


def complete(messages: list[dict], tools: list[dict] | None = None, max_tokens: int = 900) -> dict:
    """One completion. Tries the main model twice, then the fallback model; raises AIUnavailable."""
    global last_problem
    cfg = settings()
    if not cfg["token"]:
        raise AIUnavailable("not_configured")
    client = make_client(cfg)
    reason = "error"
    for model in cfg["models"]:
        for attempt in range(2):
            try:
                kwargs: dict = {"tools": tools, "tool_choice": "auto"} if tools else {}
                if "gpt-oss" in model:
                    kwargs["reasoning_effort"] = "low"  # these models think first, which eats into the reply length
                res = client.chat.completions.create(
                    model=model, messages=messages, temperature=0.3, max_tokens=max_tokens, **kwargs)
                msg = res.choices[0].message if res.choices else None
                text = re.sub(r"<think(?:ing)?>.*?(</think(?:ing)?>|$)", "", (msg and msg.content) or "", flags=re.S).strip()
                calls = [{"id": c.id, "type": "function",
                          "function": {"name": c.function.name, "arguments": c.function.arguments or "{}"}}
                         for c in (msg and msg.tool_calls) or []]
                if text or calls:
                    last_problem = ""
                    return {"content": text, "tool_calls": calls, "model": model}
                reason = "empty"
            except openai.OpenAIError as exc:
                reason = _classify(exc)
                # Log the class only: provider errors can echo the prompt
                logger.warning("%s %s: %s (%s)", provider(cfg), model, reason, type(exc).__name__)
                if reason in ("invalid_key", "no_credit"):
                    raise AIUnavailable(reason)
                if reason in ("error", "network"):
                    break  # retrying the same call will not help; try the next model
            if attempt == 0:
                time.sleep(1.2)
    raise AIUnavailable(reason)
