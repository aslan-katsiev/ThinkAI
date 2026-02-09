from pydantic import BaseModel
from enum import Enum
from typing import Optional, List, Dict


class Mode(str, Enum):
    explain = "explain"
    hint = "hint"
    check = "check"


class TaskRequest(BaseModel):
    subject: str           # "math", "physics"
    level: str             # "basic", "normal", "advanced"
    mode: Mode             # explain / hint / check
    task: str              # условие задачи
    student_answer: Optional[str] = None
    task_id: Optional[str] = None  # ID задачи для отслеживания лимитов
    history: Optional[List[Dict[str, str]]] = None  # История диалога


class AIResponse(BaseModel):
    explanation: str
    common_mistake: str
    question: str
    hints_remaining: Optional[int] = None  # Оставшиеся подсказки
    task_id: Optional[str] = None  # ID задачи для отслеживания