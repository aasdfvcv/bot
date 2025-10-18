import asyncio
import logging
import html

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from keep_alive import keep_alive
from middlewares.check_subscription import CheckSubscriptionMiddleware 
from handlers import user_handlers, admin_handlers, group_handlers

from config_data.config import Config, load_config
from handlers import user_handlers, admin_handlers
from database.requests import init_db
from database import requests as db

logging.basicConfig(
    level=logging.INFO,
    format='%(filename)s:%(lineno)d #%(levelname)-8s [%(asctime)s] - %(name)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def main():
    init_db()
    config: Config = load_config()
    
    bot = Bot(
        token=config.tg_bot.token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML)
    )
    # Create Dispatcher first, then register middlewares and routers
    storage = MemoryStorage()
    dp = Dispatcher(storage=storage)

    # Attach middleware to routers
    user_handlers.router.message.middleware(CheckSubscriptionMiddleware())
    user_handlers.router.callback_query.middleware(CheckSubscriptionMiddleware())

    # Register routers with dispatcher
    dp.include_router(admin_handlers.router)
    dp.include_router(user_handlers.router)
    dp.include_router(group_handlers.router)
    
    logger.info("Handlers configured successfully.")

    await bot.delete_webhook(drop_pending_updates=True)

    # Optional: notify recent users that bot is back online
    async def notify_recent_users():
        try:
            # Read notifier settings from config (no .env required)
            if not getattr(config, 'auto_notify_on_start', False):
                return
            days = int(getattr(config, 'notify_days', 7))
            users = db.get_users_since(days)
            if not users:
                return
            logger.info('Notifying %s recent users that bot is online...', len(users))
            for uid in users:
                try:
                    await bot.send_message(uid, html.escape('Бот қайта қосылды — қайта пайдалана аласыз!'))
                except Exception:
                    # Ignore individual send failures (blocked bot, etc.)
                    pass
                await asyncio.sleep(0.35)  # small delay to avoid hitting rate limits
        except Exception as e:
            logger.warning('Startup notification failed: %s', e)

    # Start notifications but don't block main polling startup
    asyncio.create_task(notify_recent_users())

    try:
        logger.info("Bot started polling.")
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"An error occurred during polling: {e}")
    finally:
        await bot.session.close()

if __name__ == '__main__':
    keep_alive()  # <-- Іске қосу функциясын осында шақырамыз
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped.")

