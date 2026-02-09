# Быстрый старт ThinkAI

## 1. Установка зависимостей

```bash
cd backend
pip install -r requirements.txt
```

## 2. Настройка Ollama (рекомендуется)

### Установка Ollama:
- Windows: скачайте с https://ollama.ai
- Linux/Mac: `curl -fsSL https://ollama.ai/install.sh | sh`

### Запуск и установка модели:
```bash
# Запустите Ollama (в отдельном терминале)
ollama serve

# Установите модель (в другом терминале)
ollama pull llama3.2:3b
```

### Создайте файл `.env` в папке `backend/`:
```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
AI_PROVIDER=ollama
MAX_HINTS_PER_TASK=3
```

## 3. Запуск backend

```bash
cd backend
python main.py
```

Backend запустится на http://127.0.0.1:8000

## 4. Проверка работы

Откройте в браузере: http://127.0.0.1:8000/providers

Должен вернуться список доступных провайдеров.

## 5. Запуск frontend

Откройте `frontend/index.html` в браузере или используйте Go Live в VS Code.

## Готово! 🎉

Теперь вы можете:
- Задавать вопросы по математике и физике
- Получать объяснения, подсказки и проверку решений
- Использовать до 3 подсказок на задачу
- Видеть историю диалога

## Альтернативные провайдеры

См. `README_AI_SETUP.md` для настройки GigaChat или YandexGPT.
