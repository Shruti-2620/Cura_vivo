"""Creates backend/.env with a random login secret. Never overwrites an existing file."""
import secrets
from pathlib import Path

here = Path(__file__).resolve().parent
env = here / ".env"
if env.exists():
    print("backend/.env already exists, left as it is.")
else:
    env.write_text((here / ".env.example").read_text("utf8").replace("change-me-to-a-long-random-string", secrets.token_hex(32)), "utf8")
    print("Created backend/.env. Add your Hugging Face token to HF_TOKEN.")
