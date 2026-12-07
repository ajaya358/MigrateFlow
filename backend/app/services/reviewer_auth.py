import hashlib
import hmac
import re
from collections import deque
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from fastapi import HTTPException

HASH = re.compile(r"pbkdf2_sha256\$([0-9a-f]{32})\$([0-9a-f]{64})")
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
SESSION_SECONDS = 28_800
REVIEWER = "reviewer"


class ReviewerAuth:
    def __init__(self, password_hash: str):
        self.password_hash = HASH.fullmatch(password_hash)
        self.sessions: dict[str, float] = {}
        self.attempts: deque[float] = deque()
        self.lock = Lock()

    def login(self, username: str, password: str) -> str:
        if self.password_hash is None:
            raise HTTPException(503, "Reviewer sign-in is unavailable")
        with self.lock:
            now = monotonic()
            while self.attempts and self.attempts[0] <= now - 60:
                self.attempts.popleft()
            if len(self.attempts) >= 12:
                raise HTTPException(429, "Too many sign-in attempts. Try again in one minute.")
            self.attempts.append(now)

        salt, expected = self.password_hash.groups()
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 600_000)
        valid_password = hmac.compare_digest(actual, bytes.fromhex(expected))
        valid_user = hmac.compare_digest(username.encode(), REVIEWER.encode())
        if not (valid_password and valid_user):
            raise HTTPException(401, "Invalid username or password")

        with self.lock:
            now = monotonic()
            self.sessions = {
                token: expiry for token, expiry in self.sessions.items() if expiry > now
            }
            if len(self.sessions) >= 256:
                raise HTTPException(503, "Reviewer sign-in is temporarily unavailable")
            token = token_urlsafe(32)
            self.sessions[self.digest(token)] = now + SESSION_SECONDS
            return token

    @staticmethod
    def digest(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def verify(self, authorization: str) -> str:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() == "bearer" and TOKEN.fullmatch(token):
            digest = self.digest(token)
            with self.lock:
                if self.sessions.get(digest, 0) > monotonic():
                    return digest
                self.sessions.pop(digest, None)
        raise HTTPException(401, "Reviewer authentication required")

    def logout(self, authorization: str) -> None:
        digest = self.verify(authorization)
        with self.lock:
            self.sessions.pop(digest, None)
