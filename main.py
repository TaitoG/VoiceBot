import os
import logging
from dotenv import load_dotenv
from telegram.ext import ApplicationBuilder
from database import init_db
from handlers import register_handlers

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)
    
if __name__ == "__main__":
    with open(".env", 'a+') as e:
        required_vars = [
        ("TOKEN_BOT"),
        ("ADMIN_USER_ID"),
        ]
        e.seek(0)
        content = e.read()
        for var in required_vars:
            if var not in content:
                val = input(f"Введите {var}: ")
                e.write(f"{var} = '{val}'\n")
                e.flush()
    init_db()
    load_dotenv()
    app = ApplicationBuilder().token(os.getenv("TOKEN_BOT")).build()
    register_handlers(app)
    logger.info("Бот запущен")
    app.run_polling()