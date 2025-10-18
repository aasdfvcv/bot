# matplotlib-ке графикалық емес режимді орнату
import matplotlib
matplotlib.use('Agg')

import json
import io
import asyncio
import html
import matplotlib.pyplot as plt
import datetime

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, BufferedInputFile
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.enums import ParseMode

from filters.is_admin import IsAdmin
from lexicon.lexicon_kz import LEXICON_KZ, SUBJECTS
from keyboards import reply_keyboards as rkb
from keyboards import inline_keyboards as ikb
from database import requests as db
from utils.get_project_root import get_project_root
router = Router()
router.message.filter(IsAdmin())

# --- FSM КҮЙЛЕРІ ---
class FSMBroadcast(StatesGroup):
    message = State()
class FSMAddContent(StatesGroup):
    choose_subject = State()
    add_fact = State()
    add_test_topic = State()
    add_test_question = State()
    add_test_options = State()
    add_test_answer = State()

class FSMDeleteContent(StatesGroup):
    choosing_delete_type = State()
    choosing_fact_subject = State()
    choosing_fact_to_delete = State()
    choosing_test_subject = State()
    choosing_test_topic = State()
    choosing_test_to_delete = State()

class FSMFindUser(StatesGroup):
    waiting_for_user_id = State()

class FSMSendMessageToUser(StatesGroup):
    waiting_for_message = State()

