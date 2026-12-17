import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

from backend.application import refresh
from backend.repository import transaction
from backend.security import seed

if __name__ == "__main__":
    load_dotenv()
    if not os.getenv("ORGANIZER_PASSWORD"):
        with Path(".env").open("a", encoding="utf8") as f:
            f.write("\nORGANIZER_PASSWORD=" + secrets.token_urlsafe(18) + "\n")
        load_dotenv()
    with transaction(
        os.getenv("DATABASE_URL", "sqlite:///./haven_nav.db").removeprefix("sqlite:///")
    ) as repo:
        seed(repo, os.environ["ORGANIZER_PASSWORD"])
        refresh(repo)
    print("Venue ready. Organizer password is in your local .env file.")
