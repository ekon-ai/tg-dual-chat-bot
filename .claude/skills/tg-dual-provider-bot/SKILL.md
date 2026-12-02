---
name: tg-dual-provider-bot
description: >
  Generate a Telegram bot supporting both GigaChat and YandexGPT with a
  Claude Code-style model switcher (/model, paginated inline keyboard,
  ✓ highlight, callback-based in-place edit). Use when the user asks for a
  dual-provider bot or a model switching UI.
---

## Reference Docs

Do not browse aiogram, Sber, or Yandex docs. Reuse the snippets already in
the `tg-gigachat-bot-scaffold` and `tg-yandex-bot-scaffold` skills.

## Instructions

This skill is a routing layer. Do not reimplement provider auth or request logic.

1. Read the existing `tg-gigachat-bot-scaffold` and `tg-yandex-bot-scaffold`
   skills; reuse their call functions as-is.
2. Generate a thin dispatcher: session state `user_id -> {provider, model}`.
   Initialize each user's state from `DEFAULT_MODEL` (env var, format
   `<provider>/<model-id>`, e.g. `gigachat/GigaChat-2`).
3. `/model` command: paginated inline keyboard listing ALL models from BOTH
   providers (one model per row, grouped by provider, ✓ prefix on active).
   Known models:
   - `gigachat/GigaChat-2`, `gigachat/GigaChat-2-Pro`, `gigachat/GigaChat-2-Max`,
     `gigachat/GigaChat-3-Ultra`
   - `yandex/yandexgpt-5.1`, `yandex/yandexgpt-5-pro`, `yandex/aliceai-llm`
   Callback handler edits the message in place (no new message).
   Switching model also switches provider automatically.
4. Add `/status` (shows current provider + model), `/clear` (empties history,
   replies "Conversation cleared."), and `/help`.
5. Use aiogram 3.x only. Do not introduce a second framework.

### Model resolution precedence

Resolve the effective model for a user in this exact order — first match wins:

1. `session[user_id].model` — set by the user via `/model`.
2. `DEFAULT_MODEL` env var (format `provider/model-id`).
3. Built-in fallback: `gigachat/GigaChat-2`.

`GIGACHAT_MODEL` and `YANDEX_MODEL_ID` from `.env` are **NOT** used to pick the
active model in the dual-provider bot. They are only forwarded to the provider
call functions as the "provider default" when that provider's own scaffold is
used standalone. In the dual bot, the single source of truth is
`DEFAULT_MODEL` + per-user session state.

If `DEFAULT_MODEL` is malformed (no `/`, unknown provider, or unknown model id),
log a WARNING at startup and fall back to `gigachat/GigaChat-2`. Do not crash.

## Conversation history format

Store history per user as a list of plain dicts:

    history[user_id] = [
        {"role": "user", "content": "..."},
        {"role": "assistant", "content": "..."},
        ...
    ]

This canonical form is provider-agnostic. Convert at call time — do NOT store
provider-specific objects.

### GigaChat conversion

The GigaChat SDK uses `Messages` objects and a `MessagesRole` enum:

    from gigachat.models import Chat, Messages, MessagesRole

    ROLE_MAP_GC = {
        "user": MessagesRole.USER,
        "assistant": MessagesRole.ASSISTANT,
        "system": MessagesRole.SYSTEM,
    }

    def to_gigachat(history, model_id: str):
        # model_id = session[user_id]["model"].split("/")[1]
        # Pass model per-call so switching takes effect immediately.
        # Do NOT rely on the GIGACHAT_MODEL env var after init.
        return Chat(model=model_id, messages=[
            Messages(role=ROLE_MAP_GC[m["role"]], content=m["content"])
            for m in history
        ])

### Yandex conversion

The Yandex REST API uses `"text"`, not `"content"`:

    def to_yandex(history):
        return [
            {"role": m["role"], "text": m["content"]}
            for m in history
        ]

### Round-trip and append rules

- Append the **user** message to canonical history only when the provider
  call is about to be made (not on `/start`, `/help`, `/model`, `/status`).
- Append the **assistant** reply to canonical history as
  `{"role": "assistant", "content": <reply_text>}` — never as a provider
  object. This is what makes history survive a provider/model switch
  mid-conversation.
- On provider error, do NOT append the failed turn. History stays consistent
  with what the user actually saw.

### Compaction

Run compaction on the canonical list only:

    while len(history[user_id]) > MAX_HISTORY:
        history[user_id] = history[user_id][2:]   # drop oldest user+assistant pair

Never compact inside the provider call. `MAX_HISTORY` counts individual
messages, so `MAX_HISTORY=20` means 10 user+assistant pairs. `/clear` empties
`history[user_id]` and resets `session[user_id]` to `DEFAULT_MODEL`.

## Error handling

For every provider call, catch these cases and send a clear user-facing message.
Never silently drop an error. Always log the full exception at ERROR level.

| Condition | User message |
|---|---|
| HTTP 401 / 403, or GigaChat `Unauthorized` | ⚠️ Auth failed for `<provider>` — check your API credentials |
| HTTP 429 | ⏳ Rate limit reached for `<provider>` — please wait and retry |
| `aiohttp.ClientError`, `asyncio.TimeoutError`, socket errors | 🔌 `<provider>` is unreachable — check your connection |
| GigaChat token refresh failure | ⚠️ GigaChat token refresh failed — credentials may have expired |
| Empty response / no choices | ⚠️ `<provider>` returned an empty response — try again |
| Any other exception | ❌ Unexpected error from `<provider>` — check the logs |

After sending the error message to the user, do NOT retry automatically.
Let the user decide to retry by sending the message again.

## Constraints

- `.env` is gitignored and must never be committed. Include a `.env.example`
  with all placeholder keys.
- All env vars to load from `.env`:
  - `TELEGRAM_BOT_TOKEN`
  - `DEFAULT_MODEL` — **the only model selector** for new users, format
    `provider/model-id` (e.g. `gigachat/GigaChat-2`). Required.
  - `MAX_HISTORY` — max messages kept per user (default 20 = 10 pairs).
  - `GIGACHAT_CREDENTIALS`, `GIGACHAT_SCOPE`, `GIGACHAT_BASE_URL`,
    `GIGACHAT_MODEL` — passed through to the GigaChat scaffold; NOT used to
    choose the active model in this bot.
  - `YANDEX_API_KEY`, `YANDEX_FOLDER_ID`, `YANDEX_MODEL_ID` — passed through
    to the Yandex scaffold; NOT used to choose the active model in this bot.
- Add any missing packages with `uv add <package>`, never `pip install`.
- `import pip_system_certs.wrapt_requests` MUST be the absolute first import in
  the bot file — before `gigachat`, `aiogram`, or any other import. Required for
  GigaChat SSL on Windows (Минцифры root CA via Windows Certificate Store).