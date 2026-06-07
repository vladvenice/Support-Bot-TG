"""
Клавиатуры бота.
"""
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder


# ── Reply-клавиатуры ────────────────────────────────────────────────────────

def main_menu_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="❓ Частые вопросы"),
        KeyboardButton(text="✉️ Написать оператору"),
    )
    builder.row(
        KeyboardButton(text="📋 Мои обращения"),
        KeyboardButton(text="📞 Контакты"),
    )
    return builder.as_markup(resize_keyboard=True)


def admin_menu_kb() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text="🎫 Открытые тикеты"),
        KeyboardButton(text="📊 Статистика"),
    )
    builder.row(
        KeyboardButton(text="📢 Рассылка"),
        KeyboardButton(text="🔧 Управление FAQ"),
    )
    builder.row(KeyboardButton(text="◀️ Выйти из панели"))
    return builder.as_markup(resize_keyboard=True)


def cancel_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True,
    )


def share_contact_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Поделиться контактом",
                                  request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


# ── Inline-клавиатуры ───────────────────────────────────────────────────────

def categories_kb(categories: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for cat in categories:
        builder.button(
            text=f"{cat['emoji']} {cat['name']}",
            callback_data=f"cat:{cat['id']}",
        )
    builder.adjust(2)
    return builder.as_markup()


def faqs_kb(faqs: list, category_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for faq in faqs:
        short = faq["question"][:40] + ("…" if len(faq["question"]) > 40 else "")
        builder.button(text=short, callback_data=f"faq:{faq['id']}")
    builder.button(text="◀️ Назад", callback_data="faq_back")
    builder.adjust(1)
    return builder.as_markup()


def faq_detail_kb(faq_id: int, category_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="◀️ К списку вопросов",
                   callback_data=f"cat:{category_id}")
    builder.button(text="🏠 Главное меню", callback_data="main_menu")
    builder.adjust(1)
    return builder.as_markup()


def ticket_actions_kb(ticket_id: int) -> InlineKeyboardMarkup:
    """Для клиента — действия с тикетом."""
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Закрыть обращение",
                   callback_data=f"close_ticket:{ticket_id}")
    return builder.as_markup()


def admin_ticket_kb(ticket_id: int, user_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Закрыть тикет",
                   callback_data=f"admin_close:{ticket_id}")
    builder.button(text="💬 Ответить",
                   callback_data=f"admin_reply:{ticket_id}:{user_id}")
    builder.adjust(2)
    return builder.as_markup()


def rating_kb(ticket_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for i in range(1, 6):
        stars = "⭐" * i
        builder.button(text=stars, callback_data=f"rate:{ticket_id}:{i}")
    builder.adjust(5)
    return builder.as_markup()


def confirm_broadcast_kb() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Отправить", callback_data="broadcast_confirm")
    builder.button(text="❌ Отмена",    callback_data="broadcast_cancel")
    builder.adjust(2)
    return builder.as_markup()
