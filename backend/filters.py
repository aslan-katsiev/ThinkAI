"""
Модуль для фильтрации ответов ИИ, чтобы не было готовых решений
"""
import re
from config import settings


# Паттерны, которые указывают на готовый ответ
FORBIDDEN_PATTERNS = [
    # Математические ответы
    r"x\s*=\s*\d+",
    r"ответ[аы]?\s*[:=]\s*\d+",
    r"получаем\s+[x=]\s*\d+",
    r"равно\s+\d+",
    r"результат[аы]?\s*[:=]\s*\d+",
    r"итого\s*[:=]\s*\d+",
    r"ответ[аы]?\s+равен\s+\d+",
    
    # Физические ответы
    r"скорость\s*=\s*\d+",
    r"сила\s*=\s*\d+",
    r"масса\s*=\s*\d+",
    
    # Общие фразы с ответами
    r"ответ[аы]?\s*[:=]\s*[^\?\.]+[^?]",
    r"получаем\s+[^\?\.]+[^?]",
    r"итого\s*[:=]\s*[^\?\.]+[^?]",
    
    # Финальные результаты
    r"решение[аы]?\s*[:=]\s*[^\?\.]+[^?]",
    r"результат[аы]?\s*[:=]\s*[^\?\.]+[^?]",
]


def filter_text(text: str) -> str:
    """
    Фильтрует текст, заменяя запрещенные фразы на предупреждение
    """
    if not settings.ENABLE_FILTERS:
        return text
    
    text_lower = text.lower()
    
    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, text_lower):
            return "⚠️ В ответе обнаружены элементы готового решения. Попробуй подумать самостоятельно!"
    
    return text


def filter_ai_answer(answer: dict) -> dict:
    """
    Фильтрует ответ ИИ, убирая готовые решения
    """
    filtered = {
        "explanation": filter_text(answer.get("explanation", "")),
        "common_mistake": filter_text(answer.get("common_mistake", "")),
        "question": filter_text(answer.get("question", ""))
    }
    
    # Сохраняем метаданные, если они есть
    if "hints_remaining" in answer:
        filtered["hints_remaining"] = answer["hints_remaining"]
    if "task_id" in answer:
        filtered["task_id"] = answer["task_id"]
    
    return filtered