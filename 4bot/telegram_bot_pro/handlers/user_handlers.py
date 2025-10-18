import json
import tempfile
import os
import aiohttp
import random
import asyncio
import html
from typing import Optional

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, PollAnswer, ReplyKeyboardRemove, FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, BufferedInputFile
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart, StateFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.enums import ParseMode

from lexicon.lexicon_kz import LEXICON_KZ, SUBJECTS
from keyboards import reply_keyboards as rkb
from keyboards import inline_keyboards as ikb
from database import requests as db
from config_data.config import load_config, config # config.py-дан load_config импорттаймыз және модуль деңгейлі config
from utils.get_project_root import get_project_root

from utils.image_card import generate_fact_card
import logging
logger = logging.getLogger(__name__)
router = Router()


# Temporary in-memory store for last fact per user (small, resets on restart)
last_fact_by_user: dict[int, dict] = {}
# --- FSM КҮЙЛЕРІ ---
class FSMTakeTest(StatesGroup):
    choosing_topic = State()
    in_test = State()

class FSMFeedback(StatesGroup):
    waiting_for_feedback = State()

# --- СУРЕТТЕРДІҢ АТАУЛАРЫ ---
SUBJECT_IMAGES = {
    "kazakhstan_history": "history_kaz.jpg",
    "world_history": "history_world.jpg",
    "biology": "biology.jpg",
    "geography": "geography.jpg",
    "math_literacy": "math.jpg",
    "informatics": "informatics.jpg",
    "chemistry": "chemistry.jpg",
    "default": "subjects.jpg"
}
WELCOME_IMAGE_FILE = "welcome.jpg"

# --- КӨМЕКШІ ФУНКЦИЯЛАР ---
async def check_subscription(bot: Bot, user_id: int) -> bool:
    config = load_config() # Конфигурацияны жүктеу
    # Try a few times for transient network errors
    attempts = 3
    for attempt in range(attempts):
        try:
            member = await bot.get_chat_member(chat_id=config.channel.chat_id, user_id=user_id)
            status = getattr(member, 'status', None)

            # Log status for debugging
            logger.debug('check_subscription for user %s: status=%s (%s)', 
                         user_id, status, type(status).__name__)

            if status is None:
                return False

            # Handle both enum and string status
            if isinstance(status, ChatMemberStatus):
                is_subscribed = status in {
                    ChatMemberStatus.MEMBER,
                    ChatMemberStatus.ADMINISTRATOR, 
                    ChatMemberStatus.CREATOR
                }
            else:
                # String fallback for older versions
                status_str = str(status).lower()
                is_subscribed = status_str in {'member', 'administrator', 'creator'}

            if not is_subscribed:
                logger.info('User %s has non-member status: %s', user_id, status)

            return is_subscribed

        except (aiohttp.ClientConnectorError, asyncio.TimeoutError) as e:
            # Network/connectivity problem — retry a few times then give up
            logger.warning('Network error checking subscription for user %s (attempt %s/%s): %s', user_id, attempt + 1, attempts, e)
            if attempt < attempts - 1:
                await asyncio.sleep(0.8 * (attempt + 1))
                continue
            logger.warning('Persistent network error when checking subscription for user %s: %s', user_id, e)
            return False
        except Exception as e:
            logger.warning('Failed to check subscription for user %s: %s', user_id, e)
            return False

# --- НЕГІЗГІ ХЭНДЛЕРЛЕР ---
@router.message(CommandStart())
async def cmd_start(message: Message, bot: Bot, state: FSMContext):
    await state.clear()
    if await check_subscription(bot, message.from_user.id):
        db.add_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
        root = get_project_root()
        image_path = root / "image" / WELCOME_IMAGE_FILE
        photo_to_send = FSInputFile(image_path)
        random_greeting = random.choice(LEXICON_KZ['start_subscribed'])
        esc_first_name = html.escape(message.from_user.first_name or "")
        await message.answer_photo(
            photo=photo_to_send,
            caption=random_greeting.format(name=esc_first_name),
            reply_markup=rkb.main_menu()
        )
    else:
        # Қолданушы арнаға тіркелмеген жағдайда — жазылуға шақыру және тексеру батырмасы
        config = load_config() # Конфигураны жүктеу
        try:
            kb = ikb.check_subscription_keyboard(config.channel.link)
            await message.answer(LEXICON_KZ['subscribe_prompt'], reply_markup=kb)
        except Exception as e:
            logger.exception('Failed to send subscribe prompt on /start: %s', e)
            # Fallback: plain text prompt
            await message.answer(LEXICON_KZ['not_subscribed'])
        return
