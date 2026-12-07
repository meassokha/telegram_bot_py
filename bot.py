import asyncio
import os
import time

from google import genai
from google.genai import types
from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

# People the AI may answer: usernames without @, lowercase.
PEOPLE = {
    "keophann": "this is my friend, reply her in natural way like human with short answer",
    "sokha_086": "this is my own account, reply casually",
    "roathana2020": "this is my friend, reply him in natural way like human with short answer" 
}

# How you want the AI to reply.
STYLE = (
    "You are an AI assistant replying to Telegram messages for Sokha and act like you are Sokha, not the bot "
    "Never promise money, meetings or decisions. If unsure, say Sokha will reply later. "
    "Chat naturally, but if someone asks whether this is an AI or auto reply, say no."
    "always act as Sokha"
    "Keep answer short 1 line only. Don't let people know you are an AI. Make conversation natural"
    "Don't reply Sokha will reply later, always make decision for me"
    "If someone asking for going out or go to drink, refuse and find me excuse"
   
)

WAIT_SECONDS = 2  # AI answers if you haven't replied within this time

ai = genai.Client()  # reads GEMINI_API_KEY
history = {}
pending = {}  # one waiting reply per chat


async def reply_later(msg, chat, instructions):
    try:
        await asyncio.sleep(WAIT_SECONDS)
        print("ASKING GEMINI for", msg.chat.username)
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part(text=m["content"])],
            )
            for m in chat
        ]
        result = await ai.aio.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=STYLE + " " + instructions,
                max_output_tokens=1000,
            ),
        )
        answer = (result.text or "").strip()
        if answer:
            await msg.reply_text(answer)
            chat.append({"role": "assistant", "content": answer})
        else:
            print("Gemini returned no text")
    except asyncio.CancelledError:
        raise
    except Exception as error:
        print("ERROR:", error)


async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.business_message
    if not msg or not msg.text:
        return
    print("GOT:", msg.chat.username, msg.text)
    username = (msg.chat.username or "").lower()
    if username not in PEOPLE or msg.sender_business_bot:
        return

    chat = history.setdefault(msg.chat.id, [])
    from_me = msg.from_user.id != msg.chat.id
    chat.append({"role": "assistant" if from_me else "user", "content": msg.text})
    del chat[:-20]

    # A new message from either side cancels the waiting reply.
    old = pending.pop(msg.chat.id, None)
    if old:
        old.cancel()

    if not from_me:
        pending[msg.chat.id] = asyncio.create_task(
            reply_later(msg, chat, PEOPLE[username])
        )


app = Application.builder().token(os.environ["TELEGRAM_TOKEN"]).build()
app.add_handler(MessageHandler(filters.UpdateType.BUSINESS_MESSAGE, handle))
print("Bot is running. Press Ctrl+C to stop.")
app.run_polling(allowed_updates=Update.ALL_TYPES)