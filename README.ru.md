# tg-dual-bot

Telegram-бот с поддержкой **GigaChat** и **YandexGPT** — каждый пользователь выбирает модель прямо в чате, без перезапуска бота.  
Построен на [aiogram 3](https://docs.aiogram.dev/en/latest/) и [`uv`](https://docs.astral.sh/uv/).

🇬🇧 [English version — README.md](README.md)

---

![Скриншот бота](screenshot/screenshot.png)

▶️ [Смотреть демо (MP4)](screenshot/demo.mp4)

---

## Возможности

- **7 моделей от 2 провайдеров** — GigaChat-2, GigaChat-2-Pro, GigaChat-2-Max, GigaChat-3-Ultra, YandexGPT 5.1, YandexGPT 5 Pro, Alice AI LLM
- **Переключение модели** через команду `/model` и инлайн-клавиатуру — без перезапуска
- **История диалога** у каждого пользователя своя; сохраняется при смене модели или провайдера
- `/clear` сбрасывает историю и возвращает модель по умолчанию
- Понятные сообщения об ошибках: ошибки авторизации, превышение лимитов, недоступность сервиса

## Команды

| Команда | Описание |
|---|---|
| `/start` | Приветствие и текущая модель |
| `/model` | Инлайн-клавиатура для выбора модели/провайдера |
| `/status` | Текущий провайдер и модель |
| `/clear` | Очистить историю диалога |
| `/help` | Список команд |

## Требования

- Python 3.14+
- Менеджер пакетов [`uv`](https://docs.astral.sh/uv/)
- Токен Telegram-бота ([BotFather](https://t.me/BotFather))
- Ключи GigaChat ([портал разработчиков Сбера](https://developers.sber.ru/studio))
- API-ключ и идентификатор каталога Yandex AI Studio ([консоль Yandex Cloud](https://console.yandex.cloud/))

> **Windows / SSL для GigaChat:** в Windows Certificate Store должен быть установлен корневой сертификат Минцифры.  
> Пакет `pip-system-certs` включён в зависимости и патчит `requests` автоматически — `verify_ssl_certs=False` не нужен.

## Установка

```bash
# 1. Клонировать репозиторий
git clone https://github.com/your-username/tg-dual-bot.git
cd tg-dual-bot

# 2. Установить зависимости
uv sync

# 3. Скопировать файл с переменными окружения и заполнить
cp .env.example .env
$EDITOR .env

# 4. Запустить
uv run tg-dual-bot
```

## Конфигурация (`.env`)

```dotenv
TELEGRAM_BOT_TOKEN=...

# Модель по умолчанию для новых пользователей — провайдер/модель
DEFAULT_MODEL=gigachat/GigaChat-2

# Максимум сообщений в истории на пользователя (старые пары удаляются)
MAX_HISTORY=20

# Yandex AI Studio
YANDEX_API_KEY=...
YANDEX_FOLDER_ID=...
YANDEX_MODEL_ID=yandexgpt-5.1   # используется только при автономном запуске Yandex-бота

# GigaChat
GIGACHAT_CREDENTIALS=...         # Base64(ClientID:Secret) с портала Сбера
GIGACHAT_SCOPE=GIGACHAT_API_PERS
GIGACHAT_BASE_URL=https://gigachat.devices.sberbank.ru/api/v1
GIGACHAT_MODEL=GigaChat-2        # используется только при автономном запуске GigaChat-бота
```

`DEFAULT_MODEL` — единственный источник истины для выбора модели в дуальном боте.  
Формат: `провайдер/идентификатор-модели`, например `yandex/yandexgpt-5-pro`.

## Структура проекта

```
src/tg_dual_bot/
├── __init__.py          # точка входа (main)
├── bot.py               # диспетчер, обработчики, состояние сессий и истории
├── gigachat_provider.py # обёртка над SDK GigaChat (asyncio.to_thread)
└── yandex.py            # обёртка над Yandex async polling (aiohttp)
```

## Лицензия

MIT
