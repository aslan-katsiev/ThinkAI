"""
Модуль для управления историей диалогов и лимитами подсказок
"""
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from config import settings
import hashlib


class HistoryManager:
    """Менеджер истории диалогов и лимитов"""
    
    def __init__(self):
        # Хранилище истории: {task_id: [messages]}
        self.history: Dict[str, List[Dict[str, str]]] = {}
        # Счетчики подсказок: {task_id: count}
        self.hint_counts: Dict[str, int] = {}
        # Временные метки задач: {task_id: timestamp}
        self.task_timestamps: Dict[str, datetime] = {}
        # Время жизни задачи (часы)
        self.task_ttl_hours = 24
    
    def _generate_task_id(self, task: str, subject: str) -> str:
        """Генерирует уникальный ID задачи"""
        content = f"{subject}:{task}"
        return hashlib.md5(content.encode()).hexdigest()[:12]
    
    def get_or_create_task_id(self, task: str, subject: str, provided_id: Optional[str] = None) -> str:
        """Получает существующий или создает новый ID задачи"""
        if provided_id:
            return provided_id
        return self._generate_task_id(task, subject)
    
    def add_message(self, task_id: str, role: str, content: str):
        """Добавляет сообщение в историю"""
        if task_id not in self.history:
            self.history[task_id] = []
            self.hint_counts[task_id] = 0
            self.task_timestamps[task_id] = datetime.now()
        
        self.history[task_id].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
        
        # Ограничиваем длину истории
        if len(self.history[task_id]) > settings.HISTORY_MAX_LENGTH:
            self.history[task_id] = self.history[task_id][-settings.HISTORY_MAX_LENGTH:]
    
    def get_history(self, task_id: str) -> List[Dict[str, str]]:
        """Получает историю диалога для задачи"""
        if task_id not in self.history:
            return []
        
        # Проверяем TTL
        if task_id in self.task_timestamps:
            age = datetime.now() - self.task_timestamps[task_id]
            if age > timedelta(hours=self.task_ttl_hours):
                # История устарела, очищаем
                self.clear_task(task_id)
                return []
        
        return self.history[task_id].copy()
    
    def increment_hint_count(self, task_id: str):
        """Увеличивает счетчик подсказок"""
        if task_id not in self.hint_counts:
            self.hint_counts[task_id] = 0
        self.hint_counts[task_id] += 1
    
    def get_hint_count(self, task_id: str) -> int:
        """Получает количество использованных подсказок"""
        return self.hint_counts.get(task_id, 0)
    
    def can_use_hint(self, task_id: str) -> bool:
        """Проверяет, можно ли использовать подсказку"""
        count = self.get_hint_count(task_id)
        return count < settings.MAX_HINTS_PER_TASK
    
    def get_hints_remaining(self, task_id: str) -> int:
        """Возвращает количество оставшихся подсказок"""
        used = self.get_hint_count(task_id)
        return max(0, settings.MAX_HINTS_PER_TASK - used)
    
    def clear_task(self, task_id: str):
        """Очищает историю и счетчики для задачи"""
        if task_id in self.history:
            del self.history[task_id]
        if task_id in self.hint_counts:
            del self.hint_counts[task_id]
        if task_id in self.task_timestamps:
            del self.task_timestamps[task_id]
    
    def cleanup_old_tasks(self):
        """Очищает устаревшие задачи"""
        now = datetime.now()
        tasks_to_remove = []
        
        for task_id, timestamp in self.task_timestamps.items():
            if now - timestamp > timedelta(hours=self.task_ttl_hours):
                tasks_to_remove.append(task_id)
        
        for task_id in tasks_to_remove:
            self.clear_task(task_id)


# Глобальный экземпляр менеджера истории
history_manager = HistoryManager()