# --- ЖАЛПЫ КОМАНДАЛАР ---
@router.message(F.text == LEXICON_KZ['cancel_button'], StateFilter("*"))
async def cancel_handler(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None: return
    await state.clear()
    await message.answer(LEXICON_KZ['cancel_action'], reply_markup=rkb.admin_panel())

@router.message(Command("admin"))
async def cmd_admin_panel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(LEXICON_KZ['admin_welcome'], reply_markup=rkb.admin_panel())

@router.message(F.text == LEXICON_KZ['main_menu_button'])
async def back_to_main_menu(message: Message):
    await message.answer(LEXICON_KZ['back_to_main'], reply_markup=rkb.main_menu())

# --- ХАБАРЛАМА ТАРАТУ БЛОГЫ ---
@router.message(F.text == LEXICON_KZ['broadcast_btn'])
async def start_broadcast(message: Message, state: FSMContext):
    await message.answer(LEXICON_KZ['broadcast_prompt'], reply_markup=rkb.cancel_fsm_keyboard())
    await state.set_state(FSMBroadcast.message)

@router.message(StateFilter(FSMBroadcast.message))
async def broadcast_message(message: Message, state: FSMContext, bot: Bot):
    await state.clear()
    users = db.get_all_users()
    
    success_count = 0
    fail_count = 0
    
    await message.answer(f"📢 Тарату басталды... Барлығы {len(users)} қолданушы.", reply_markup=rkb.admin_panel())

    for user_id in users:
        try:
            await bot.copy_message(user_id, message.chat.id, message.message_id)
            success_count += 1
            await asyncio.sleep(0.1)

        except TelegramRetryAfter as e:
            print(f"Rate limit-ке жеттік. {e.retry_after} секунд күтеміз.")
            await asyncio.sleep(e.retry_after)
            try:
                await bot.copy_message(user_id, message.chat.id, message.message_id)
                success_count += 1
            except (TelegramForbiddenError, TelegramBadRequest):
                fail_count += 1
                print(f"ID {user_id} қолданушысына қайта жіберілмеді. Бот бұғатталған болуы мүмкін.")
            except Exception as inner_e:
                fail_count += 1
                print(f"ID {user_id} қолданушысына қайта жіберу кезінде белгісіз қате: {inner_e}")

        except (TelegramForbiddenError, TelegramBadRequest):
            fail_count += 1
            print(f"ID {user_id} қолданушысына жіберілмеді. Бот бұғатталған болуы мүмкін.")
        
        except Exception as e:
            fail_count += 1
            print(f"ID {user_id} қолданушысымен белгісіз қате: {e}")

    report_text = (
        f"✅ Тарату аяқталды!\n\n"
        f"👍 Сәтті жіберілді: {success_count}\n"
        f"👎 Сәтсіз болды: {fail_count}"
    )
    await message.answer(report_text)


# --- СТАТИСТИКА БЛОГЫ ---
@router.message(F.text == LEXICON_KZ['stats_btn'])
async def get_stats(message: Message):
    total_users = db.get_users_count()
    new_users_24h = db.get_new_users_count(1)
    new_users_7d = db.get_new_users_count(7)
    total_tests = db.get_total_tests_taken()
    
    stats_text = (
        f"📊 **Бот статистикасы**\n\n"
        f"👥 **Қолданушылар:**\n"
        f"• Жалпы саны: **{total_users}**\n"
        f"• Соңғы 24 сағатта: **+{new_users_24h}**\n"
        f"• Соңғы 7 күнде: **+{new_users_7d}**\n\n"
        f"📝 **Белсенділік:**\n"
        f"• Барлығы тапсырылған тесттер: **{total_tests}**\n\n"
        f"📚 **Пәндер бойынша танымалдылық:**\n"
    )

    subject_popularity = db.get_subject_popularity()
    if subject_popularity:
        for subject_code, count in subject_popularity:
            subject_name_full = SUBJECTS.get(subject_code, "Белгісіз")
            stats_text += f"• {subject_name_full}: **{count}** қолданушы\n"
    else:
        stats_text += "• Әзірге қолданушылар пән таңдамаған.\n"

    if total_users > 0:
        try:
            labels, sizes = [], []
            if subject_popularity:
                for subject_code, count in subject_popularity[:4]:
                    subject_name_with_emoji = SUBJECTS.get(subject_code, "???")
                    label_text = subject_name_with_emoji.split(' ', 1)[1] if ' ' in subject_name_with_emoji else subject_name_with_emoji
                    labels.append(label_text)
                    sizes.append(count)
                
                if len(subject_popularity) > 4:
                    other_count = sum(count for _, count in subject_popularity[4:])
                    labels.append("Басқалары")
                    sizes.append(other_count)
            else:
                labels, sizes = ['Пән таңдамағандар'], [total_users]

            fig1, ax1 = plt.subplots(figsize=(8, 6), facecolor='none')
            ax1.pie(sizes, labels=labels, autopct='%1.1f%%', startangle=90, pctdistance=0.85)
            centre_circle = plt.Circle((0,0),0.70,fc='white')
            fig = plt.gcf()
            fig.gca().add_artist(centre_circle)
            ax1.axis('equal')
            
            buf = io.BytesIO()
            plt.savefig(buf, format='png', transparent=True)
            buf.seek(0)
            photo_to_send = BufferedInputFile(buf.getvalue(), filename="stats.png")
            
            await message.answer_photo(photo=photo_to_send, caption=stats_text, parse_mode="Markdown")
            plt.close(fig1)

        except Exception as e:
            print(f"Статистика диаграммасын жасау кезінде қате пайда болды: {e}")
            await message.answer(stats_text, parse_mode="Markdown")
    else:
        await message.answer(stats_text, parse_mode="Markdown")

# --- КОНТЕНТ ҚОСУ БЛОГЫ ---
@router.message(F.text == LEXICON_KZ['add_content_btn'])
async def add_content_menu(message: Message, state: FSMContext):
    await message.answer("Қай контент түрін қосқыңыз келеді?", reply_markup=rkb.admin_panel()) # Қазіргі админ панелін қайта жібереді, өйткені батырмалар сол жерде

@router.message(F.text == LEXICON_KZ['add_fact_btn'])
async def start_add_fact(message: Message, state: FSMContext):
    await state.set_state(FSMAddContent.choose_subject)
    await state.update_data(next_step='add_fact')
    await message.answer(LEXICON_KZ['choose_subject_for_action'].format(action="Факт"), reply_markup=ikb.subjects_keyboard())

@router.message(F.text == LEXICON_KZ['add_test_btn'])
async def start_add_test(message: Message, state: FSMContext):
    await state.set_state(FSMAddContent.choose_subject)
    await state.update_data(next_step='add_test')
    await message.answer(LEXICON_KZ['choose_subject_for_action'].format(action="Тест сұрағын"), reply_markup=ikb.subjects_keyboard())

@router.callback_query(StateFilter(FSMAddContent.choose_subject), F.data.startswith('subject_'))
async def process_subject_choice_for_add(callback: CallbackQuery, state: FSMContext):
    subject_code = callback.data.split('_', 1)[1]
    subject_name = SUBJECTS.get(subject_code, "Белгісіз пән")
    await state.update_data(subject_code=subject_code, subject_name=subject_name)
    data = await state.get_data()
    await callback.message.delete()
    if data['next_step'] == 'add_fact':
        await callback.message.answer(LEXICON_KZ['add_fact_prompt'].format(subject_name=html.escape(subject_name)), reply_markup=rkb.cancel_fsm_keyboard())
        await state.set_state(FSMAddContent.add_fact)
    elif data['next_step'] == 'add_test':
        await callback.message.answer(LEXICON_KZ['add_test_topic_prompt'], reply_markup=rkb.cancel_fsm_keyboard())
        await state.set_state(FSMAddContent.add_test_topic)
    await callback.answer()

@router.message(StateFilter(FSMAddContent.add_fact))
async def process_add_fact(message: Message, state: FSMContext):
    data = await state.get_data()
    root = get_project_root()
    file_path = root / "data" / "facts" / f"{data['subject_code']}.json"
    new_fact = {"text": message.text, "image_file": None} # Жаңа форматқа сай
    try:
        try:
            with open(file_path, 'r', encoding='utf-8') as f: content = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError): content = []
        content.append(new_fact)
        with open(file_path, 'w', encoding='utf-8') as f: json.dump(content, f, ensure_ascii=False, indent=4)
        await message.answer(LEXICON_KZ['add_fact_success'], reply_markup=rkb.admin_panel())
    except Exception as e:
        await message.answer(LEXICON_KZ['generic_error'].format(error=e), reply_markup=rkb.admin_panel())
    finally: await state.clear()

