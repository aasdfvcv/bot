# handlers/group_handlers.py

import asyncio
import time
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, PollAnswer
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.utils.keyboard import InlineKeyboardBuilder

# ӨЗГЕРТІЛДІ: Дерекқор функцияларын импорттау
from database import requests as db

# --- Жалпы күйді сақтайтын "жад" ---
active_quizzes = {}

# --- Пән/тақырып таңдауға арналған FSM ---
class QuizSetup(StatesGroup):
    choosing_subject = State()
    choosing_topic = State()

router = Router()
# Бұл роутер тек топтарда жұмыс істейді ('group' немесе 'supergroup')
router.message.filter(F.chat.type.in_({'group', 'supergroup'}))


# === Деректер мен Батырмалар ===

# ӨЗГЕРТІЛДІ: Статикалық деректерді өшіріп, батырмаларды динамикалық түрде жасаймыз
def get_subjects_keyboard():
    builder = InlineKeyboardBuilder()
    subjects = db.get_all_subjects() # Дерекқордан алу
    for name, code in subjects:
        builder.button(text=name, callback_data=f"subject_{code}")
    builder.adjust(2)
    return builder.as_markup()

def get_topics_keyboard(subject_code: str):
    builder = InlineKeyboardBuilder()
    topics = db.get_topics_for_subject(subject_code) # Дерекқордан алу
    for name, code in topics:
        builder.button(text=name, callback_data=f"topic_{subject_code}_{code}")
    builder.button(text="⬅️ Артқа", callback_data="back_to_subjects")
    builder.adjust(2)
    return builder.as_markup()

def get_join_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🎮 Қосылу", callback_data="join_quiz")
    return builder.as_markup()

# === Көмекші функциялар (өзгеріссіз) ===
# ... is_quiz_admin функциясы осында ...

# === Викторинаны бастау және баптау (өзгеріссіз) ===
# ... /quiz, back_to_subjects, choose_subject хэндлерлері осында ...

# ӨЗГЕРТІЛДІ: Тақырып таңдағанда сұрақтарды дерекқордан аламыз
@router.callback_query(F.data.startswith("topic_"), QuizSetup.choosing_topic)
async def choose_topic_handler(callback: CallbackQuery, state: FSMContext):
    _, subject_code, topic_code = callback.data.split("_")
    
    # Дерекқордан сұрақтарды алу
    quiz_questions = db.get_questions_for_topic(topic_code)
    
    if not quiz_questions:
        await callback.answer("Бұл тақырып бойынша сұрақтар әлі дайын емес немесе табылмады.", show_alert=True)
        return

    # ӨЗГЕРТІЛДІ: Тақырып атауын дерекқордан алу керек, бірақ оңай болу үшін осылай қалдырамыз
    # Шынайы проектте, тақырып атауын да db функциясымен алған дұрыс
    topic_name = next((name for name, code in db.get_topics_for_subject(subject_code) if code == topic_code), topic_code)

    await state.clear()
    await create_quiz_lobby(callback, subject_code, topic_name, quiz_questions)


# === Лобби, Ойын процесі, Басқару командалары, Нәтижелер ===
# Бұл бөлімде ешқандай өзгеріс жоқ. Ол жаңадан алынған 'quiz_questions' 
# тізімімен жұмыс істей береді. Сіз алдыңғы жіберілген кодты толығымен
# осы жерге қоя аласыз.
# ... create_quiz_lobby ...
# ... lobby_countdown_task ...
# ... join_quiz_callback ...
# ... handle_management_commands (/stop_quiz, /extend_time, etc.) ...
# ... run_quiz ...
# ... handle_poll_answer ...
# ... show_results ...

# --- Төмендегі кодтар өзгеріссіз қалады ---
async def is_quiz_admin(user_id: int, chat_id: int, bot: Bot) -> bool:
    if chat_id not in active_quizzes: return False
    quiz = active_quizzes[chat_id]
    if user_id == quiz.get('creator'): return True
    chat_member = await bot.get_chat_member(chat_id, user_id)
    if chat_member.status in ('creator', 'administrator'): return True
    return False

