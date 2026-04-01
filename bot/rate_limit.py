import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

WINDOW_SEC = 60
MAX_REQUESTS = 10


class RateLimitMiddleware(BaseMiddleware):
    """Не более MAX_REQUESTS событий за WINDOW_SEC секунд на пользователя."""

    def __init__(self) -> None:
        self._buckets: Dict[int, Deque[float]] = defaultdict(deque)

    def _prune(self, user_id: int, now: float) -> None:
        dq = self._buckets[user_id]
        while dq and now - dq[0] > WINDOW_SEC:
            dq.popleft()

    def _uid(self, event: TelegramObject) -> Optional[int]:
        if isinstance(event, Message) and event.from_user:
            return event.from_user.id
        if isinstance(event, CallbackQuery) and event.from_user:
            return event.from_user.id
        return None

    async def __call__(self, handler, event: TelegramObject, data: dict):
        uid = self._uid(event)
        if uid is None:
            return await handler(event, data)
        now = time.monotonic()
        self._prune(uid, now)
        dq = self._buckets[uid]
        if len(dq) >= MAX_REQUESTS:
            if isinstance(event, Message):
                await event.answer(
                    "Слишком много запросов. Подождите минуту и попробуйте снова."
                )
            elif isinstance(event, CallbackQuery):
                await event.answer(
                    "Слишком много запросов. Подождите минуту.",
                    show_alert=True,
                )
            return None
        dq.append(now)
        return await handler(event, data)
