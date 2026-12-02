import pip_system_certs.wrapt_requests  # MUST be first — patches requests SSL for GigaChat

import asyncio
import logging
import os

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)
from dotenv import load_dotenv

from . import gigachat_provider
from . import yandex as yandex_provider

load_dotenv()

logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
YANDEX_API_KEY = os.environ.get("YANDEX_API_KEY", "")
YANDEX_FOLDER_ID = os.environ.get("YANDEX_FOLDER_ID", "")
_DEFAULT_MODEL_ENV = os.environ.get("DEFAULT_MODEL", "gigachat/GigaChat-2")
MAX_HISTORY = int(os.environ.get("MAX_HISTORY", "20"))

KNOWN_MODELS: dict[str, list[str]] = {
    "gigachat": ["GigaChat-2", "GigaChat-2-Pro", "GigaChat-2-Max", "GigaChat-3-Ultra"],
    "yandex": ["yandexgpt-5.1", "yandexgpt-5-pro", "aliceai-llm"],
}


def _parse_model_env(raw: str) -> tuple[str, str]:
    if "/" in raw:
        provider, model_id = raw.split("/", 1)
        if provider in KNOWN_MODELS and model_id in KNOWN_MODELS[provider]:
            return provider, model_id
    logger.warning("DEFAULT_MODEL %r is invalid; falling back to gigachat/GigaChat-2", raw)
    return "gigachat", "GigaChat-2"


DEFAULT_PROVIDER, DEFAULT_MODEL_ID = _parse_model_env(_DEFAULT_MODEL_ENV)

_sessions: dict[int, dict] = {}   # user_id -> {provider, model}
_history: dict[int, list[dict]] = {}  # user_id -> canonical history


def _get_session(user_id: int) -> dict:
    if user_id not in _sessions:
        _sessions[user_id] = {"provider": DEFAULT_PROVIDER, "model": DEFAULT_MODEL_ID}
    return _sessions[user_id]


def _get_history(user_id: int) -> list[dict]:
    if user_id not in _history:
        _history[user_id] = []
    return _history[user_id]


bot = Bot(token=TELEGRAM_BOT_TOKEN)
dp = Dispatcher()


