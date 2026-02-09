"""
Модуль для работы с различными ИИ-провайдерами в РФ
Поддерживает: YandexGPT, GigaChat, Ollama
"""
import os
import json
import time
import logging
import threading
from abc import ABC, abstractmethod
from typing import Optional, List, Dict, Iterator
import httpx
from dotenv import load_dotenv

# Загружаем переменные окружения перед импортом config
load_dotenv()

from config import settings

logger = logging.getLogger("thinkai")


class AIProvider(ABC):
    """Базовый класс для ИИ-провайдеров"""
    
    @abstractmethod
    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        """Генерирует ответ на основе промпта"""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Проверяет доступность провайдера"""
        pass


class YandexGPTProvider(AIProvider):
    """Провайдер для YandexGPT"""
    
    def __init__(self, api_key: Optional[str] = None, folder_id: Optional[str] = None):
        self.api_key = api_key or os.getenv("YANDEX_API_KEY") or settings.YANDEX_API_KEY
        self.folder_id = folder_id or os.getenv("YANDEX_FOLDER_ID") or settings.YANDEX_FOLDER_ID
        self.base_url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
        
    def is_available(self) -> bool:
        return bool(self.api_key and self.folder_id)
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        """Генерирует ответ через YandexGPT"""
        if not self.is_available():
            raise ValueError("YandexGPT не настроен. Укажите YANDEX_API_KEY и YANDEX_FOLDER_ID")
        
        headers = {
            "Authorization": f"Api-Key {self.api_key}",
            "Content-Type": "application/json"
        }
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "text": system_prompt})
        messages.append({"role": "user", "text": prompt})
        
        payload = {
            "modelUri": f"gpt://{self.folder_id}/yandexgpt/latest",
            "completionOptions": {
                "stream": False,
                "temperature": 0.6,
                "maxTokens": 1000
            },
            "messages": messages
        }
        
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.post(self.base_url, headers=headers, json=payload)
                response.raise_for_status()
                result = response.json()
                return result["result"]["alternatives"][0]["message"]["text"]
        except Exception as e:
            raise Exception(f"Ошибка YandexGPT: {str(e)}")


class GigaChatProvider(AIProvider):
    """Провайдер для GigaChat (Сбер)"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GIGACHAT_API_KEY") or settings.GIGACHAT_API_KEY
        self.base_url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
        self._access_token: Optional[str] = None
        
    def _get_access_token(self) -> str:
        """Получает токен доступа для GigaChat"""
        if self._access_token:
            return self._access_token
            
        auth_url = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
        headers = {
            "Authorization": f"Basic {self.api_key}",
            "RqUID": "123456789",
            "Content-Type": "application/x-www-form-urlencoded"
        }
        data = "scope=GIGACHAT_API_PERS"
        
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(auth_url, headers=headers, content=data)
                response.raise_for_status()
                self._access_token = response.json()["access_token"]
                return self._access_token
        except Exception as e:
            raise Exception(f"Ошибка авторизации GigaChat: {str(e)}")
    
    def is_available(self) -> bool:
        return bool(self.api_key)
    
    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        """Генерирует ответ через GigaChat"""
        if not self.is_available():
            raise ValueError("GigaChat не настроен. Укажите GIGACHAT_API_KEY")
        
        access_token = self._get_access_token()
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        payload = {
            "model": "GigaChat",
            "messages": messages,
            "temperature": 0.6,
            "max_tokens": 1000
        }
        
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.post(self.base_url, headers=headers, json=payload)
                response.raise_for_status()
                result = response.json()
                return result["choices"][0]["message"]["content"]
        except Exception as e:
            raise Exception(f"Ошибка GigaChat: {str(e)}")


