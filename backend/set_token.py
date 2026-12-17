"""Save the Hugging Face token. It is typed privately, tested with one real request, then written to backend/.env."""
import os
import re
from getpass import getpass
from pathlib import Path

import setup_env  # noqa: F401  (creates .env if it is missing)
from app import config  # noqa: F401  (loads .env, so the configured model is tested)
from plugins.assistant import llm


def main() -> int:
    token = getpass("Paste your Hugging Face token (it stays hidden), then press Enter: ").strip()
    if not re.fullmatch(r"hf_\w{20,}", token):
        print("That does not look like a Hugging Face token. It starts with hf_")
        return 1
    os.environ["HF_TOKEN"] = token
    print("Testing it with one real request...")
    try:
        res = llm.complete([{"role": "user", "content": "Reply with the single word: ready"}], max_tokens=200)
    except llm.AIUnavailable as exc:
        print(f"Not saved. {exc}")
        if exc.reason == "invalid_key":
            print('Check that the token has the permission "Make calls to Inference Providers".')
        return 1
    env = Path(__file__).resolve().parent / ".env"
    text = re.sub(r"(?m)^HF_TOKEN=.*$", "", env.read_text("utf8")).rstrip()
    env.write_text(f"{text}\nHF_TOKEN={token}\n", "utf8")
    print(f"Saved. {res['model']} answered: {res['content'][:60]}\nRestart CURA to turn the AI on.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