def _model_keyboard(user_id: int) -> InlineKeyboardMarkup:
    sess = _get_session(user_id)
    active = f"{sess['provider']}/{sess['model']}"
    rows = []
    for provider, models in KNOWN_MODELS.items():
        for m in models:
            key = f"{provider}/{m}"
            label = ("✓ " if key == active else "") + f"{provider}: {m}"
            rows.append([InlineKeyboardButton(text=label, callback_data=f"model:{key}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    sess = _get_session(message.from_user.id)
    await message.answer(
        "Hi! I'm a dual-provider AI bot.\n"
        f"Active model: {sess['provider']}/{sess['model']}\n\n"
        "Commands: /model /status /clear /help"
    )


@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "/start — welcome\n"
        "/model — switch AI model\n"
        "/status — current provider & model\n"
        "/clear — clear conversation history\n"
        "/help — this message"
    )


@dp.message(Command("status"))
async def cmd_status(message: Message) -> None:
    sess = _get_session(message.from_user.id)
    await message.answer(f"Provider: {sess['provider']}\nModel: {sess['model']}")


@dp.message(Command("clear"))
async def cmd_clear(message: Message) -> None:
    user_id = message.from_user.id
    _history[user_id] = []
    _sessions[user_id] = {"provider": DEFAULT_PROVIDER, "model": DEFAULT_MODEL_ID}
    await message.answer("Conversation cleared.")


@dp.message(Command("model"))
async def cmd_model(message: Message) -> None:
    await message.answer("Choose a model:", reply_markup=_model_keyboard(message.from_user.id))


@dp.callback_query(F.data.startswith("model:"))
async def cb_select_model(callback: CallbackQuery) -> None:
    key = callback.data[len("model:"):]
    provider, model_id = key.split("/", 1)
    user_id = callback.from_user.id
    _sessions[user_id] = {"provider": provider, "model": model_id}
    await callback.message.edit_reply_markup(reply_markup=_model_keyboard(user_id))
    await callback.answer(f"Switched to {provider}/{model_id}")


@dp.message(F.text)
async def handle_text(message: Message) -> None:
    await message.answer("Generating, please wait…")
    asyncio.create_task(_generate_and_reply(message, message.text))


async def _generate_and_reply(message: Message, user_text: str) -> None:
    user_id = message.from_user.id
    sess = _get_session(user_id)
    provider = sess["provider"]
    model_id = sess["model"]

    hist = _get_history(user_id)
    hist.append({"role": "user", "content": user_text})
    while len(hist) > MAX_HISTORY:
        hist = hist[2:]
    _history[user_id] = hist

    try:
        if provider == "gigachat":
            reply = await _call_gigachat(hist, model_id, provider)
        else:
            reply = await _call_yandex(hist, model_id, provider)
        _history[user_id].append({"role": "assistant", "content": reply})
        await message.answer(reply)
    except _ProviderError as e:
        if _history[user_id] and _history[user_id][-1]["role"] == "user":
            _history[user_id].pop()
        await message.answer(str(e))


class _ProviderError(Exception):
    pass


async def _call_gigachat(hist: list[dict], model_id: str, provider: str) -> str:
    try:
        return await gigachat_provider.call_gigachat(hist, model_id)
    except _ProviderError:
        raise
    except Exception as e:
        logger.error("GigaChat call failed", exc_info=True)
        s = str(e).lower()
        # Token refresh failure (more specific than generic auth)
        if ("token" in s or "oauth" in s) and ("refresh" in s or "expired" in s):
            raise _ProviderError("⚠️ GigaChat token refresh failed — credentials may have expired")
        # HTTP status codes embedded in message or via requests exception
        for code in _http_codes_in(e, s):
            if code in (401, 403):
                raise _ProviderError(f"⚠️ Auth failed for {provider} — check your API credentials")
            if code == 429:
                raise _ProviderError(f"⏳ Rate limit reached for {provider} — please wait and retry")
        if "unauthorized" in s or "auth" in s:
            raise _ProviderError(f"⚠️ Auth failed for {provider} — check your API credentials")
        if isinstance(e, (ConnectionError, TimeoutError, OSError)):
            raise _ProviderError(f"🔌 {provider} is unreachable — check your connection")
        if isinstance(e, ValueError):
            raise _ProviderError(f"⚠️ {provider} returned an empty response — try again")
        raise _ProviderError(f"❌ Unexpected error from {provider} — check the logs")


async def _call_yandex(hist: list[dict], model_id: str, provider: str) -> str:
    try:
        return await yandex_provider.call_yandex(YANDEX_FOLDER_ID, YANDEX_API_KEY, model_id, hist)
    except _ProviderError:
        raise
    except Exception as e:
        logger.error("Yandex call failed", exc_info=True)
        s = str(e).lower()
        if isinstance(e, aiohttp.ClientResponseError):
            if e.status in (401, 403):
                raise _ProviderError(f"⚠️ Auth failed for {provider} — check your API credentials")
            if e.status == 429:
                raise _ProviderError(f"⏳ Rate limit reached for {provider} — please wait and retry")
        if isinstance(e, (aiohttp.ClientError, asyncio.TimeoutError, TimeoutError)):
            raise _ProviderError(f"🔌 {provider} is unreachable — check your connection")
        for code in _http_codes_in(e, s):
            if code in (401, 403):
                raise _ProviderError(f"⚠️ Auth failed for {provider} — check your API credentials")
            if code == 429:
                raise _ProviderError(f"⏳ Rate limit reached for {provider} — please wait and retry")
        if isinstance(e, ValueError):
            raise _ProviderError(f"⚠️ {provider} returned an empty response — try again")
        raise _ProviderError(f"❌ Unexpected error from {provider} — check the logs")


def _http_codes_in(exc: Exception, msg: str) -> list[int]:
    codes: list[int] = []
    # requests.exceptions.HTTPError carries a response attribute
    response = getattr(exc, "response", None)
    if response is not None:
        status = getattr(response, "status_code", None)
        if isinstance(status, int):
            codes.append(status)
    # RuntimeError messages like "failed [401]:"
    import re
    for m in re.findall(r"\[(\d{3})]", msg):
        codes.append(int(m))
    return codes
