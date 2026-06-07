"""
Панель администратора.
"""
import logging
from aiogram import Router, F, Bot
from aiogram.filters import Filter
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from keyboards import (
    admin_menu_kb, admin_ticket_kb, main_menu_kb,
    confirm_broadcast_kb, cancel_kb
)
from config import Config

router = Router()
logger = logging.getLogger(__name__)


class IsAdmin(Filter):
    async def __call__(self, event: Message | CallbackQuery,
                       config: Config) -> bool:
        uid = event.from_user.id
        return uid in config.admin_ids


class AdminFSM(StatesGroup):
    replying        = State()    # ответ оператора на тикет
    broadcast_text  = State()    # подготовка рассылки
    broadcast_confirm = State()  # подтверждение рассылки
    adding_faq_q    = State()
    adding_faq_a    = State()


router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


# ── Открытые тикеты ──────────────────────────────────────────────────────────

@router.message(F.text == "🎫 Открытые тикеты")
async def open_tickets(message: Message, db):
    tickets = await db.get_all_open_tickets()
    if not tickets:
        await message.answer("✅ Открытых тикетов нет.")
        return

    for t in tickets[:10]:  # показываем не более 10
        uname = f"@{t['username']}" if t["username"] else "без username"
        date = t["created_at"].strftime("%d.%m.%Y %H:%M")
        await message.answer(
            f"🎫 <b>Тикет #{t['id']}</b> [{t['status']}]\n"
            f"👤 {t['full_name']} ({uname})\n"
            f"📅 {date}\n"
            f"📝 {t['subject'] or '—'}",
            reply_markup=admin_ticket_kb(t["id"], t["user_id"]),
            parse_mode="HTML",
        )


# ── Закрытие тикета администратором ─────────────────────────────────────────

@router.callback_query(F.data.startswith("admin_close:"))
async def admin_close_ticket(call: CallbackQuery, db, bot: Bot):
    ticket_id = int(call.data.split(":")[1])
    ticket = await db.get_ticket(ticket_id)
    if not ticket:
        await call.answer("Тикет не найден.", show_alert=True)
        return

    await db.update_ticket_status(ticket_id, "closed")
    await call.message.edit_reply_markup(reply_markup=None)
    await call.message.answer(f"✅ Тикет #{ticket_id} закрыт.")

    # Уведомляем клиента
    try:
        from keyboards import rating_kb
        await bot.send_message(
            ticket["user_id"],
            f"✅ Ваше обращение <b>#{ticket_id}</b> закрыто оператором.\n\n"
            "Пожалуйста, оцените качество поддержки:",
            reply_markup=rating_kb(ticket_id),
            parse_mode="HTML",
        )
    except Exception as e:
        logger.warning("Не удалось уведомить клиента: %s", e)

    await call.answer("Тикет закрыт.")


# ── Ответ оператора ──────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("admin_reply:"))
async def admin_reply_start(call: CallbackQuery, state: FSMContext):
    parts = call.data.split(":")
    ticket_id, user_id = int(parts[1]), int(parts[2])

    await state.set_state(AdminFSM.replying)
    await state.update_data(ticket_id=ticket_id, user_id=user_id)

    await call.message.answer(
        f"✏️ Введите ответ для тикета <b>#{ticket_id}</b>:",
        reply_markup=cancel_kb(),
        parse_mode="HTML",
    )
    await call.answer()


@router.message(AdminFSM.replying, F.text, F.text != "❌ Отмена")
async def admin_reply_send(message: Message, state: FSMContext, db, bot: Bot):
    data = await state.get_data()
    ticket_id = data["ticket_id"]
    user_id = data["user_id"]

    await db.add_message(ticket_id, message.from_user.id,
                         message.text, is_admin=True)
    await db.update_ticket_status(ticket_id, "in_progress")
    await state.clear()

    # Отправить ответ клиенту
    try:
        from keyboards import ticket_actions_kb
        await bot.send_message(
            user_id,
            f"💬 <b>Ответ оператора по обращению #{ticket_id}:</b>\n\n"
            f"{message.text}",
            reply_markup=ticket_actions_kb(ticket_id),
            parse_mode="HTML",
        )
        await message.answer("✅ Ответ отправлен клиенту.", reply_markup=admin_menu_kb())
    except Exception as e:
        logger.warning("Ошибка отправки клиенту: %s", e)
        await message.answer(f"⚠️ Не удалось доставить сообщение: {e}",
                             reply_markup=admin_menu_kb())


