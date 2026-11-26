"""Video Downloader backend — Flask + yt-dlp + ffmpeg.

Endpoints:
  GET  /                  -> serves the frontend (index.html)
  GET  /api/health        -> {"status": "ok"}
  POST /api/info          -> {url} returns title/thumbnail/duration/formats
  GET  /api/download      -> ?url=...&format=mp4|mp3|avi|webm streams the file back

Run locally:
  pip install -r requirements.txt
  python server.py            (serves on http://127.0.0.1:5000)

Production (Render, see render.yaml / Dockerfile):
  gunicorn --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 300 server:app
"""

import os
import re
import shutil
import tempfile
import urllib.parse

from flask import Flask, jsonify, request, send_file, after_this_request

import yt_dlp
from yt_dlp.utils import DownloadError, ExtractorError, UnsupportedError

app = Flask(__name__, static_folder=".", static_url_path="")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
MAX_HEIGHT = 1080  # cap video quality so free-tier downloads stay manageable
FORMATS = {
    # format: (yt-dlp format selector, postprocessors)
    # The trailing "/b" fallback matters: single-file sources (direct mp4
    # links, many Instagram/Facebook/TikTok videos, HLS renditions) offer
    # only one combined format, so "bv*+ba" alone fails with
    # "Requested format is not available" on them.
    "mp4": (
        "bv*[height<=1080]+ba/b[height<=1080]/b",
        [{"key": "FFmpegVideoConvertor", "preferedformat": "mp4"}],
    ),
    "webm": (
        "bv*[height<=1080]+ba/b[height<=1080]/b",
        [{"key": "FFmpegVideoConvertor", "preferedformat": "webm"}],
    ),
    "avi": (
        "bv*[height<=1080]+ba/b[height<=1080]/b",
        [{"key": "FFmpegVideoConvertor", "preferedformat": "avi"}],
    ),
    "mp3": (
        "ba/b",
        [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}],
    ),
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _is_public_url(url):
    """Reject non-http(s) URLs and local/private hosts (basic SSRF guard)."""
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return False
        host = (parsed.hostname or "").lower()
        if not host or host == "localhost":
            return False
        if host.startswith("127.") or host.startswith("10.") or host.startswith("192.168."):
            return False
        if host.startswith("172."):
            try:
                second = int(host.split(".")[1])
                if 16 <= second <= 31:
                    return False
            except (ValueError, IndexError):
                pass
        return True
    except Exception:
        return False


def _safe_filename(name, ext):
    """Make a download filename safe for browsers and filesystems."""
    name = re.sub(r"[\\/:*?\"<>|]+", " ", name or "video").strip()
    name = re.sub(r"\s+", " ", name)[:100] or "video"
    return f"{name}.{ext}"


def _classify_error(exc):
    """Map a yt-dlp error to (http_status, error_code, user_message)."""
    msg = str(exc) or "Download failed."
    low = msg.lower()
    if "unsupported url" in low:
        return 400, "unsupported_url", (
            "This link is not supported. Try a link from Instagram, Facebook, "
            "X, TikTok, Vimeo, YouTube or another supported site."
        )
    if any(k in low for k in (
        "unable to obtain file audio codec", "no audio",
    )):
        return 422, "no_audio", (
            "This video has no audio track, so an MP3 cannot be created "
            "from it. Try MP4 instead."
        )
    if any(k in low for k in (
        "private video", "video unavailable", "no longer available",
        "has been removed", "has been deleted", "not available",
        "this video is private", "account is private",
    )):
        return 404, "unavailable", (
            "This video is private, deleted or no longer available."
        )
    if any(k in low for k in (
        "failed to extract any player response", "player response",
        "po token", "proof of origin",
    )):
        return 502, "youtube_blocked", (
            "YouTube is blocking downloads from this server right now. "
            "Please try again in a while, or try a TikTok, X or Facebook link."
        )
    if any(k in low for k in (
        "sign in to confirm", "confirm you're not a bot", "login required",
        "log in", "cookies", "rate-limit", "too many requests",
        "unable to download", "http error 429", "http error 403",
    )):
        return 502, "platform_blocked", (
            "The platform blocked this download right now (login wall, "
            "bot check or rate limit). Please try again later, or try a "
            "different link."
        )
    return 502, "download_failed", msg[:300]


