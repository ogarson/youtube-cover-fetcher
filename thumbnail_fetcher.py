"""YouTube URL parsing and thumbnail fetching with quality fallback."""

import re
from dataclasses import dataclass
from io import BytesIO

import requests


@dataclass
class ThumbnailResult:
    video_id: str
    quality: str
    resolution: str
    image_data: bytes
    title: str = ""


# YouTube thumbnail qualities from highest to lowest
_QUALITIES = [
    ("maxresdefault", "1280×720"),
    ("sddefault", "640×480"),
    ("hqdefault", "480×360"),
    ("mqdefault", "320×180"),
    ("default", "120×90"),
]

# Regex patterns for various YouTube URL formats
_URL_PATTERNS = [
    r"(?:https?://)?(?:www\.)?youtube\.com/watch\?.*v=([A-Za-z0-9_-]{11})",
    r"(?:https?://)?youtu\.be/([A-Za-z0-9_-]{11})",
    r"(?:https?://)?(?:www\.)?youtube\.com/embed/([A-Za-z0-9_-]{11})",
    r"(?:https?://)?(?:www\.)?youtube\.com/v/([A-Za-z0-9_-]{11})",
    r"(?:https?://)?(?:www\.)?youtube\.com/shorts/([A-Za-z0-9_-]{11})",
    r"(?:https?://)?(?:www\.)?m\.youtube\.com/watch\?.*v=([A-Za-z0-9_-]{11})",
]


def extract_video_id(url: str) -> str | None:
    """Extract the 11-character YouTube video ID from a URL."""
    url = url.strip()
    for pattern in _URL_PATTERNS:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    # Check if the input is already a raw video ID
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url):
        return url
    return None


def fetch_thumbnail(video_id: str) -> ThumbnailResult | None:
    """Fetch the highest available thumbnail for a YouTube video.

    Tries qualities from maxresdefault down to default, returning the first
    that exists (HTTP 200).
    """
    session = requests.Session()
    session.headers.update(
        {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    )

    for quality, resolution in _QUALITIES:
        url = f"https://img.youtube.com/vi/{video_id}/{quality}.jpg"
        resp = session.get(url, timeout=10)
        if resp.status_code == 200 and len(resp.content) > 1000:
            return ThumbnailResult(
                video_id=video_id,
                quality=quality,
                resolution=resolution,
                image_data=resp.content,
            )

    return None


def fetch_video_title(video_id: str) -> str:
    """Fetch the video title via YouTube's oEmbed endpoint."""
    try:
        url = f"https://www.youtube.com/oembed?url=https://youtube.com/watch?v={video_id}&format=json"
        resp = requests.get(url, timeout=8)
        if resp.status_code == 200:
            return resp.json().get("title", "")
    except Exception:
        pass
    return ""
