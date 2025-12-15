import asyncio
import re
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.filters import Command
from aiogram.enums import ParseMode
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.exceptions import TelegramBadRequest

import parse  
from composer import main as analyze_reviews 

BOT_TOKEN = "мяу"
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
router = Router()

user_sessions = {}
executor = ThreadPoolExecutor(max_workers=3)


def extract_product_id(text: str) -> str | None:
    text = text.strip()
    match = re.search(r'/catalog/(\d+)', text)
    if match:
        return match.group(1)
    if text.isdigit():
        return text
    return None


def build_stats_message(reviews: list) -> str:
    total = len(reviews)
    if total == 0:
        return "Нет отзывов для анализа"

    ai_count = sum(1 for r in reviews if r.get('is_ai') is True)
    human_count = sum(1 for r in reviews if r.get('is_ai') is False)
    error_count = sum(1 for r in reviews if r.get('is_ai') == "error")

    ai_ratio = (ai_count / total * 100) if total else 0
    human_ratio = (human_count / total * 100) if total else 0

    valid_scores = [
        r.get('score', 0)
        for r in reviews
        if isinstance(r.get('score'), (int, float)) and r.get('is_ai') in (True, False)
    ]
    avg_score = sum(valid_scores) / len(valid_scores) if valid_scores else 0

    ratings_all = [
        r.get('rating', 0)
        for r in reviews
        if isinstance(r.get('rating'), (int, float))
    ]
    ratings_human = [
        r.get('rating', 0)
        for r in reviews
        if isinstance(r.get('rating'), (int, float)) and r.get('is_ai') is False
    ]
    ratings_ai = [
        r.get('rating', 0)
        for r in reviews
        if isinstance(r.get('rating'), (int, float)) and r.get('is_ai') is True
    ]

    avg_rating_all = sum(ratings_all) / len(ratings_all) if ratings_all else 0
    avg_rating_human = sum(ratings_human) / len(ratings_human) if ratings_human else None
    avg_rating_ai = sum(ratings_ai) / len(ratings_ai) if ratings_ai else None

    def fmt_rating(value):
        return f"{value:.1f}" if value is not None else "-"

    return (
        f" <b>Статистика по отзывам</b>\n\n"
        f" Всего отзывов с текстом: <b>{total}</b>\n"
        f"AI-отзывы: <b>{ai_count}</b> ({ai_ratio:.1f}%)\n"
        f"Человеческие: <b>{human_count}</b> ({human_ratio:.1f}%)\n"
        f"Ошибок анализа: <b>{error_count}</b>\n"
        f"Рейтинг: <b>{fmt_rating(avg_rating_all)}</b>\n"
        f"Рейтинг без AI: <b>{fmt_rating(avg_rating_human)}</b>\n"
        f"Рейтинг только AI: <b>{fmt_rating(avg_rating_ai)}</b>\n"
    )


def get_menu_keyboard() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="AI-отзывы", callback_data="show_ai")
    kb.button(text="Человеческие", callback_data="show_human")
    kb.button(text=" Статистика", callback_data="show_stats")
    kb.button(text="Все отзывы", callback_data="browse_0")
    kb.adjust(2, 2)
    return kb.as_markup()


def get_universal_navigation_keyboard(prefix: str, current_idx: int, total: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    row = []
    if current_idx > 0:
        row.append(InlineKeyboardButton(text="<-", callback_data=f"{prefix}_{current_idx - 1}"))
    else:
        row.append(InlineKeyboardButton(text=" ", callback_data="noop"))
    row.append(InlineKeyboardButton(text="menu", callback_data="back_to_menu"))
    if current_idx < total - 1:
        row.append(InlineKeyboardButton(text="->", callback_data=f"{prefix}_{current_idx + 1}"))
    else:
        row.append(InlineKeyboardButton(text=" ", callback_data="noop"))
    kb.row(*row)
    return kb.as_markup()


async def safe_edit_message(message: Message, text: str, reply_markup=None):
    try:
        await message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    except TelegramBadRequest as e:
        if "message is not modified" not in e.message:
            raise


async def run_heavy_task(func, *args):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(executor, lambda: func(*args))



@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Отправь мне <b>ID товара</b> или <b>ссылку</b>:\n\n"
        "<code>355711137</code>\n"
        "<code>https://www.wildberries.ru/catalog/355711137/detail.aspx</code>",
        parse_mode=ParseMode.HTML
    )