def _ydl_opts_base():
    return {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "no_color": True,
        # A real browser user-agent helps some platforms accept the request.
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0 Safari/537.36"
            )
        },
        # YouTube: the "web" player client is blocked on datacenter IPs
        # (Render, this VM) with a bot check / 429. The "android" client
        # uses a different player API that is not blocked the same way,
        # so try web first (full formats) and fall back to android
        # (360p/720p) when web fails. Verified 2026-11-26: both of his
        # failing videos download end-to-end this way.
        "extractor_args": {
            "youtube": {"player_client": ["web", "android"]},
        },
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    return app.send_static_file("index.html")


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/api/info", methods=["POST"])
def info():
    data = request.get_json(silent=True) or {}
    url = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "No URL provided.", "code": "missing_url"}), 400
    if not _is_public_url(url):
        return jsonify({"error": "That URL is not valid.", "code": "invalid_url"}), 400

    opts = _ydl_opts_base()
    opts["skip_download"] = True
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            meta = ydl.extract_info(url, download=False)
    except (DownloadError, ExtractorError, UnsupportedError) as exc:
        status, code, message = _classify_error(exc)
        return jsonify({"error": message, "code": code}), status
    except Exception as exc:  # noqa: BLE001 - keep the API from ever crashing
        return jsonify({"error": f"Unexpected error: {exc}", "code": "internal"}), 500

    formats = []
    seen = set()
    for f in (meta.get("formats") or [])[::-1]:
        key = (f.get("format_id"), f.get("ext"))
        if key in seen:
            continue
        seen.add(key)
        height = f.get("height")
        resolution = f.get("resolution")
        if not resolution:
            if height:
                resolution = f"{height}p"
            elif (f.get("vcodec") not in (None, "none")
                    or f.get("ext") in ("mp4", "webm", "mkv", "avi", "mov", "flv", "m4v")):
                resolution = "video"
            else:
                resolution = "audio"
        formats.append({
            "format_id": f.get("format_id"),
            "ext": f.get("ext"),
            "resolution": resolution,
            "filesize": f.get("filesize") or f.get("filesize_approx"),
        })
        if len(formats) >= 20:
            break

    return jsonify({
        "title": meta.get("title"),
        "thumbnail": meta.get("thumbnail"),
        "duration": meta.get("duration"),
        "uploader": meta.get("uploader") or meta.get("channel"),
        "webpage_url": meta.get("webpage_url") or url,
        "extractor": meta.get("extractor"),
        "formats": formats,
    })


@app.route("/api/download", methods=["GET"])
def download():
    url = (request.args.get("url") or "").strip()
    fmt = (request.args.get("format") or "mp4").strip().lower()
    if not url:
        return jsonify({"error": "No URL provided.", "code": "missing_url"}), 400
    if fmt not in FORMATS:
        return jsonify({
            "error": f"Unknown format '{fmt}'. Use mp4, mp3, avi or webm.",
            "code": "bad_format",
        }), 400
    if not _is_public_url(url):
        return jsonify({"error": "That URL is not valid.", "code": "invalid_url"}), 400

    format_selector, postprocessors = FORMATS[fmt]
    tmpdir = tempfile.mkdtemp(prefix="vd-")

    @after_this_request
    def cleanup(response):
        shutil.rmtree(tmpdir, ignore_errors=True)
        return response

    opts = _ydl_opts_base()
    opts.update({
        "format": format_selector,
        "outtmpl": os.path.join(tmpdir, "%(title).80B.%(ext)s"),
        "postprocessors": postprocessors,
        "restrictfilenames": True,
    })
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            meta = ydl.extract_info(url, download=True)
    except (DownloadError, ExtractorError, UnsupportedError) as exc:
        status, code, message = _classify_error(exc)
        return jsonify({"error": message, "code": code}), status
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": f"Unexpected error: {exc}", "code": "internal"}), 500

    files = [f for f in os.listdir(tmpdir)
             if os.path.isfile(os.path.join(tmpdir, f))]
    if not files:
        return jsonify({
            "error": "Download finished but no file was produced.",
            "code": "no_file",
        }), 502
    # If several files appeared (e.g. thumbnail), take the largest media file.
    files.sort(key=lambda f: os.path.getsize(os.path.join(tmpdir, f)), reverse=True)
    filepath = os.path.join(tmpdir, files[0])
    title = (meta or {}).get("title") or "video"
    ext = os.path.splitext(files[0])[1].lstrip(".") or fmt
    return send_file(
        filepath,
        as_attachment=True,
        download_name=_safe_filename(title, ext),
    )


@app.after_request
def _cors(response):
    # The frontend is served from the same origin in production; this also
    # lets the page work if it is hosted on a different domain later.
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, threaded=True)
