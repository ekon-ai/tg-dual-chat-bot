import asyncio
import logging

import aiohttp

logger = logging.getLogger(__name__)

_COMPLETION_URL = "https://llm.api.cloud.yandex.net/foundationModels/v1/completionAsync"
_OPERATION_URL = "https://operation.api.cloud.yandex.net/operations/{}"
_POLL_INTERVAL = 2.0
_TIMEOUT = 120.0


def to_yandex(history: list[dict]) -> list[dict]:
    return [{"role": m["role"], "text": m["content"]} for m in history]


async def _run(
    session: aiohttp.ClientSession,
    folder_id: str,
    api_key: str,
    model_id: str,
    messages: list[dict],
) -> str:
    headers = {
        "Authorization": f"Api-Key {api_key}",
        "x-folder-id": folder_id,
        "Content-Type": "application/json",
    }
    payload = {
        "modelUri": f"gpt://{folder_id}/{model_id}/latest",
        "completionOptions": {"stream": False, "temperature": 0.6, "maxTokens": "2000"},
        "messages": messages,
    }

    async with session.post(_COMPLETION_URL, json=payload, headers=headers) as resp:
        if resp.status != 200:
            body = await resp.text()
            raise RuntimeError(f"completionAsync failed [{resp.status}]: {body[:200]}")
        data = await resp.json()

    op_id = data.get("id")
    logger.info("Yandex operation started: %s", op_id)

    poll_headers = {"Authorization": f"Api-Key {api_key}"}
    elapsed = 0.0
    while elapsed < _TIMEOUT:
        await asyncio.sleep(_POLL_INTERVAL)
        elapsed += _POLL_INTERVAL
        async with session.get(
            _OPERATION_URL.format(op_id), headers=poll_headers
        ) as resp:
            if resp.status != 200:
                body = await resp.text()
                raise RuntimeError(f"Operation poll failed [{resp.status}]: {body[:200]}")
            op = await resp.json()

        if op.get("done"):
            logger.info("Operation %s done after %.0fs", op_id, elapsed)
            alternatives = op.get("response", {}).get("alternatives") or []
            if not alternatives:
                raise ValueError("Empty alternatives in operation response")
            return alternatives[0]["message"]["text"]

    raise TimeoutError(f"Operation {op_id} did not complete within {_TIMEOUT}s")


async def generate(
    session: aiohttp.ClientSession,
    folder_id: str,
    api_key: str,
    model_id: str,
    text: str,
) -> str:
    return await _run(session, folder_id, api_key, model_id, [{"role": "user", "text": text}])


async def call_yandex(
    folder_id: str,
    api_key: str,
    model_id: str,
    history: list[dict],
) -> str:
    async with aiohttp.ClientSession() as session:
        return await _run(session, folder_id, api_key, model_id, to_yandex(history))