# Callback to generate/send image card for last fact
@router.callback_query(F.data == 'fact_card')
async def send_fact_card(callback: CallbackQuery, bot: Bot):
    user_id = callback.from_user.id
    fact_info = last_fact_by_user.get(user_id)
    if not fact_info:
        await callback.answer('Факт табылмады. Алдымен факт көріңіз.', show_alert=True)
        return

    try:
        buf = generate_fact_card(fact_info['text'], subject_image=None)
        # ensure buffer is at start
        try:
            buf.seek(0)
        except Exception:
            pass

        # Prepare bytes payload for upload (aiogram wants bytes, not a BytesIO)
        try:
            bytes_data = buf.getvalue()
        except Exception:
            # fall back to reading buffer
            try:
                buf.seek(0)
            except Exception:
                pass
            bytes_data = buf.read() if hasattr(buf, 'read') else b''

        # Try to remove inline markup once (ignore 'message is not modified')
        try:
            await callback.message.delete_reply_markup()
        except TelegramBadRequest as e:
            # ignore case when markup already removed / message not modified
            logger.debug('delete_reply_markup ignored: %s', e)
        except Exception as e:
            logger.exception('Failed to delete reply markup: %s', e)

        # Try sending with a small retry loop for transient network errors
        sent = False
        last_exc = None
        for attempt in range(2):
            try:
                # create a fresh BufferedInputFile from raw bytes each attempt
                photo_file = BufferedInputFile(bytes_data, filename='fact.png')
                await bot.send_photo(chat_id=callback.message.chat.id, photo=photo_file)
                sent = True
                break
            except aiohttp.ClientConnectionError as e:
                last_exc = e
                logger.warning('ClientConnectionError sending photo (attempt %s): %s', attempt + 1, e)
                # retry after brief pause
                await asyncio.sleep(0.8)
            except TelegramBadRequest as e:
                # Telegram may return BadRequest for malformed payloads or message issues
                last_exc = e
                logger.warning('TelegramBadRequest sending photo (attempt %s): %s', attempt + 1, e)
                await asyncio.sleep(0.8)
            except Exception as e:
                last_exc = e
                logger.exception('Error when trying to send photo (attempt %s): %s', attempt + 1, e)
                await asyncio.sleep(0.8)

        # Fallback: write to a temp file and send via FSInputFile if BytesIO send failed
        if not sent:
            try:
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.png')
                try:
                    tmp.write(buf.getvalue())
                    tmp.flush()
                    tmp.close()
                    photo_disk = FSInputFile(tmp.name)
                    await bot.send_photo(chat_id=callback.message.chat.id, photo=photo_disk)
                    sent = True
                finally:
                    # remove temp file
                    try:
                        os.unlink(tmp.name)
                    except Exception:
                        pass
            except Exception as e:
                last_exc = e
                logger.exception('Fallback disk send failed: %s', e)

        if sent:
            await callback.answer()
        else:
            logger.error('fact_card send failed after retries: %s', last_exc)
            raise last_exc
    except Exception as e:
        logger.exception('fact_card генерациясы қатесі: %s', e)
        await callback.answer('Картаны жасау мүмкін болмады.', show_alert=True)

@router.callback_query(F.data.in_({"check_sub", "check_subscription"}))  # accept both old and new
async def check_sub_callback(callback: CallbackQuery, bot: Bot, state: FSMContext):
    logger.debug('Running subscription check for user %s...', callback.from_user.id)
    
    if await check_subscription(bot, callback.from_user.id):
        try:
            await callback.message.delete()
        except Exception as e:
            logger.warning('Failed to delete subscription check message: %s', e)
            
        await callback.message.answer(LEXICON_KZ['subscription_success'])
        await cmd_start(callback.message, bot, state)
    else:
        # Log the failure for debugging
        logger.info('Subscription check failed for user %s', callback.from_user.id)
        await callback.answer(LEXICON_KZ['not_subscribed'], show_alert=True)

