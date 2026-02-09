// Хранилище для task_id и истории
let currentTaskId = null;
let taskHistory = [];

// URL бэкенда — запросы с сайта идут сюда
const BACKEND_URL = "http://127.0.0.1:8000";

// Проверка связи с бэкендом при загрузке страницы (таймаут 5 сек)
function setBackendStatus(text, isError) {
  const el = document.getElementById("backend-status");
  if (el) {
    el.textContent = text;
    el.style.color = isError ? "#ffb3b3" : "rgba(255,255,255,0.95)";
  }
}

async function checkBackend() {
  const timeoutMs = 5000;
  try {
    const controller = new AbortController();
    const t = setTimeout(() => controller.abort(), timeoutMs);
    const r = await fetch(BACKEND_URL + "/health", { method: "GET", signal: controller.signal });
    clearTimeout(t);
    const data = await r.json().catch(() => ({}));
    if (r.ok && data.status === "ok") {
      setBackendStatus("Бэкенд: подключён (Ollama: " + (data.ollama_url || "—") + ")", false);
    } else {
      setBackendStatus("Бэкенд: ошибка — " + (data.message || r.status), true);
    }
  } catch (e) {
    if (e.name === "AbortError") {
      setBackendStatus("Бэкенд: нет ответа за 5 сек. Запустите backend на порту 8000.", true);
    } else {
      setBackendStatus("Бэкенд: нет связи. Запустите: cd backend && python main.py (порт 8000)", true);
    }
    console.error("Backend check failed:", e);
  }
}
document.addEventListener("DOMContentLoaded", checkBackend);

