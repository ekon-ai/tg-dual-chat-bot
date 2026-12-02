# tg-dual-bot

A Telegram bot that lets each user pick between **GigaChat** and **YandexGPT** models on the fly.  
Built with [aiogram 3](https://docs.aiogram.dev/en/latest/) and [`uv`](https://docs.astral.sh/uv/).

🇷🇺 [Русская версия — README.ru.md](README.ru.md)

---

![Bot screenshot](screenshot/screenshot.png)

▶️ [Watch demo (MP4)](screenshot/demo.mp4)

---

## Features

- **7 models across 2 providers** — GigaChat-2, GigaChat-2-Pro, GigaChat-2-Max, GigaChat-3-Ultra, YandexGPT 5.1, YandexGPT 5 Pro, Alice AI LLM
- **Per-user model switching** via `/model` inline keyboard — no restart required
- **Persistent conversation history** per user (configurable depth); survives model/provider switches mid-conversation
- `/clear` resets history and returns to the default model
- Structured error messages for auth failures, rate limits, and connectivity issues

## Commands

| Command | Description |
|---|---|
| `/start` | Welcome message, shows active model |
| `/model` | Inline keyboard to switch model/provider |
| `/status` | Show current provider and model |
| `/clear` | Clear conversation history |
| `/help` | List commands |

## Requirements

- Python 3.14+
- [`uv`](https://docs.astral.sh/uv/) package manager
- A Telegram bot token ([BotFather](https://t.me/BotFather))
- GigaChat API credentials ([Sber developer portal](https://developers.sber.ru/studio))
- Yandex AI Studio API key and folder ID ([Yandex Cloud console](https://console.yandex.cloud/))

> **Windows / GigaChat SSL:** The Минцифры root CA must be installed in the Windows Certificate Store.  
> `pip-system-certs` is bundled and patches `requests` automatically — no `verify_ssl_certs=False` needed.

## Setup

```bash
# 1. Clone and enter the repo
git clone https://github.com/your-username/tg-dual-bot.git
cd tg-dual-bot

# 2. Install dependencies
uv sync

# 3. Copy the example env file and fill in your credentials
cp .env.example .env
$EDITOR .env

# 4. Run
uv run tg-dual-bot
```

## Configuration (`.env`)

```dotenv
TELEGRAM_BOT_TOKEN=...

# Default model for new users — provider/model-id
DEFAULT_MODEL=gigachat/GigaChat-2

# Max messages kept per user (older pairs dropped)
MAX_HISTORY=20

# Yandex AI Studio
YANDEX_API_KEY=...
YANDEX_FOLDER_ID=...
YANDEX_MODEL_ID=yandexgpt-5.1   # used only when this bot is run standalone

# GigaChat
GIGACHAT_CREDENTIALS=...         # Base64(ClientID:Secret) from Sber portal
GIGACHAT_SCOPE=GIGACHAT_API_PERS
GIGACHAT_BASE_URL=https://gigachat.devices.sberbank.ru/api/v1
GIGACHAT_MODEL=GigaChat-2        # used only when this bot is run standalone
```

`DEFAULT_MODEL` is the single source of truth for model selection in the dual-provider bot.  
Format: `provider/model-id` — e.g. `yandex/yandexgpt-5-pro`.

## Project layout

```
src/tg_dual_bot/
├── __init__.py          # entry point (main)
├── bot.py               # dispatcher, handlers, session & history state
├── gigachat_provider.py # GigaChat SDK wrapper (asyncio.to_thread)
└── yandex.py            # Yandex async polling wrapper (aiohttp)
```

## License

MIT
