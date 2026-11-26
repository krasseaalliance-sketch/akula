from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import ssl
from typing import Any

import httpx

MAX_API_BASE_URL = "https://platform-api2.max.ru"
MAX_MESSAGE_UPDATE_TYPES = [
    "message_created",
    "message_edited",
    "bot_started",
    "bot_added",
    "bot_removed",
    "bot_admin_permissions_changed",
]
# The deployed integration has only verified plain-text message delivery.
# Keep interactive buttons disabled until a real MAX sandbox callback proves support.
MAX_CAPTAIN_BUTTONS_SUPPORTED = False


def max_captain_delivery_payload(text: str) -> dict[str, str]:
    """Return the only captain payload currently supported by the MAX adapter."""
    return {"text": text}


class MaxApiError(RuntimeError):
    """Sanitized MAX API failure without credentials or response content."""

    def __init__(self, code: str, *, status_code: int | str | None = None) -> None:
        super().__init__(code)
        self.status_code = status_code


@dataclass(frozen=True)
class MaxMessageUpdate:
    chat_id: str
    message_id: str
    text: str
    sender_id: str | None
    sender_name: str | None
    sender_is_bot: bool
    sent_at: datetime | None
    edited_at: datetime | None
    reply_to_id: str | None
    event_type: str
    attachments: list[dict[str, Any]]
    raw_payload: dict[str, Any]


@dataclass(frozen=True)
class MaxBotStartedUpdate:
    chat_id: str
    sender_id: str
    payload: str


def parse_max_bot_started_update(payload: dict[str, Any]) -> MaxBotStartedUpdate | None:
    """Read MAX's bot_started deep-link proof without treating it as a work message."""
    if payload.get("update_type") != "bot_started":
        return None
    user = payload.get("user") if isinstance(payload.get("user"), dict) else {}
    chat_id = payload.get("chat_id")
    sender_id = user.get("user_id")
    start_payload = payload.get("payload")
    if chat_id is None or sender_id is None or not isinstance(start_payload, str) or not start_payload.startswith("link_"):
        return None
    return MaxBotStartedUpdate(str(chat_id), str(sender_id), start_payload)


def _timestamp(value: Any) -> datetime | None:
    if value is None:
        return None
    try:
        return datetime.fromtimestamp(int(value) / 1000, tz=UTC).replace(tzinfo=None)
    except (TypeError, ValueError, OverflowError):
        return None


def resolve_max_message_chat_id(payload: dict[str, Any]) -> str | None:
    """Resolve a stable external dialog id for group and private MAX updates.

    Group updates carry ``chat_id``.  A private dialog can instead contain
    only the sender/recipient user ids, so represent it with the same
    ``user:<max_user_id>`` key used by the Constructive dialog catalog.
    """
    message = payload.get("message") if isinstance(payload.get("message"), dict) else {}
    message_recipient = message.get("recipient") if isinstance(message.get("recipient"), dict) else {}
    payload_recipient = payload.get("recipient") if isinstance(payload.get("recipient"), dict) else {}
    recipient = message_recipient or payload_recipient
    payload_sender = payload.get("user") if isinstance(payload.get("user"), dict) else {}
    message_sender = message.get("sender") if isinstance(message.get("sender"), dict) else {}
    sender = message_sender or payload_sender
    if str(recipient.get("chat_type") or "").strip().lower() in {"dialog", "private", "user"}:
        direct_user_id = message_recipient.get("user_id") or payload_recipient.get("user_id")
        if not sender.get("is_bot"):
            direct_user_id = sender.get("user_id")
        return f"user:{direct_user_id}" if direct_user_id is not None else None

    for candidate in (
        payload.get("chat_id"),
        message_recipient.get("chat_id"),
        payload_recipient.get("chat_id"),
    ):
        if candidate is not None and str(candidate).strip():
            return str(candidate)

    sender_is_bot = bool(sender.get("is_bot", False))
    if sender_is_bot:
        direct_user_id = (
            message_recipient.get("user_id")
            or payload_recipient.get("user_id")
        )
    else:
        direct_user_id = sender.get("user_id") or message_sender.get("user_id")
    if direct_user_id is None:
        return None
    return f"user:{direct_user_id}"


