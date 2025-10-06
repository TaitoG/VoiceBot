from telegram import (Update, CallbackQuery, InlineQueryResultCachedVoice, 
                      InlineQueryResultCachedVideo, InlineKeyboardMarkup, InlineKeyboardButton)
from telegram.ext import (CallbackQueryHandler, CommandHandler, MessageHandler, 
                          filters, InlineQueryHandler, ContextTypes, ConversationHandler)
import logging
import sqlite3
import hashlib
import os
import converter
import database as db

logger = logging.getLogger(__name__)

def is_admin(user_id: int) -> bool:
    return user_id == int(os.getenv("ADMIN_USER_ID"))

async def inline_voice_query(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.inline_query.query.strip()
    try:
        offset = int(update.inline_query.offset) if update.inline_query.offset else 0
    except ValueError:
        offset = 0
    logger.info(f"Получен инлайн-запрос: '{query}', offset: {offset}")

    LIMIT = 50
    conn = db.get_connection()
    saved_voices = []
    next_offset = None

    try:
        if query:
            cursor = conn.execute('''
                SELECT file_id, title, type
                FROM voices 
                WHERE title LIKE ?
                ORDER BY timestamp DESC
                LIMIT ? OFFSET ?
            ''', ("%" + query + "%", LIMIT, offset))
            total_cursor = conn.execute('SELECT COUNT(*) FROM voices WHERE title LIKE ?', ("%" + query + "%",))
        else:
            cursor = conn.execute('''
                SELECT file_id, title, type
                FROM voices 
                ORDER BY timestamp DESC
                LIMIT ? OFFSET ?
            ''', (LIMIT, offset))
            total_cursor = conn.execute('SELECT COUNT(*) FROM voices')
            
        saved_voices = cursor.fetchall()

        total = total_cursor.fetchone()[0]
        if offset + LIMIT < total:
            next_offset = offset + LIMIT
        else:
            next_offset = None

    except sqlite3.Error as e:
        logger.error(f"Ошибка SQL: {e}")
    finally:
        conn.close()

    results = []
    for idx, voice in enumerate(saved_voices):
        file_id = voice['file_id']
        title = voice['title']
        type = voice['type']
        result_id = hashlib.md5(f"{file_id}_{offset}_{idx}".encode()).hexdigest()

        if not file_id or not title:
            logger.warning(f"Пропущен невалидный voice: {voice}")
            continue
        
        if type == 'voice':
            results.append(
                InlineQueryResultCachedVoice(
                    id=result_id,
                    voice_file_id=file_id,
                    title=title[:64]
                )
            )
        elif type == 'video_v':
            results.append(
                InlineQueryResultCachedVideo(
                    id=result_id,
                    video_file_id=file_id,
                    title=title[:64]
                )
            )
    try:
        await update.inline_query.answer(
            results,
            cache_time=10,
            next_offset=str(next_offset) if next_offset is not None else None
        )
        logger.info(f"Успешно отправлено {len(results)} результатов. Следующий offset: {next_offset}")
    except Exception as e:
        logger.error(f"Ошибка answerInlineQuery: {e}")

ASK_FOR_EDIT = 1.1
ASK_FOR_TYPE = 1.2
ENTER_DURATION = 1.3
ASK_FOR_TITLE = 1.4
CANCEL = 1.5

async def save_vm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_id = update.message.from_user.id
    if not is_admin(user_id):
        await update.message.reply_text("Только администратор может отправлять голосовые сообщения!")
        return ConversationHandler.END

    if update.message.voice:
        file_id = update.message.voice.file_id
        context.user_data['file_id'] = file_id
        context.user_data['file_type'] = 'voice'
        await update.message.reply_text("Как вы хотите подписать это голосовое сообщение?")

        return ASK_FOR_TITLE
    
    elif update.message.video_note:
        file_id = update.message.video_note.file_id
        context.user_data['file_id'] = file_id
        context.user_data['file_type'] = 'video_v'
        await update.message.reply_text("Как вы хотите подписать это видео сообщение?")

        return ASK_FOR_TITLE
    
    elif update.message.audio:
        file_id = update.message.audio.file_id
        context.user_data['file'] = update.message.audio
        context.user_data['file_id'] = file_id
        context.user_data['file_type'] = 'voice'
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("Да", callback_data="edit_yes")],
            [InlineKeyboardButton("Нет", callback_data="edit_no")]
        ])
        await update.message.reply_text("Это аудио. Я конвертирую его в голосовое сообщение. Хотите ли изменить его длительность?", reply_markup=keyboard)

        return ASK_FOR_EDIT

    elif update.message.video:
        file_id = update.message.video.file_id
        if update.message.video.duration > 60:
            await update.message.reply_text("Видео слишком длинное (макс 60 секунд). Пожалуйста, отправьте более короткое видео.")
            return ConversationHandler.END
        context.user_data['file'] = update.message.video
        context.user_data['file_id'] = file_id
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🎤 Голосовое", callback_data="type_voice")],
            [InlineKeyboardButton("🎥 Видео", callback_data="type_video")]
        ])
        await update.message.reply_text("Это видео. Как вы хотите конвертировать его?", reply_markup=keyboard)
        return ASK_FOR_TYPE

