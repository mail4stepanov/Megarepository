import os
import logging
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
import requests

# Configuration
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OLLAMA_API = os.getenv("OLLAMA_API", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "phi3:mini")

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я NanoClaw — лёгкий помощник для управления задачами и генерации кода.\n"
        "Команды:\n"
        "/new_task <текст> — добавить задачу\n"
        "/tasks — показать открытые задачи\n"
        "/code <язык> <запрос> — сгенерировать фрагмент кода\n"
        "/summary — дайджест последних задач"
    )

# In-memory task storage (for demo; replace with SQLite/Redis for persistence)
tasks = []

async def new_task(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Укажите описание задачи: /new_task <текст>")
        return
    task_text = " ".join(context.args)
    task_id = len(tasks) + 1
    tasks.append({"id": task_id, "text": task_text, "done": False})
    await update.message.reply_text(f"Задача #{task_id} добавлена: {task_text}")

async def tasks_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not tasks:
        await update.message.reply_text("Список задач пуст.")
        return
    msg = "\n".join([f"#{t['id']}: {'[x]' if t['done'] else '[ ]'} {t['text']}" for t in tasks])
    await update.message.reply_text(f"Текущие задачи:\n{msg}")

async def code_gen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) < 2:
        await update.message.reply_text("Укажите язык и запрос: /code <язык> <запрос>")
        return
    lang = context.args[0]
    prompt = " ".join(context.args[1:])
    # Build a minimal prompt for the LLM
    full_prompt = f"""# {lang}
# Task: {prompt}
"""
    # Call local Ollama API
    try:
        resp = requests.post(OLLAMA_API, json={
            "model": OLLAMA_MODEL,
            "prompt": full_prompt,
            "stream": False,
            "options": {"num_predict": 150, "temperature": 0.2}
        }, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        generated = data.get("response", "").strip()
        # Remove the prompt echo if present
        if generated.startswith(full_prompt):
            generated = generated[len(full_prompt):].strip()
        await update.message.reply_text(f"```{lang}\n{generated}\n```")
    except Exception as e:
        logging.error(f"LLM error: {e}")
        await update.message.reply_text("Не удалось получить ответ от локальной модели. Убедитесь, что Ollama запущен и модель доступна.")

async def summary(update: Update, context: ContextTypes.DEFAULT_TYPE):
    recent = tasks[-5:] if tasks else []
    if not recent:
        await update.message.reply_text("Нет задач для дайджеста.")
        return
    lines = []
    for t in recent:
        lines.append(f"#{t['id']}: {'[x]' if t['done'] else '[ ]'} {t['text']}")
    await update.message.reply_text("Последние задачи:\n" + "\n".join(lines))

def main():
    if not TELEGRAM_TOKEN:
        raise RuntimeError("Set TELEGRAM_TOKEN environment variable")
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("new_task", new_task))
    app.add_handler(CommandHandler("tasks", tasks_list))
    app.add_handler(CommandHandler("code", code_gen))
    app.add_handler(CommandHandler("summary", summary))
    print("NanoClaw bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
