import sqlite3
from typing import Optional, List, Tuple
import datetime
import logging
from pathlib import Path

from utils.get_project_root import get_project_root

logger = logging.getLogger(__name__)

# --- Негізгі функциялар ---

def _get_connection():
    """Дерекқорға қосылуды жасайды."""
    return sqlite3.connect('users_data.db')

def init_db():
    """Дерекқорды және кестелерді бірінші рет құру немесе жаңарту."""
    with _get_connection() as conn:
        cur = conn.cursor()
        
        # 'users' кестесін құру немесе жаңарту
        cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            selected_subject TEXT,
            registration_date TIMESTAMP,
            is_banned INTEGER DEFAULT 0 
        )
        ''')
        
        # Бағандардың бар-жоғын тексеру және қосу (ескі ДБ-мен үйлесімділік үшін)
        cur.execute("PRAGMA table_info(users)")
        columns = [column[1] for column in cur.fetchall()]
        
        if 'registration_date' not in columns:
            cur.execute("ALTER TABLE users ADD COLUMN registration_date TIMESTAMP")
        if 'is_banned' not in columns:
            cur.execute("ALTER TABLE users ADD COLUMN is_banned INTEGER DEFAULT 0")

        # 'test_results' кестесін құру немесе жаңарту
        cur.execute('''
        CREATE TABLE IF NOT EXISTS test_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            subject TEXT,
            topic TEXT,             -- Жаңадан қосылған баған
            total_questions INTEGER,
            correct_answers INTEGER,
            test_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
        ''')

        # 'topic' бағанын тексеру және қосу
        cur.execute("PRAGMA table_info(test_results)")
        tr_columns = [column[1] for column in cur.fetchall()]
        if 'topic' not in tr_columns:
            cur.execute("ALTER TABLE test_results ADD COLUMN topic TEXT")
        
        conn.commit()

# --- Қолданушылармен жұмыс ---

def add_user(user_id: int, username: Optional[str], first_name: str):
    """Жаңа қолданушыны қосады немесе ескісін жаңартады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        now = datetime.datetime.now()
        # INSERT OR IGNORE жаңа қолданушы болса қосады, егер бар болса ештеңе істемейді
        cur.execute(
            "INSERT OR IGNORE INTO users (user_id, username, first_name, registration_date, is_banned) VALUES (?, ?, ?, ?, 0)",
            (user_id, username, first_name, now)
        )
        # Егер қолданушы бұрыннан бар болса, аты мен username-ін жаңарту
        cur.execute(
            "UPDATE users SET username = ?, first_name = ? WHERE user_id = ?",
            (username, first_name, user_id)
        )
        conn.commit()

def set_subject(user_id: int, subject: str):
    """Қолданушының таңдаған пәнін сақтайды."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE users SET selected_subject = ? WHERE user_id = ?", (subject, user_id))
        conn.commit()

def get_user_subject(user_id: int) -> Optional[str]:
    """Қолданушының таңдаған пәнін қайтарады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT selected_subject FROM users WHERE user_id = ?", (user_id,))
        result = cur.fetchone()
        return result[0] if result else None

def get_user_by_id(user_id: int) -> Optional[tuple]:
    """Бір қолданушы туралы толық ақпаратты ID арқылы алады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT user_id, first_name, username, registration_date, selected_subject, is_banned FROM users WHERE user_id = ?", (user_id,))
        return cur.fetchone()

def ban_user(user_id: int):
    """Қолданушыны бұғаттайды."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE users SET is_banned = 1 WHERE user_id = ?", (user_id,))
        conn.commit()

def unban_user(user_id: int):
    """Қолданушыны бұғаттан шығарады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("UPDATE users SET is_banned = 0 WHERE user_id = ?", (user_id,))
        conn.commit()

def is_user_banned(user_id: int) -> bool:
    """Қолданушының бұғатталғанын тексереді."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT is_banned FROM users WHERE user_id = ?", (user_id,))
        result = cur.fetchone()
        return result[0] == 1 if result else False

def get_all_users() -> List[int]:
    """Барлық қолданушылардың ID тізімін қайтарады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM users")
        return [row[0] for row in cur.fetchall()]


def get_users_since(days: int) -> List[int]:
    """Return users who registered within the last `days` days.
    This is useful for limiting notifications to recently active users.
    """
    since = datetime.datetime.now() - datetime.timedelta(days=days)
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM users WHERE registration_date >= ?", (since,))
        return [row[0] for row in cur.fetchall()]

# --- Статистика және Рейтинг ---

def save_test_result(user_id: int, subject: str, topic: str, correct: int, total: int):
    """Тест нәтижесін сақтайды."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("INSERT INTO test_results (user_id, subject, topic, correct_answers, total_questions) VALUES (?, ?, ?, ?, ?)",
                    (user_id, subject, topic, correct, total))
        conn.commit()

def get_rating(subject: str) -> List[Tuple[str, int]]:
    """Пән бойынша рейтингті қайтарады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute('''
        SELECT u.first_name, SUM(tr.correct_answers) as total_correct
        FROM test_results tr JOIN users u ON tr.user_id = u.user_id
        WHERE tr.subject = ? GROUP BY tr.user_id ORDER BY total_correct DESC LIMIT 10
        ''', (subject,))
        return cur.fetchall()

def get_users_count() -> int:
    """Жалпы қолданушылар санын қайтарады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users")
        return cur.fetchone()[0]

def get_new_users_count(days: int) -> int:
    """Соңғы N күнде тіркелген қолданушылар санын қайтарады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        date_n_days_ago = datetime.datetime.now() - datetime.timedelta(days=days)
        cur.execute("SELECT COUNT(*) FROM users WHERE registration_date >= ?", (date_n_days_ago,))
        return cur.fetchone()[0]

def get_total_tests_taken() -> int:
    """Барлығы қанша тест тапсырылғанын қайтарады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM test_results")
        return cur.fetchone()[0]

def get_subject_popularity() -> List[Tuple[str, int]]:
    """Пәндердің танымалдылығын қайтарады."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT selected_subject, COUNT(*) as count 
            FROM users WHERE selected_subject IS NOT NULL 
            GROUP BY selected_subject ORDER BY count DESC
        """)
        return cur.fetchall()

def get_user_test_stats(user_id: int) -> Optional[dict]:
    """Бір қолданушының тест статистикасын алады (жалпы тесттер саны мен орташа ұпайы)."""
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT COUNT(*), AVG(CAST(correct_answers AS REAL) * 100 / total_questions) 
            FROM test_results WHERE user_id = ?
        """, (user_id,))
        stats = cur.fetchone()
        if stats and stats[0] > 0:
            return {'total_tests': stats[0], 'avg_score': stats[1]}
        return None

def get_all_subjects():
    """Барлық пәндерді атауы мен кодымен бірге қайтарады."""
    tests_db = Path(get_project_root()) / 'data' / 'tests.db'
    if not tests_db.exists():
        logger.warning('Tests DB not found at %s', tests_db)
        return []
    with sqlite3.connect(str(tests_db)) as db:
        cursor = db.cursor()
        cursor.execute("SELECT name, code FROM subjects")
        # Мысалы: [('Математика', 'math'), ('Биология', 'bio')]
        return cursor.fetchall()

def get_topics_for_subject(subject_code: str):
    """Белгілі бір пәнге жататын тақырыптарды қайтарады."""
    tests_db = Path(get_project_root()) / 'data' / 'tests.db'
    if not tests_db.exists():
        logger.warning('Tests DB not found at %s', tests_db)
        return []
    with sqlite3.connect(str(tests_db)) as db:
        cursor = db.cursor()
        cursor.execute("""
            SELECT t.name, t.code 
            FROM topics t 
            JOIN subjects s ON t.subject_id = s.id 
            WHERE s.code = ?
        """, (subject_code,))
        # Мысалы: [('Алгебра', 'algebra'), ('Геометрия', 'geometry')]
        return cursor.fetchall()

def get_questions_for_topic(topic_code: str):
    """
    Белгілі бір тақырыпқа жататын сұрақтарды ойынға дайын форматта қайтарады.
    """
    tests_db = Path(get_project_root()) / 'data' / 'tests.db'
    if not tests_db.exists():
        logger.warning('Tests DB not found at %s', tests_db)
        return []
    with sqlite3.connect(str(tests_db)) as db:
        cursor = db.cursor()
        cursor.execute("""
            SELECT q.id, q.text 
            FROM questions q 
            JOIN topics t ON q.topic_id = t.id 
            WHERE t.code = ?
        """, (topic_code,))
        questions_raw = cursor.fetchall()

        quiz_questions = []
        for q_id, q_text in questions_raw:
            # Әр сұраққа жататын варианттарды алу
            cursor.execute("SELECT text, is_correct FROM options WHERE question_id = ?", (q_id,))
            options_raw = cursor.fetchall()

            options = [opt[0] for opt in options_raw]
            correct_option_id = next((i for i, opt in enumerate(options_raw) if opt[1] == 1), None)

            # Егер дұрыс жауап табылмаса, сұрақты өткізіп жібереміз
            if correct_option_id is None:
                continue

            quiz_questions.append({
                'question': q_text,
                'options': options,
                'correct_option_id': correct_option_id
            })
        return quiz_questions