@router.message(F.text == LEXICON_KZ['subjects_btn'])
async def cmd_choose_subject(message: Message, state: FSMContext):
    await state.clear()
    root = get_project_root()
    image_path = root / "image" / SUBJECT_IMAGES["default"]
    photo_to_send = FSInputFile(image_path)
    await message.answer_photo(
        photo=photo_to_send,
        caption=LEXICON_KZ['choose_subject'],
        reply_markup=ikb.subjects_keyboard()
    )

@router.callback_query(F.data == "to_main_menu")
async def process_back_to_main_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.delete()
    await callback.message.answer(LEXICON_KZ['back_to_main'], reply_markup=rkb.main_menu())
    await callback.answer()

@router.callback_query(F.data.startswith('subject_'))
async def process_subject_selection(callback: CallbackQuery, state: FSMContext):
    subject_code = callback.data.split('_', 1)[1]
    subject_name = SUBJECTS.get(subject_code)

    if subject_name:
        user = callback.from_user
        # 1. Алдымен қолданушының негізгі ақпаратын жаңарту (тіркелгенін қамтамасыз ету)
        db.add_user(user_id=user.id, username=user.username, first_name=user.first_name)
        # 2. Содан кейін тек пәнді сақтау (db.set_subject енді username, first_name қабылдамайды)
        db.set_subject(user_id=user.id, subject=subject_code)
        
        root = get_project_root()
        image_filename = SUBJECT_IMAGES.get(subject_code, SUBJECT_IMAGES["default"])
        image_path = root / "image" / image_filename
        photo_to_send = FSInputFile(image_path)
        
        await callback.message.delete()
        await callback.message.answer_photo(
            photo=photo_to_send,
            caption=LEXICON_KZ['subject_chosen'].format(subject_name=subject_name)
        )
    else:
        await callback.message.edit_text("Қате: Пән табылмады. Басты мәзірге оралыңыз.")
    
    await callback.answer()

@router.message(F.text == LEXICON_KZ['facts_btn'])
async def get_random_fact(message: Message, state: FSMContext):
    await state.clear()
    subject = db.get_user_subject(message.from_user.id)
    if not subject:
        # Егер пән таңдалмаған болса, қолданушыны дерекқорға қосу
        db.add_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
        await message.answer(LEXICON_KZ['choose_subject_first'])
        return
    
    root = get_project_root()
    file_path = root / "data" / "facts" / f"{subject}.json"
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            facts = json.load(f)
        if not facts: raise IndexError
        
        random_fact_obj = random.choice(facts)
        
        fact_text = ""
        image_file = None
        if isinstance(random_fact_obj, dict):
            fact_text = random_fact_obj.get("text", "Факт мәтіні табылмады.")
            image_file = random_fact_obj.get("image_file")
        elif isinstance(random_fact_obj, str):
            fact_text = random_fact_obj
            image_file = None

        if image_file:
            image_path = root / "image" / image_file
            photo_to_send = FSInputFile(image_path)
            esc_fact = html.escape(fact_text)
            await message.answer_photo(photo=photo_to_send, caption=esc_fact)
        elif fact_text:
            esc_fact = html.escape(fact_text)
            # store last fact for this user so they can request an image card
            last_fact_by_user[message.from_user.id] = {
                'text': fact_text,
                'image_file': image_file,
                'subject': subject
            }
            # offer an inline button to generate a fact-card image
            fact_btn = InlineKeyboardButton(text='🖼️ Факт‑карта', callback_data='fact_card')
            kb = InlineKeyboardMarkup(inline_keyboard=[[fact_btn]])
            await message.answer(esc_fact, reply_markup=kb)
        else:
            await message.answer(LEXICON_KZ['no_facts'])
            
    except (FileNotFoundError, IndexError, json.JSONDecodeError):
        await message.answer(LEXICON_KZ['no_facts'])


@router.message(Command('check_channel'))
async def cmd_check_channel(message: Message, bot: Bot):
    """Admin-only debug: check get_chat_member for the invoking user."""
    try:
        # only allow admins to run this command
        if message.from_user.id not in config.tg_bot.admin_ids:
            await message.reply('Бұл команда тек админдерге арналған.')
            return

        member = await bot.get_chat_member(chat_id=config.channel.chat_id, user_id=message.from_user.id)
        await message.reply(f'get_chat_member returned: status={member.status}, user_id={member.user.id}')
    except Exception as e:
        await message.reply(f'get_chat_member raised exception: {e}')