class OllamaProvider(AIProvider):
    """Провайдер для локального Ollama (официальная библиотека ollama)."""

    _lock = threading.Lock()  # Один запрос к Ollama в момент — меньше 502 при двух кликах подряд

    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None):
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3.2:3b")

    def _client(self, timeout: float = 90.0):
        """Клиент ollama с нашим host и таймаутом."""
        from ollama import Client
        logger.info("[Ollama] Создание клиента: host=%s timeout=%.1f с", self.base_url, timeout)
        return Client(host=self.base_url, timeout=timeout)

    def is_available(self) -> bool:
        """Проверяет доступность Ollama."""
        logger.info("[Ollama] Проверка доступности: host=%s", self.base_url)
        try:
            client = self._client(timeout=5.0)
            result = client.list()
            models = result.get("models", []) if isinstance(result, dict) else []
            names = [m.get("name", "?") for m in models[:10]] if models else []
            logger.info("[Ollama] Доступен. Моделей: %s, список: %s", len(models), names)
            return True
        except Exception as e:
            logger.warning("[Ollama] Недоступен: %s", e)
            return False

    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> str:
        """Генерирует ответ через Ollama (chat с system + user)."""
        # Упрощаем системный промпт для длинных контекстов
        system_content = ""
        if system_prompt:
            system_key_parts = []
            for line in system_prompt.split("\n"):
                if any(k in line.lower() for k in ["запрещено", "обязательно", "режим", "предмет"]):
                    system_key_parts.append(line)
            system_content = "\n".join(system_key_parts[:10])

        user_content = prompt
        if len(user_content) > 2000:
            user_content = user_content[:2000] + "..."

        messages = [{"role": "user", "content": user_content}]
        if system_content:
            messages.insert(0, {"role": "system", "content": system_content})

        options = {
            "temperature": 0.7,
            "num_predict": 800,
            "top_p": 0.9,
            "repeat_penalty": 1.1,
        }

        total_chars = sum(len(m.get("content", "")) for m in messages)
        logger.info(
            "[Ollama] Запрос chat: host=%s model=%s messages=%s total_chars=%s options=%s",
            self.base_url,
            self.model,
            len(messages),
            total_chars,
            options,
        )
        logger.info(
            "[Ollama] Превью user-сообщения: %s",
            (user_content[:120] + "…") if len(user_content) > 120 else user_content,
        )

        try:
            with OllamaProvider._lock:
                logger.info("[Ollama] Получен lock, выполняем chat...")
                return self._generate_chat(messages, options, user_content)
        except Exception as e:
            err = str(e).lower()
            if "502" in err:
                _body = getattr(e, "args", (None,))[0] if getattr(e, "args", None) else None
                logger.info(
                    "[Ollama] 502 тело ответа: %s",
                    _body if _body else "(пусто)",
                )
            if "connection" in err or "refused" in err or "connect" in err:
                raise Exception(
                    f"Не удалось подключиться к Ollama по адресу {self.base_url}. "
                    "Убедитесь, что Ollama запущен (ollama serve)."
                )
            if "timeout" in err:
                raise Exception(
                    f"Таймаут при обращении к Ollama. Модель {self.model} может быть слишком медленной. "
                    "Попробуйте позже или используйте более лёгкую модель."
                )
            if "502" in err or "not found" in err or "model" in err:
                raise Exception(
                    f"Модель {self.model} недоступна или не загружена. Выполните: ollama pull {self.model}. "
                    "Либо один раз прогрейте модель: ollama run {0} \"Привет\" и подождите ответа.".format(
                        self.model
                    )
                )
            raise Exception(f"Ошибка Ollama: {e}")

    def _generate_chat(self, messages: list, options: dict, user_content: str) -> str:
        """Внутренний вызов chat (вызывается под _lock). При 502 пробуем generate()."""
        client = self._client(timeout=90.0)
        last_error = None
        for attempt in range(2):
            try:
                if attempt > 0:
                    logger.info("[Ollama] Повторная попытка chat (попытка %s)", attempt + 1)
                t0 = time.perf_counter()
                response = client.chat(
                    model=self.model,
                    messages=messages,
                    options=options,
                )
                elapsed = time.perf_counter() - t0
                content = response.get("message", {}).get("content", "")
                logger.info(
                    "[Ollama] Ответ получен за %.2f с: len=%s preview=%s",
                    elapsed,
                    len(content),
                    (content[:100] + "…") if len(content) > 100 else content,
                )
                if response.get("eval_count"):
                    logger.info(
                        "[Ollama] eval_count=%s eval_duration=%s",
                        response.get("eval_count"),
                        response.get("eval_duration"),
                    )
                return content
            except Exception as e:
                last_error = e
                logger.warning(
                    "[Ollama] Ошибка chat (попытка %s): %s тип=%s",
                    attempt + 1,
                    e,
                    type(e).__name__,
                )
                if "502" in str(e).lower():
                    if attempt == 0:
                        logger.info(
                            "[Ollama] 502, ждём 8 с и повторяем (модель может грузиться)..."
                        )
                        time.sleep(8)
                        continue
                    # вторая 502 — выходим из цикла и пробуем generate()
                    break
                raise
        # Запасной вариант: /api/generate вместо /api/chat (иногда помогает при 502)
        combined = "\n\n".join(m.get("content", "") for m in messages)
        if len(combined) > 4000:
            combined = combined[:4000] + "..."
        logger.info("[Ollama] Пробуем generate() вместо chat (prompt_len=%s)", len(combined))
        try:
            response = client.generate(model=self.model, prompt=combined, options=options)
            content = response.get("response", "")
            if content:
                logger.info("[Ollama] generate() успешен: len=%s", len(content))
                return content
        except Exception as e2:
            logger.warning("[Ollama] generate() тоже ошибка: %s", e2)
        if last_error is not None:
            raise last_error
        raise RuntimeError("Ollama: не удалось получить ответ")

    def generate_stream(
        self, prompt: str, system_prompt: Optional[str] = None, **kwargs
    ) -> Iterator[str]:
        """Стримит ответ по кускам (только Ollama)."""
        system_content = ""
        if system_prompt:
            system_key_parts = []
            for line in system_prompt.split("\n"):
                if any(k in line.lower() for k in ["запрещено", "обязательно", "режим", "предмет"]):
                    system_key_parts.append(line)
            system_content = "\n".join(system_key_parts[:10])

        user_content = prompt
        if len(user_content) > 2000:
            user_content = user_content[:2000] + "..."

        messages = [{"role": "user", "content": user_content}]
        if system_content:
            messages.insert(0, {"role": "system", "content": system_content})

        options = {
            "temperature": 0.7,
            "num_predict": 800,
            "top_p": 0.9,
            "repeat_penalty": 1.1,
        }

        try:
            with OllamaProvider._lock:
                client = self._client(timeout=90.0)
                stream = client.chat(
                    model=self.model,
                    messages=messages,
                    options=options,
                    stream=True,
                )
                for chunk in stream:
                    part = chunk.get("message", {}).get("content", "")
                    if part:
                        yield part
        except Exception as e:
            err = str(e).lower()
            if "502" in err or "connection" in err or "refused" in err:
                raise Exception(
                    f"Ошибка Ollama (стриминг): не удалось подключиться к {self.base_url}. "
                    "Убедитесь, что Ollama запущен (ollama serve)."
                )
            if "timeout" in err:
                raise Exception("Таймаут при стриминге ответа от Ollama.")
            raise Exception(f"Ошибка Ollama (стриминг): {e}")


