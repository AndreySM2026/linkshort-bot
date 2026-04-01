import os
import uuid
from typing import Optional

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import CallbackQuery, Message
from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from bot.admin import (
    build_links_keyboard,
    format_clicks_table,
    format_stats_shortcode,
    is_admin,
)
from bot.database import get_session
from bot.models import Click, Link
from bot.url_validate import is_valid_shorten_url

load_dotenv()

router = Router()


def _domain() -> str:
    return os.environ.get("DOMAIN", "https://sbermarketing.ru").rstrip("/")


def _make_shortcode() -> str:
    return uuid.uuid4().hex[:7]


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Команды:\n"
        "/short <URL> — сократить ссылку\n"
        "/stats <код> — статистика по коду\n"
        "/admin — панель (только админы)"
    )


@router.message(Command("short"))
async def cmd_short(message: Message, command: CommandObject) -> None:
    if not command.args:
        await message.answer("Укажите URL: /short https://example.com")
        return
    url = command.args.strip()
    if not is_valid_shorten_url(url):
        await message.answer(
            "Некорректный URL. Нужен http(s):// и валидный адрес (до 2048 символов)."
        )
        return
    uid = message.from_user.id if message.from_user else 0
    code: Optional[str] = None
    for _ in range(8):
        attempt = _make_shortcode()
        try:
            with get_session() as session:
                session.add(
                    Link(
                        shortcode=attempt,
                        original_url=url,
                        owner_id=uid,
                    )
                )
                session.flush()
            code = attempt
            break
        except IntegrityError:
            continue
    if code is None:
        await message.answer("Не удалось создать уникальный код. Попробуйте ещё раз.")
        return

    short_url = f"{_domain()}/{code}"
    await message.answer(f"Готово:\n{short_url}")


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    if not message.from_user or not is_admin(message.from_user.id):
        await message.answer("Доступ запрещён.")
        return
    with get_session() as session:
        links = session.scalars(
            select(Link).order_by(Link.created_at.desc()).limit(50)
        ).all()
    if not links:
        await message.answer("Пока нет ссылок.")
        return
    with get_session() as session:
        kb = build_links_keyboard(links, session)
    await message.answer("Ссылки (последние 50):", reply_markup=kb)


@router.callback_query(F.data.startswith("stats_"))
async def cb_stats(callback: CallbackQuery) -> None:
    if not callback.from_user or not is_admin(callback.from_user.id):
        await callback.answer("Доступ запрещён.", show_alert=True)
        return
    try:
        link_id = int(callback.data.split("_", 1)[1])
    except (IndexError, ValueError):
        await callback.answer("Неверные данные.", show_alert=True)
        return
    with get_session() as session:
        link = session.get(Link, link_id)
        if not link:
            await callback.answer("Ссылка не найдена.", show_alert=True)
            return
        clicks = session.scalars(
            select(Click)
            .where(Click.link_id == link_id)
            .order_by(Click.clicked_at.desc())
            .limit(100)
        ).all()
        text = (
            f"`{link.shortcode}` → {link.original_url}\n\n"
            + format_clicks_table(clicks)
        )
    if len(text) > 4000:
        text = text[:3900] + "\n…(обрезано)"
    if callback.message:
        await callback.message.edit_text(text)
    await callback.answer()


@router.message(Command("stats"))
async def cmd_stats(message: Message, command: CommandObject) -> None:
    if not command.args:
        await message.answer("Укажите код: /stats a1b2c3d")
        return
    code = command.args.strip().lower()
    if len(code) > 10:
        await message.answer("Код слишком длинный.")
        return
    with get_session() as session:
        link = session.scalar(select(Link).where(Link.shortcode == code))
        if not link:
            await message.answer("Ссылка с таким кодом не найдена.")
            return
        if message.from_user and link.owner_id != message.from_user.id:
            if not is_admin(message.from_user.id):
                await message.answer("Эта статистика доступна только владельцу или админу.")
                return
        header = format_stats_shortcode(link, session)
        clicks = session.scalars(
            select(Click)
            .where(Click.link_id == link.id)
            .order_by(Click.clicked_at.desc())
            .limit(50)
        ).all()
    table = format_clicks_table(clicks)
    text = f"{header}\n\n{table}"
    if len(text) > 4000:
        text = text[:3900] + "\n…"
    await message.answer(text)