# ── Статистика ───────────────────────────────────────────────────────────────

@router.message(F.text == "📊 Статистика")
async def show_stats(message: Message, db):
    s = await db.get_stats()
    avg = s["avg_rating"] or "нет оценок"
    await message.answer(
        "📊 <b>Статистика</b>\n\n"
        f"👥 Пользователей: <b>{s['total_users']}</b>\n"
        f"🎫 Всего тикетов: <b>{s['total_tickets']}</b>\n"
        f"🟢 Открытых: <b>{s['open_tickets']}</b>\n"
        f"✅ Закрытых: <b>{s['closed_tickets']}</b>\n"
        f"⭐ Средняя оценка: <b>{avg}</b>",
        parse_mode="HTML",
    )


# ── Рассылка ─────────────────────────────────────────────────────────────────

@router.message(F.text == "📢 Рассылка")
async def broadcast_start(message: Message, state: FSMContext):
    await state.set_state(AdminFSM.broadcast_text)
    await message.answer(
        "📢 Введите текст рассылки (HTML-разметка поддерживается):",
        reply_markup=cancel_kb(),
    )


@router.message(AdminFSM.broadcast_text, F.text, F.text != "❌ Отмена")
async def broadcast_preview(message: Message, state: FSMContext):
    await state.set_state(AdminFSM.broadcast_confirm)
    await state.update_data(broadcast_text=message.text)
    await message.answer(
        f"📋 <b>Предпросмотр сообщения:</b>\n\n{message.text}\n\n"
        "Отправить всем пользователям?",
        reply_markup=confirm_broadcast_kb(),
        parse_mode="HTML",
    )


@router.callback_query(AdminFSM.broadcast_confirm, F.data == "broadcast_confirm")
async def broadcast_send(call: CallbackQuery, state: FSMContext, db, bot: Bot):
    data = await state.get_data()
    text = data["broadcast_text"]
    await state.clear()

    users = await db.get_all_users()
    sent, failed = 0, 0

    await call.message.edit_text("⏳ Рассылка начата...")

    for user in users:
        try:
            await bot.send_message(user["id"], text, parse_mode="HTML")
            sent += 1
        except Exception:
            failed += 1

    await call.message.answer(
        f"✅ Рассылка завершена.\n"
        f"Отправлено: {sent}, ошибок: {failed}.",
        reply_markup=admin_menu_kb(),
    )


@router.callback_query(AdminFSM.broadcast_confirm, F.data == "broadcast_cancel")
async def broadcast_cancel(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await call.message.edit_text("❌ Рассылка отменена.")
    await call.message.answer("Панель администратора", reply_markup=admin_menu_kb())
    await call.answer()


# ── Управление FAQ ───────────────────────────────────────────────────────────

@router.message(F.text == "🔧 Управление FAQ")
async def faq_mgmt(message: Message, state: FSMContext):
    await state.set_state(AdminFSM.adding_faq_q)
    await message.answer(
        "📝 Введите текст нового вопроса для FAQ:",
        reply_markup=cancel_kb(),
    )


@router.message(AdminFSM.adding_faq_q, F.text, F.text != "❌ Отмена")
async def faq_set_question(message: Message, state: FSMContext):
    await state.update_data(faq_question=message.text)
    await state.set_state(AdminFSM.adding_faq_a)
    await message.answer("✏️ Теперь введите ответ на этот вопрос:")


@router.message(AdminFSM.adding_faq_a, F.text, F.text != "❌ Отмена")
async def faq_set_answer(message: Message, state: FSMContext, db):
    data = await state.get_data()
    faq_id = await db.add_faq(
        category_id=4,  # «Общие вопросы» по умолчанию
        question=data["faq_question"],
        answer=message.text,
    )
    await state.clear()
    await message.answer(
        f"✅ Вопрос добавлен в FAQ (ID #{faq_id}).",
        reply_markup=admin_menu_kb(),
    )


# ── Отмена ───────────────────────────────────────────────────────────────────

@router.message(F.text == "❌ Отмена")
async def admin_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Действие отменено.", reply_markup=admin_menu_kb())
