import json
import logging
from typing import List, Optional

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from lexicon.lexicon_kz import SUBJECTS, LEXICON_KZ
from utils.get_project_root import get_project_root

logger = logging.getLogger(__name__)


def _coerce_markup(value) -> InlineKeyboardMarkup:
    """Ensure the returned value is an InlineKeyboardMarkup.
    If builder.as_markup() returns a dict without 'inline_keyboard', return an empty markup instead.
    """
    if isinstance(value, InlineKeyboardMarkup):
        return value
    if hasattr(value, 'as_markup'):
        try:
            value = value.as_markup()
        except Exception:
            return InlineKeyboardMarkup(inline_keyboard=[])
    if isinstance(value, dict):
        if 'inline_keyboard' in value:
            try:
                return InlineKeyboardMarkup(**value)
            except Exception:
                logger.warning('Failed to convert dict to InlineKeyboardMarkup: %s', value)
                return InlineKeyboardMarkup(inline_keyboard=[])
        else:
            logger.debug('Unsupported dict returned by builder.as_markup(): %s', value)
            return InlineKeyboardMarkup(inline_keyboard=[])
    # Unknown type -> return empty markup
    return InlineKeyboardMarkup(inline_keyboard=[])

def subjects_keyboard() -> InlineKeyboardMarkup:
    """Пәндер тізімі бар inline пернетақтаны жасайды."""
    # Build an explicit InlineKeyboardMarkup to avoid InlineKeyboardBuilder edge-cases
    buttons = []
    row = []
    for i, (code, name) in enumerate(SUBJECTS.items()):
        btn = InlineKeyboardButton(text=name, callback_data=f"subject_{code}")
        row.append(btn)
        # two buttons per row
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def check_subscription_keyboard(channel_url: str) -> InlineKeyboardMarkup:
    """Арнаға жазылуды тексеретін пернетақтаны жасайды."""
    # Build explicit InlineKeyboardMarkup to avoid builder edge-cases
    subscribe_btn = InlineKeyboardButton(text=LEXICON_KZ['subscribe_button'], url=channel_url)
    check_btn = InlineKeyboardButton(text=LEXICON_KZ['subscribed_check_button'], callback_data="check_subscription")
    # two rows: [subscribe] and [check]
    return InlineKeyboardMarkup(inline_keyboard=[[subscribe_btn], [check_btn]])

def topics_keyboard(topics: List[str]) -> InlineKeyboardMarkup:
    """Тақырыптар тізімін қабылдап, индекстері бар пернетақта жасайды."""
    # Construct explicit rows where each topic is on its own row
    buttons = [[InlineKeyboardButton(text=topic_name, callback_data=f"topic_{index}")] for index, topic_name in enumerate(topics)]
    # add back button as a separate row
    buttons.append([InlineKeyboardButton(text=LEXICON_KZ['back_button'], callback_data="to_main_menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# --- АДМИН ПАНЕЛІНЕ АРНАЛҒАН ЖАҢА ПЕРНЕТАҚТАЛАР ---

def choose_delete_type_keyboard() -> InlineKeyboardMarkup:
    """Өшіретін контент түрін таңдау пернетақтасы."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text=LEXICON_KZ['delete_facts'], callback_data="delete_type_fact"),
        InlineKeyboardButton(text=LEXICON_KZ['delete_tests'], callback_data="delete_type_test")
    )
    return _coerce_markup(builder)

def confirm_deletion_keyboard() -> InlineKeyboardMarkup:
    """Өшіруді растайтын универсалды пернетақта."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text=LEXICON_KZ['confirm_delete'],
            callback_data="confirm_delete"
        ),
        InlineKeyboardButton(
            text=LEXICON_KZ['cancel_delete'],
            callback_data="cancel_deletion"
        )
    )
    return _coerce_markup(builder)

def user_profile_actions_keyboard(user_id: int, is_banned: bool) -> InlineKeyboardMarkup:
    """Қолданушы профиліндегі әрекеттер пернетақтасы."""
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text=LEXICON_KZ['send_message_btn'],
            callback_data=f"send_message_to_user_{user_id}"
        )
    )
    if is_banned:
        builder.row(
            InlineKeyboardButton(
                text=LEXICON_KZ['unban_user_btn'],
                callback_data=f"unban_user_{user_id}"
            )
        )
    else:
        builder.row(
            InlineKeyboardButton(
                text=LEXICON_KZ['ban_user_btn'],
                callback_data=f"ban_user_{user_id}"
            )
        )
    return _coerce_markup(builder)