async def handle_type(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    if query.data == "type_voice":
        context.user_data['file_type'] = 'voice'
        await converter.convert_file(query, context)
        await query.edit_message_text("Как вы хотите подписать это голосовое сообщение?")
        return ASK_FOR_TITLE
    elif query.data == "type_video":
        context.user_data['file_type'] = 'video_v'
        await converter.convert_file(query, context)
        await query.edit_message_text("Как вы хотите подписать это видео сообщение?")
        return ASK_FOR_TITLE

async def edit_vm(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    query = update.callback_query
    await query.answer()
    if query.data == "edit_yes":
        await query.edit_message_text("Введите новую длительность в секундах в формате '00:14 - 00:44':")

        return ENTER_DURATION
    
    elif query.data == "edit_no":
        await converter.convert_file(query, context)
        await query.edit_message_text("Как вы хотите подписать это видео сообщение?")
        return ASK_FOR_TITLE
    else:
        await query.edit_message_text("Операция отменена.")
        return ConversationHandler.END

async def handle_duration(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    duration_text = update.message.text.strip()
    
    try:
        ss_str, to_str = [t.strip() for t in duration_text.split('-')]
        ss_parts = [int(part) for part in ss_str.split(':')]
        to_parts = [int(part) for part in to_str.split(':')]

        ss = sum(x * 60 ** i for i, x in enumerate(reversed(ss_parts)))
        to = sum(x * 60 ** i for i, x in enumerate(reversed(to_parts)))

        if ss < 0 or to <= ss:
            raise ValueError("Неверный диапазон времени.")
        
        await converter.convert_file(update, context, ss, to)
        
        await update.message.reply_text("Как вы хотите подписать это голосовое сообщение?")
        return ASK_FOR_TITLE

    except Exception as e:
        logger.error(f"Ошибка при разборе длительности: {e}")
        await update.message.reply_text("Пожалуйста, введите длительность в правильном формате '00:14 - 00:44'.")
        return ENTER_DURATION

async def handle_title(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if isinstance(update, CallbackQuery):
        update = update.callback_query
    title = update.message.text
    file_id = context.user_data.get('file_id')
    type = context.user_data.get('file_type')
    if file_id:
        if type == 'voice':
            db.save_voice_file_id(file_id, title, type)
            try:
                await context.bot.send_voice(chat_id=os.getenv("TARGET_CHAT_ID"), voice=file_id)
            except Exception as e:
                logger.error(f"Ошибка при отправке голосового сообщения: {e}")
            
            await update.message.reply_text(f"Голосовое сообщение сохранено с подписью: '{title}'")
            
        elif type == 'video_v':
            db.save_voice_file_id(file_id, title, type)
            try:
                await context.bot.send_video(chat_id=os.getenv("TARGET_CHAT_ID"), video=file_id)
            except Exception as e:
                logger.error(f"Ошибка при отправке видео сообщения: {e}")
            await update.message.reply_text(f"Видео сообщение сохранено с подписью: '{title}'")    

    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Операция отменена.")
    return ConversationHandler.END

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Скинь голосовое сообщение!")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Привет! Отправь голосовое сообщение, и я помогу его подписать.")

CHS_V = 2
CHS_T = 2.1

async def delete(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.message.from_user.id
    if not is_admin(user_id):
        await update.message.reply_text("Только администратор может удалять голосовые сообщения!")
        return
    context.user_data["action"] = "delete"
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔍 Выбрать", switch_inline_query_current_chat="")]])
    await update.message.reply_text("Нажмите кнопку ниже, чтобы выбрать голосовое сообщение для удаления:", reply_markup=keyboard)
    return CHS_V

async def edit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.message.from_user.id
    if not is_admin(user_id):
        await update.message.reply_text("Только администратор может редактировать голосовые сообщения!")
        return
    context.user_data["action"] = "edit"
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("🔍 Выбрать", switch_inline_query_current_chat="")]])
    await update.message.reply_text("Нажмите кнопку ниже, чтобы выбрать голосовое сообщение для редактирования:", reply_markup=keyboard)
    return CHS_V

async def handle_chosen_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    
    action = context.user_data.get("action")
    
    file_id = None

    if update.message.voice:
        file_id = update.message.voice.file_id
    elif update.message.video_note:
        file_id = update.message.video_note.file_id
    elif update.message.audio:
        file_id = update.message.audio.file_id
    elif update.message.video:
        file_id = update.message.video.file_id

    conn = db.get_connection()
    try:
        cursor = conn.execute('SELECT id FROM voices WHERE file_id = ?', (file_id,))
        row = cursor.fetchone()
        if not row:
            await update.message.reply_text("Этот файл не найден в базе данных.")
            return
        voice_id = row['id']
    except sqlite3.Error as e:
        logger.error(f"Ошибка SQL: {e}")
        await update.message.reply_text("Произошла ошибка при доступе к базе данных.")
        return
    finally:
        conn.close()

    if action == "delete":
        db.delete_voice_by_id(voice_id)
        await update.message.reply_text("Голосовое/видео сообщение удалено.")
        return ConversationHandler.END

    elif action == "edit":
        context.user_data['file_id'] = voice_id
        await update.message.reply_text(f"Введите новое имя для голосового/видео сообщения:")
        return CHS_T

async def handle_edit_title(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    voice_id = context.user_data.get('file_id')
    new_title = update.message.text

    if voice_id and new_title:
        db.edit_v_title(voice_id, new_title)
        await update.message.reply_text(f"Название голосового/видео сообщения обновлено.")
    context.user_data.pop('edit_voice_id', None)
    return ConversationHandler.END

async def sql(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    
    user_id = update.message.from_user.id
    if not is_admin(user_id):
        await update.message.reply_text("Только администратор может выполнять SQL-запросы!")
        return

    query = update.message.text.split(' ', 1)[1] if ' ' in update.message.text else ''

    if not query:
        await update.message.reply_text("Напиши SQL-запрос после команды!")
        return

    conn = db.get_connection()
    try:
        conn.execute(query)
        conn.commit()
        await update.message.reply_text("Запрос выполнен успешно!")
    except sqlite3.Error as e:
        await update.message.reply_text(f"Ошибка: {e}")
    finally:
        conn.close()
        
def register_handlers(app):
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("sql", sql))
    
    app.add_handler(ConversationHandler(
        entry_points=[CommandHandler("edit", edit), CommandHandler("delete", delete)],
        states={
            CHS_V: [MessageHandler(filters.VOICE | filters.VIDEO_NOTE |
                                    filters.AUDIO | filters.VIDEO, handle_chosen_file)],
            CHS_T: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_edit_title)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    ))
    app.add_handler(ConversationHandler(
        entry_points=[MessageHandler(filters.VOICE | filters.VIDEO_NOTE |
                                     filters.AUDIO | filters.VIDEO, save_vm)],
        states={
            ASK_FOR_EDIT: [CallbackQueryHandler(edit_vm)],
            ASK_FOR_TYPE: [CallbackQueryHandler(handle_type)],
            ENTER_DURATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_duration)],
            ASK_FOR_TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_title)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    ))
    
    # Message handlers
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_edit_title))
    app.add_handler(MessageHandler(filters.TEXT, handle_text))
    # Inline Query
    app.add_handler(InlineQueryHandler(inline_voice_query))