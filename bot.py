import os
import logging
import tempfile
from typing import Dict, List
from pathlib import Path

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from dotenv import load_dotenv

from config import (
    MAX_FILES_PER_USER,
    MAX_PARTICIPANTS_FOR_LIST,
    SUPPORTED_FORMATS,
    MAX_FILE_SIZE_MB,
)
from participant_extractor import ParticipantExtractor
from excel_generator import ExcelGenerator
from utils import (
    validate_file_format,
    safe_delete_file,
    format_file_size,
    get_file_extension,
)

load_dotenv()

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

user_sessions: Dict[int, Dict[str, any]] = {}
processing_tasks: Dict[int, any] = {}


def get_user_session(user_id: int) -> Dict[str, any]:
    if user_id not in user_sessions:
        user_sessions[user_id] = {
            'files': [],
            'file_count': 0,
            'processing': False,
        }
    return user_sessions[user_id]


def clear_user_session(user_id: int):
    if user_id in processing_tasks:
        processing_tasks[user_id].cancel()
        del processing_tasks[user_id]

    if user_id in user_sessions:
        session = user_sessions[user_id]
        for file_path in session['files']:
            safe_delete_file(file_path)
        del user_sessions[user_id]


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_message = (
        "👋 Добро пожаловать в бот!\n\n"
        "Бот извлекает список участников из экспорта истории чата Telegram.\n\n"
        "📋 <b>Как пользоваться:</b>\n"
        "1. Экспортируйте историю чата в Telegram (Настройки → Данные и хранилище → Экспорт истории чата)\n"
        "2. Отправьте экспортированные файлы этому боту (формат JSON или HTML)\n"
        "3. Можно отправить до 10 файлов за раз\n"
        "4. Бот обработает их и пришлет результат\n\n"
        "📊 <b>Результат:</b>\n"
        f"• Меньше {MAX_PARTICIPANTS_FOR_LIST} участников — список в чате\n"
        f"• {MAX_PARTICIPANTS_FOR_LIST} и больше — Excel-файл\n\n"
        "🔒 <b>Приватность:</b>\n"
        "Файлы обрабатываются сразу и не сохраняются на сервере.\n\n"
        "Отправьте файлы истории чата, чтобы начать!"
    )
    await update.message.reply_text(welcome_message, parse_mode='HTML')


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_message = (
        "📖 <b>Команды бота:</b>\n\n"
        "/start — начать работу с ботом\n"
        "/help — показать эту справку\n"
        "/cancel — отменить текущую загрузку файлов\n"
        "/process — запустить обработку загруженных файлов вручную\n\n"
        "<b>Форматы:</b> JSON, HTML\n"
        f"<b>Макс. файлов:</b> {MAX_FILES_PER_USER}\n"
        f"<b>Макс. размер файла:</b> {MAX_FILE_SIZE_MB} МБ\n\n"
        "Просто отправьте файлы истории чата для обработки!"
    )
    await update.message.reply_text(help_message, parse_mode='HTML')


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    clear_user_session(user_id)
    await update.message.reply_text(
        "✅ Сессия отменена. Все загруженные файлы удалены.\n"
        "Можно начать заново, отправив новые файлы."
    )


