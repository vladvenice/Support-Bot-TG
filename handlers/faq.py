"""
Обработчики раздела «Частые вопросы».
"""
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from keyboards import (
    categories_kb, faqs_kb, faq_detail_kb, main_menu_kb, cancel_kb
)

router = Router()


class SearchFAQ(StatesGroup):
    waiting_query = State()


@router.message(F.text == "❓ Частые вопросы")
async def faq_menu(message: Message, db):
    categories = await db.get_categories()
    if not categories:
        await message.answer("Раздел FAQ пока пуст.")
        return
    await message.answer(
        "📚 <b>Частые вопросы</b>\n\nВыберите категорию:",
        reply_markup=categories_kb(categories),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("cat:"))
async def show_category(call: CallbackQuery, db):
    category_id = int(call.data.split(":")[1])
    faqs = await db.get_faqs_by_category(category_id)

    if not faqs:
        await call.answer("В этой категории пока нет вопросов.", show_alert=True)
        return

    categories = await db.get_categories()
    cat = next((c for c in categories if c["id"] == category_id), None)
    cat_name = f"{cat['emoji']} {cat['name']}" if cat else "Категория"

    await call.message.edit_text(
        f"<b>{cat_name}</b>\n\nВыберите вопрос:",
        reply_markup=faqs_kb(faqs, category_id),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(F.data.startswith("faq:"))
async def show_faq(call: CallbackQuery, db):
    faq_id = int(call.data.split(":")[1])
    faq = await db.get_faq(faq_id)

    if not faq:
        await call.answer("Вопрос не найден.", show_alert=True)
        return

    text = (
        f"❓ <b>{faq['question']}</b>\n\n"
        f"💡 {faq['answer']}"
    )
    await call.message.edit_text(
        text,
        reply_markup=faq_detail_kb(faq_id, faq["category_id"]),
        parse_mode="HTML",
    )
    await call.answer()


@router.callback_query(F.data == "faq_back")
async def faq_back(call: CallbackQuery, db):
    categories = await db.get_categories()
    await call.message.edit_text(
        "📚 <b>Частые вопросы</b>\n\nВыберите категорию:",
        reply_markup=categories_kb(categories),
        parse_mode="HTML",
    )
    await call.answer()