@router.message(StateFilter(FSMAddContent.add_test_topic))
async def process_add_test_topic(message: Message, state: FSMContext):
    await state.update_data(topic=message.text)
    data = await state.get_data()
    await message.answer(LEXICON_KZ['add_test_question_prompt'].format(subject_name=html.escape(data['subject_name']), topic=html.escape(message.text)))
    await state.set_state(FSMAddContent.add_test_question)

@router.message(StateFilter(FSMAddContent.add_test_question))
async def process_add_test_question(message: Message, state: FSMContext):
    await state.update_data(question=message.text)
    await message.answer(LEXICON_KZ['add_test_options_prompt'])
    await state.set_state(FSMAddContent.add_test_options)

@router.message(StateFilter(FSMAddContent.add_test_options))
async def process_add_test_options(message: Message, state: FSMContext):
    options = [opt.strip() for opt in message.text.split(',')]
    await state.update_data(options=options)
    await message.answer(LEXICON_KZ['add_test_answer_prompt'])
    await state.set_state(FSMAddContent.add_test_answer)

@router.message(StateFilter(FSMAddContent.add_test_answer))
async def process_add_test_answer(message: Message, state: FSMContext):
    data = await state.get_data()
    if message.text not in data['options']:
        await message.answer(LEXICON_KZ['add_test_answer_error'], reply_markup=rkb.admin_panel())
        await state.clear()
        return
    new_test = {"question": data['question'], "options": data['options'], "answer": message.text}
    root = get_project_root()
    file_path = root / "data" / "tests" / f"{data['subject_code']}.json"
    topic = data['topic']
    try:
        try:
            with open(file_path, 'r', encoding='utf-8') as f: content = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError): content = {}
        if topic in content: content[topic].append(new_test)
        else: content[topic] = [new_test]
        with open(file_path, 'w', encoding='utf-8') as f: json.dump(content, f, ensure_ascii=False, indent=4)
        await message.answer(LEXICON_KZ['add_test_success'], reply_markup=rkb.admin_panel())
    except Exception as e:
        await message.answer(LEXICON_KZ['generic_error'].format(error=e), reply_markup=rkb.admin_panel())
    finally: await state.clear()