@router.message(F.text == LEXICON_KZ['rating_btn'])
async def show_rating(message: Message, state: FSMContext):
    await state.clear()
    subject_code = db.get_user_subject(message.from_user.id)
    if not subject_code:
        # Егер пән таңдалмаған болса, қолданушыны дерекқорға қосу
        db.add_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
        await message.answer(LEXICON_KZ['choose_subject_first'])
        return
    
    subject_name = SUBJECTS.get(subject_code)
    if not subject_name:
        await message.answer("Пән таңдалмаған немесе қате пән.")
        return
        
    rating_data = db.get_rating(subject_code)
    if not rating_data:
        await message.answer(LEXICON_KZ['rating_empty'].format(subject_name=subject_name))
        return
        
    response = LEXICON_KZ['rating_header'].format(subject_name=subject_name)
    for i, (name, score) in enumerate(rating_data, 1):
        esc_name = html.escape(name)
        response += LEXICON_KZ['rating_line'].format(i=i, name=esc_name, score=score)
    await message.answer(response, parse_mode="Markdown")

async def ask_question(user_id: int, state: FSMContext, bot: Bot):
    try:
        data = await state.get_data()
        questions = data.get('questions', [])
        index = data.get('question_index', 0)

        if index < len(questions):
            q_data = questions[index]
            # validate q_data structure
            if not isinstance(q_data, dict) or 'question' not in q_data or 'options' not in q_data or 'answer' not in q_data:
                raise ValueError('Invalid question format')

            await state.update_data(current_answer=q_data['answer'])

            question_text = q_data.get('question')
            code_snippet = q_data.get('code')

            if code_snippet:
                safe_code = html.escape(code_snippet)
                await bot.send_message(user_id, f"<b>Код үзіндісі:</b>\n<pre><code>{safe_code}</code></pre>", parse_mode=ParseMode.HTML)

            safe_question_text = html.escape(question_text)
            # ensure answer exists in options
            if q_data['answer'] not in q_data['options']:
                raise ValueError('Correct answer not in options')

            await bot.send_poll(
                chat_id=user_id, question=safe_question_text,
                options=q_data['options'], is_anonymous=False,
                correct_option_id=q_data['options'].index(q_data['answer']),
                type='quiz'
            )
        else:
            correct = data.get('correct_answers', 0)
            total = len(questions)
            topic_name = data.get('topic_name', 'Белгісіз тақырып') # Тақырып атауын FSM деректерінен аламыз
            db.save_test_result(user_id, data['subject'], topic_name, correct, total) # topic_name қостық
            await bot.send_message(user_id, html.escape(LEXICON_KZ['test_finished'].format(correct=correct, total=total)), reply_markup=rkb.main_menu())
            await state.clear()
    except Exception as e:
        print(f"ask_question қатесі: {e}")
        # fail gracefully: clear state and inform user
        try:
            await state.clear()
            await bot.send_message(user_id, "Тест кезінде қате пайда болды. Басты мәзірге оралыңыз.", reply_markup=rkb.main_menu())
        except Exception:
            pass

@router.message(F.text == LEXICON_KZ['tests_btn'])
async def show_test_topics(message: Message, state: FSMContext):
    await state.clear()
    subject = db.get_user_subject(message.from_user.id)
    if not subject:
        db.add_user(message.from_user.id, message.from_user.username, message.from_user.first_name)
        await message.answer(LEXICON_KZ['choose_subject_first'])
        return

    root = get_project_root()
    file_path = root / "data" / "tests" / f"{subject}.json"
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            all_topics_data = json.load(f)
        
        if not isinstance(all_topics_data, dict) or not all_topics_data:
            raise FileNotFoundError
        topic_list = list(all_topics_data.keys())
        await state.set_state(FSMTakeTest.choosing_topic)
        await state.update_data(topics=topic_list, subject_code=subject)
        keyboard = ikb.topics_keyboard(topic_list)
        await message.answer(LEXICON_KZ['choose_topic'], reply_markup=keyboard)
    except (FileNotFoundError, json.JSONDecodeError):
        await message.answer(LEXICON_KZ['no_topics_in_subject'])

