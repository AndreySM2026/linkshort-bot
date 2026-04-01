import os
from typing import Sequence

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from dotenv import load_dotenv
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from bot.models import Click, Link

load_dotenv()


def get_admin_ids() -> set[int]:
    raw = os.environ.get("ADMIN_IDS", "")
    ids: set[int] = set()
    for part in raw.replace(" ", "").split(","):
        if part.isdigit():
            ids.add(int(part))
    return ids


def is_admin(user_id: int) -> bool:
    return user_id in get_admin_ids()


def build_links_keyboard(links: Sequence[Link], session: Session) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for link in links:
        cnt = session.scalar(
            select(func.count()).select_from(Click).where(Click.link_id == link.id)
        )
        cnt = int(cnt or 0)
        label = f"{link.shortcode} ({cnt} кликов)"
        rows.append(
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=f"stats_{link.id}",
                )
            ]
        )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def format_clicks_table(clicks: Sequence[Click]) -> str:
    if not clicks:
        return "Пока нет кликов."
    lines = [
        "| ID | Дата | Время | IP | Ref |",
        "|----|------|-------|----|----|",
    ]
    for c in clicks:
        dt = c.clicked_at
        if dt.tzinfo is not None:
            dt_local = dt
        else:
            dt_local = dt
        d_str = dt_local.strftime("%Y-%m-%d")
        t_str = dt_local.strftime("%H:%M:%S")
        ip = str(c.ip) if c.ip is not None else "—"
        ref = (c.ref_url or "—")[:40]
        lines.append(f"| {c.id} | {d_str} | {t_str} | {ip} | {ref} |")
    return "\n".join(lines)


def format_stats_shortcode(link: Link, session: Session) -> str:
    total = session.scalar(
        select(func.count()).select_from(Click).where(Click.link_id == link.id)
    )
    total = int(total or 0)
    return (
        f"Ссылка: {link.shortcode}\n"
        f"URL: {link.original_url}\n"
        f"Всего кликов: {total}"
    )
