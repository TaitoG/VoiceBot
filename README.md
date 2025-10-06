# VoiceBot

A Telegram bot that lets you convert audio or video files into voice messages or video messages, with optional trimming, editing, and inline search for saved messages.

## Features

✅ Convert MP3 / M4A / MP4 / other audio/video files to Telegram voice/video messages  
✅ Optional trimming (e.g., 00:10 - 00:40) before sending  
✅ Inline mode — instantly send saved voice messages via @YourBotName  
✅ Admin-only panel for adding, editing, and deleting saved messages  
✅ Stores message info in SQLite  
✅ Clean async implementation using python-telegram-bot 22+


## Installation

```bash
git clone https://github.com/TaitoG/VoiceBot.git
cd VoiceBot
pip install -r requirements.txt
python3 main.py
```

## 💡 Usage

Convert and Save

Send the bot:
- a voice message
- an audio file (MP3, M4A, etc.)
- a video or video note

The bot will ask if you want to:
- Convert it to a voice message
- Convert it to a video message
- Trim it to a specific duration (e.g. 00:10 - 00:40)

Add a custom title for storage

Inline Search
In any chat, type: @YourBotName <query>
and the bot will show saved voice or video messages matching the title.

| Command   | Description                               |
| --------- | ----------------------------------------- |
| `/start`  | Start the bot                             |
| `/edit`   | Edit a saved voice/video title            |
| `/delete` | Delete a saved voice/video message        |
| `/sql`    | Execute SQL directly for some reason      |


## Requirements

- Python 3.9 or higher
- FFmpeg (for conversion)
- pip (Python package manager)


## Project Structure

VoiceBot/  
├─ converter.py        # Handles ffmpeg conversion logic  
├─ database.py         # SQLite helper functions  
├─ handlers.py         # Telegram command and message handlers  
├─ main.py             # Main entry point  
├─ requirements.txt    # Python dependencies  
└─ README.md           # This file


## License

This project is licensed under the MIT License.
