import logging

from openai import OpenAI
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, filters, ContextTypes

from src import OPENAI_API_KEY, ASSISTANT_ID, TELEGRAM_TOKEN

# --- Инициализация клиентов ---
client = OpenAI(api_key=OPENAI_API_KEY)

# --- Логирование ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
user_threads = {}

# --- Приветственное сообщение ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Обработчик команды /start — отправляет приветственное сообщение
    await update.message.reply_text(
        "👋 Привет! Я бот, анализирующий отзывы.\n"
        "Отправь отзыв клиента, я передам его ассистенту OpenAI."
    )
    
# --- Основная логика ---
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_message = update.message.text
    user_id = update.message.from_user.id

    status_msg = await update.message.reply_text("Обрабатываю запрос...")

    try:
        # --- Работа с потоками OpenAI ---
        if user_id in user_threads:
            thread_id = user_threads[user_id]
        else:
            thread = client.beta.threads.create()
            thread_id = thread.id
            user_threads[user_id] = thread_id

        # Отправляем сообщение пользователя в созданный поток OpenAI
        client.beta.threads.messages.create(
            thread_id=thread_id,
            role="user",
            content=user_message
        )

        # Запускаем ассистента для обработки потока
        run = client.beta.threads.runs.create(
            thread_id=thread_id,
            assistant_id=ASSISTANT_ID
        )

        # Ожидаем завершения обработки (пока статус - в очереди или выполняется)
        while run.status in ("queued", "in_progress"):
            run = client.beta.threads.runs.retrieve(
                thread_id=thread_id,
                run_id=run.id
            )

        # Получаем список всех сообщений в потоке
        messages = client.beta.threads.messages.list(thread_id=thread_id)

        # Извлекаем ответы ассистента из сообщений потока
        response_texts = [
            msg.content[0].text.value
            for msg in messages.data
            if msg.role == "assistant"
        ]

        response = response_texts[0] if response_texts else "Нет ответа от ассистента."

        await status_msg.edit_text(response)
        
    except Exception as e:
        logger.error(e)
        await update.message.reply_text("Ошибка при обработке запроса. Попробуйте позже.")

# --- Запуск бота ---
def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))  
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))  

    print("✅ Бот запущен!")
    app.run_polling()

if __name__ == "__main__":
    main()
