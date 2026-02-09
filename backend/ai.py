"""
Модуль для работы с ИИ через провайдеры
"""
import json
import re
import time
import logging
from typing import Iterator, Tuple, Union
from ai_providers import provider_manager
from prompts import prompt_builder
from history_manager import history_manager
from schemas import TaskRequest
from config import settings

logger = logging.getLogger("thinkai")


def parse_ai_response(text: str) -> dict:
    """
    Парсит ответ ИИ и извлекает explanation, common_mistake, question
    Улучшенный парсер для более точного извлечения структурированных ответов
    """
    text = text.strip()
    
    # Пытаемся найти структурированный ответ (JSON)
    json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
    if json_match:
        try:
            parsed = json.loads(json_match.group())
            if all(key in parsed for key in ["explanation", "common_mistake", "question"]):
                return parsed
        except:
            pass
    
    # Пытаемся найти части по нумерации или маркерам
    # Формат: 1. ОБЪЯСНЕНИЕ ... 2. ТИПИЧНАЯ ОШИБКА ... 3. ВОПРОС ...
    parts = re.split(r'\n\s*(?:[0-9]+\.|[-*]|ОБЪЯСНЕНИЕ|ТИПИЧНАЯ|ВОПРОС)', text, flags=re.IGNORECASE)
    
    explanation = ""
    common_mistake = ""
    question = ""
    
    # Ищем по ключевым словам
    explanation_patterns = [
        r'(?:объяснение|explanation|объясни)[:：]?\s*(.+?)(?=\n\s*(?:типичная|common|вопрос|question|2\.|3\.)|$)',
        r'1\.\s*(.+?)(?=\n\s*(?:2\.|типичная|common)|$)',
    ]
    
    mistake_patterns = [
        r'(?:типичная ошибка|common mistake|ошибка)[:：]?\s*(.+?)(?=\n\s*(?:вопрос|question|3\.)|$)',
        r'2\.\s*(.+?)(?=\n\s*(?:3\.|вопрос|question)|$)',
    ]
    
    question_patterns = [
        r'(?:вопрос|question)[:：]?\s*(.+?)$',
        r'3\.\s*(.+?)$',
    ]
    
    # Ищем explanation
    for pattern in explanation_patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            explanation = match.group(1).strip()
            # Очищаем от лишних символов
            explanation = re.sub(r'^[-*•]\s*', '', explanation)
            break
    
    # Ищем common_mistake
    for pattern in mistake_patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            common_mistake = match.group(1).strip()
            common_mistake = re.sub(r'^[-*•]\s*', '', common_mistake)
            break
    
    # Ищем question
    for pattern in question_patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            question = match.group(1).strip()
            question = re.sub(r'^[-*•]\s*', '', question)
            break
    
    # Если не нашли структурированные части, разбиваем текст умнее
    if not explanation:
        # Берем первые абзацы до упоминания ошибки или вопроса
        sentences = re.split(r'[.!?]+', text)
        # Берем первые 3-5 предложений
        explanation_sentences = []
        for s in sentences[:5]:
            s = s.strip()
            if s and len(s) > 10:  # Минимальная длина предложения
                explanation_sentences.append(s)
                if len(' '.join(explanation_sentences)) > 150:  # Достаточно длинное объяснение
                    break
        explanation = '. '.join(explanation_sentences)
        if explanation:
            explanation += '.'
    
    if not common_mistake:
        # Ищем фразы про ошибки в тексте
        mistake_patterns_text = [
            r'(?:часто|обычно|типично|нередко).+?(?:ошибка|неправильно|неверно|путают)[^.!?]*[.!?]',
            r'не стоит[^.!?]*[.!?]',
            r'важно не[^.!?]*[.!?]',
            r'не нужно[^.!?]*[.!?]',
        ]
        for pattern in mistake_patterns_text:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                common_mistake = match.group(0).strip()
                break
    
    if not question:
        # Ищем вопросы в тексте
        questions = re.findall(r'[А-ЯЁ][^.!?]*\?', text)
        if questions:
            question = questions[-1].strip()
        else:
            # Ищем фразы, которые можно превратить в вопрос
            question_phrases = [
                r'подумай[^.!?]*[.!?]',
                r'попробуй[^.!?]*[.!?]',
                r'что[^.!?]*[.!?]',
            ]
            for pattern in question_phrases:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    phrase = match.group(0).strip()
                    # Превращаем в вопрос
                    if not phrase.endswith('?'):
                        question = phrase.rstrip('.!') + '?'
                    else:
                        question = phrase
                    break
    
    # Очищаем от лишних пробелов и переносов
    explanation = re.sub(r'\s+', ' ', explanation).strip()
    common_mistake = re.sub(r'\s+', ' ', common_mistake).strip()
    question = re.sub(r'\s+', ' ', question).strip()
    
    return {
        "explanation": explanation or "Давай разберёмся с этой задачей.",
        "common_mistake": common_mistake or "Подумай внимательно над каждым шагом.",
        "question": question or "С чего бы ты начал(а)?"
    }