# --- КОНТЕНТТІ ӨШІРУ БЛОГЫ ---
@router.message(F.text == LEXICON_KZ['delete_content_btn'])
async def delete_content_start(message: Message, state: FSMContext):
    await state.set_state(FSMDeleteContent.choosing_delete_type)
    await message.answer(LEXICON_KZ['choose_content_to_delete'], reply_markup=ikb.choose_delete_type_keyboard())

@router.callback_query(StateFilter(FSMDeleteContent.choosing_delete_type), F.data == "delete_type_fact")
async def delete_fact_subject_choice(callback: CallbackQuery, state: FSMContext):
    await state.set_state(FSMDeleteContent.choosing_fact_subject)
    await callback.message.edit_text(LEXICON_KZ['choose_subject_for_delete'], reply_markup=ikb.subjects_keyboard())
    await callback.answer()

@router.callback_query(StateFilter(FSMDeleteContent.choosing_fact_subject), F.data.startswith('subject_'))
async def show_facts_for_deletion(callback: CallbackQuery, state: FSMContext):
    subject_code = callback.data.split('_', 1)[1]
    subject_name = SUBJECTS.get(subject_code, "Белгісіз пән")
    root = get_project_root()
    file_path = root / "data" / "facts" / f"{subject_code}.json"

    try:
        with open(file_path, "r", encoding="utf-8") as f: facts = json.load(f)
        if not facts:
            await callback.answer(LEXICON_KZ['no_facts_to_delete'], show_alert=True)
            await callback.message.delete()
            await state.clear()
            return
        
        facts_text = ""
        display_facts = facts[:20]
        
        for i, fact_obj in enumerate(display_facts, 1):
            text = fact_obj.get('text', fact_obj) if isinstance(fact_obj, dict) else fact_obj
            fact_preview = text[:60] + '...' if len(text) > 60 else text
            facts_text += f"{i}. {html.escape(fact_preview)}\n"
        
        message_to_send = LEXICON_KZ['facts_list_for_deletion'].format(subject_name=html.escape(subject_name), facts_text=facts_text)

        if len(facts) > 20:
            message_to_send += f"\n...\n**Ескерту: Тек алғашқы 20 факт көрсетілді.**"

        await state.update_data(subject_code=subject_code, content_list=facts, content_type='fact')
        await callback.message.edit_text(message_to_send, parse_mode="HTML")
        await state.set_state(FSMDeleteContent.choosing_fact_to_delete)
    except (FileNotFoundError, json.JSONDecodeError):
        await callback.answer(LEXICON_KZ['no_facts_to_delete'], show_alert=True)
        await callback.message.delete()
        await state.clear()
    finally:
        await callback.answer()

@router.message(StateFilter(FSMDeleteContent.choosing_fact_to_delete))
async def confirm_fact_deletion(message: Message, state: FSMContext):
    try:
        item_index = int(message.text) - 1
        data = await state.get_data()
        facts = data.get("content_list", [])

        if 0 <= item_index < len(facts):
            fact_to_delete = facts[item_index]
            fact_text = fact_to_delete.get('text', fact_to_delete) if isinstance(fact_to_delete, dict) else fact_to_delete
            await state.update_data(item_index=item_index)
            await message.answer(
                LEXICON_KZ['confirm_fact_deletion'].format(fact_text=html.escape(fact_text)),
                reply_markup=ikb.confirm_deletion_keyboard(),
                parse_mode="HTML"
            )
        else:
            await message.answer(LEXICON_KZ['invalid_fact_number'])
    except (ValueError, TypeError):
        await message.answer(LEXICON_KZ['invalid_fact_number'])

@router.callback_query(StateFilter(FSMDeleteContent.choosing_delete_type), F.data == "delete_type_test")
async def delete_test_subject_choice(callback: CallbackQuery, state: FSMContext):
    await state.set_state(FSMDeleteContent.choosing_test_subject)
    await callback.message.edit_text(LEXICON_KZ['choose_subject_for_test_delete'], reply_markup=ikb.subjects_keyboard())
    await callback.answer()

