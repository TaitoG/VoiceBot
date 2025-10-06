import os
import tempfile
import subprocess
import logging
from telegram import Update
from telegram.ext import ContextTypes
from typing import Optional

logger = logging.getLogger(__name__)

async def convert_file(update: Update, context: ContextTypes.DEFAULT_TYPE, 
                       ss: Optional[int] = None, to: Optional[int] = None) -> None:
    b = context.bot
    f = context.user_data.get('file')
    type = context.user_data.get('file_type')
    temp_files = []

    try:
        i_suffix = ".mp3" if f.mime_type == "audio/mpeg" else ".mp4"
        o_suffix = ".ogg" if f.mime_type == "audio/mpeg" else ".mp4"
        input_tmp = tempfile.NamedTemporaryFile(delete=False, suffix=i_suffix)
        input_tmp.close()
        tg_file = await b.get_file(f.file_id)
        await tg_file.download_to_drive(custom_path=input_tmp.name)
        temp_files.append(input_tmp.name)
        logger.info(f"📥 Downloaded audio to {input_tmp.name}")

        output_tmp = tempfile.NamedTemporaryFile(delete=False, suffix=o_suffix)
        output_tmp.close()
        temp_files.append(output_tmp.name)
        
        cmd = [
            "ffmpeg", "-y",
            "-i", input_tmp.name,
            *(["-ss", str(ss), "-to", str(to)] if to is not None else []),
            *(["-vn",
            "-ac", "1",
            "-ar", "48000",
            "-c:a", "libopus",
            "-b:a", "32k",
            "-vbr", "on",
            "-compression_level", "10",
            "-frame_duration", "60",
            "-application", "voip",
            "-map_metadata", "-1"] if type == "voice" 
              else [
            "-vf", "scale=640:640:force_original_aspect_ratio=increase,crop=640:640",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-c:a", "aac",
            "-b:a", "96k",
            "-movflags", "+faststart",
                ]),
            output_tmp.name
        ]

        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        logger.info(f"🎙️ Converted audio to {output_tmp.name}")
        
        with open(output_tmp.name, "rb") as file:
            if type == "voice":
                msg = await b.send_voice(
                    chat_id=update.message.chat_id,
                    filename="voice.ogg",
                    duration=f.duration if not to else to - ss, 
                    voice=file
                )
                context.user_data["file_id"] = msg.voice.file_id
            elif type == "video_v":
                msg = await b.send_video_note(
                    chat_id=update.message.chat_id,
                    filename="video.mp4",
                    duration=f.duration if not to else to - ss,
                    video_note=file
                )
                context.user_data["file_id"] = msg.video_note.file_id
                
        logger.info("✅ Sent converted voice/video message")
        
    except subprocess.CalledProcessError:
        await update.message.reply_text("❌ Ошибка при конвертации аудио (ffmpeg).")
        logger.exception("FFmpeg conversion error")

    except Exception as e:
        await update.message.reply_text("❌ Произошла ошибка при обработке файла.")
        logger.exception(e)

    finally:
        for path in temp_files:
            try:
                os.unlink(path)
                logger.info(f"🧹 Deleted temp file: {path}")
            except Exception as cleanup_err:
                logger.warning(f"⚠️ Could not delete temp file {path}: {cleanup_err}")
