"""YouTube havolasini tekshirish, video nomi va muqovasini olish (kalitsiz va bepul)."""
from __future__ import annotations

import re
from urllib.parse import parse_qs, quote_plus, urlparse

import requests

from core import config

HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be"}


def normalize_url(raw: str) -> str:
    """Har xil ko‘rinishdagi havolani https://www.youtube.com/watch?v=... shakliga keltiradi."""
    raw = raw.strip()
    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or host not in HOSTS:
        raise ValueError("Bu YouTube havolasi emas. Videoni ochib, manzilini to‘liq nusxalang.")
    query = parse_qs(parsed.query)
    parts = [part for part in parsed.path.split("/") if part]
    video_id = ""
    if host == "youtu.be" and parts:
        video_id = parts[0]
    elif "v" in query:
        video_id = query["v"][0]
    elif len(parts) >= 2 and parts[0] in ("shorts", "live", "embed"):
        video_id = parts[1]
    if re.fullmatch(r"[\w-]{11}", video_id):
        return f"https://www.youtube.com/watch?v={video_id}"
    playlist = query.get("list", [""])[0]
    if parts[:1] == ["playlist"] and re.fullmatch(r"[\w-]{10,}", playlist):
        return f"https://www.youtube.com/playlist?list={playlist}"
    raise ValueError("Havolada video topilmadi. Video sahifasining manzilini nusxalang.")


def video_id(url: str) -> str:
    """normalize_url() qaytargan havoladagi video belgisi. Pleylistda bo‘sh."""
    return parse_qs(urlparse(url).query).get("v", [""])[0]


def fetch_title(url: str) -> str:
    """Video nomi. Internet bo‘lmasa yoki video yopiq bo‘lsa bo‘sh matn."""
    try:
        response = requests.get("https://www.youtube.com/oembed", params={"url": url, "format": "json"}, timeout=8)
        return str(response.json().get("title", "")).strip() if response.ok else ""
    except (requests.RequestException, ValueError):
        return ""


def thumbnail(video_id: str) -> bytes:
    """Video muqovasi. Bir marta yuklanadi, keyin diskdan olinadi. Internet bo‘lmasa bo‘sh qaytadi."""
    path = config.PICTURES_DIR / f"{video_id}.jpg"
    if path.exists():
        return path.read_bytes()
    try:
        response = requests.get(f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg", timeout=8)
    except requests.RequestException:
        return b""
    if not response.ok or not response.headers.get("Content-Type", "").startswith("image/"):
        return b""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response.content)
    return response.content


def search_url(query: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(query)}"