@router.message(F.text)
async def handle_product_input(message: Message):
    product_id = extract_product_id(message.text)
    if not product_id:
        await message.answer(
            "<b>Не удалось распознать ID товара.</b>\n\n"
            "Отправьте корректную ссылку или артикул:",
            parse_mode=ParseMode.HTML
        )
        return

    status_msg = await message.answer(
        f"<b>Запускаю анализ товара:</b> <code>{product_id}</code>\n"
        "Собираю и анализирую отзывы...",
        parse_mode=ParseMode.HTML
    )

    try:
        total, text_count, raw_reviews = await run_heavy_task(parse.main, product_id)

        if not raw_reviews:
            await safe_edit_message(
                status_msg,
                "<b>Не найдено отзывов с текстом</b>\n\n"
                "Попробуйте другой товар или проверьте ID",
                InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="Повторить", callback_data="restart")]
                ])
            )
            return

        analyzed_reviews = await run_heavy_task(analyze_reviews, product_id)
        ai_reviews = [r for r in analyzed_reviews if r.get('is_ai') is True]
        human_reviews = [r for r in analyzed_reviews if r.get('is_ai') is False]

        user_sessions[message.chat.id] = {
            'reviews': analyzed_reviews,
            'ai_reviews': ai_reviews,
            'human_reviews': human_reviews,
            'product_id': product_id,
            'timestamp': datetime.now().isoformat()
        }

        stats_message = build_stats_message(analyzed_reviews)
        await safe_edit_message(
            status_msg,
            f"<b>Анализ завершен!</b>\n\n"
            f" <b>Товар:</b> <code>{product_id}</code>\n\n"
            f"{stats_message}",
            get_menu_keyboard()
        )

    except Exception as e:
        error_text = f"<b>Ошибка при анализе:</b>\n<code>{str(e)[:100]}</code>"
        await safe_edit_message(
            status_msg,
            error_text,
            InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="Повторить", callback_data="restart")]
            ])
        )


@router.callback_query(F.data == "show_stats")
async def show_stats(callback: CallbackQuery):
    session = user_sessions.get(callback.message.chat.id)
    if not session:
        await callback.answer("Сессия устарела. Отправьте ID заново.", show_alert=True)
        return
    stats_message = build_stats_message(session['reviews'])
    await safe_edit_message(
        callback.message,
        stats_message,
        InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="X", callback_data="back_to_menu")]
        ])
    )


@router.callback_query(F.data == "show_ai")
async def show_ai(callback: CallbackQuery):
    session = user_sessions.get(callback.message.chat.id)
    if not session:
        await callback.answer("Сессия устарела.", show_alert=True)
        return
    ai_reviews = session['ai_reviews']
    if not ai_reviews:
        await safe_edit_message(
            callback.message,
            "<b>ии-отзывы не найдены</b>\n\nВозможно, все отзывы написаны людьми.",
            InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="X", callback_data="back_to_menu")]
            ])
        )
        return
    await show_ai_review(callback, 0, len(ai_reviews))


@router.callback_query(F.data == "show_human")
async def show_human(callback: CallbackQuery):
    session = user_sessions.get(callback.message.chat.id)
    if not session:
        await callback.answer("Сессия устарела.", show_alert=True)
        return
    human_reviews = session['human_reviews']
    if not human_reviews:
        await safe_edit_message(
            callback.message,
            "<b>Человеческие отзывы не найдены</b>\n\nВозможно, все отзывы сгенерированы AI.",
            InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="X", callback_data="back_to_menu")]
            ])
        )
        return
    await show_human_review(callback, 0, len(human_reviews))


async def show_ai_review(callback: CallbackQuery, idx: int, total: int):
    session = user_sessions.get(callback.message.chat.id)
    if not session or idx >= len(session['ai_reviews']):
        await callback.answer("Неверный индекс", show_alert=True)
        return
    review = session['ai_reviews'][idx]
    rating = review.get('rating', '?')
    score = review.get('score', 0)
    text = (
        f"<b>AI-отзыв {idx + 1} из {total}</b>\n"
        f"Рейтинг: {rating}\n"
        f"{review['full_text']}"
    )
    await safe_edit_message(
        callback.message,
        text,
        get_universal_navigation_keyboard("ai", idx, total)
    )


async def show_human_review(callback: CallbackQuery, idx: int, total: int):
    session = user_sessions.get(callback.message.chat.id)
    if not session or idx >= len(session['human_reviews']):
        await callback.answer("Неверный индекс", show_alert=True)
        return
    review = session['human_reviews'][idx]
    rating = review.get('rating', '?')
    text = (
        f"<b>Человеческий отзыв {idx + 1} из {total}</b>\n"
        f"Рейтинг: {rating}\n\n"
        f"{review['full_text']}"
    )
    await safe_edit_message(
        callback.message,
        text,
        get_universal_navigation_keyboard("human", idx, total)
    )


