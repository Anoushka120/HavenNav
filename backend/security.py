import hashlib
import secrets
from time import time
from uuid import uuid4

from .core.routing import DEFAULT


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 600000
    ).hex()


def seed(repo, password):
    if password and not repo.get("user", "organizer"):
        if not 12 <= len(password) <= 200:
            raise ValueError("Use an organizer password of 12 to 200 characters")
        salt = secrets.token_hex(16)
        repo.save(
            "user",
            "organizer",
            dict(
                id="organizer",
                role="organizer",
                salt=salt,
                hash=password_hash(password, salt),
                created=time(),
            ),
        )


def login(repo, role, password):
    if role == "organizer":
        u = repo.get("user", role)
        if not u or not secrets.compare_digest(
            password_hash(password, u["salt"]), u["hash"]
        ):
            return None
        uid = "organizer"
    else:
        uid = str(uuid4())
        repo.save("user", uid, dict(id=uid, role=role, created=time()))
        repo.save("profile", uid, dict(DEFAULT, user=uid))
    token = secrets.token_urlsafe(32)
    session = repo.save(
        "session", digest(token), dict(user=uid, role=role, expires=time() + 86400)
    )
    return dict(session, token=token)
