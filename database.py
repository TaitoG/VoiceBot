import sqlite3 as sq
import logging

logger = logging.getLogger(__name__)

def get_connection():
    c = sq.connect('voice_messages.db')
    c.row_factory = sq.Row
    return c

def init_db():
    conn = get_connection()
    try:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS voices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_id TEXT NOT NULL,
                title TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        logger.info("Таблица 'voices' успешно создана или уже существует.")
    except sq.Error as e:
        logger.error(f"Ошибка при создании таблицы: {e}")
    finally:
        conn.close()

def save_voice_file_id(file_id: str, title: str, type: str):
    conn = get_connection()
    try:
        conn.execute('INSERT INTO voices (file_id, title, type) VALUES (?, ?, ?)', 
                     (file_id, title, type))
        conn.commit()
        logger.info(f"file_id {file_id} сохранен в базе данных.")
    except sq.Error as e:
        logger.error(f"Ошибка при сохранении file_id в базе данных: {e}")
    finally:
        conn.close()

def get_saved_voice_file_ids():
    conn = get_connection()
    try:
        cursor = conn.execute('SELECT file_id FROM voices ORDER BY timestamp DESC')
        file_ids = [row['file_id'] for row in cursor.fetchall()]
        logger.info(f"Получены {len(file_ids)} сохраненных voice_id из базы данных.")
    except sq.Error as e:
        logger.error(f"Ошибка при извлечении данных из базы данных: {e}")
        file_ids = []
    finally:
        conn.close()
    return file_ids

def get_saved_voices():
    conn = get_connection()
    try:
        cursor = conn.execute('SELECT id, file_id, title FROM voices ORDER BY timestamp DESC')
        saved_voices = cursor.fetchall()
        logger.info(f"Получены {len(saved_voices)} сохраненных голосовых сообщений.")
    except sq.Error as e:
        logger.error(f"Ошибка при извлечении данных из базы данных: {e}")
        saved_voices = []
    finally:
        conn.close()
    return saved_voices

def delete_voice_by_id(file_id):
    conn = get_connection()
    try:
        conn.execute('DELETE FROM voices WHERE id = ?', (file_id,))
        conn.commit()
        logger.info(f"Голосовое сообщение {file_id} удалено из базы данных.")
    except sq.Error as e:
        logger.error(f"Ошибка при удалении голосового сообщения из базы данных: {e}")
    finally:
        conn.close()
        
def edit_v_title(voice_id, new_title):
    conn = get_connection()
    try:
        conn.execute('UPDATE voices SET title = ? WHERE id = ?', (new_title, voice_id))
        conn.commit()
    except sq.Error as e:
        logger.error(f"Ошибка при обновлении заголовка: {e}")
    finally:
        conn.close()