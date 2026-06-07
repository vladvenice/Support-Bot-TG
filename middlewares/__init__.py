"""
Middleware: регистрация пользователя + проверка блокировки.
"""
from typing import Any, Awaitable, Callable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery


class UserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        db = data.get("db")
        user = None

        if isinstance(event, (Message, CallbackQuery)):
            tg_user = event.from_user
            if tg_user and db:
                full_name = tg_user.full_name or tg_user.username or str(tg_user.id)
                await db.upsert_user(tg_user.id, tg_user.username, full_name)

                if await db.is_banned(tg_user.id):
                    if isinstance(event, Message):
                        await event.answer("🚫 Вы заблокированы и не можете пользоваться ботом.")
                    elif isinstance(event, CallbackQuery):
                        await event.answer("🚫 Вы заблокированы.", show_alert=True)
                    return

        return await handler(event, data)
