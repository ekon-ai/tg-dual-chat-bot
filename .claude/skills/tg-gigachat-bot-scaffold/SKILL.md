---
name: tg-gigachat-bot-scaffold
description: Generate a Telegram bot skeleton using aiogram with GigaChat async text generation. Use when the user asks to create a Telegram bot that replies using GigaChat in asynchronous mode. Includes .env configuration, logging, and certificate handling.
---

Generate a Telegram bot with GigaChat async text generation.

## Reference Docs (read these first; do NOT browse the GigaChat docs site)

Use ONLY the snippets below. Do not fetch the Sber developer docs site; the
primer above already contains everything needed. Do not fetch embeddings,
image generation, or streaming examples — this skill is text generation only.

### GigaChat async generation request

GigaChat's `gigachat` Python SDK is synchronous by default. Async mode is
achieved by running the SDK call in a thread via `asyncio.to_thread()` so the
aiogram event loop is never blocked.

POST `https://gigachat.devices.sberbank.ru/api/v1/chat/completions`
Headers:
  Authorization: Bearer <access_token>
  Content-Type: application/json
Body:
{
  "model": "<GIGACHAT_MODEL>",
  "messages": [ { "role": "user", "content": "<user input>" } ],
  "temperature": 0.6,
  "max_tokens": 2000
}

Response (OpenAI-compatible):
{
  "choices": [ { "message": { "role": "assistant", "content": "<text>" } } ],
  "usage": { ... }
}

SDK equivalent (what the skill should use):

```python
import pip_system_certs.wrapt_requests  # MUST be the first import — patches
                                        # requests to use the OS cert store
                                        # (Windows Certificate Store on
                                        # Windows) instead of certifi.
from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole
import os
import logging

logger = logging.getLogger(__name__)

giga = GigaChat(
    credentials=os.environ.get("GIGACHAT_CREDENTIALS"),
    scope=os.environ.get("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
    base_url=os.environ.get("GIGACHAT_BASE_URL"),
    model=os.environ.get("GIGACHAT_MODEL"),  # no hardcoded model name
    # verify_ssl_certs can stay at the default (True) now — pip_system_certs
    # makes requests trust the Windows Certificate Store, which must contain
    # the Минцифры root CA.
)

async def generate_gigachat_response(user_input: str) -> str:
    """Async wrapper around the synchronous GigaChat SDK call."""
    history = Chat(messages=[
        Messages(role=MessagesRole.USER, content=user_input),
    ])
    try:
        response = await asyncio.to_thread(giga.chat, history)
        return response.choices[0].message.content
    except Exception as e:
        logger.exception("GigaChat request failed")
        raise
```

### aiogram 3 minimal skeleton

from aiogram import Bot, Dispatcher
from aiogram.filters import CommandStart
from aiogram.types import Message

dp = Dispatcher()

@dp.message(CommandStart())
async def start(message: Message):
    await message.answer("Hi! Send me a prompt.")

## Bot side (aiogram 3.x)
1. `bot.py`: `Dispatcher`, `/start` handler returning a welcome text.
2. A catch-all text handler that accepts user input, immediately replies
   "Generating, please wait…", and then triggers the async generation flow.
3. Because the GigaChat SDK is synchronous, do NOT call it directly in the
   handler. Use `asyncio.create_task()` to run `generate_gigachat_response()`
   in the background, then send the final result back to the chat.
4. Load `TELEGRAM_BOT_TOKEN`, `GIGACHAT_CREDENTIALS`, `GIGACHAT_SCOPE`,
   `GIGACHAT_BASE_URL`, and `GIGACHAT_MODEL` from `.env` via `python-dotenv`;
   never hardcode any of them.

## GigaChat async generation
5. Use `asyncio.to_thread()` to wrap the synchronous SDK call as shown above —
   do NOT call `giga.chat()` directly from an async handler.
6. All credentials and model selection come from `.env`:
   - `TELEGRAM_BOT_TOKEN`
   - `GIGACHAT_CREDENTIALS` — Base64-encoded Client ID and Secret from the Sber
     developer portal
   - `GIGACHAT_SCOPE` — `GIGACHAT_API_PERS` (personal) or `GIGACHAT_API_CORP`
     (corporate)
   - `GIGACHAT_BASE_URL` — `https://gigachat.devices.sberbank.ru/api/v1`
   - `GIGACHAT_MODEL` — model name, e.g. `GigaChat-2`, `GigaChat-2-Pro`,
     `GigaChat-2-Max`, `GigaChat-3-Ultra`
7. Flow:
   - Append the user's message to their history (see `## Conversation history`).
   - Build a `Chat` object from the full history list (see section below).
   - Run `giga.chat(chat_obj)` via `asyncio.to_thread()` → receive response.
   - Extract `response.choices[0].message.content`, append as assistant entry, send.
8. Add basic logging and error handling for the SDK call (SDK exceptions, empty
   choices, network errors).

## Conversation history
- **Storage**: `user_history: dict[int, list[dict]]` keyed by Telegram `user_id`.
  In-memory only (cleared on restart). Format: `{"role": "user"|"assistant", "content": str}`.
- **Per-turn flow**: append `{"role": "user", "content": user_input}` BEFORE the
  API call; append `{"role": "assistant", "content": reply}` on success only.
  Never append on error.
- **Compaction**: before each API call, while `len(history) > MAX_HISTORY`, drop
  the two oldest entries (a user+assistant pair). Load `MAX_HISTORY` from `.env`
  as an int (default: 20 messages = 10 turns).
- **Building the `Chat` object** from full history:
  ```python
  Chat(messages=[
      Messages(
          role=MessagesRole.USER if m["role"] == "user" else MessagesRole.ASSISTANT,
          content=m["content"],
      )
      for m in history
  ])
  ```
- **`/clear` command**: reset `user_history[user_id]` and reply "Conversation cleared."

## Constraints
- Do NOT call the GigaChat SDK synchronously from an async handler; always use
  `asyncio.to_thread()`.
- `import pip_system_certs.wrapt_requests` MUST be the very first import in the
  file — before `gigachat`, `aiohttp`, or any other import.
- `.env` is gitignored and must never be committed. Include a `.env.example`
  with placeholder keys instead.
- Add the two missing dependencies before running: `uv add gigachat pip_system_certs`.
  Do NOT use `pip install` or create a `requirements.txt`.
- Load `MAX_HISTORY` from `.env` (int, default 20). Add `MAX_HISTORY=20` to `.env.example`.