@router.callback_query(StateFilter(FSMDeleteContent.choosing_test_subject), F.data.startswith('subject_'))
async def delete_test_topic_choice(callback: CallbackQuery, state: FSMContext):
    subject_code = callback.data.split('_', 1)[1]
    await state.update_data(subject_code=subject_code)
    keyboard = ikb.topics_keyboard(subject_code)
    if keyboard:
        await callback.message.edit_text(LEXICON_KZ['choose_topic_for_test_delete'], reply_markup=keyboard)
        await state.set_state(FSMDeleteContent.choosing_test_topic)
    else:
        await callback.answer("Бұл пәнде тест тақырыптары жоқ.", show_alert=True)
        await state.clear()
    await callback.answer()

@router.callback_query(StateFilter(FSMDeleteContent.choosing_test_topic), F.data.startswith('start_test_'))
async def show_tests_for_deletion(callback: CallbackQuery, state: FSMContext):
    _, subject_code, topic_name_part = callback.data.split('_', 2)
    root = get_project_root()
    file_path = root / "data" / "tests" / f"{subject_code}.json"
    
    try:
        with open(file_path, "r", encoding="utf-8") as f: all_topics = json.load(f)
        chosen_topic_name = next((name for name in all_topics if name.startswith(topic_name_part)), None)
        if not chosen_topic_name:
            await callback.answer("Тақырып табылмады!", show_alert=True)
            return

        questions = all_topics[chosen_topic_name]
        if not questions:
            await callback.answer(LEXICON_KZ['no_tests_to_delete'], show_alert=True)
            return

        tests_text = ""
        for i, test in enumerate(questions[:20], 1): # Тек алғашқы 20 сұрақты көрсету
            question_preview = test['question'][:60] + '...' if len(test['question']) > 60 else test['question']
            tests_text += f"{i}. {html.escape(question_preview)}\n"

        message_to_send = LEXICON_KZ['test_list_for_deletion'].format(topic_name=html.escape(chosen_topic_name), tests_text=tests_text)
        if len(questions) > 20:
            message_to_send += f"\n...\n**Ескерту: Тек алғашқы 20 сұрақ көрсетілді.**"

        await state.update_data(topic_name=chosen_topic_name, content_list=questions, content_type='test')
        await callback.message.edit_text(message_to_send, parse_mode="HTML")
        await state.set_state(FSMDeleteContent.choosing_test_to_delete)
    except (FileNotFoundError, json.JSONDecodeError):
        await callback.answer(LEXICON_KZ['no_tests_to_delete'], show_alert=True)
    finally:
        await callback.answer()

@router.message(StateFilter(FSMDeleteContent.choosing_test_to_delete))
async def confirm_test_deletion(message: Message, state: FSMContext):
    try:
        item_index = int(message.text) - 1
        data = await state.get_data()
        questions = data.get("content_list", [])

        if 0 <= item_index < len(questions):
            question_to_delete = questions[item_index]
            question_text = question_to_delete.get('question', '')
            await state.update_data(item_index=item_index)
            await message.answer(
                LEXICON_KZ['confirm_test_deletion'].format(question_text=html.escape(question_text)),
                reply_markup=ikb.confirm_deletion_keyboard(),
                parse_mode="HTML"
            )
        else:
            await message.answer(LEXICON_KZ['invalid_test_number'])
    except (ValueError, TypeError):
        await message.answer(LEXICON_KZ['invalid_test_number'])

