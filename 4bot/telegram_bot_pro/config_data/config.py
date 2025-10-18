from dataclasses import dataclass

@dataclass
class TgBot:
    token: str
    admin_ids: list[int]

@dataclass
class Channel:
    link: str
    chat_id: int

@dataclass
class Config:
    tg_bot: TgBot
    channel: Channel
    # Optional runtime settings
    auto_notify_on_start: bool = False
    notify_days: int = 7

def load_config() -> Config:
    # Осы жердегі мәліметтерді өзіңіздікімен алмастырыңыз
    return Config(
        tg_bot=TgBot(
            token="7685318464:AAGDjFqkns-kvChrv_oRW-dFIRhuTXHp5zo",          # @BotFather-дан алынған токен
            admin_ids=[5318415057]  # Сіздің және басқа админдердің Telegram ID-лері
        ),
        channel=Channel(
            link="https://t.me/tarihp", # Тексерілетін арнаның @username сілтемесі
            chat_id=-1003072506982                     # Арнаның ID-сы (міндетті түрде -100 деп басталуы керек)
        )
    )


# Module-level config instance for easy imports: `from config_data.config import config`
config = load_config()