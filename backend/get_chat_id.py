"""
get_chat_id.py — Helper to discover your Telegram chat ID.

Run this AFTER adding TELEGRAM_BOT_TOKEN to .env:

    cd backend
    source ../.venv/bin/activate
    python get_chat_id.py

Then send /start (or any message) to your bot on Telegram.
This script prints your chat ID — paste it into .env as TELEGRAM_ALLOWED_CHAT_IDS.
"""

import asyncio
import sys
from pathlib import Path

# Load .env from project root
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

import os
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

if not TOKEN:
    print("\n❌  TELEGRAM_BOT_TOKEN not set in .env")
    print("   Get a token from @BotFather on Telegram first.\n")
    sys.exit(1)


async def main():
    from telegram import Update
    from telegram.ext import Application, MessageHandler, CommandHandler, ContextTypes, filters

    print("\n🤖  Chat ID Finder running...")
    print("━" * 45)
    print("➡  Open Telegram and send ANY message to your bot.")
    print("   Your chat ID will appear below.")
    print("   Press Ctrl+C to stop.\n")

    async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        user = update.effective_user
        print(f"✅  FOUND YOUR CHAT ID!")
        print(f"━" * 45)
        print(f"   Chat ID  : {chat.id}")
        print(f"   Your name: {user.full_name}")
        print(f"   Username : @{user.username or 'none'}")
        print(f"━" * 45)
        print(f"\n📋  Add this to your .env file:")
        print(f"    TELEGRAM_ALLOWED_CHAT_IDS={chat.id}\n")
        await update.message.reply_text(
            f"✅ Got it!\n\nYour chat ID is: `{chat.id}`\n\n"
            f"Add this to your .env:\n"
            f"`TELEGRAM_ALLOWED_CHAT_IDS={chat.id}`",
            parse_mode="Markdown"
        )

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", handle))
    app.add_handler(MessageHandler(filters.ALL, handle))

    await app.initialize()
    await app.start()
    await app.updater.start_polling(drop_pending_updates=True)

    # Wait for Ctrl+C
    try:
        await asyncio.Event().wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        await app.updater.stop()
        await app.stop()
        await app.shutdown()
        print("\n👋  Chat ID finder stopped.")

if __name__ == "__main__":
    asyncio.run(main())
