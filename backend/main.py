from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from schemas import TaskRequest, AIResponse
from ai import ask_ai, ask_ai_stream
from filters import filter_ai_answer
import uvicorn
import logging
import time
import json

logger = logging.getLogger("thinkai")

# Вывод логов по ручке /ask в консоль
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(_h)
    logger.setLevel(logging.INFO)

app = FastAPI(
    title="ThinkAI",
    description="Интеллектуальный ассистент для осознанного обучения",
    version="1.0"
)

# Настройка CORS для подключения frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В продакшене укажите конкретный домен
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get('/')
def index():
    return 'Hello, World!'

@app.get("/health")
def health():
    """Проверка связи: бэкенд запущен и какой URL для Ollama используется."""
    try:
        from ai_providers import provider_manager
        p = provider_manager.get_provider(None)
        ollama_url = getattr(p, "base_url", None)
        return {"status": "ok", "ollama_url": ollama_url or "—"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.get("/ollama-check")
def ollama_check():
    """
    Диагностика: запрос от бэкенда к Ollama.
    Откройте в браузере http://127.0.0.1:8000/ollama-check
    Если status_code не 200, запросы с сайта до Ollama не доходят или Ollama отвечает ошибкой.
    """
    import httpx
    from config import settings
    url = f"{settings.OLLAMA_BASE_URL}/api/tags"
    try:
        with httpx.Client(timeout=10.0) as c:
            r = c.get(url)
        return {
            "ollama_url": url,
            "status_code": r.status_code,
            "ok": r.status_code == 200,
            "body_preview": (r.text or "")[:500] if r.status_code != 200 else "OK (модели получены)",
        }
    except Exception as e:
        return {"ollama_url": url, "status_code": None, "ok": False, "error": str(e)}

@app.post("/ask", response_model=AIResponse)
def ask_thinkai(data: TaskRequest):
    t0 = time.perf_counter()
    logger.info(
        "[ASK] Входящий запрос: subject=%s level=%s mode=%s task_id=%s history_len=%s task_preview=%s",
        data.subject,
        data.level,
        data.mode.value if hasattr(data.mode, "value") else str(data.mode),
        data.task_id,
        len(data.history) if data.history else 0,
        (data.task[:80] + "…") if len(data.task) > 80 else data.task,
    )
    raw_answer = ask_ai(data)
    t1 = time.perf_counter()
    logger.info(
        "[ASK] ask_ai выполнен за %.2f с: task_id=%s hints_remaining=%s",
        t1 - t0,
        raw_answer.get("task_id"),
        raw_answer.get("hints_remaining"),
    )
    safe_answer = filter_ai_answer(raw_answer)
    t2 = time.perf_counter()
    logger.info(
        "[ASK] Ответ готов за %.2f с (всего %.2f с): explanation_len=%s common_mistake_len=%s question_len=%s",
        t2 - t1,
        t2 - t0,
        len(safe_answer.get("explanation", "")),
        len(safe_answer.get("common_mistake", "")),
        len(safe_answer.get("question", "")),
    )
    return safe_answer


def sse_stream(request: TaskRequest):
    """Генератор SSE: data-события с кусками текста, в конце event done с JSON."""
    for kind, payload in ask_ai_stream(request):
        if kind == "chunk":
            # SSE: строки в data экранируем (переносы -> \ndata: )
            text = payload.replace("\r\n", "\n").replace("\n", "\ndata: ")
            yield f"data: {text}\n\n"
        else:
            # done
            yield f"event: done\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@app.post("/ask/stream")
def ask_thinkai_stream(data: TaskRequest):
    """Стриминг ответа ИИ по кускам (Server-Sent Events)."""
    logger.info(
        "[ASK/stream] subject=%s level=%s mode=%s task_preview=%s",
        data.subject,
        data.level,
        data.mode.value if hasattr(data.mode, "value") else str(data.mode),
        (data.task[:60] + "…") if len(data.task) > 60 else data.task,
    )
    return StreamingResponse(
        sse_stream(data),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/providers")
def list_providers():
    """Возвращает список доступных ИИ-провайдеров"""
    try:
        from ai_providers import provider_manager
        provider = provider_manager.get_provider()
        return {
            "available": provider_manager.list_available(),
            "current": provider.__class__.__name__
        }
    except Exception as e:
        return {
            "available": [],
            "current": None,
            "error": str(e)
        }


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=False  # Отключаем reload для избежания проблем на Windows
    )
