"""Create a sample tests.db with minimal schema and example data.
Run this from the `telegram_bot_pro` folder:
    python scripts/create_tests_db.py
"""
from pathlib import Path
import sqlite3
import sys

# Try to import the project's helper; if running as a script, fall back to locating the project root by file location
try:
    from utils.get_project_root import get_project_root
    root = Path(get_project_root())
except Exception:
    # script is in telegram_bot_pro/scripts -> project root is parent.parent
    script_dir = Path(__file__).resolve().parent
    root = script_dir.parent
data_dir = root / 'data'
data_dir.mkdir(parents=True, exist_ok=True)

db_path = data_dir / 'tests.db'
print(f'Creating sample tests DB at: {db_path}')

conn = sqlite3.connect(str(db_path))
cur = conn.cursor()

# Create schema
cur.execute('''
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    code TEXT NOT NULL UNIQUE
);
''')

cur.execute('''
CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    code TEXT NOT NULL,
    FOREIGN KEY(subject_id) REFERENCES subjects(id)
);
''')

cur.execute('''
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    FOREIGN KEY(topic_id) REFERENCES topics(id)
);
''')

cur.execute('''
CREATE TABLE IF NOT EXISTS options (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    is_correct INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY(question_id) REFERENCES questions(id)
);
''')

conn.commit()

# Insert sample data if empty
cur.execute('SELECT COUNT(*) FROM subjects')
if cur.fetchone()[0] == 0:
    # Subject: Math
    cur.execute('INSERT INTO subjects (name, code) VALUES (?, ?)', ('Математикалық сауаттылық', 'math_literacy'))
    subj_id = cur.lastrowid

    # Topic: Алгебра
    cur.execute('INSERT INTO topics (subject_id, name, code) VALUES (?, ?, ?)', (subj_id, 'Алгебра', 'algebra'))
    topic_id = cur.lastrowid

    # Question
    cur.execute('INSERT INTO questions (topic_id, text) VALUES (?, ?)', (topic_id, '2 + 2 = ?'))
    q_id = cur.lastrowid
    cur.execute('INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, ?)', (q_id, '3', 0))
    cur.execute('INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, ?)', (q_id, '4', 1))
    cur.execute('INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, ?)', (q_id, '5', 0))

    # Another subject: Biology
    cur.execute('INSERT INTO subjects (name, code) VALUES (?, ?)', ('Биология', 'biology'))
    b_subj = cur.lastrowid
    cur.execute('INSERT INTO topics (subject_id, name, code) VALUES (?, ?, ?)', (b_subj, 'Клетка', 'cell'))
    b_topic = cur.lastrowid
    cur.execute('INSERT INTO questions (topic_id, text) VALUES (?, ?)', (b_topic, 'Жасуша нені білдіреді?'))
    b_q = cur.lastrowid
    cur.execute('INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, ?)', (b_q, 'Өсімдік тіні', 0))
    cur.execute('INSERT INTO options (question_id, text, is_correct) VALUES (?, ?, ?)', (b_q, 'Клетка', 1))

    conn.commit()
    print('Inserted sample subjects/topics/questions.')
else:
    print('Subjects already exist in DB, skipping inserts.')

conn.close()
print('Done.')