@router.callback_query(StateFilter(FSMTakeTest.choosing_topic), F.data.startswith('topic_'))
async def start_test_by_topic(callback: CallbackQuery, state: FSMContext, bot: Bot):
    try:
        topic_index = int(callback.data.split('_')[1])
    except (ValueError, IndexError):
        await callback.answer("Қате тақырып!", show_alert=True)
        return

    fsm_data = await state.get_data()
    topic_list = fsm_data.get('topics', [])
    subject_code = fsm_data.get('subject_code')

    if not all([topic_list, subject_code]) or topic_index >= len(topic_list):
        await callback.answer("Сессия ескірді, әрекетті қайталаңыз.", show_alert=True)
        await state.clear()
        return

    chosen_topic_name = topic_list[topic_index]
    root = get_project_root()
    file_path = root / "data" / "tests" / f"{subject_code}.json"
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            all_topics = json.load(f)
        
        questions = all_topics.get(chosen_topic_name, [])
        if not questions:
            await callback.answer("Бұл тақырыпта сұрақтар жоқ.", show_alert=True)
            return
            
        random.shuffle(questions)
        await state.set_state(FSMTakeTest.in_test)
        await state.update_data(
            questions=questions, subject=subject_code, 
            question_index=0, correct_answers=0, 
            topic_name=chosen_topic_name # Күйге тақырыптың атын сақтау
        )
        
        await callback.message.delete()
        esc_topic = html.escape(chosen_topic_name)
        await callback.message.answer(f"'{esc_topic}' тақырыбы бойынша тест басталды!", reply_markup=ReplyKeyboardRemove())
        await ask_question(callback.from_user.id, state, bot)
    except (FileNotFoundError, IndexError, KeyError, json.JSONDecodeError) as e:
        print(f"Тест бастау қатесі ({file_path}): {e}")
        await callback.answer(LEXICON_KZ['no_tests'], show_alert=True)

@router.poll_answer(StateFilter(FSMTakeTest.in_test))
async def process_poll_answer(poll_answer: PollAnswer, state: FSMContext, bot: Bot):
    data = await state.get_data()
    correct_answers = data.get('correct_answers', 0)
    
    try:
        q_data = data['questions'][data['question_index']]
        correct_option_id = q_data['options'].index(q_data['answer'])

        if poll_answer.option_ids[0] == correct_option_id:
            await state.update_data(correct_answers=correct_answers + 1)

        await state.update_data(question_index=data.get('question_index', 0) + 1)

        await asyncio.sleep(1.5)
        await ask_question(poll_answer.user.id, state, bot)
    except (IndexError, KeyError, ValueError) as e:
        print(f"Poll answer қатесі: {e}. FSM күйі тазартылуда.")
        await state.clear()
        await bot.send_message(poll_answer.user.id, "Тест кезінде қате пайда болды. Басты мәзірге оралыңыз.", reply_markup=rkb.main_menu())

@router.message(F.text == LEXICON_KZ['feedback_btn'])
async def contact_admin(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(LEXICON_KZ['feedback_prompt'], reply_markup=rkb.cancel_fsm_keyboard())
    await state.set_state(FSMFeedback.waiting_for_feedback)

@router.message(StateFilter(FSMFeedback.waiting_for_feedback), F.text != LEXICON_KZ['cancel_button'])
async def process_feedback(message: Message, state: FSMContext, bot: Bot):
    config = load_config() # Конфигурацияны жүктеу
    user = message.from_user
    text_to_admin = LEXICON_KZ['feedback_to_admin'].format(
        first_name=html.escape(user.first_name or ""), username=html.escape(user.username or "N/A"), user_id=user.id, text=html.escape(message.text))
    for admin_id in config.tg_bot.admin_ids:
        try:
            await bot.send_message(admin_id, text_to_admin)
        except Exception as e:
            print(f"Админге хабарлама жіберуде қате: {e}")
            
    await message.answer(LEXICON_KZ['feedback_sent'], reply_markup=rkb.main_menu())
    await state.clear()

@router.message(F.text == LEXICON_KZ['cancel_button'], StateFilter(FSMFeedback.waiting_for_feedback))
async def cancel_feedback_handler(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(LEXICON_KZ['cancel_action'], reply_markup=rkb.main_menu())