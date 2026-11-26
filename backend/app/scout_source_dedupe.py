"""Canonical identity and idempotent keys for Scout sources and signals."""

from __future__ import annotations

import hashlib
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "from", "ref", "ref_src"}


def canonicalize_source_url(url: str) -> str | None:
    value = url.strip()
    if not value:
        return None
    if not re.match(r"^https?://", value, flags=re.IGNORECASE):
        value = f"https://{value}"
    parsed = urlsplit(value)
    host = parsed.netloc.casefold()
    if host.startswith("m."):
        host = host[2:]
    if host == "www.t.me":
        host = "t.me"
    if host == "m.vk.com":
        host = "vk.com"
    path = re.sub(r"/{2,}", "/", parsed.path).rstrip("/")
    parts = [part for part in path.split("/") if part]
    if host == "t.me" and parts and parts[0] == "s":
        parts = parts[1:]
    if host == "t.me" and len(parts) > 1 and parts[-1].isdigit():
        parts = parts[:-1]
    path = "/" + "/".join(parts) if parts else ""
    query = urlencode([(key, val) for key, val in parse_qsl(parsed.query, keep_blank_values=True) if key.casefold() not in TRACKING_PARAMS])
    return urlunsplit(("https", host, path, query, ""))


def source_identity(platform: str, object_kind: str, canonical_url: str) -> str:
    return f"{platform.casefold()}:{object_kind.casefold()}:{canonical_url}"


def signal_dedupe_key(platform: str, source_identity_value: str, external_id: str | None, normalized_text: str) -> str:
    basis = external_id.strip() if external_id and external_id.strip() else " ".join(normalized_text.casefold().split())
    return hashlib.sha256(f"{platform.casefold()}|{source_identity_value}|{basis}".encode("utf-8")).hexdigest()