async function send(mode) {
  console.log('Функция send вызвана с режимом:', mode);
  
  const taskInput = document.getElementById("task");
  const task = taskInput.value.trim();
  
  if (!task) {
    // Показываем красивое сообщение об ошибке
    showInputError(taskInput);
    return;
  }
  
  // Убираем ошибку, если она была
  clearInputError(taskInput);

  console.log('Отправка запроса (stream):', BACKEND_URL + '/ask/stream', { mode, task });
  addMessage(task, "user");
  taskHistory.push({ role: "user", content: task });

  const requestData = {
    subject: document.getElementById("subject").value,
    level: document.getElementById("level").value,
    mode: mode,
    task: task,
    task_id: currentTaskId,
    history: taskHistory.slice(-5)
  };

  // Контейнер для стриминга: показываем ответ по мере поступления
  const streamContainer = addMessage("...", "ai");

  try {
    const response = await fetch(BACKEND_URL + "/ask/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(requestData)
    });

    if (!response.ok) {
      const body = await response.text();
      throw new Error(`Ошибка сервера: ${response.status}. ${body.slice(0, 200)}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let currentEvent = "";
    let lastWasData = false;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (line.startsWith("event: ")) {
          currentEvent = line.slice(7).trim();
          lastWasData = false;
        } else if (line === "" || line === "\r") {
          lastWasData = false;
        } else if (line.startsWith("data: ")) {
          const data = line.slice(6);
          if (currentEvent === "done") {
            try {
              const payload = JSON.parse(data);
              if (payload.task_id) currentTaskId = payload.task_id;
              taskHistory.push({
                role: "assistant",
                content: (payload.explanation || "") + " " + (payload.question || "")
              });
              let hintsInfo = "";
              if (payload.hints_remaining !== undefined) {
                hintsInfo = `<br><small style="opacity: 0.7;">Осталось подсказок: ${payload.hints_remaining}</small>`;
              }
              streamContainer.innerHTML =
                `💡 ${escapeHtml(payload.explanation || "")}<br>⚠️ ${escapeHtml(payload.common_mistake || "")}<br>❓ ${escapeHtml(payload.question || "")}${hintsInfo}`;
            } catch (_) {}
          } else {
            if (streamContainer.textContent === "...") streamContainer.textContent = "";
            if (lastWasData) streamContainer.textContent += "\n";
            streamContainer.textContent += data;
            lastWasData = true;
            scrollChatToBottom();
          }
        }
      }
    }
    // Остаток в buffer
    if (buffer.length) {
      const lines = buffer.split("\n");
      for (const line of lines) {
        if (line.startsWith("event: ")) {
          currentEvent = line.slice(7).trim();
          lastWasData = false;
        } else if (line === "" || line === "\r") {
          lastWasData = false;
        } else if (line.startsWith("data: ")) {
          const data = line.slice(6);
          if (currentEvent === "done") {
            try {
              const payload = JSON.parse(data);
              if (payload.task_id) currentTaskId = payload.task_id;
              taskHistory.push({
                role: "assistant",
                content: (payload.explanation || "") + " " + (payload.question || "")
              });
              let hintsInfo = payload.hints_remaining !== undefined
                ? `<br><small style="opacity: 0.7;">Осталось подсказок: ${payload.hints_remaining}</small>` : "";
              streamContainer.innerHTML =
                `💡 ${escapeHtml(payload.explanation || "")}<br>⚠️ ${escapeHtml(payload.common_mistake || "")}<br>❓ ${escapeHtml(payload.question || "")}${hintsInfo}`;
            } catch (_) {}
          } else {
            if (streamContainer.textContent === "...") streamContainer.textContent = "";
            if (lastWasData) streamContainer.textContent += "\n";
            streamContainer.textContent += data;
            lastWasData = true;
            scrollChatToBottom();
          }
        }
      }
    }
  } catch (error) {
    console.error('Ошибка при отправке запроса:', error);
    streamContainer.textContent = "";
    let errorMsg = 'Произошла ошибка при обработке запроса. ';
    if (error.message.includes('Failed to fetch') || error.message.includes('NetworkError')) {
      errorMsg += 'Не удалось подключиться к серверу. Убедитесь, что backend запущен на http://127.0.0.1:8000';
    } else {
      errorMsg += error.message;
    }
    streamContainer.innerHTML = errorMsg;
  }

  document.getElementById("task").value = "";
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function scrollChatToBottom() {
  const chat = document.getElementById("chat");
  if (chat) chat.scrollTop = chat.scrollHeight;
}

function addMessage(text, type) {
  const chat = document.getElementById("chat");
  const div = document.createElement("div");
  div.className = `message ${type}-message`;
  div.innerHTML = text;
  chat.appendChild(div);
  
  // Прокручиваем чат вниз
  chat.scrollTop = chat.scrollHeight;
  
  // Возвращаем элемент для возможности удаления (для индикатора загрузки)
  return div;
}

function removeMessage(element) {
  if (element && element.parentNode) {
    element.parentNode.removeChild(element);
  }
}

function showInputError(inputElement) {
  // Убираем предыдущую ошибку, если есть
  clearInputError(inputElement);
  
  // Добавляем класс ошибки к полю ввода
  inputElement.classList.add('input-error');
  
  // Создаем красивое сообщение об ошибке
  const errorMessage = document.createElement('div');
  errorMessage.className = 'input-error-message';
  errorMessage.innerHTML = '✏️ Введите задачу в поле выше';
  
  // Вставляем сообщение после поля ввода
  inputElement.parentNode.insertBefore(errorMessage, inputElement.nextSibling);
  
  // Фокусируемся на поле ввода
  inputElement.focus();
  
  // Убираем ошибку через 3 секунды или при начале ввода
  const removeError = () => {
    clearInputError(inputElement);
    inputElement.removeEventListener('input', removeError);
    inputElement.removeEventListener('focus', removeError);
  };
  
  setTimeout(removeError, 3000);
  inputElement.addEventListener('input', removeError);
  inputElement.addEventListener('focus', removeError);
}

function clearInputError(inputElement) {
  inputElement.classList.remove('input-error');
  const errorMsg = inputElement.parentNode.querySelector('.input-error-message');
  if (errorMsg) {
    errorMsg.remove();
  }
}