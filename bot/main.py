import asyncio
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dotenv import load_dotenv
from sqlalchemy import text

from bot.database import engine
from bot.handlers import router
from bot.logging_config import configure_logging
from bot.rate_limit import RateLimitMiddleware

load_dotenv()


async def wait_for_db(max_attempts: int = 30, delay: float = 1.0) -> None:
    import structlog

    log = structlog.get_logger()
    for i in range(max_attempts):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            log.info("db_ready", attempt=i + 1)
            return
        except Exception as e:
            log.warning("db_wait", attempt=i + 1, error=str(e))
            await asyncio.sleep(delay)
    print("PostgreSQL недоступен", file=sys.stderr)
    sys.exit(1)


async def main() -> None:
    configure_logging("bot")
    import structlog

    log = structlog.get_logger()
    await wait_for_db()

    token = os.environ["TG_TOKEN"]
    bot = Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp.update.middleware(RateLimitMiddleware())
    dp.include_router(router)

    log.info("bot_starting")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