def parse_max_message_update(payload: dict[str, Any]) -> MaxMessageUpdate | None:
    """Extract only supported message events from a MAX webhook update."""
    update_type = payload.get("update_type")
    if update_type not in {"message_created", "message_edited"}:
        return None
    message = payload.get("message") if isinstance(payload.get("message"), dict) else {}
    body = message.get("body") if isinstance(message.get("body"), dict) else {}
    sender = message.get("sender") if isinstance(message.get("sender"), dict) else {}
    if not sender and isinstance(payload.get("user"), dict):
        sender = payload["user"]
    chat_id = resolve_max_message_chat_id(payload)
    message_id = body.get("mid") or body.get("message_id") or message.get("message_id")
    text = body.get("text")
    if chat_id is None or message_id is None:
        return None
    attachments = body.get("attachments") if isinstance(body.get("attachments"), list) else []
    timestamp = message.get("timestamp") or payload.get("timestamp")
    reply_to = message.get("reply_to") if isinstance(message.get("reply_to"), dict) else {}
    body_reply_to = body.get("reply_to") if isinstance(body.get("reply_to"), dict) else {}
    link = message.get("link") if isinstance(message.get("link"), dict) else body.get("link") if isinstance(body.get("link"), dict) else {}
    reply_to_id = (
        message.get("reply_to_id")
        or payload.get("reply_to_id")
        or body.get("reply_to_id")
        or reply_to.get("message_id")
        or reply_to.get("id")
        or reply_to.get("mid")
        or body_reply_to.get("message_id")
        or body_reply_to.get("id")
        or body_reply_to.get("mid")
        or link.get("message_id")
        or link.get("mid")
    )
    return MaxMessageUpdate(
        chat_id=str(chat_id),
        message_id=str(message_id),
        text=text if isinstance(text, str) else "",
        sender_id=str(sender["user_id"]) if sender.get("user_id") is not None else None,
        sender_name=str(sender["name"]) if isinstance(sender.get("name"), str) and sender["name"].strip() else None,
        sender_is_bot=bool(sender.get("is_bot", False)),
        sent_at=_timestamp(timestamp),
        edited_at=_timestamp(timestamp) if payload.get("update_type") == "message_edited" else None,
        reply_to_id=str(reply_to_id) if reply_to_id is not None else None,
        event_type=str(update_type),
        attachments=attachments,
        raw_payload=payload,
    )


def parse_max_history_message(message: dict[str, Any], chat_id: str) -> MaxMessageUpdate | None:
    """Convert a message returned by GET /messages to the webhook shape."""
    body = message.get("body") if isinstance(message.get("body"), dict) else {}
    sender = message.get("sender") if isinstance(message.get("sender"), dict) else {}
    message_id = message.get("message_id") or message.get("id") or body.get("mid") or body.get("message_id")
    text = body.get("text")
    if message_id is None or not isinstance(text, str) or not text.strip():
        return None
    timestamp = message.get("timestamp")
    return MaxMessageUpdate(
        chat_id=str(chat_id),
        message_id=str(message_id),
        text=text,
        sender_id=str(sender["user_id"]) if sender.get("user_id") is not None else None,
        sender_name=str(sender["name"]) if isinstance(sender.get("name"), str) and sender["name"].strip() else None,
        sender_is_bot=bool(sender.get("is_bot", False)),
        sent_at=_timestamp(timestamp),
        edited_at=None,
        reply_to_id=None,
        event_type="history_message",
        attachments=body.get("attachments") if isinstance(body.get("attachments"), list) else [],
        raw_payload=message,
    )


def max_history_message_id(message: dict[str, Any]) -> str:
    """Return the stable MAX history identifier across response variants."""
    body = message.get("body") if isinstance(message.get("body"), dict) else {}
    value = message.get("message_id") or message.get("id") or body.get("mid") or body.get("message_id")
    return str(value) if value is not None else ""


