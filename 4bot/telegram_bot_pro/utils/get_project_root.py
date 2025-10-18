# utils/get_project_root.py

from pathlib import Path

def get_project_root() -> Path:
    """Жобаның негізгі қалтасының жолын қайтарады."""
    return Path(__file__).parent.parent