from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from lexicon.lexicon_kz import LEXICON_KZ

# --- Негізгі мәзір ---
def main_menu() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text=LEXICON_KZ['subjects_btn']))
    builder.row(
        KeyboardButton(text=LEXICON_KZ['facts_btn']),
        KeyboardButton(text=LEXICON_KZ['tests_btn'])
    )
    builder.row(
        KeyboardButton(text=LEXICON_KZ['rating_btn']),
        KeyboardButton(text=LEXICON_KZ['feedback_btn'])
    )
    return builder.as_markup(resize_keyboard=True)

# --- Админ панелі ---
def admin_panel() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text=LEXICON_KZ['broadcast_btn']),
        KeyboardButton(text=LEXICON_KZ['stats_btn'])
    )
    builder.row(
        KeyboardButton(text=LEXICON_KZ['add_content_btn']), # Жаңа түйме
        KeyboardButton(text=LEXICON_KZ['delete_content_btn']) # Жаңа түйме
    )
    builder.row(KeyboardButton(text=LEXICON_KZ['user_management_btn'])) # Жаңа түйме
    builder.row(KeyboardButton(text=LEXICON_KZ['main_menu_button']))
    return builder.as_markup(resize_keyboard=True)

# --- FSM-ді тоқтату түймесі ---
def cancel_fsm_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text=LEXICON_KZ['cancel_button']))
    return builder.as_markup(resize_keyboard=True)

# --- Қолданушыларды басқару мәзірі ---
def user_management_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text=LEXICON_KZ['find_user_btn']))
    builder.row(KeyboardButton(text=LEXICON_KZ['back_to_admin_menu_btn']))
    return builder.as_markup(resize_keyboard=True)

# --- Қолданушы профиліндегі әрекеттер (админ үшін) ---
def user_profile_actions_keyboard(user_is_banned: bool) -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text=LEXICON_KZ['send_message_btn']))
    if user_is_banned:
        builder.row(KeyboardButton(text=LEXICON_KZ['unban_user_btn']))
    else:
        builder.row(KeyboardButton(text=LEXICON_KZ['ban_user_btn']))
    builder.row(KeyboardButton(text=LEXICON_KZ['back_to_admin_menu_btn']))
    return builder.as_markup(resize_keyboard=True)

# --- Контент қосу түймелері (факт немесе тест) ---
def add_content_type_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text=LEXICON_KZ['add_fact_btn']))
    builder.row(KeyboardButton(text=LEXICON_KZ['add_test_btn']))
    builder.row(KeyboardButton(text=LEXICON_KZ['back_to_admin_menu_btn']))
    return builder.as_markup(resize_keyboard=True)

# --- Контентті өшіру түрін таңдау ---
def delete_content_type_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text=LEXICON_KZ['delete_facts']))
    builder.row(KeyboardButton(text=LEXICON_KZ['delete_tests']))
    builder.row(KeyboardButton(text=LEXICON_KZ['back_to_admin_menu_btn']))
    return builder.as_markup(resize_keyboard=True)

# --- Өшіруді растау ---
def confirm_delete_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text=LEXICON_KZ['confirm_delete']),
        KeyboardButton(text=LEXICON_KZ['cancel_delete'])
    )
    return builder.as_markup(resize_keyboard=True)