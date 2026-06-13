import asyncio
import logging
import random
import time
import uuid
from typing import Optional

from config import (
    BROWSER_PROFILES,
    SESSION_IDLE_TIMEOUT,
    SESSION_MAX_LIFETIME,
    MY_DOMAIN,
    TARGET_DOMAIN,
)

logger = logging.getLogger("session_manager")


class Session:
    def __init__(self, sid: str):
        self.sid = sid
        self.cookies: dict[str, str] = {}
        self.profile = random.choice(BROWSER_PROFILES)
        self.created_at = time.time()
        self.last_used = time.time()
        self.user_agent = self.profile["user_agent"]

    def touch(self):
        self.last_used = time.time()

    def is_expired(self) -> bool:
        now = time.time()
        if now - self.created_at > SESSION_MAX_LIFETIME:
            return True
        if now - self.last_used > SESSION_IDLE_TIMEOUT:
            return True
        return False

    def update_cookies(self, new_cookies: dict):
        self.cookies.update(new_cookies)


class SessionManager:
    def __init__(self):
        self.sessions: dict[str, Session] = {}
        self._lock = asyncio.Lock()
        self._cleanup_task = None

    async def get_or_create(self, era_sid: Optional[str] = None) -> Session:
        async with self._lock:
            # Try existing
            if era_sid and era_sid in self.sessions:
                session = self.sessions[era_sid]
                if not session.is_expired():
                    session.touch()
                    return session
                else:
                    del self.sessions[era_sid]

            # Create new
            new_sid = str(uuid.uuid4())
            session = Session(new_sid)
            self.sessions[new_sid] = session
            logger.info(f"New session created: {new_sid[:8]}...")
            return session

    def get(self, sid: str) -> Optional[Session]:
        return self.sessions.get(sid)

    async def update_cookies(self, sid: str, cookies: dict):
        async with self._lock:
            if sid in self.sessions:
                self.sessions[sid].update_cookies(cookies)

    async def cleanup_expired(self):
        while True:
            await asyncio.sleep(300)  # Every 5 minutes
            async with self._lock:
                expired = [sid for sid, s in self.sessions.items() if s.is_expired()]
                for sid in expired:
                    del self.sessions[sid]
                if expired:
                    logger.info(f"Cleaned up {len(expired)} expired sessions, {len(self.sessions)} remaining")

    async def start_cleanup(self):
        self._cleanup_task = asyncio.create_task(self.cleanup_expired())

    async def stop(self):
        if self._cleanup_task:
            self._cleanup_task.cancel()


# Singleton
session_manager = SessionManager()