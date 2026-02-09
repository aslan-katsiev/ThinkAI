from typing import Optional
import os
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()


class Settings:
    def __init__(self):
        # 🔐 Ключи ИИ-провайдеров
        self.YANDEX_API_KEY: str = os.getenv("YANDEX_API_KEY", "")
        self.YANDEX_FOLDER_ID: str = os.getenv("YANDEX_FOLDER_ID", "")
        self.GIGACHAT_API_KEY: str = os.getenv("GIGACHAT_API_KEY", "")
        self.OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
        self.OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
        
        # 🎯 Выбор провайдера (приоритет: ollama > gigachat > yandex)
        self.AI_PROVIDER: str = os.getenv("AI_PROVIDER", "auto")  # auto, ollama, gigachat, yandex

        # 🎓 ограничения обучения
        self.MAX_HINTS_PER_TASK: int = int(os.getenv("MAX_HINTS_PER_TASK", "3"))
        self.ALLOW_FINAL_ANSWER: bool = False

        # 🧠 стиль ИИ
        self.AI_TONE: str = "friendly_teacher"
        self.STUDENT_ADDRESSING: str = "ты"

        # 🛡 анти-списывание
        self.ENABLE_FILTERS: bool = True

        # 🌍 сервер
        self.BACKEND_URL: str = "http://127.0.0.1:8000"
        
        # 💾 История диалогов (в памяти, можно заменить на БД)
        self.ENABLE_HISTORY: bool = True
        self.HISTORY_MAX_LENGTH: int = 10  # Максимум сообщений в истории


settings = Settings()