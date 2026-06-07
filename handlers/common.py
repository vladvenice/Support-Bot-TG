"""
Обработчик /start и главного меню.
"""
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext

from keyboards import main_menu_kb, admin_menu_kb
from config import Config

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, config: Config):
    await state.clear()
    name = message.from_user.first_name or "пользователь"
    is_admin = message.from_user.id in config.admin_ids

    text = (
        f"👋 Добро пожаловать в <b>{config.bot_name}</b>!\n\n"
        f"Здесь вы можете:\n"
        f"• Найти ответ в разделе «Частые вопросы»\n"
        f"• Написать напрямую оператору\n"
        f"• Просмотреть историю своих обращений\n\n"
        f"Чем могу помочь, {name}?"
    )

    kb = admin_menu_kb() if is_admin else main_menu_kb()
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@router.message(Command("admin"))
async def cmd_admin(message: Message, config: Config):
    if message.from_user.id not in config.admin_ids:
        await message.answer("⛔ Нет доступа.")
        return
    await message.answer("👨‍💼 Панель администратора", reply_markup=admin_menu_kb())


@router.message(F.text == "◀️ Выйти из панели")
async def exit_admin(message: Message, config: Config):
    await message.answer("Вы вышли из панели администратора.",
                         reply_markup=main_menu_kb())


@router.message(F.text == "📞 Контакты")
async def contacts(message: Message, config: Config):
    await message.answer(
        f"📞 <b>Контакты {config.company_name}</b>\n\n"
        "• Email: support@example.com\n"
        "• Телефон: +7 (800) 000-00-00\n"
        "• Режим работы: Пн–Пт, 9:00–18:00\n\n"
        "Или напишите нам прямо здесь, нажав «✉️ Написать оператору».",
        parse_mode="HTML"
    )


@router.callback_query(F.data == "main_menu")
async def cb_main_menu(call: CallbackQuery, state: FSMContext, config: Config):
    await state.clear()
    await call.message.delete()
    kb = admin_menu_kb() if call.from_user.id in config.admin_ids else main_menu_kb()
    await call.message.answer("🏠 Главное меню", reply_markup=kb)
    await call.answer()