class MaxBotClient:
    """Small synchronous client for the MAX bot API used by FastAPI services."""

    def __init__(
        self,
        access_token: str,
        *,
        base_url: str = MAX_API_BASE_URL,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 15.0,
    ) -> None:
        if not access_token or not access_token.strip():
            raise ValueError("MAX_ACCESS_TOKEN_NOT_CONFIGURED")
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": access_token, "Content-Type": "application/json"},
            transport=transport,
            verify=ssl.create_default_context(),
            timeout=timeout,
        )
        self._sent_by_key: dict[str, str] = {}

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = self._client.request(method, path, **kwargs)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", "UNKNOWN")
            raise MaxApiError(f"MAX_API_REQUEST_FAILED_{status}", status_code=status) from exc
        if not isinstance(data, dict):
            raise MaxApiError("MAX_API_INVALID_RESPONSE")
        return data

    def get_me(self) -> dict[str, Any]:
        return self._request("GET", "/me")

    def get_chat(self, chat_id: str) -> dict[str, Any]:
        return self._request("GET", f"/chats/{chat_id}")

    def get_message(self, message_id: str) -> dict[str, Any]:
        """Fetch one message by its stable MAX history identifier."""
        if not message_id or any(char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-" for char in message_id):
            raise ValueError("MAX_MESSAGE_ID_INVALID")
        return self._request("GET", f"/messages/{message_id}")

    def get_messages(
        self,
        chat_id: str,
        *,
        count: int = 100,
        from_timestamp: int | None = None,
        to_timestamp: int | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"chat_id": str(chat_id), "count": max(1, min(count, 100))}
        if from_timestamp is not None:
            params["from"] = from_timestamp
        if to_timestamp is not None:
            params["to"] = to_timestamp
        data = self._request("GET", "/messages", params=params)
        messages = data.get("messages")
        return [item for item in messages if isinstance(item, dict)] if isinstance(messages, list) else []

    def send_message(self, chat_id: str, text: str, *, idempotency_key: str) -> str:
        return self._send_message({"chat_id": str(chat_id)}, text, idempotency_key=idempotency_key)

    def send_reply(self, chat_id: str, reply_to_mid: str, text: str, *, idempotency_key: str) -> str:
        return self._send_message(
            {"chat_id": str(chat_id)},
            text,
            idempotency_key=idempotency_key,
            link={"type": "reply", "mid": str(reply_to_mid)},
        )

    def send_message_to_user(self, user_id: str, text: str, *, idempotency_key: str) -> str:
        """Send a direct message to one MAX user (not to a chat id)."""
        return self._send_message({"user_id": str(user_id)}, text, idempotency_key=idempotency_key)

    def delete_message(self, message_id: str) -> dict[str, Any]:
        """Delete one MAX message by an explicit, validated message id."""
        if not message_id or any(char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-" for char in message_id):
            raise ValueError("MAX_MESSAGE_ID_INVALID")
        return self._request("DELETE", "/messages", params={"message_id": message_id})

    def _send_message(self, recipient: dict[str, str], text: str, *, idempotency_key: str, link: dict[str, str] | None = None) -> str:
        if idempotency_key in self._sent_by_key:
            return self._sent_by_key[idempotency_key]
        payload: dict[str, Any] = {"text": text}
        if link is not None:
            payload["link"] = link
        data = self._request("POST", "/messages", params=recipient, json=payload)
        message = data.get("message") if isinstance(data.get("message"), dict) else data
        message_id = max_history_message_id(message)
        if message_id is None:
            raise MaxApiError("MAX_API_MESSAGE_ID_MISSING")
        result = str(message_id)
        self._sent_by_key[idempotency_key] = result
        return result

    def subscribe_webhook(self, url: str, secret: str) -> dict[str, Any]:
        if not url.startswith("https://"):
            raise ValueError("MAX_WEBHOOK_HTTPS_REQUIRED")
        if not secret or len(secret) < 5:
            raise ValueError("MAX_WEBHOOK_SECRET_REQUIRED")
        return self._request(
            "POST",
            "/subscriptions",
            json={"url": url, "update_types": MAX_MESSAGE_UPDATE_TYPES, "secret": secret},
        )

    def ensure_webhook_subscription(self, url: str, secret: str) -> dict[str, bool]:
        """Register the webhook and return the scheduler's normalized status shape."""
        response = self.subscribe_webhook(url, secret)
        subscribed = response.get("subscribed")
        if not isinstance(subscribed, bool):
            subscribed = response.get("success") is True
        repaired = response.get("repaired")
        if not isinstance(repaired, bool):
            repaired = subscribed
        return {"subscribed": subscribed, "repaired": repaired}

    def close(self) -> None:
        self._client.close()
