"""
Главный файл запуска Telegram-бота поддержки клиентов.
"""
import asyncio
import logging
from typing import Any

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from config import Config
from database import Database
from middlewares import UserMiddleware
from handlers import common, faq, tickets, admin

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


async def main():
    config = Config.from_env()
    db = Database()

    await db.connect(
        host=config.db_host,
        port=config.db_port,
        user=config.db_user,
        password=config.db_password,
        db=config.db_name,
    )

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())

    # ── Middleware ────────────────────────────────────────────────────────────
    dp.message.middleware(UserMiddleware())
    dp.callback_query.middleware(UserMiddleware())

    # ── Передаём зависимости через workflow_data ──────────────────────────────
    dp["db"]     = db
    dp["config"] = config

    # ── Роутеры (порядок важен: admin → tickets → faq → common) ──────────────
    dp.include_router(admin.router)
    dp.include_router(tickets.router)
    dp.include_router(faq.router)
    dp.include_router(common.router)

    logger.info("Бот запущен. Нажмите Ctrl+C для остановки.")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await db.disconnect()
        await bot.session.close()
        logger.info("Бот остановлен.")


if __name__ == "__main__":
    asyncio.run(main())
