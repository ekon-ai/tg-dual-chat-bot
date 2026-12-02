---
name: tg-yandex-bot-scaffold
description: Generate a Telegram bot skeleton using aiogram with Yandex AI Studio async text generation. Use when the user asks to create a Telegram bot that replies using YandexGPT in asynchronous mode.
---

Generate a Telegram bot with Yandex AI Studio async text generation.

## Reference Docs (read these first; do NOT browse the Yandex docs site)

Use ONLY the snippets below. The Yandex docs site is behind an anti-bot page and
searching it wastes tokens. Do not fetch OpenAI-compatible, Images, or Realtime API docs.

### Async generation request (Yandex Text Generation API)

POST https://ai.api.cloud.yandex.net/foundationModels/v1/completionAsync
Headers:
  Authorization: Api-Key <YANDEX_API_KEY>
  x-folder-id: <YANDEX_FOLDER_ID>
  Content-Type: application/json
Body:
{
  "modelUri": "gpt://<folder_id>/<model_id>/latest",
  "completionOptions": { "stream": false, "temperature": 0.6, "maxTokens": "2000" },
  "messages": [ { "role": "user", "text": "<user input>" } ]
}

Response:
{
  "id": "<operation_id>",
  "description": "...",
  "createdAt": "...",
  "done": false
}

Poll: GET https://operation.api.cloud.yandex.net/operations/<operation_id>
Headers: Authorization: Api-Key <YANDEX_API_KEY>
When "done": true, the generated text is at:
  response.alternatives[0].message.text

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
3. Because Yandex async mode returns an `Operation` ID and requires polling,
   do NOT block the handler. Use `asyncio.create_task()` to run the polling
   loop in the background, then send the final result back to the chat.
4. Load `TELEGRAM_BOT_TOKEN`, `YANDEX_API_KEY`, `YANDEX_FOLDER_ID`, and
   `YANDEX_MODEL_ID` from `.env` via `python-dotenv`; never hardcode any of them.

## Yandex async generation
5. Use the async endpoint `completionAsync` shown above — NOT the OpenAI-compatible
   Chat Completions API (which is synchronous). Endpoint base:
   `https://ai.api.cloud.yandex.net/foundationModels/v1/`.
6. All credentials and model selection come from `.env`:
   - `TELEGRAM_BOT_TOKEN`
   - `YANDEX_API_KEY`
   - `YANDEX_FOLDER_ID`
   - `YANDEX_MODEL_ID` — one of the Yandex-native Text Generation API models
     (the only ones that support `completionAsync`):
     `yandexgpt-5.1`, `yandexgpt-5-pro`, `aliceai-llm`
   Model URI is built as: `gpt://{YANDEX_FOLDER_ID}/{YANDEX_MODEL_ID}/latest`.
7. Flow:
   - Append the user's message to their history (see `## Conversation history`).
   - Build the `messages` array from the full history (use `"text"` key, not `"content"`).
   - POST to `completionAsync` → receive `Operation` object with `id`.
   - Poll `https://operation.api.cloud.yandex.net/operations/<id>` until `done: true`.
   - Extract `response.alternatives[0].message.text`, append as assistant entry, send.
8. Add basic logging and error handling for both the bot polling and the Operation
   polling loop (timeouts, non-200 responses, empty alternatives).

## Conversation history
- **Storage**: `user_history: dict[int, list[dict]]` keyed by Telegram `user_id`.
  In-memory only (cleared on restart). Format: `{"role": "user"|"assistant", "content": str}`.
- **Per-turn flow**: append `{"role": "user", "content": user_input}` BEFORE the
  API call; append `{"role": "assistant", "content": reply}` on success only.
  Never append on error.
- **Compaction**: before each API call, while `len(history) > MAX_HISTORY`, drop
  the two oldest entries (a user+assistant pair). Load `MAX_HISTORY` from `.env`
  as an int (default: 20 messages = 10 turns).
- **Building the Yandex `messages` array** — note Yandex uses `"text"`, NOT `"content"`:
  ```python
  [{"role": m["role"], "text": m["content"]} for m in history]
  ```
- **`/clear` command**: reset `user_history[user_id]` and reply "Conversation cleared."

## Constraints
- Do NOT use the synchronous `completion` endpoint; the whole point is async mode.
- Async mode does not support intermediate streaming; the user sees only the final result.
- `.env` is gitignored and must never be committed. Include a `.env.example`
  with placeholder keys instead.
- All required packages are already in `pyproject.toml`. If you add a new
  dependency, use `uv add <package>`, never `pip install`.
- Load `MAX_HISTORY` from `.env` (int, default 20). Add `MAX_HISTORY=20` to `.env.example`.