@router.message(Command("quiz"))
async def start_quiz_setup(message: Message, state: FSMContext):
    if message.chat.id in active_quizzes:
        await message.answer("Бұл топта қазірдің өзінде ойын жүріп жатыр. Аяқталғанын күтіңіз.")
        return
    await message.answer("Тест үшін пәнді таңдаңыз:", reply_markup=get_subjects_keyboard())
    await state.set_state(QuizSetup.choosing_subject)

@router.callback_query(F.data == "back_to_subjects", QuizSetup.choosing_topic)
async def back_to_subjects_handler(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text("Тест үшін пәнді таңдаңыз:", reply_markup=get_subjects_keyboard())
    await state.set_state(QuizSetup.choosing_subject)

@router.callback_query(F.data.startswith("subject_"), QuizSetup.choosing_subject)
async def choose_subject_handler(callback: CallbackQuery, state: FSMContext):
    subject_code = callback.data.split("_")[1]
    subject_name = next((name for name, code in db.get_all_subjects() if code == subject_code), "")
    await state.update_data(subject=subject_code)
    await callback.message.edit_text(f"<b>{subject_name}</b> пәні бойынша тақырыпты таңдаңыз:",
                                     reply_markup=get_topics_keyboard(subject_code))
    await state.set_state(QuizSetup.choosing_topic)

async def create_quiz_lobby(callback: CallbackQuery, subject_code: str, topic_name: str, quiz_questions: list):
    chat_id = callback.message.chat.id
    lobby_duration = 60
    end_time = time.time() + lobby_duration
    subject_name = next((name for name, code in db.get_all_subjects() if code == subject_code), "")

    active_quizzes[chat_id] = {
        'creator': callback.from_user.id,
        'subject': subject_name,
        'topic': topic_name,
        'questions': quiz_questions,
        'current_question_index': 0,
        'players': {},
        'status': 'waiting',
        'lobby_end_time': end_time,
        'lobby_task': None
    }
    
    await callback.message.edit_text(
        f"✅ Тақырып: <b>{topic_name}</b>\n\n"
        f"⏳ Ойын ~{lobby_duration} секундтан кейін басталады!\n"
        f"🎮 Қатысу үшін 'Қосылу' батырмасын басыңыз.",
        reply_markup=get_join_keyboard()
    )
    
    task = asyncio.create_task(lobby_countdown_task(chat_id, callback.message.bot))
    active_quizzes[chat_id]['lobby_task'] = task

async def lobby_countdown_task(chat_id: int, bot: Bot):
    quiz = active_quizzes.get(chat_id)
    if not quiz: return

    try:
        while time.time() < quiz['lobby_end_time']:
            await asyncio.sleep(1)
        
        if chat_id in active_quizzes:
            if not quiz['players']:
                try:
                    await bot.send_message(chat_id, "Ешкім қосылмағандықтан, ойын тоқтатылды.")
                except Exception: pass
                if chat_id in active_quizzes: del active_quizzes[chat_id]
                return
            await run_quiz(chat_id, bot)
    except asyncio.CancelledError:
        pass

@router.callback_query(F.data == "join_quiz")
async def join_quiz_callback(callback: CallbackQuery):
    chat_id = callback.message.chat.id
    user = callback.from_user
    quiz = active_quizzes.get(chat_id)
    if not quiz or quiz['status'] != 'waiting':
        await callback.answer("Кешіріңіз, қазір ойынға қосылу мүмкін емес.", show_alert=True)
        return
    if user.id in quiz['players']:
        await callback.answer("Сіз ойынға қазірдің өзінде қосылғансыз.", show_alert=True)
        return
    quiz['players'][user.id] = {'name': user.full_name, 'score': 0}
    await callback.answer("Сіз ойынға сәтті қосылдыңыз!")
    
    players_list = "\n".join([p['name'] for p in quiz['players'].values()])
    remaining_time = int(quiz['lobby_end_time'] - time.time())
    try:
        await callback.message.edit_text(
            f"✅ Тақырып: <b>{quiz['topic']}</b>\n\n"
            f"⏳ Ойын ~{max(0, remaining_time)} секундтан кейін басталады!\n"
            f"🎮 Қатысу үшін 'Қосылу' батырмасын басыңыз.\n\n"
            f"<b>Қатысушылар ({len(quiz['players'])}):</b>\n{players_list}",
            reply_markup=get_join_keyboard()
        )
    except Exception: pass

@router.message(Command("stop_quiz", "extend_time", "start_now", "players", "kick_player"))
async def handle_management_commands(message: Message, bot: Bot):
    is_admin = await is_quiz_admin(message.from_user.id, message.chat.id, bot)
    if not is_admin:
        await message.reply("Бұл команданы тек ойынды бастаушы немесе топ әкімшісі қолдана алады.")
        return
    chat_id = message.chat.id
    quiz = active_quizzes.get(chat_id)
    command = message.text.split()[0]
    if not quiz or quiz['status'] != 'waiting':
        await message.reply("Қазір басқаруға болатын белсенді тіркелу жоқ.")
        return
    if command == "/stop_quiz":
        if quiz['lobby_task']: quiz['lobby_task'].cancel()
        if chat_id in active_quizzes: del active_quizzes[chat_id]
        await message.answer("✅ Тіркелу тоқтатылды. Ойын басталмайды.")
    elif command == "/extend_time":
        quiz['lobby_end_time'] += 30
        await message.answer("✅ Тіркелу уақыты 30 секундқа ұзартылды!")
    elif command == "/start_now":
        quiz['lobby_end_time'] = time.time()
        await message.answer("✅ Тіркелу аяқталды. Ойын қазір басталады...")
    elif command == "/players":
        if not quiz['players']: await message.answer("Әзірге ешкім тіркелмеді."); return
        players_list = "\n".join([p['name'] for p in quiz['players'].values()])
        await message.answer(f"<b>Тіркелген қатысушылар:</b>\n\n{players_list}")
    elif command == "/kick_player":
        if not message.reply_to_message: await message.reply("Ойыншыны шығару үшін, оның хабарламасына осы командамен жауап беріңіз."); return
        kicked_user_id = message.reply_to_message.from_user.id
        if kicked_user_id in quiz['players']:
            name = quiz['players'][kicked_user_id]['name']
            del quiz['players'][kicked_user_id]
            await message.answer(f"✅ Ойыншы {name} тізімнен шығарылды.")
        else: await message.answer("Бұл қолданушы ойынға тіркелмеген.")

async def run_quiz(chat_id: int, bot: Bot):
    quiz = active_quizzes[chat_id]
    quiz['status'] = 'running'
    await bot.send_message(chat_id, f"🏁 Ойын басталды! Барлығы {len(quiz['questions'])} сұрақ.\n\nАлғашқы сұрақ:")
    
    for i, question_data in enumerate(quiz['questions']):
        quiz['current_question_index'] = i
        poll_message = await bot.send_poll(
            chat_id=chat_id, question=question_data['question'], options=question_data['options'],
            is_anonymous=False, type='quiz', correct_option_id=question_data['correct_option_id'],
            open_period=20
        )
        quiz['active_poll_id'] = poll_message.poll.id
        await asyncio.sleep(22)
        
    await show_results(chat_id, bot)

@router.poll_answer()
async def handle_poll_answer(poll_answer: PollAnswer):
    user_id = poll_answer.user.id
    poll_id = poll_answer.poll_id
    for quiz in active_quizzes.values():
        if quiz.get('active_poll_id') == poll_id:
            if user_id not in quiz['players']: return
            question_index = quiz['current_question_index']
            correct_option = quiz['questions'][question_index]['correct_option_id']
            if poll_answer.option_ids and poll_answer.option_ids[0] == correct_option:
                quiz['players'][user_id]['score'] += 1
            return

async def show_results(chat_id: int, bot: Bot):
    quiz = active_quizzes.get(chat_id)
    if not quiz: return
    sorted_players = sorted(quiz['players'].values(), key=lambda p: p['score'], reverse=True)
    results_text = "<b>🏆 Ойын аяқталды! Нәтижелер:</b>\n\n"
    if not sorted_players: results_text += "Ешкім қатыспады."
    else:
        for i, player in enumerate(sorted_players):
            medal = "🥇" if i == 0 else "🥈" if i == 1 else "🥉" if i == 2 else f"<b>{i+1}.</b>"
            results_text += f"{medal} {player['name']}: {player['score']} ұпай\n"
    await bot.send_message(chat_id, results_text)
    if chat_id in active_quizzes: del active_quizzes[chat_id]