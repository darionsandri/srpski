"""YouTube Data API v3 (search + details) and Serbian caption fetching."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
import requests
from translit import to_latin

API = "https://www.googleapis.com/youtube/v3"


@dataclass
class Video:
    video_id: str
    title: str
    channel: str
    duration_sec: int
    audio_lang: str = ""
    has_captions: bool = False


@dataclass
class Segment:
    start: float
    end: float
    text: str  # Latin script


@dataclass
class Transcript:
    video_id: str
    segments: list[Segment] = field(default_factory=list)
    auto_generated: bool = False


_ID = r"[A-Za-z0-9_-]{11}"


def parse_video_id(url_or_id: str) -> str | None:
    """Accepts a bare id or any common YouTube URL (watch, youtu.be, shorts, embed, live, mobile)."""
    s = url_or_id.strip()
    if re.fullmatch(_ID, s):
        return s
    for pat in (rf"[?&]v=({_ID})", rf"youtu\.be/({_ID})", rf"/(?:shorts|embed|live|v)/({_ID})"):
        m = re.search(pat, s)
        if m:
            return m.group(1)
    return None


def parse_duration(iso: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def search(api_key: str, query: str, max_results: int = 15, manual_captions_only: bool = True) -> list[str]:
    params = {
        "part": "snippet", "type": "video", "q": query, "maxResults": max_results,
        "relevanceLanguage": "sr", "regionCode": "RS", "videoEmbeddable": "true",
        "safeSearch": "strict", "key": api_key,
    }
    if manual_captions_only:
        params["videoCaption"] = "closedCaption"
    r = requests.get(f"{API}/search", params=params, timeout=20)
    r.raise_for_status()
    return [it["id"]["videoId"] for it in r.json().get("items", []) if it.get("id", {}).get("videoId")]


def details(api_key: str, ids: list[str]) -> list[Video]:
    if not ids:
        return []
    r = requests.get(f"{API}/videos", params={
        "part": "snippet,contentDetails,status", "id": ",".join(ids[:50]), "key": api_key,
    }, timeout=20)
    r.raise_for_status()
    out = []
    for it in r.json().get("items", []):
        if not it.get("status", {}).get("embeddable", False):
            continue  # the app plays clips in the embedded player
        sn, cd = it["snippet"], it["contentDetails"]
        out.append(Video(
            video_id=it["id"],
            title=to_latin(sn.get("title", "")),
            channel=to_latin(sn.get("channelTitle", "")),
            duration_sec=parse_duration(cd.get("duration", "")),
            audio_lang=(sn.get("defaultAudioLanguage") or sn.get("defaultLanguage") or "").lower(),
            has_captions=cd.get("caption") == "true",
        ))
    return out


SERBIAN_CODES = ["sr", "sr-Latn", "sr-Cyrl", "sr-RS", "sh"]


class CaptionsBlocked(Exception):
    """YouTube refused the request (typical from cloud/datacenter IPs), as opposed to no captions."""


_BLOCK_HINTS = ("RequestBlocked", "IpBlocked", "TooManyRequests", "YouTubeRequestFailed", "PoTokenRequired")


def _transcript_api():
    """YouTube blocks caption requests from cloud servers (GitHub runners included).
    If WEBSHARE_PROXY_USERNAME/PASSWORD (residential plan) or CAPTION_PROXY_URL is set,
    route caption requests through it; otherwise connect directly (works from home)."""
    import os
    from youtube_transcript_api import YouTubeTranscriptApi
    user, pw = os.environ.get("WEBSHARE_PROXY_USERNAME"), os.environ.get("WEBSHARE_PROXY_PASSWORD")
    if user and pw:
        from youtube_transcript_api.proxies import WebshareProxyConfig
        return YouTubeTranscriptApi(proxy_config=WebshareProxyConfig(proxy_username=user, proxy_password=pw))
    url = os.environ.get("CAPTION_PROXY_URL")
    if url:
        from youtube_transcript_api.proxies import GenericProxyConfig
        return YouTubeTranscriptApi(proxy_config=GenericProxyConfig(http_url=url, https_url=url))
    return YouTubeTranscriptApi()


def fetch_transcript(video_id: str, allow_auto: bool = True) -> Transcript | None:
    """Serbian captions only (manual preferred). Cyrillic is transliterated to Latin.
    Returns None when the video has no Serbian captions; raises CaptionsBlocked when
    YouTube blocks the request. Uses the unofficial youtube-transcript-api (see README)."""
    api = _transcript_api()
    try:
        listing = api.list(video_id)
    except Exception as e:
        if any(h in type(e).__name__ for h in _BLOCK_HINTS):
            raise CaptionsBlocked(type(e).__name__) from e
        return None
    try:
        try:
            tr = listing.find_manually_created_transcript(SERBIAN_CODES)
        except Exception:
            if not allow_auto:
                return None
            tr = listing.find_generated_transcript(SERBIAN_CODES)
        fetched = tr.fetch()
    except Exception as e:
        if any(h in type(e).__name__ for h in _BLOCK_HINTS):
            raise CaptionsBlocked(type(e).__name__) from e
        return None
    segs = []
    for sn in fetched:
        text = to_latin(" ".join(sn.text.split()))
        if text and not text.startswith("["):
            segs.append(Segment(start=float(sn.start), end=float(sn.start + sn.duration), text=text))
    return Transcript(video_id, segs, auto_generated=tr.is_generated) if segs else None


def clip_text(tr: Transcript, start: float, end: float) -> str:
    """Text of every caption segment overlapping [start, end]."""
    return " ".join(s.text for s in tr.segments if s.end > start and s.start < end)
