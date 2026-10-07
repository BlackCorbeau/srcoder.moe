import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

from flask import Blueprint, jsonify

listenbrainz_bp = Blueprint("listenbrainz", __name__)

LB_USERNAME = os.environ.get("LISTENBRAINZ_USERNAME", "").strip()
LB_TOKEN = os.environ.get("LISTENBRAINZ_TOKEN", "").strip()
HISTORY_TTL = 30
HISTORY_LIMIT = 30
API_BASE = "https://api.listenbrainz.org/1"

_history_lock = threading.Lock()
_history_cache: dict = {"at": 0.0, "payload": None, "error": None}

_YT_ID_RE = re.compile(r"(?:youtu\.be/|v=|shorts/)([\w-]{6,})")


def _get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    if LB_TOKEN:
        req.add_header("Authorization", f"Token {LB_TOKEN}")
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.load(resp)
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(data["error"])
    return data


def _cover(meta, origin_url):
    mbid = (meta.get("mbid_mapping") or {}).get("release_mbid")
    if mbid:
        return f"https://coverartarchive.org/release/{mbid}/front-250"

    if origin_url:
        match = _YT_ID_RE.search(origin_url)
        if match:
            return f"https://i.ytimg.com/vi/{match.group(1)}/hqdefault.jpg"
    return None


def _serialize_listen(item):
    meta = item.get("track_metadata") or {}
    additional = meta.get("additional_info") or {}
    origin_url = additional.get("origin_url")

    listened_at = item.get("listened_at")
    day = time.strftime("%Y-%m-%d", time.localtime(int(listened_at))) if listened_at else None

    duration = additional.get("duration")

    return {
        "id": item.get("recording_msid") or f"{meta.get('artist_name')}:{meta.get('track_name')}:{listened_at}",
        "album_id": None,
        "title": meta.get("track_name") or "Без названия",
        "artists": [meta["artist_name"]] if meta.get("artist_name") else [],
        "cover": _cover(meta, origin_url),
        "duration_ms": int(duration) * 1000 if duration else None,
        "day": day,
        "nowplaying": bool(item.get("playing_now")),
        "context": meta.get("release_name") or None,
        "url": origin_url,
    }


def _fetch_recent():
    user = urllib.parse.quote(LB_USERNAME)
    listens = _get(f"{API_BASE}/user/{user}/listens?count={HISTORY_LIMIT}")
    now = _get(f"{API_BASE}/user/{user}/playing-now")

    entries = []
    now_payload = now.get("payload") or {}
    playing = now_payload.get("playing_now")
    if isinstance(playing, dict):
        entries.append(_serialize_listen(playing))
    elif playing is True:
        for item in now_payload.get("listens") or []:
            if isinstance(item, dict) and item.get("playing_now"):
                entries.append(_serialize_listen(item))
                break

    for item in ((listens.get("payload") or {}).get("listens") or []):
        if isinstance(item, dict) and not item.get("playing_now"):
            entries.append(_serialize_listen(item))

    entries = entries[:HISTORY_LIMIT + 1]
    return {
        "ok": True,
        "updated_at": int(time.time()),
        "count": len(entries),
        "tracks": entries,
    }


@listenbrainz_bp.route("/api/listenbrainz/recent")
def listenbrainz_recent():
    if not LB_USERNAME:
        return jsonify(ok=False, error="LISTENBRAINZ_USERNAME is not set"), 503

    now = time.monotonic()
    with _history_lock:
        if _history_cache["payload"] is not None and now - _history_cache["at"] < HISTORY_TTL:
            return jsonify(_history_cache["payload"])

        try:
            payload = _fetch_recent()
        except (RuntimeError, OSError, ValueError, KeyError, AttributeError) as exc:
            if _history_cache["payload"] is not None:
                stale = dict(_history_cache["payload"])
                stale["stale"] = True
                return jsonify(stale)
            _history_cache["error"] = str(exc)
            return jsonify(ok=False, error=str(exc)), 502

        _history_cache["at"] = now
        _history_cache["payload"] = payload
        return jsonify(payload)
