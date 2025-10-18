from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery
from database import requests as db

class CheckBanMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        # data сөздігінен event_from_user-ді алуға тырысамыз
        # aiogram оны автоматты түрде қосады
        user = data.get('event_from_user')

        # Егер бұл қолданушыдан келген әрекет болмаса (мысалы, арнадағы пост)
        if user is None:
            return await handler(event, data)

        # Дерекқордан қолданушының бұғаттау статусын тексереміз
        if db.is_user_banned(user.id):
            # Егер бұғатталған болса, ештеңе істемей, әрекетті тоқтатамыз
            return
        
        # Егер бұғатталмаған болса, хэндлерге өтіп, әрекетті орындауға рұқсат береміз
        return await handler(event, data)