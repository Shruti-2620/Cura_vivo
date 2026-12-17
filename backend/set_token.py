"""Save the AI token (Hugging Face hf_..., or Groq gsk_...). It is typed privately, tested with one real request, then written to backend/.env."""
import os
import re
from getpass import getpass
from pathlib import Path

import setup_env  # noqa: F401  (creates .env if it is missing)
from app import config  # noqa: F401  (loads .env, so the configured model is tested)
from plugins.assistant import llm


PROVIDERS = {
    "hf_": {"HF_BASE_URL": "https://router.huggingface.co/v1", "HF_MODEL": "meta-llama/Llama-3.3-70B-Instruct",
            "HF_FALLBACK_MODEL": "openai/gpt-oss-20b"},
    "gsk_": {"HF_BASE_URL": "https://api.groq.com/openai/v1", "HF_MODEL": "openai/gpt-oss-120b",
             "HF_FALLBACK_MODEL": "openai/gpt-oss-20b"},
}


def main() -> int:
    token = getpass("Paste your Groq or Hugging Face token (it stays hidden), then press Enter: ").strip()
    found = re.fullmatch(r"(hf_|gsk_)\w{20,}", token)
    if not found:
        print("That does not look right. Groq keys start with gsk_ and Hugging Face tokens with hf_")
        return 1
    values = {"HF_TOKEN": token, **PROVIDERS[found.group(1)]}
    os.environ.update(values)
    print("Testing it with one real request...")
    try:
        res = llm.complete([{"role": "user", "content": "Reply with the single word: ready"}], max_tokens=200)
    except llm.AIUnavailable as exc:
        print(f"Not saved. {exc}")
        if exc.reason == "invalid_key" and token.startswith("hf_"):
            print('Check that the token has the permission "Make calls to Inference Providers".')
        return 1
    env = Path(__file__).resolve().parent / ".env"
    text = env.read_text("utf8")
    for key, value in values.items():
        text, n = re.subn(rf"(?m)^{key}=.*$", lambda _: f"{key}={value}", text)
        if not n:
            text = f"{text.rstrip()}\n{key}={value}\n"
    env.write_text(text, "utf8")
    print(f"Saved. {res['model']} answered: {res['content'][:60]}\nRestart CURA to turn the AI on.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