def ask_ai(data: TaskRequest) -> dict:
    """
    Основная функция для запроса к ИИ
    """
    mode_value = data.mode.value if hasattr(data.mode, "value") else str(data.mode)

    # Получаем или создаем ID задачи
    task_id = history_manager.get_or_create_task_id(
        data.task,
        data.subject,
        data.task_id,
    )
    logger.info("[ASK] task_id=%s mode=%s", task_id, mode_value)

    # Проверяем лимит подсказок для режима hint
    if mode_value == "hint":
        if not history_manager.can_use_hint(task_id):
            logger.info("[ASK] Лимит подсказок исчерпан для task_id=%s", task_id)
            return {
                "explanation": "Ты использовал(а) все доступные подсказки для этой задачи.",
                "common_mistake": "Попробуй подумать самостоятельно или используй режим 'Объяснение'.",
                "question": "Что ты уже понял(а) из задачи?",
                "hints_remaining": 0,
                "task_id": task_id,
            }
        history_manager.increment_hint_count(task_id)
        logger.info(
            "[ASK] Подсказка использована: task_id=%s hints_remaining=%s",
            task_id,
            history_manager.get_hints_remaining(task_id),
        )

    # Получаем историю диалога
    history = []
    if settings.ENABLE_HISTORY:
        # Используем историю из запроса, если она есть, иначе берем из менеджера
        if data.history:
            history = data.history
        else:
            history = history_manager.get_history(task_id)
        # Добавляем текущий запрос в историю
        history_manager.add_message(task_id, "user", data.task)
    logger.info("[ASK] history: messages=%s", len(history) + 1)

    # Строим промпты
    system_prompt = prompt_builder.build_system_prompt(data.subject, data.level)
    user_prompt = prompt_builder.build_user_prompt(data, history)
    logger.info("[ASK] Промпты: system_len=%s user_len=%s", len(system_prompt), len(user_prompt))

    try:
        provider_name = settings.AI_PROVIDER if settings.AI_PROVIDER != "auto" else None
        provider = provider_manager.get_provider(provider_name)
        ollama_url = getattr(provider, "base_url", None)
        model = getattr(provider, "model", "N/A")
        logger.info(
            "[ASK] Провайдер: %s base_url=%s model=%s",
            provider.__class__.__name__,
            ollama_url or "—",
            model,
        )

        t0 = time.perf_counter()
        raw_response = provider.generate(
            prompt=user_prompt,
            system_prompt=system_prompt,
        )
        elapsed = time.perf_counter() - t0
        logger.info(
            "[ASK] ИИ ответил за %.2f с: response_len=%s preview=%s",
            elapsed,
            len(raw_response),
            (raw_response[:150] + "…") if len(raw_response) > 150 else raw_response,
        )

        parsed_response = parse_ai_response(raw_response)
        logger.info(
            "[ASK] Распарсено: explanation=%s common_mistake=%s question=%s",
            len(parsed_response["explanation"]),
            len(parsed_response["common_mistake"]),
            len(parsed_response["question"]),
        )

        if settings.ENABLE_HISTORY:
            response_text = f"{parsed_response['explanation']} {parsed_response['question']}"
            history_manager.add_message(task_id, "assistant", response_text)

        parsed_response["hints_remaining"] = history_manager.get_hints_remaining(task_id)
        parsed_response["task_id"] = task_id
        return parsed_response

    except Exception as e:
        error_msg = str(e)
        logger.exception(
            "[ASK] Ошибка ИИ: %s task_id=%s mode=%s",
            error_msg,
            task_id,
            mode_value,
        )

        if mode_value == "hint":
            history_manager.hint_counts[task_id] = max(
                0, history_manager.get_hint_count(task_id) - 1
            )

        if "502" in error_msg or "не загружена" in error_msg.lower():
            hint_text = "Перезапустите Ollama или выполните: ollama pull " + getattr(
                settings, "OLLAMA_MODEL", "gemma3:4b"
            )
        elif "Таймаут" in error_msg or "timeout" in error_msg.lower():
            hint_text = "Модель отвечает слишком долго. Попробуйте позже или используйте более лёгкую модель (например llama3.2:3b)."
        else:
            hint_text = "Проверьте, что Ollama запущен (ollama serve) и модель установлена (ollama list)."

        return {
            "explanation": "Сервис ИИ временно недоступен. Сейчас вы видите это сообщение вместо ответа модели.",
            "common_mistake": hint_text,
            "question": "После исправления подключения к Ollama отправьте запрос ещё раз.",
            "hints_remaining": history_manager.get_hints_remaining(task_id),
            "task_id": task_id,
        }


