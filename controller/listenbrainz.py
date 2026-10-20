from utils.listenbrainzutils import _HISTORY_CACHE, _HISTORY_LOCK, HISTORY_TTL, _NOW_CACHE, _NOW_LOCK, NOW_TTL, LB_USERNAME, _fetch_recent, _fetch_now, _serve
from flask import Blueprint, jsonify

listenbrainz_bp = Blueprint("listenbrainz", __name__)

@listenbrainz_bp.route("/api/listenbrainz/recent")
def listenbrainz_recent():
    if not LB_USERNAME:
        return jsonify(ok=False, error="LISTENBRAINZ_USERNAME is not set"), 503
    return _serve(_HISTORY_CACHE, _HISTORY_LOCK, HISTORY_TTL, _fetch_recent)


@listenbrainz_bp.route("/api/listenbrainz/now")
def listenbrainz_now():
    if not LB_USERNAME:
        return jsonify(ok=False, error="LISTENBRAINZ_USERNAME is not set"), 503
    return _serve(_NOW_CACHE, _NOW_LOCK, NOW_TTL, _fetch_now)