async def process_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    session = user_sessions.get(user_id)

    if not session or not session['files']:
        await update.message.reply_text(
            "❌ Файлы не загружены. Сначала отправьте файлы истории чата."
        )
        return

    if session.get('processing', False):
        await update.message.reply_text(
            "⏳ Файлы уже обрабатываются. Подождите..."
        )
        return

    session['processing'] = True
    await process_files(update, context, user_id)


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    session = get_user_session(user_id)

    document = update.message.document

    if not document:
        await update.message.reply_text("❌ Отправьте файл.")
        return

    if session['file_count'] >= MAX_FILES_PER_USER:
        await update.message.reply_text(
            f"❌ Достигнут лимит файлов ({MAX_FILES_PER_USER}).\n"
            "Используйте /cancel для новой сессии или дождитесь окончания обработки."
        )
        return

    filename = document.file_name or ""
    if not validate_file_format(filename, SUPPORTED_FORMATS):
        await update.message.reply_text(
            f"❌ Неподдерживаемый формат. Отправьте файлы JSON или HTML.\n"
            f"Поддерживаются: {', '.join(SUPPORTED_FORMATS)}"
        )
        return

    file_size_mb = document.file_size / (1024 * 1024) if document.file_size else 0
    if file_size_mb > MAX_FILE_SIZE_MB:
        await update.message.reply_text(
            f"❌ Файл слишком большой ({format_file_size(document.file_size)}).\n"
            f"Максимум: {MAX_FILE_SIZE_MB} МБ"
        )
        return

    try:
        status_msg = await update.message.reply_text(
            f"📥 Загрузка файла {session['file_count'] + 1}/{MAX_FILES_PER_USER}..."
        )

        file = await context.bot.get_file(document.file_id)

        ext = get_file_extension(filename)
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=ext)
        temp_path = temp_file.name
        temp_file.close()

        await file.download_to_drive(temp_path)

        session['files'].append(temp_path)
        session['file_count'] += 1

        await status_msg.edit_text(
            f"✅ Файл {session['file_count']}/{MAX_FILES_PER_USER} получен: {filename}\n"
            f"Отправьте ещё файлы или подождите — начнётся обработка..."
        )

        if user_id in processing_tasks:
            processing_tasks[user_id].cancel()

        import asyncio

        async def delayed_process():
            await asyncio.sleep(5)
            if user_id in user_sessions:
                current_session = user_sessions[user_id]
                if not current_session.get('processing', False) and current_session['files']:
                    current_session['processing'] = True
                    await process_files(update, context, user_id)

        if session['file_count'] >= MAX_FILES_PER_USER:
            session['processing'] = True
            await process_files(update, context, user_id)
        else:
            task = asyncio.create_task(delayed_process())
            processing_tasks[user_id] = task

    except Exception as e:
        logger.error(f"Error handling document: {e}")
        await update.message.reply_text(
            f"❌ Ошибка при обработке файла: {str(e)}\n"
            "Попробуйте снова или обратитесь в поддержку."
        )


async def process_files(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int):
    session = user_sessions.get(user_id)
    if not session or not session['files']:
        return

    file_paths = session['files'].copy()
    temp_excel_path = None

    try:
        processing_msg = await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="⏳ Обработка файлов... Подождите немного."
        )

        extractor = ParticipantExtractor()
        success = extractor.process_files(file_paths)

        if not success:
            await processing_msg.edit_text(
                "❌ Не удалось обработать файлы. Проверьте, что это корректный экспорт из Telegram."
            )
            clear_user_session(user_id)
            return

        participants = extractor.get_participants()
        mentions = extractor.get_mentions()
        channels = extractor.get_channels()
        participant_count = len(participants)

        for file_path in file_paths:
            safe_delete_file(file_path)
        clear_user_session(user_id)

        if participant_count < MAX_PARTICIPANTS_FOR_LIST:
            generator = ExcelGenerator()
            result_text = generator.format_participant_list(participants)
            await processing_msg.edit_text(result_text)
        else:
            generator = ExcelGenerator()
            temp_excel = tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx')
            temp_excel_path = temp_excel.name
            temp_excel.close()

            generator.generate_file(
                participants=participants,
                mentions=mentions if mentions else None,
                channels=channels if channels else None,
                output_path=temp_excel_path
            )

            await processing_msg.edit_text(
                f"✅ Обработка завершена!\n"
                f"📊 Найдено участников: {participant_count}.\n"
                f"📎 Отправляю Excel-файл..."
            )

            with open(temp_excel_path, 'rb') as excel_file:
                await context.bot.send_document(
                    chat_id=update.effective_chat.id,
                    document=excel_file,
                    filename=f"участники_чата_{participant_count}.xlsx",
                    caption=f"📊 Экспорт участников чата\n"
                           f"Участников: {participant_count}\n"
                           f"Упоминаний: {len(mentions)}\n"
                           f"Каналов: {len(channels)}"
                )

            safe_delete_file(temp_excel_path)

    except Exception as e:
        logger.error(f"Error processing files: {e}", exc_info=True)
        await update.message.reply_text(
            f"❌ Произошла ошибка при обработке файлов: {str(e)}\n"
            "Попробуйте снова или обратитесь в поддержку."
        )
        for file_path in file_paths:
            safe_delete_file(file_path)
        if temp_excel_path and os.path.exists(temp_excel_path):
            safe_delete_file(temp_excel_path)
        clear_user_session(user_id)


def main():
    bot_token = os.getenv('BOT_TOKEN')

    if not bot_token:
        logger.error("BOT_TOKEN не найден в переменных окружения!")
        logger.error("Создайте файл .env с BOT_TOKEN=ваш_токен")
        return

    application = Application.builder().token(bot_token).build()

    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("cancel", cancel_command))
    application.add_handler(CommandHandler("process", process_command))
    application.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    logger.info("Бот запускается...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