class AIProviderManager:
    """Менеджер для управления провайдерами ИИ"""
    
    def __init__(self):
        self.providers: Dict[str, AIProvider] = {}
        self._initialize_providers()
    
    def _initialize_providers(self):
        """Инициализирует доступные провайдеры"""
        # YandexGPT
        try:
            yandex = YandexGPTProvider()
            if yandex.is_available():
                self.providers["yandex"] = yandex
        except:
            pass
        
        # GigaChat
        try:
            gigachat = GigaChatProvider()
            if gigachat.is_available():
                self.providers["gigachat"] = gigachat
        except:
            pass
        
        # Ollama (приоритет для локального использования)
        # Добавляем Ollama если он настроен, проверка доступности будет при использовании
        try:
            ollama_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
            ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
            # Если есть настройки Ollama, добавляем провайдер
            # Проверка доступности будет при первом использовании
            ollama = OllamaProvider(base_url=ollama_url, model=ollama_model)
            self.providers["ollama"] = ollama
        except Exception:
            pass  # Провайдер недоступен, пропускаем
    
    def get_provider(self, provider_name: Optional[str] = None) -> AIProvider:
        """Получает провайдера по имени или возвращает первый доступный"""
        if provider_name and provider_name in self.providers:
            return self.providers[provider_name]
        
        # Приоритет: Ollama > GigaChat > YandexGPT
        for name in ["ollama", "gigachat", "yandex"]:
            if name in self.providers:
                return self.providers[name]
        
        raise ValueError("Нет доступных ИИ-провайдеров. Настройте хотя бы один.")
    
    def list_available(self) -> List[str]:
        """Возвращает список доступных провайдеров"""
        return list(self.providers.keys())


# Глобальный экземпляр менеджера
provider_manager = AIProviderManager()