def ask_ai_stream(data: TaskRequest) -> Iterator[Tuple[str, Union[str, dict]]]:
    """
    Стримит ответ ИИ: выдаёт ("chunk", text) по кускам, в конце ("done", {...}).
    Если провайдер не поддерживает стриминг (не Ollama), отдаёт весь ответ одним куском.
    """
    mode_value = data.mode.value if hasattr(data.mode, "value") else str(data.mode)
    task_id = history_manager.get_or_create_task_id(
        data.task,
        data.subject,
        data.task_id,
    )

    if mode_value == "hint":
        if not history_manager.can_use_hint(task_id):
            yield ("done", {
                "explanation": "Ты использовал(а) все доступные подсказки для этой задачи.",
                "common_mistake": "Попробуй подумать самостоятельно или используй режим 'Объяснение'.",
                "question": "Что ты уже понял(а) из задачи?",
                "hints_remaining": 0,
                "task_id": task_id,
            })
            return
        history_manager.increment_hint_count(task_id)

    history = []
    if settings.ENABLE_HISTORY:
        history = data.history or history_manager.get_history(task_id)
        history_manager.add_message(task_id, "user", data.task)

    system_prompt = prompt_builder.build_system_prompt(data.subject, data.level)
    user_prompt = prompt_builder.build_user_prompt(data, history)

    try:
        provider_name = settings.AI_PROVIDER if settings.AI_PROVIDER != "auto" else None
        provider = provider_manager.get_provider(provider_name)

        if hasattr(provider, "generate_stream"):
            full_text = []
            for chunk in provider.generate_stream(
                prompt=user_prompt,
                system_prompt=system_prompt,
            ):
                full_text.append(chunk)
                yield ("chunk", chunk)

            raw_response = "".join(full_text)
        else:
            raw_response = provider.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
            yield ("chunk", raw_response)

        parsed = parse_ai_response(raw_response)
        if settings.ENABLE_HISTORY:
            response_text = f"{parsed['explanation']} {parsed['question']}"
            history_manager.add_message(task_id, "assistant", response_text)

        parsed["hints_remaining"] = history_manager.get_hints_remaining(task_id)
        parsed["task_id"] = task_id
        yield ("done", parsed)

    except Exception as e:
        logger.exception("[ASK] Ошибка ИИ (стриминг): %s", e)
        if mode_value == "hint":
            history_manager.hint_counts[task_id] = max(
                0, history_manager.get_hint_count(task_id) - 1
            )
        error_msg = str(e)
        if "502" in error_msg or "не загружена" in error_msg.lower():
            hint_text = "Перезапустите Ollama или выполните: ollama pull " + getattr(
                settings, "OLLAMA_MODEL", "gemma3:4b"
            )
        elif "Таймаут" in error_msg or "timeout" in error_msg.lower():
            hint_text = "Модель отвечает слишком долго. Попробуйте позже или более лёгкую модель."
        else:
            hint_text = "Проверьте, что Ollama запущен (ollama serve) и модель установлена (ollama list)."
        yield ("done", {
            "explanation": "Сервис ИИ временно недоступен.",
            "common_mistake": hint_text,
            "question": "После исправления отправьте запрос ещё раз.",
            "hints_remaining": history_manager.get_hints_remaining(task_id),
            "task_id": task_id,
        })