@router.callback_query(F.data.startswith("ai_"))
async def browse_ai_reviews(callback: CallbackQuery):
    try:
        _, idx_str = callback.data.split("_", 1)
        idx = int(idx_str)
    except (ValueError, IndexError):
        await callback.answer("Ошибка", show_alert=True)
        return
    session = user_sessions.get(callback.message.chat.id)
    if not session:
        await callback.answer("Сессия устарела.", show_alert=True)
        return
    total = len(session['ai_reviews'])
    if 0 <= idx < total:
        await show_ai_review(callback, idx, total)
    else:
        await callback.answer("Неверный номер", show_alert=True)


@router.callback_query(F.data.startswith("human_"))
async def browse_human_reviews(callback: CallbackQuery):
    try:
        _, idx_str = callback.data.split("_", 1)
        idx = int(idx_str)
    except (ValueError, IndexError):
        await callback.answer("Ошибка", show_alert=True)
        return
    session = user_sessions.get(callback.message.chat.id)
    if not session:
        await callback.answer("Сессия устарела.", show_alert=True)
        return
    total = len(session['human_reviews'])
    if 0 <= idx < total:
        await show_human_review(callback, idx, total)
    else:
        await callback.answer("Неверный номер", show_alert=True)


@router.callback_query(F.data.startswith("browse_"))
async def browse_all_reviews(callback: CallbackQuery):
    session = user_sessions.get(callback.message.chat.id)
    if not session:
        await callback.answer("Сессия устарела.", show_alert=True)
        return
    try:
        _, idx_str = callback.data.split("_", 1)
        idx = int(idx_str)
    except (ValueError, IndexError):
        await callback.answer("Ошибка навигации", show_alert=True)
        return
    reviews = session['reviews']
    total = len(reviews)
    if not (0 <= idx < total):
        await callback.answer("Неверный номер страницы", show_alert=True)
        return
    review = reviews[idx]
    is_ai = review.get('is_ai')
    if is_ai is True:
        label = f"AI-отзыв)"
    elif is_ai is False:
        label = "Человеческий отзыв"
    else:
        label = "Ошибка анализа"
    rating = review.get('rating', '?')
    text = (
        f"<b>Отзыв {idx + 1} из {total}</b>\n"
        f"Рейтинг: {rating}\n"
        f"Тип: {label}\n\n"
        f"{review['full_text']}"
    )
    await safe_edit_message(
        callback.message,
        text,
        get_universal_navigation_keyboard("browse", idx, total)
    )


@router.callback_query(F.data == "back_to_menu")
async def back_to_menu(callback: CallbackQuery):
    session = user_sessions.get(callback.message.chat.id)
    if not session:
        await safe_edit_message(
            callback.message,
            "Сессия устарела. Отправьте ID товара заново.",
            InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="Повторить", callback_data="restart")]
            ])
        )
        return
    stats_message = build_stats_message(session['reviews'])
    await safe_edit_message(
        callback.message,
        f"<b>Анализ завершен!</b>\n\n"
        f" <b>Товар:</b> <code>{session['product_id']}</code>\n\n"
        f"{stats_message}",
        get_menu_keyboard()
    )


@router.callback_query(F.data == "restart")
async def restart(callback: CallbackQuery):
    await safe_edit_message(
        callback.message,
        "👋 <b>Привет! Я анализатор отзывов Wildberries.</b>\n\n"
        "Отправь мне <b>ID товара</b> или <b>ссылку</b>:\n\n"
        "<code>355711137</code>\n"
        "<code>https://www.wildberries.ru/catalog/355711137/detail.aspx</code>",
        parse_mode=ParseMode.HTML
    )


@router.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery):
    await callback.answer()



async def cleanup_sessions():
    while True:
        try:
            now = datetime.now()
            to_remove = [
                chat_id for chat_id, sess in user_sessions.items()
                if (now - datetime.fromisoformat(sess['timestamp'])).total_seconds() > 3600
            ]
            for chat_id in to_remove:
                user_sessions.pop(chat_id, None)
            await asyncio.sleep(300)
        except Exception as e:
            print(f"Ошибка очистки сессий: {e}")
            await asyncio.sleep(60)



async def main():
    dp.include_router(router)
    asyncio.create_task(cleanup_sessions())
    try:
        me = await bot.get_me()
        print(f"Бот @{me.username} успешно запущен!")
        print(f"Используйте: https://t.me/{me.username}")
    except Exception as e:
        print(f"Ошибка подключения к Telegram: {e}")
        return
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    try:
        import torch
        torch.set_float32_matmul_precision('high')
    except ImportError:
        pass

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Бот остановлен пользователем")
    except Exception as e:
        print(f"Критическая ошибка: {e}")
    finally:
        executor.shutdown(wait=False)
        print("🧹 Ресурсы очищены")