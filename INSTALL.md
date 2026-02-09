# Инструкция по установке и запуску ThinkAI

## Шаг 1: Установка зависимостей Python

Откройте терминал в папке `backend` и выполните:

```bash
cd backend
pip install -r requirements.txt
```

Или установите вручную:
```bash
pip install fastapi uvicorn pydantic httpx python-dotenv
```

## Шаг 2: Настройка ИИ-провайдера (выберите один вариант)

### Вариант А: Ollama (РЕКОМЕНДУЕТСЯ - самый простой)

1. **Скачайте и установите Ollama:**
   - Windows: https://ollama.ai/download (скачайте установщик)
   - Или через PowerShell: `winget install Ollama.Ollama`

2. **Запустите Ollama:**
   - После установки Ollama запустится автоматически
   - Или вручную: откройте терминал и выполните `ollama serve`

3. **Установите модель:**
   ```bash
   ollama pull llama3.2:3b
   ```
   Это займет несколько минут (скачается ~2GB)

4. **Создайте файл `.env` в папке `backend/`:**
   ```
   OLLAMA_BASE_URL=http://localhost:11434
   OLLAMA_MODEL=llama3.2:3b
   AI_PROVIDER=ollama
   MAX_HINTS_PER_TASK=3
   ```

### Вариант Б: GigaChat (если нужен облачный провайдер)

1. Зарегистрируйтесь на https://developers.sber.ru/gigachat
2. Получите API ключ
3. Создайте файл `.env` в папке `backend/`:
   ```
   GIGACHAT_API_KEY=ваш_ключ_здесь
   AI_PROVIDER=gigachat
   MAX_HINTS_PER_TASK=3
   ```

### Вариант В: YandexGPT

1. Зарегистрируйтесь в Яндекс Cloud
2. Создайте каталог и получите API ключ и Folder ID
3. Создайте файл `.env` в папке `backend/`:
   ```
   YANDEX_API_KEY=ваш_ключ
   YANDEX_FOLDER_ID=ваш_folder_id
   AI_PROVIDER=yandex
   MAX_HINTS_PER_TASK=3
   ```

## Шаг 3: Запуск Backend

Откройте терминал в папке `backend`:

```bash
cd backend
python main.py
```

Вы должны увидеть:
```
INFO:     Started server process [XXXX]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000
```

**Важно:** Оставьте этот терминал открытым!

## Шаг 4: Проверка Backend

Откройте в браузере: http://127.0.0.1:8000/providers

Должен вернуться JSON с доступными провайдерами, например:
```json
{
  "available": ["ollama"],
  "current": "OllamaProvider"
}
```

Если видите ошибку - проверьте, что:
- Ollama запущен (`ollama serve`)
- Модель установлена (`ollama pull llama3.2:3b`)
- Файл `.env` создан правильно

## Шаг 5: Запуск Frontend

### Способ 1: Через VS Code (Go Live)
1. Откройте файл `frontend/index.html` в VS Code
2. Нажмите правой кнопкой на файл → "Open with Live Server"
3. Или используйте расширение "Live Server"

### Способ 2: Прямо в браузере
1. Откройте файл `frontend/index.html` в браузере
2. Двойной клик по файлу или перетащите в браузер

### Способ 3: Через Python HTTP сервер
```bash
cd frontend
python -m http.server 5500
```
Затем откройте: http://localhost:5500

## Шаг 6: Проверка работы

1. В frontend выберите предмет (Математика/Физика)
2. Выберите уровень (Базовый/Обычный/Углублённый)
3. Введите задачу, например: "Реши уравнение 2x + 5 = 13"
4. Нажмите кнопку 💡 (Объяснить)

Должен прийти ответ от ИИ с объяснением!

## Возможные проблемы и решения

### Проблема: "ModuleNotFoundError: No module named 'httpx'"
**Решение:** Установите зависимости:
```bash
pip install -r requirements.txt
```

### Проблема: "Ollama недоступен"
**Решение:**
1. Проверьте, что Ollama запущен: `ollama serve`
2. Проверьте модель: `ollama list` (должна быть llama3.2:3b)
3. Если модели нет: `ollama pull llama3.2:3b`

### Проблема: "Нет доступных ИИ-провайдеров"
**Решение:**
1. Проверьте файл `.env` в папке `backend/`
2. Убедитесь, что Ollama запущен
3. Проверьте переменные окружения

### Проблема: Frontend не подключается к backend
**Решение:**
1. Убедитесь, что backend запущен на http://127.0.0.1:8000
2. Откройте консоль браузера (F12) и проверьте ошибки
3. Проверьте CORS настройки в `main.py`

### Проблема: ИИ дает готовые ответы
**Решение:**
1. Проверьте фильтры в `filters.py`
2. Убедитесь, что `ENABLE_FILTERS = True` в `config.py`
3. Проверьте промпты в `prompts.py`

## Структура проекта

```
ThinkAI/
├── backend/
│   ├── main.py              # FastAPI приложение
│   ├── ai.py                # Основная логика ИИ
│   ├── ai_providers.py      # Провайдеры ИИ
│   ├── prompts.py           # Система промптов
│   ├── filters.py           # Фильтры ответов
│   ├── history_manager.py   # История диалогов
│   ├── schemas.py           # Модели данных
│   ├── config.py            # Конфигурация
│   ├── requirements.txt     # Зависимости
│   └── .env                 # Переменные окружения (создайте сами)
├── frontend/
│   ├── index.html           # Главная страница
│   ├── script.js            # JavaScript логика
│   └── style.css            # Стили
└── INSTALL.md               # Эта инструкция
```

## Готово! 🎉

Теперь все должно работать. Если возникли проблемы - проверьте логи в терминале backend и консоль браузера (F12).
