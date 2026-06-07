"""
Обработчики тикетов (со стороны клиента).
"""
import logging
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from keyboards import (
    main_menu_kb, cancel_kb, ticket_actions_kb, rating_kb
)
from config import Config

router = Router()
logger = logging.getLogger(__name__)


class TicketFSM(StatesGroup):
    waiting_subject = State()
    chatting = State()
    rating_comment = State()


# ── Создание обращения ───────────────────────────────────────────────────────

@router.message(F.text == "✉️ Написать оператору")
async def start_ticket(message: Message, state: FSMContext, db):
    existing = await db.get_open_ticket(message.from_user.id)
    if existing:
        await message.answer(
            f"У вас уже есть открытое обращение <b>#{existing['id']}</b>.\n"
            "Напишите своё сообщение — оператор ответит вам здесь.",
            reply_markup=ticket_actions_kb(existing["id"]),
            parse_mode="HTML",
        )
        await state.set_state(TicketFSM.chatting)
        await state.update_data(ticket_id=existing["id"])
        return

    await message.answer(
        "✉️ <b>Новое обращение</b>\n\n"
        "Опишите кратко тему вашего вопроса (1–2 предложения):",
        reply_markup=cancel_kb(),
        parse_mode="HTML",
    )
    await state.set_state(TicketFSM.waiting_subject)


@router.message(TicketFSM.waiting_subject, F.text != "❌ Отмена")
async def receive_subject(message: Message, state: FSMContext, db, bot: Bot,
                          config: Config):
    subject = message.text[:255]
    ticket_id = await db.create_ticket(message.from_user.id, subject)
    await db.add_message(ticket_id, message.from_user.id, subject, is_admin=False)

    await state.set_state(TicketFSM.chatting)
    await state.update_data(ticket_id=ticket_id)

    await message.answer(
        f"✅ Обращение <b>#{ticket_id}</b> создано!\n\n"
        "Оператор ответит вам в ближайшее время. "
        "Вы можете продолжить описывать проблему — все сообщения будут переданы оператору.",
        reply_markup=ticket_actions_kb(ticket_id),
        parse_mode="HTML",
    )

    # Уведомить всех админов
    user = message.from_user
    name = user.full_name
    uname = f"@{user.username}" if user.username else "без username"
    for admin_id in config.admin_ids:
        try:
            await bot.send_message(
                admin_id,
                f"🆕 <b>Новое обращение #{ticket_id}</b>\n"
                f"👤 {name} ({uname})\n"
                f"📝 <i>{subject}</i>\n\n"
                f"Ответьте через панель администратора.",
                parse_mode="HTML",
            )
        except Exception as e:
            logger.warning("Не удалось уведомить администратора %s: %s", admin_id, e)


# ── Чат с оператором ─────────────────────────────────────────────────────────

@router.message(TicketFSM.chatting, F.text, F.text != "❌ Отмена")
async def client_message(message: Message, state: FSMContext, db, bot: Bot,
                         config: Config):
    data = await state.get_data()
    ticket_id = data.get("ticket_id")
    if not ticket_id:
        await state.clear()
        await message.answer("Что-то пошло не так. Попробуйте снова.",
                             reply_markup=main_menu_kb())
        return

    await db.add_message(ticket_id, message.from_user.id,
                         message.text, is_admin=False)

    # Пересылаем администраторам
    user = message.from_user
    uname = f"@{user.username}" if user.username else str(user.id)
    for admin_id in config.admin_ids:
        try:
            await bot.send_message(
                admin_id,
                f"💬 <b>Тикет #{ticket_id}</b> — сообщение от клиента\n"
                f"👤 {user.full_name} ({uname}):\n\n"
                f"{message.text}",
                parse_mode="HTML",
            )
        except Exception as e:
            logger.warning("Не удалось уведомить администратора %s: %s", admin_id, e)

    await message.answer("📨 Сообщение отправлено оператору.")


# ── Закрытие тикета клиентом ─────────────────────────────────────────────────

@router.callback_query(F.data.startswith("close_ticket:"))
async def close_ticket(call: CallbackQuery, state: FSMContext, db):
    ticket_id = int(call.data.split(":")[1])
    await db.update_ticket_status(ticket_id, "closed")
    await state.clear()

    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(
        f"✅ Обращение <b>#{ticket_id}</b> закрыто.\n\n"
        "Пожалуйста, оцените качество поддержки:",
        reply_markup=rating_kb(ticket_id),
        parse_mode="HTML",
    )
    await call.answer()


# ── Оценка ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("rate:"))
async def rate_ticket(call: CallbackQuery, db):
    _, ticket_id, score = call.data.split(":")
    ticket_id, score = int(ticket_id), int(score)

    await db.add_rating(ticket_id, call.from_user.id, score)

    stars = "⭐" * score
    await call.message.edit_text(
        f"Спасибо за вашу оценку {stars}!\n"
        "Мы постоянно работаем над улучшением сервиса.",
    )
    await call.answer("Спасибо!", show_alert=False)


# ── История обращений ────────────────────────────────────────────────────────

@router.message(F.text == "📋 Мои обращения")
async def my_tickets(message: Message, db):
    tickets = await db.get_user_tickets(message.from_user.id)
    if not tickets:
        await message.answer("У вас пока нет обращений.")
        return

    STATUS_EMOJI = {"open": "🟢", "in_progress": "🔄", "closed": "✅"}
    STATUS_TEXT  = {"open": "Открыт", "in_progress": "В работе", "closed": "Закрыт"}

    lines = ["📋 <b>Ваши обращения:</b>\n"]
    for t in tickets:
        em = STATUS_EMOJI.get(t["status"], "❓")
        st = STATUS_TEXT.get(t["status"], t["status"])
        date = t["created_at"].strftime("%d.%m.%Y")
        subj = (t["subject"] or "—")[:60]
        lines.append(f"{em} <b>#{t['id']}</b> [{st}] {date}\n   {subj}")

    await message.answer("\n".join(lines), parse_mode="HTML")


# ── Отмена ───────────────────────────────────────────────────────────────────

@router.message(F.text == "❌ Отмена")
async def cancel_action(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Действие отменено.", reply_markup=main_menu_kb())