@router.callback_query(F.data == "confirm_delete")
async def delete_item_confirmed(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    content_type = data.get("content_type")

    try:
        if content_type == 'fact':
            subject_code, item_index = data['subject_code'], data['item_index']
            root = get_project_root()
            file_path = root / "data" / "facts" / f"{subject_code}.json"
            with open(file_path, "r", encoding="utf-8") as f: items = json.load(f)
            items.pop(item_index)
            with open(file_path, 'w', encoding='utf-8') as f: json.dump(items, f, ensure_ascii=False, indent=4)
            await callback.message.edit_text(LEXICON_KZ['fact_deleted_successfully'])

        elif content_type == 'test':
            subject_code, topic_name, item_index = data['subject_code'], data['topic_name'], data['item_index']
            root = get_project_root()
            file_path = root / "data" / "tests" / f"{subject_code}.json"
            with open(file_path, "r", encoding="utf-8") as f: all_topics = json.load(f)
            all_topics[topic_name].pop(item_index)
            if not all_topics[topic_name]: del all_topics[topic_name]
            with open(file_path, 'w', encoding='utf-8') as f: json.dump(all_topics, f, ensure_ascii=False, indent=4)
            await callback.message.edit_text(LEXICON_KZ['test_deleted_successfully'])
    
    except Exception as e:
        await callback.message.edit_text(f"Файлды өңдеу кезінде қате пайда болды: {e}")
    finally:
        await state.clear()
        await callback.answer()


@router.callback_query(F.data == "cancel_deletion")
async def cancel_deletion_handler(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(LEXICON_KZ['deletion_cancelled'])
    await callback.answer()

# --- ҚОЛДАНУШЫЛАРДЫ БАСҚАРУ ---
@router.message(F.text == LEXICON_KZ['user_management_btn'])
async def user_management_menu(message: Message):
    await message.answer(LEXICON_KZ['user_management_menu'], reply_markup=rkb.user_management_keyboard())

@router.message(F.text == LEXICON_KZ['back_to_admin_menu_btn'])
async def back_to_admin_menu(message: Message):
    await message.answer(LEXICON_KZ['admin_welcome'], reply_markup=rkb.admin_panel())

@router.message(F.text == LEXICON_KZ['find_user_btn'])
async def find_user_start(message: Message, state: FSMContext):
    await message.answer(LEXICON_KZ['enter_user_id_prompt'], reply_markup=rkb.cancel_fsm_keyboard())
    await state.set_state(FSMFindUser.waiting_for_user_id)

@router.message(StateFilter(FSMFindUser.waiting_for_user_id))
async def process_user_id_for_profile(message: Message, state: FSMContext):
    try:
        user_id = int(message.text)
    except ValueError:
        await message.answer("❌ ID тек сандардан тұруы керек. Қайталап енгізіңіз.")
        return

    user_data = db.get_user_by_id(user_id)
    
    if user_data:
        user_id_db, first_name, username, reg_date, subject_code, is_banned = user_data
        test_stats = db.get_user_test_stats(user_id)
        subject_name = SUBJECTS.get(subject_code, "Таңдалмаған")
        reg_date_formatted = reg_date.split(" ")[0] if reg_date else "N/A"
        status = LEXICON_KZ['status_banned'] if is_banned else LEXICON_KZ['status_active']

        # Escape user-provided values to prevent Telegram entity parsing errors
        esc_first_name = html.escape(first_name or "")
        esc_username = html.escape(username or 'N/A')
        esc_subject = html.escape(subject_name)
        esc_status = html.escape(status)
        esc_reg_date = html.escape(reg_date_formatted)

        profile_text = (
            f"👤 <b>Қолданушы профилі</b>\n\n"
            f"<b>ID:</b> <code>{user_id_db}</code>\n"
            f"<b>Статусы:</b> {esc_status}\n"
            f"<b>Аты:</b> {esc_first_name}\n"
            f"<b>Username:</b> @{esc_username}\n"
            f"<b>Тіркелген күні:</b> {esc_reg_date}\n\n"
            f"<b>Таңдаған пәні:</b> {esc_subject}\n\n"
        )

        if test_stats:
            profile_text += (
                f"<b>Тест статистикасы:</b>\n"
                f"• Барлығы тапсырды: <b>{test_stats['total_tests']}</b> тест\n"
                f"• Орташа ұпай: <b>{test_stats['avg_score']:.1f}%</b>"
            )
        else:
            profile_text += "<b>Тест статистикасы:</b>\n• Қолданушы әлі тест тапсырмаған."

        await message.answer(
            profile_text,
            parse_mode="HTML",
            reply_markup=ikb.user_profile_actions_keyboard(user_id_db, is_banned)
        )
        await state.clear()
    else:
        await message.answer(LEXICON_KZ['user_not_found'])

@router.callback_query(F.data.startswith("send_message_to_user_"))
async def start_send_message_to_user(callback: CallbackQuery, state: FSMContext):
    user_id = int(callback.data.split('_')[-1])
    await state.set_state(FSMSendMessageToUser.waiting_for_message)
    await state.update_data(target_user_id=user_id)
    
    await callback.message.answer(
        LEXICON_KZ['enter_message_for_user_prompt'].format(user_id=user_id),
        reply_markup=rkb.cancel_fsm_keyboard()
    )
    await callback.answer()

@router.message(StateFilter(FSMSendMessageToUser.waiting_for_message))
async def send_message_to_user(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    target_user_id = data.get('target_user_id')
    
    if not target_user_id:
        await message.answer("❌ Қате! Қолданушы ID-сы табылмады. Әрекетті басынан бастаңыз.", reply_markup=rkb.admin_panel())
        await state.clear()
        return

    try:
        text_to_user = LEXICON_KZ['message_from_admin_prefix'] + html.escape(message.text)
        await bot.send_message(chat_id=target_user_id, text=text_to_user, parse_mode="HTML")
        await message.answer(LEXICON_KZ['message_sent_to_user_success'], reply_markup=rkb.admin_panel())
    except (TelegramBadRequest, TelegramForbiddenError):
        await message.answer(LEXICON_KZ['message_sent_to_user_fail'], reply_markup=rkb.admin_panel())
    finally:
        await state.clear()

async def update_user_profile_view(callback: CallbackQuery, user_id: int):
    user_data = db.get_user_by_id(user_id)
    if not user_data:
        await callback.message.edit_text(LEXICON_KZ['user_not_found'])
        return

    user_id_db, first_name, username, reg_date, subject_code, is_banned = user_data
    test_stats = db.get_user_test_stats(user_id)
    subject_name = SUBJECTS.get(subject_code, "Таңдалмаған")
    reg_date_formatted = reg_date.split(" ")[0] if reg_date else "N/A"
    status = LEXICON_KZ['status_banned'] if is_banned else LEXICON_KZ['status_active']

    # Escape user-provided values
    esc_first_name = html.escape(first_name or "")
    esc_username = html.escape(username or 'N/A')
    esc_subject = html.escape(subject_name)
    esc_status = html.escape(status)
    esc_reg_date = html.escape(reg_date_formatted)

    profile_text = (
        f"👤 <b>Қолданушы профилі</b>\n\n"
        f"<b>ID:</b> <code>{user_id_db}</code>\n"
        f"<b>Статусы:</b> {esc_status}\n"
        f"<b>Аты:</b> {esc_first_name}\n"
        f"<b>Username:</b> @{esc_username}\n"
        f"<b>Тіркелген күні:</b> {esc_reg_date}\n\n"
        f"<b>Таңдаған пәні:</b> {esc_subject}\n\n"
    )

    if test_stats:
        profile_text += (
            f"<b>Тест статистикасы:</b>\n"
            f"• Барлығы тапсырды: <b>{test_stats['total_tests']}</b> тест\n"
            f"• Орташа ұпай: <b>{test_stats['avg_score']:.1f}%</b>"
        )
    else:
        profile_text += "<b>Тест статистикасы:</b>\n• Қолданушы әлі тест тапсырмаған."

    await callback.message.edit_text(
        profile_text,
        parse_mode="HTML",
        reply_markup=ikb.user_profile_actions_keyboard(user_id_db, is_banned)
    )

@router.callback_query(F.data.startswith("ban_user_"))
async def ban_user_handler(callback: CallbackQuery):
    user_id = int(callback.data.split('_')[-1])
    db.ban_user(user_id)
    await callback.answer(LEXICON_KZ['user_banned_success'], show_alert=True)
    await update_user_profile_view(callback, user_id)

@router.callback_query(F.data.startswith("unban_user_"))
async def unban_user_handler(callback: CallbackQuery):
    user_id = int(callback.data.split('_')[-1])
    db.unban_user(user_id)
    await callback.answer(LEXICON_KZ['user_unbanned_success'], show_alert=True)
    await update_user_profile_view(callback, user_id)