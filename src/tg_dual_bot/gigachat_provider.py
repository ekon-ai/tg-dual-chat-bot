import asyncio
import logging
import os

from gigachat import GigaChat
from gigachat.models import Chat, Messages, MessagesRole

logger = logging.getLogger(__name__)

_ROLE_MAP = {
    "user": MessagesRole.USER,
    "assistant": MessagesRole.ASSISTANT,
    "system": MessagesRole.SYSTEM,
}

_client: GigaChat | None = None


def _get_client() -> GigaChat:
    global _client
    if _client is None:
        _client = GigaChat(
            credentials=os.environ.get("GIGACHAT_CREDENTIALS"),
            scope=os.environ.get("GIGACHAT_SCOPE", "GIGACHAT_API_PERS"),
            base_url=os.environ.get("GIGACHAT_BASE_URL"),
            model=os.environ.get("GIGACHAT_MODEL"),
        )
    return _client


def to_gigachat(history: list[dict], model_id: str) -> Chat:
    return Chat(
        model=model_id,
        messages=[
            Messages(role=_ROLE_MAP[m["role"]], content=m["content"])
            for m in history
        ],
    )


async def call_gigachat(history: list[dict], model_id: str) -> str:
    client = _get_client()
    chat_obj = to_gigachat(history, model_id)
    response = await asyncio.to_thread(client.chat, chat_obj)
    choices = response.choices
    if not choices:
        raise ValueError("GigaChat returned no choices")
    return choices[0].message.content
