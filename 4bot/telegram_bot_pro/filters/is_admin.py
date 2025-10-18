from aiogram.filters import BaseFilter
from aiogram.types import Message
from config_data.config import Config, load_config

class IsAdmin(BaseFilter):
    async def __call__(self, message: Message) -> bool:
        config: Config = load_config()
        return message.from_user.id in config.tg_bot.admin_ids